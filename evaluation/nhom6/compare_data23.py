"""Compare aggregate scores only. No contract, prompt or private case identifier in the report."""

import json
import sys
from pathlib import Path

ROLES = ("EMPLOYEE", "EMPLOYER", "all")
MODES = ("actual", "supported")


def read_run(folder):
    cfg = json.loads((folder / "config.json").read_bytes())
    cfg.pop("source", None)
    records = [json.loads(line) for line in (folder / "calls.jsonl").read_bytes().splitlines()]
    good = [r for r in records if r.get("sha256") and r["status"] == "COMPLETED" and not r["error"] and not any(r["errors"])]
    keys = {f"X{i:02}_{role}" for i in range(1, 19) for role in ROLES[:2]}
    if len(good) != len(keys) or {row["key"] for row in good} != keys:
        raise ValueError("incomplete session coverage")
    for row in good:
        if (
            set(row["starts"]) != ({"RISK_ANALYSIS"} if row.get("clause_cache") else {"CLAUSE_CLASSIFICATION", "RISK_ANALYSIS"})
            or row["starts"] != row["ends"]
            or len(row["errors"]) != len(row["starts"])
            or row["http"] != [[200, cfg["GEMINI_MODEL_ID"]]] * len(row["starts"])
        ):
            raise ValueError("invalid Gemini calls")
        if row["pins"] != good[0]["pins"] or row["day"] != good[0]["day"]:
            raise ValueError("mixed configurations")
    meta = dict(config=cfg, day=good[0]["day"], pins=good[0]["pins"].copy())
    prompt = meta["pins"].pop("risk_prompt_version")
    meta["pins"].pop("app_commit")
    stats = dict(
        prompt=prompt, failed=len(records) - len(good), calls=sum(len(r["starts"]) for r in records), unsupported=sum(r["unsupported"] for r in good)
    )
    if cfg.get("followup"):
        stats.update(
            missing=sum(r["missing_before"] for r in good),
            added=sum(len(r["added_sources"]) for r in good),
            retained=sum(r["citations"]["retained"] for r in good),
            invalid=sum(r["citations"]["invalid_retained"] for r in good),
        )
        if stats["invalid"] or stats["missing"] != stats["unsupported"] + stats["added"]:
            raise ValueError("invalid evidence audit")
    return meta, stats, json.loads((folder / "metrics.json").read_bytes())


def pct(x):
    return f"{100 * x:.2f}%"


