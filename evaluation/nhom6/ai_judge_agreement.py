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
    "Bạn là giám khảo độc lập chấm chất lượng cảnh báo rủi ro hợp đồng lao động Việt Nam theo rubric.\n"
    "Quy tắc chấm độc lập từng trường (KHÔNG để việc thiếu/có `recommendation` ảnh hưởng đến điểm `core`):\n"
    "1. quote: chép nguyên văn một cụm >= 5 ký tự từ `target`.\n"
    "2. core (chỉ chấm độ chính xác của nhận định rủi ro, giải thích và căn cứ pháp lý):\n"
    "   - OK: xác định đúng hướng rủi ro phù hợp `target` và `role`, giải thích đúng bản chất pháp lý; "
    "nếu có `provided_law` thì căn cứ liên quan trực tiếp (kể cả khi dẫn điều/khoản tương đương trong cùng hệ thống luật).\n"
    "   - PART: đúng hướng rủi ro nhưng thiếu căn cứ trực tiếp khi `provided_law` rỗng/chưa sát, hoặc giải thích còn chung chung/nhầm nhãn phụ.\n"
    "   - WRONG: không có cơ sở trong `target`, đảo ngược chủ thể/quy định pháp luật, hoặc trích căn cứ sai hoàn toàn vấn đề.\n"
    "3. draft (chỉ chấm riêng `finding.recommendation`): MISSING nếu rỗng/null; ngược lại chấm OK / PART / HARMFUL.\n"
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
    pa = m / n if n else 0.0
    # Gwet's AC1 avoids Cohen's kappa prevalence paradox when both judges overwhelmingly agree on OK.
    cats = sorted(LEVEL)
    q = len(cats)
    pi = {k: (x[k] + y[k]) / (2 * n) if n else 0.0 for k in cats}
    pe_ac1 = sum(pi[k] * (1.0 - pi[k]) for k in cats) / (q - 1) if q > 1 else 0.0
    ac1 = round((pa - pe_ac1) / (1.0 - pe_ac1), 4) if pe_ac1 < 1.0 else 1.0
    return {
        "n": n,
        "matches": m,
        "agreement": round(pa, 4),
        "kappa": round((m * n - expected) / (n * n - expected), 4) if expected != n * n else None,
        "gwet_ac1": ac1,
    }


def build_items_from_results(results_dir: Path, limit: int = 40) -> list[dict]:
    """Build stratified blind-judge items from saved final_result JSONs with draft_templates applied."""
    from app.result.drafts import project

    by_bucket: dict[tuple[str, str], list[dict]] = {}
    for path in sorted(results_dir.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        res = project(raw.get("result", raw))
        clauses = {c["clause_id"]: c["original_text"] for c in res.get("clauses", [])}
        cites = {c["citation_id"]: c for c in res.get("citations", [])}
        role = res.get("role", "EMPLOYEE")
        for idx, risk in enumerate(res.get("risks", []), 1):
            cid = risk["clause_id"]
            label = (risk.get("risk_labels") or ["OTHER"])[0]
            oid = f"{path.stem}_{cid}_{idx}"
            provided_law = [
                {
                    "citation_id": c_id,
                    "document_name": cites[c_id].get("document_name", ""),
                    "article": cites[c_id].get("article", ""),
                    "content": cites[c_id].get("content", ""),
                }
                for c_id in risk.get("citation_ids", [])
                if c_id in cites
            ]
            item = {
                "output_id": oid,
                "role": role,
                "target": clauses.get(cid, "").strip(),
                "finding": {
                    "risk_labels": risk.get("risk_labels", []),
                    "basis_type": (risk.get("risk_basis") or [{}])[0].get("basis_type"),
                    "evidence_status": risk.get("evidence_status"),
                    "explanation": risk.get("explanation", ""),
                    "citation_ids": risk.get("citation_ids", []),
                    "recommendation": risk.get("recommendation"),
                },
                "provided_law": provided_law,
            }
            by_bucket.setdefault((label, role), []).append(item)

    selected: list[dict] = []
    buckets = [by_bucket[k] for k in sorted(by_bucket)]
    cursor = 0
    while len(selected) < limit and any(cursor < len(b) for b in buckets):
        for b in buckets:
            if cursor < len(b) and len(selected) < limit:
                selected.append(b[cursor])
        cursor += 1
    return selected


async def _judge_one(client: OpenRouterClient, model_id: str, item: dict) -> dict:
    import asyncio
    from app.ai.provider import ProviderFailure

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
    resp = None
    for attempt in range(5):
        try:
            resp = await client.generate_structured(
                model_id=model_id,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_payload},
                ],
                response_schema=JUDGE_SCHEMA,
                timeout_s=60,
            )
            break
        except ProviderFailure as exc:
            if attempt == 4 or not exc.retryable:
                raise
            wait_s = min(15.0, 2.0 * (attempt + 1))
            print(f"  [retry {attempt + 1}/4] {model_id} {item['output_id']} ({exc}) -> sleep {wait_s:.0f}s")
            await asyncio.sleep(wait_s)
    assert resp is not None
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
    ckpt = out_dir / "checkpoint.jsonl"
    cached: dict[str, tuple[dict, dict]] = {}
    if ckpt.is_file():
        for line in ckpt.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            cached[rec["output_id"]] = (rec["a"], rec["b"])

    rows_a, rows_b = [], []
    with ckpt.open("a", encoding="utf-8") as ckpt_f:
        for idx, item in enumerate(items, 1):
            oid = item["output_id"]
            if oid in cached:
                ra, rb = cached[oid]
                tag = "(cached)"
            else:
                ra, rb = await asyncio.gather(_judge_one(client, model_a, item), _judge_one(client, model_b, item))
                ckpt_f.write(json.dumps({"output_id": oid, "a": ra, "b": rb}, ensure_ascii=False) + "\n")
                ckpt_f.flush()
                tag = ""
                await asyncio.sleep(0.6)
            rows_a.append(ra)
            rows_b.append(rb)
            print(f"[{idx}/{len(items)}] {oid}: {model_a}={ra['core']}/{ra['draft']} vs {model_b}={rb['core']}/{rb['draft']} {tag}".strip())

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
    p.add_argument("--from-results", type=Path, default=None, help="Sample stratified items directly from saved 380 results dir.")
    p.add_argument("--out-dir", type=Path, default=Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_40_unseen\ai_judge_380"))
    p.add_argument("--model-a", default="google/gemini-3-flash-preview")
    p.add_argument("--model-b", default="openai/gpt-4.1")
    p.add_argument("--limit", type=int, default=40)
    args = p.parse_args()
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY in this shell before running.")
    if args.from_results is not None:
        items = build_items_from_results(args.from_results, limit=args.limit)
    else:
        items = json.loads(args.input.read_text(encoding="utf-8"))[: args.limit]
    summary = asyncio.run(run_judges(items, args.model_a, args.model_b, args.out_dir, key))
    print("SUMMARY:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
