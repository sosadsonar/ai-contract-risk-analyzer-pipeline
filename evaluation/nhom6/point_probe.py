"""Offline sensitivity test on saved candidates. Never imported by the runtime."""

import csv
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

from app.legal.corpus_loader import load_corpus
from app.risk.citation_validator import effective_provisions
from compare import INPUTS, digest, read_targets, require
from docx import Document


def normalize(text):
    text = unicodedata.normalize("NFC", text).casefold().replace("hàng năm", "hằng năm").replace("hàng tuần", "hằng tuần")
    return " ".join(text.split())


def days(text):
    rules = {
        "regular": r"\bngày (?:làm việc bình |bình )?thường\b",
        "weekly": r"\bngày nghỉ hằng tuần\b",
        "holiday": r"\b(?:ngày (?:nghỉ )?lễ|tết|ngày nghỉ có hưởng lương)\b",
    }
    return {key for key, pattern in rules.items() if re.search(pattern, text)}


def unsafe_shift(text):
    return re.search(
        r"\b(?:cuối tuần|chủ nhật|thứ (?:bảy|7)|ngày nghỉ bù|đêm|không|chưa[^,.;]*(?:làm thêm|ngày)|trừ)\b"
        r"|\b(?:2[234]|0?[0-5])\s*(?:giờ|h|:\d\d)",
        text,
    )


def shift_days(query, paragraphs):
    """Only resolve a unique numbered shift, with a single adjacent same-day antecedent."""
    if unsafe_shift(query):
        return set()
    refs = re.findall(r"\bkhoản\s+(\d+)\.(\d+)\b", query)
    if not refs:
        return set() if re.search(r"(?:của|dựa trên|tính theo|căn cứ vào|bằng)[^.;]*ngày", query) else days(query)
    if len(refs) != 1:
        return set()
    section, n = refs[0]

    def lookup(num):
        matches = [normalize(s) for s in paragraphs if re.match(rf"^\s*{section}\.{num}(?:\.\s+|\s+)", s)]
        return matches[0] if len(matches) == 1 else ""

    shift = lookup(n)
    if "làm thêm" not in shift or unsafe_shift(shift):
        return set()
    if "ngày đó" in shift or "cùng ngày" in shift:
        previous = lookup(int(n) - 1)
        if not previous or unsafe_shift(previous):
            return set()
        shift = previous + " " + shift
    found = days(shift)
    return found if not days(query) or days(query) == found else set()


def choose(text, pool, active, paragraphs=()):
    """Abstain on unsupported or conflicting cues. No access to labels, scores, file IDs or targets."""
    query = normalize(text)
    if re.search(r"\b(không|chưa|trừ|ngoại trừ|đêm|thay vì|chẳng)\b", query):
        return None
    overtime = "làm thêm" in query and ("lương" in query or "thanh toán" in query or "tiền làm thêm" in query)
    leave = "nghỉ hằng năm" in query and "đủ 12 tháng" in query and "điều kiện bình thường" in query
    if overtime == leave:
        return None
    if leave and re.search(r"thành niên|khuyết tật|nặng nhọc|độc hại|nguy hiểm|dưới 18", query):
        return None
    wanted = shift_days(query, paragraphs) if overtime else set()
    if overtime and len(wanted) != 1:
        return None
    matches = []
    for key in pool:
        parent = active[key]
        if parent.point or not parent.clause:
            continue
        head = normalize(parent.content)
        if overtime and not ("làm thêm" in head and "lương" in head):
            continue
        if leave and "nghỉ hằng năm" not in head:
            continue
        children = [
            x
            for x in active.values()
            if x.point
            and x.parent_path[:-1] == parent.parent_path
            and (x.document_id, x.version, x.article, x.clause) == (parent.document_id, parent.version, parent.article, parent.clause)
        ]
        if any(x.citation_id in pool for x in children):
            return None
        for x in children:
            body = normalize(x.content)
            if (overtime and days(body) == wanted) or (leave and "điều kiện bình thường" in body):
                matches.append(x.citation_id)
    return matches[0] if len(matches) == 1 else None


