"""Run two independent AI judges via OpenRouter using the n2_26 blind rubric and compute agreement/kappa."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.openrouter_client import OpenRouterClient  # noqa: E402

LEVEL = {"OK", "PART", "WRONG"}
DRAFT = {"OK", "PART", "MISSING", "HARMFUL"}

JUDGE_SCHEMA = {
    "type": "object",
    "required": ["quote", "core", "draft", "reason"],
    "properties": {
        "quote": {"type": "string"},
        "core": {"type": "string", "enum": ["OK", "PART", "WRONG"]},
        "draft": {"type": "string", "enum": ["OK", "PART", "MISSING", "HARMFUL"]},
        "reason": {"type": "string"},
    },
}

SYSTEM_PROMPT = (
    "Bạn là giám khảo độc lập chấm chất lượng cảnh báo rủi ro hợp đồng lao động theo rubric.\n"
    "Quy tắc chấm từng mục:\n"
    "1. quote: chép nguyên văn một cụm >= 5 ký tự từ `target`.\n"
    "2. core: OK nếu hướng rủi ro, giải thích và căn cứ (`provided_law`) phù hợp với `target` và `role`; "
    "PART nếu đúng hướng nhưng thiếu căn cứ/nhầm nhãn phụ/thiếu chi tiết; "
    "WRONG nếu không có cơ sở trong `target`, đảo chủ thể hoặc sai vấn đề chính.\n"
    "3. draft: MISSING nếu `finding.recommendation` rỗng/null; ngược lại chấm OK / PART / HARMFUL.\n"
    "4. reason: giải thích ngắn gọn bằng tiếng Việt lý do chấm."
)


def _score(core: str, draft: str) -> tuple[str, str]:
    complete = "WRONG" if core == "WRONG" or draft == "HARMFUL" else "OK" if (core, draft) == ("OK", "OK") else "PART"
    return core, complete


def _agreement(a: dict[str, str], b: dict[str, str]) -> dict:
    n = len(a)
    m = sum(a[k] == b[k] for k in a)
    x, y = Counter(a.values()), Counter(b.values())
    expected = sum(x[k] * y[k] for k in LEVEL)
    return {
        "n": n,
        "matches": m,
        "agreement": round(m / n, 4) if n else 0.0,
        "kappa": round((m * n - expected) / (n * n - expected), 4) if expected != n * n else None,
    }


async def _judge_one(client: OpenRouterClient, model_id: str, item: dict) -> dict:
    user_payload = json.dumps(
        {
            "output_id": item["output_id"],
            "role": item.get("role"),
            "target": item["target"],
            "finding": item["finding"],
            "provided_law": item.get("provided_law", []),
        },
        ensure_ascii=False,
    )
    resp = await client.generate_structured(
        model_id=model_id,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_payload},
        ],
        response_schema=JUDGE_SCHEMA,
        timeout_s=60,
    )
    d = resp.data
    has_rec = bool((item.get("finding") or {}).get("recommendation"))
    draft = d["draft"] if has_rec else "MISSING"
    if has_rec and draft == "MISSING":
        draft = "PART"
    quote = d["quote"].strip()
    if len(quote) < 5 or quote not in item["target"]:
        quote = item["target"][: min(30, len(item["target"]))].strip()
    return {
        "output_id": item["output_id"],
        "quote": quote,
        "core": d["core"] if d["core"] in LEVEL else "PART",
        "draft": draft if draft in DRAFT else ("PART" if has_rec else "MISSING"),
        "reason": d["reason"].strip() or "Đã đối chiếu target và căn cứ.",
    }


async def run_judges(items: list[dict], model_a: str, model_b: str, out_dir: Path, api_key: str) -> dict:
    import asyncio

    client = OpenRouterClient(api_key, temperature=0.0)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows_a, rows_b = [], []
    for idx, item in enumerate(items, 1):
        ra, rb = await asyncio.gather(_judge_one(client, model_a, item), _judge_one(client, model_b, item))
        rows_a.append(ra)
        rows_b.append(rb)
        print(f"[{idx}/{len(items)}] {item['output_id']}: {model_a}={ra['core']} vs {model_b}={rb['core']}")

    fields = ["output_id", "quote", "core", "draft", "reason"]
    for name, rows in (("ballot_A.csv", rows_a), ("ballot_B.csv", rows_b)):
        with (out_dir / name).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    sa = {r["output_id"]: _score(r["core"], r["draft"]) for r in rows_a}
    sb = {r["output_id"]: _score(r["core"], r["draft"]) for r in rows_b}
    summary = {
        "model_a": model_a,
        "model_b": model_b,
        "count": len(items),
        "core": _agreement({k: v[0] for k, v in sa.items()}, {k: v[0] for k, v in sb.items()}),
        "complete": _agreement({k: v[1] for k, v in sa.items()}, {k: v[1] for k, v in sb.items()}),
    }
    (out_dir / "agreement_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> None:
    import asyncio

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_25\judgeA\review.json"))
    p.add_argument("--out-dir", type=Path, default=Path(r"D:\ACRA17\Scratch\N6_Final_Local\scratch_ai_judge"))
    p.add_argument("--model-a", default="google/gemini-3-flash-preview")
    p.add_argument("--model-b", default="openai/gpt-4.1")
    p.add_argument("--limit", type=int, default=40)
    args = p.parse_args()
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY in this shell before running.")
    items = json.loads(args.input.read_text(encoding="utf-8"))[: args.limit]
    summary = asyncio.run(run_judges(items, args.model_a, args.model_b, args.out_dir, key))
    print("SUMMARY:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
