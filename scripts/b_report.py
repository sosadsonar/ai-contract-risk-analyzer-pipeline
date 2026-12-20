"""Internal Dev comparison. No query, prompt, contract or classifier input is exported."""

from ai_pipeline.evaluation.retrieval_benchmark import report


def changes(before, after, i, j, k):
    def hits(rows, index):
        return {key for key, pair in rows.items() if (pair[index]["rank"] or 9) <= k}

    a, b = hits(before, i), hits(after, j)

    def describe(key):
        return f"{key} ({before[key][i]['rank'] or '–'}→{after[key][j]['rank'] or '–'})"

    return [", ".join(map(describe, sorted(group))) or "–" for group in (b - a, a - b)]


def render(folder):
    manifest = report.read(folder / "manifest.json")
    runs = {name: report.read(folder / (name + ".json")) for name in manifest["variants"]}
    table = [
        "# Milestone B · Nội bộ Dev",
        "",
        "Mỗi cặp theo thứ tự OFF → ON. Độ trễ CPU tính bằng ms. Dấu – là ngoài Top 8 hoặc không có ca thay đổi.",
    ]
    details = [
        "# Ca thay đổi · Nội bộ",
        "",
        "Khóa D1 và D2 là nhóm.thứ tự, bắt đầu từ 1. Mỗi ô ghi hạng trước → sau. Tra cạnh và ID trong rows của JSON.",
    ]
    for ds in runs["baseline"]["rows"]:
        table.extend(["", f"## {ds}", "", "|Cấu hình|Recall@5|Recall@8|p50|p95|Fallback|", "|---|---|---|---|---|---|"])
        details.extend(["", f"## {ds}", "", "|Từ|Đến|K|Cứu|Mất|", "|---|---|---|---|---|"])
        for name, run in runs.items():
            pair = run["summary"][ds]
            cols = [" → ".join(f"{x[k]['hits']}/{x['n']}" for x in pair) for k in ("5", "8")]
            cols += [" → ".join(f"{x[k]:.2f}" for x in pair) for k in ("p50", "p95")]
            cols.append(" → ".join(str(x["fallback"]) for x in pair))
            table.append("|" + "|".join([name, *cols]) + "|")
            comparisons = [(name, 0, 1)]
            for control in ("baseline", "n2"):
                if control != name:
                    comparisons.extend((control, i, i) for i in (0, 1))
            if name == "bm25" and "labels" in runs:
                comparisons.extend(("labels", i, i) for i in (0, 1))
            for control, i, j in comparisons:
                for k in (5, 8):
                    saved, lost = changes(runs[control]["rows"][ds], run["rows"][ds], i, j, k)
                    modes = ("OFF", "ON")
                    details.append(f"|{control} {modes[i]}|{name} {modes[j]}|{k}|{saved}|{lost}|")
    for file, lines in (("README.md", table), ("changes.md", details)):
        with (folder / file).open("x", encoding="utf8") as stream:
            stream.write("\n".join(lines) + "\n")