def trial(pool, parent, child):
    """Counterfactual at fixed K. Keep the parent and the first five IDs."""
    if not child or child in pool or parent not in pool or len(pool) != 8:
        return pool[:]
    result = pool[:]
    result[-2 if parent == pool[-1] else -1] = child
    return result


def audit_pool(query, pool, active, paragraphs=()):
    """Simulate one change, keeping protected ranks and avoiding a second change on ambiguity."""
    if len(pool) != 8 or len(set(pool)) != len(pool):
        raise ValueError("expected eight distinct candidates")
    child = choose(query, pool, active, paragraphs)
    if child:
        parent = next(k for k in pool if active[k].parent_path == active[child].parent_path[:-1])
        return trial(pool, parent, child), child

    # A tail point can locate an absent parent. Only replace that point itself.
    query = normalize(query)
    if "làm thêm" not in query or len(shift_days(query, paragraphs)) != 1:
        return pool[:], None
    proposals = []
    for i in range(5, 8):
        old = active[pool[i]]
        if not old.point or not days(normalize(old.content)):
            continue
        parents = [
            cid
            for cid, p in active.items()
            if p.parent_path == old.parent_path[:-1]
            and not p.point
            and (p.document_id, p.version, p.article, p.clause) == (old.document_id, old.version, old.article, old.clause)
        ]
        if len(parents) != 1 or parents[0] in pool:
            continue
        projected = pool[:]
        projected[i] = parents[0]
        replacement = choose(query, projected, active, paragraphs)
        if replacement and replacement not in pool and active[replacement].parent_path[:-1] == old.parent_path[:-1]:
            proposals.append((i, replacement))
    if len(proposals) != 1:
        return pool[:], None
    i, replacement = proposals[0]
    return pool[:i] + [replacement] + pool[i + 1 :], replacement


def coverage(pool, groups, k):
    return bool(groups) and all(set(pool[:k]).intersection(g) for g in groups)


def measure(spec, corpus, prefix):
    meta = json.loads(prefix.with_suffix(".json").read_text("utf8"))
    require(meta["manifest"] == digest((corpus / "manifest.yaml").read_bytes()), "manifest mismatch")
    require(meta["k"] == 8 and meta["mode"] == "OFFLINE_NULL_RISK_SURROGATE_LABELS_PROTECTED_CPU", "mode")
    active = effective_provisions(load_corpus(corpus, allow_draft=True), date.fromisoformat(meta["analysis_date"]))
    targets = read_targets(spec / "kiem-tra/doi-chieu-24.csv")
    texts = {}
    for case, sha in INPUTS.items():
        path = spec / "moc-quay" / f"HDLD-{case}-2026.docx"
        require(digest(path.read_bytes()) == sha, "source mismatch")
        texts[case] = [p.text for p in Document(path).paragraphs]
    rows = []
    with prefix.with_suffix(".csv").open(encoding="utf-8-sig") as src:
        for r in csv.DictReader(src):
            case, role, number = r["case"], r["role"], r["number"]
            t = targets.pop((case, role, number))
            (query,) = [p for p in texts[case] if t["anchor"] in p]
            pool = r["pool"].split("|")
            require(len(pool) == len(set(pool)) == 8 and set(pool) <= active.keys(), "invalid pool")
            after, child = audit_pool(query, pool, active, texts[case])
            groups = t["sources"]
            require(groups == json.loads(r["source_groups"]), "source mismatch")
            require(coverage(pool, groups, 8) == (r["status"] == "IN_POOL"), "baseline mismatch")
            rows.append(
                dict(
                    case=case,
                    role=role,
                    number=number,
                    scored=bool(groups),
                    top5=coverage(pool, groups, 5),
                    before=coverage(pool, groups, 8),
                    after=coverage(after, groups, 8),
                    point=child,
                    dropped=sorted(set(pool) - set(after)),
                    pool=after,
                )
            )
    require(not targets, "missing rows")
    return dict(summary={k: sum(row[k] for row in rows) for k in ("scored", "top5", "before", "after")}, rows=rows)


if __name__ == "__main__":
    report = measure(*map(Path, sys.argv[1:]))
    print(json.dumps(report, indent=2))