def table(data):
    lines = ["| Vai | Chế độ | TP | FP | FN | Precision | Recall | Micro-F1 | Macro-F1 | FNR |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for role in ROLES:
        for mode in MODES:
            row = data[role][mode]
            m = row["micro"]
            tp, fp, fn = m["tp"], m["fp"], m["fn"]
            precision = pct(tp / (tp + fp)) if tp + fp else "—"
            lines.append(
                f"| {role} | {mode} | {tp} | {fp} | {fn} | {precision} | {pct(1 - m['fnr'])} | "
                f"{pct(m['f1'])} | {pct(row['macro'])} | {pct(m['fnr'])} |"
            )
    return lines


def evidence_changes(before, after):
    """Count clause-role transitions, not semantic matches or relevance judgments."""
    from collections import Counter

    def states(folder):
        rows = json.loads((folder / "review_template.json").read_bytes())
        result = {}
        for row in rows:
            key = row["output"].rsplit("_", 1)[0], row["clause"]
            if key in result:
                raise ValueError("duplicate clause-role")
            result[key] = "có nguồn" if row["citations"] else "thiếu nguồn"
        return result

    a, b = states(before), states(after)
    return Counter((a.get(k, "không thẻ"), b.get(k, "không thẻ")) for k in a.keys() | b.keys())


def compare(before, after, *, retrieval=False):
    config, stats, base = read_run(before)
    other, new_stats, new = read_run(after)
    corpus = config["pins"]["corpus_version"]
    followup = other["config"].get("followup")
    if retrieval:
        if followup:
            cfg = other["config"]
            if cfg.pop("primary") != config["config"]["LEGAL_CORPUS_DIR"]:
                raise ValueError("different primary corpus")
            cfg.pop("primary_cache")
            cfg.pop("followup")
        if stats["prompt"] + ("+evidence-v1" if followup else "") != new_stats["prompt"]:
            raise ValueError("different Risk prompts")
        corpus += " → " + other["pins"]["corpus_version"]
        for meta in (config, other):
            meta["config"].pop("LEGAL_CORPUS_DIR")
            meta["pins"].pop("corpus_version")
            meta["pins"].pop("data_graph_version")
    if config != other:
        raise ValueError("incompatible benchmark settings")
    lines = [
        "# Data23 Dev",
        "",
        f"Model `{config['config']['GEMINI_MODEL_ID']}` · {config['day']} · "
        f"Kho `{corpus}` · 18 DOCX × 2 vai · 252 cặp khoản–vai.",
        "",
    ]
    if retrieval and followup:
        prior = json.loads((after / "metrics_before.json").read_bytes())
        if any(prior[role]["actual"] != new[role]["actual"] for role in ROLES):
            raise ValueError("changed actual")
        lines.extend([
            "## Cùng dự đoán D trước khi bổ sung nguồn",
            "",
            *table(prior),
            "",
            f"Thiếu nguồn {new_stats['missing']} → {new_stats['unsupported']}. "
            f"Thêm nguồn cho {new_stats['added']} thẻ. "
            f"Giữ {new_stats['retained']} lượt dẫn, {new_stats['invalid']} ngoài ứng viên hoặc hết hiệu lực.",
            "Chưa chấm độ phù hợp độc lập. C là mốc lịch sử. Bảng chênh lệch bên dưới so C với D sau bổ sung.",
            "",
        ])
    if retrieval:
        method = "D dùng chỉ mục của C ở lượt đầu và kho mở rộng khi bổ sung." if followup else "Đổi cả kho và cách chọn ứng viên."
        lines.extend([method + " Ghép theo khoản và vai, chưa xác nhận cùng nhận định hoặc nguồn phù hợp.",
                      "", "| Trước | Sau | Số cặp |", "|---|---|---:|"])
        lines.extend(f"| {a} | {b} | {n} |" for (a,b),n in sorted(evidence_changes(before, after).items()))
        lines.append("")
    for title, info, data in (("Trước", stats, base), ("Sau", new_stats, new)):
        lines.extend(
            [
                f"## {title}",
                "",
                f"Prompt `{info['prompt']}` · {info['calls']} lượt gọi · {info['failed']} lần chạy lỗi · {info['unsupported']} thẻ thiếu căn cứ.",
                "",
                *table(data),
                "",
            ]
        )
    lines.extend(
        [
            "## Chênh lệch sau trừ trước",
            "",
            "Các cột tỷ lệ tính theo điểm phần trăm.",
            "",
            "| Vai | Chế độ | ΔTP | ΔFP | ΔFN | ΔMicro-F1 | ΔMacro-F1 | ΔFNR |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    details = []
    for role in ROLES:
        for mode in MODES:
            a, b = base[role][mode], new[role][mode]
            delta = {k: b["micro"][k] - a["micro"][k] for k in a["micro"]}
            lines.append(
                f"| {role} | {mode} | {delta['tp']:+} | {delta['fp']:+} | {delta['fn']:+} | "
                f"{100 * delta['f1']:+.2f} | {100 * (b['macro'] - a['macro']):+.2f} | {100 * delta['fnr']:+.2f} |"
            )
            details.extend(
                [
                    "",
                    f"### {role} · {mode}",
                    "",
                    "| Nhãn | TP/FP/FN trước | TP/FP/FN sau | F1 trước | F1 sau | ΔF1 |",
                    "|---|---:|---:|---:|---:|---:|",
                ]
            )
            for label, x in a["by_label"].items():
                y = b["by_label"][label]
                details.append(
                    f"| {label} | {x['tp']}/{x['fp']}/{x['fn']} | {y['tp']}/{y['fp']}/{y['fn']} | "
                    f"{pct(x['f1'])} | {pct(y['f1'])} | {100 * (y['f1'] - x['f1']):+.2f} |"
                )
    return "\n".join(lines + details) + "\n"


if __name__ == "__main__":
    Path(sys.argv[3]).write_text(compare(Path(sys.argv[1]), Path(sys.argv[2]), retrieval=sys.argv[4:] == ["--retrieval"]), encoding="utf8")
