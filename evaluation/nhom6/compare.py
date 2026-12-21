"""Offline evaluator. Not imported into the application."""

import csv
import hashlib
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from app.document.extractor import extract_bytes
from app.risk.citation_validator import effective_provisions
from app.risk.taxonomy import severity_for
from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = json.loads(Path("ai_pipeline/schemas/final_result_v1.json").read_bytes())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
INPUTS = {
    "042": "94dee0e1cbf94d961c075e49d220f4c15b0e4af66afeee78f2e02b3704befada",
    "043": "0df770059d215b8e9195afcc4934980362ef4def2190c7fb795027d9f277c4a3",
}
LINKS = {("042", "4.1"): "7.1", ("042", "7.3"): "6.2", ("043", "3.2"): "4.1", ("043", "4.4"): "4.3", ("043", "5.3"): "1.2"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def source_groups(source):
    groups = []
    for part in source.split(" và ") if source else []:
        m = re.fullmatch(r"(?:điểm ([a-zđ]) )?(?:khoản (\d+) )?điều (\d+)", part.casefold())
        require(m, "unknown source")
        point, clause, article = m.groups()
        cid = "BLLD2019:art" + article
        if clause:
            cid += ":cl" + clause
        if point:
            cid += ":pt" + point
        groups.append([cid + ":cl1", cid + ":cl2"] if article == "104" and not clause else [cid])
    return groups


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read_targets(path):
    require(digest(path.read_bytes()) == "8e734c1692db57b99b95d033f00fa89c06fe680667159184e5eda275c31e4b3e", "wrong reference")
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in list(csv.reader(f))[1:]:
            case, role, number, topic, level, label, basis, source, anchor = row[:9]
            case = case.split("-")[0]
            number = number.split()[-1]
            k = case, role, number
            require(k not in result, "duplicate")
            result[k] = dict(
                number=number, level=level, label=label, basis=basis, anchor=anchor, sources=source_groups(source), link=LINKS.get((case, number), "")
            )
    return result


def check_result(d, control, law, *, diagnostic=False):
    require(next(VALIDATOR.iter_errors(d), None) is None, "invalid final_result_v1")
    for key in ("role", "session_id", "analysis_date", "version_pins", "canonical_text"):
        require(d[key] == control[key], key)
    text = d["canonical_text"]
    require(unicodedata.is_normalized("NFC", text), "normalization")
    seen = set()
    cursor = 0
    gaps = 0
    for c in d["clauses"]:
        end = c["end_char"]
        if diagnostic and cursor < c["start_char"] and text[cursor : c["start_char"]].isspace():
            gaps += c["start_char"] - cursor
            cursor = c["start_char"]
        require(
            c["clause_id"] not in seen and c["start_char"] == cursor and cursor < end <= len(text) and text[cursor:end] == c["original_text"],
            "partition",
        )
        seen.add(c["clause_id"])
        cursor = end
    require(cursor == len(text), "length")
    pool = set()
    for c in d["citations"]:
        cid = c["citation_id"]
        p = law.get(cid)
        require(
            cid not in pool and p and all(c.get(k) == getattr(p, k) for k in ("document_name", "article", "content", "clause")), "invalid evidence"
        )
        pool.add(cid)
    risk_ids = set()
    used = set()
    for x in d["risks"]:
        cid = x["clause_id"]
        require(cid in seen - risk_ids and set(x.get("related_clause_ids", [])) <= seen - {cid}, "risk link")
        for linked in x.get("related_clause_ids", []):
            relation = control.get("contexts", {}).get(cid, {}).get(linked)
            require(
                relation in {"PREVIOUS", "NEXT", "REFERS_TO", "REFERRED_BY", "PARENT_OF", "CHILD_OF"}
                and all(b["basis_type"] == "AMBIGUOUS" for b in x["risk_basis"]),
                "unsupported link",
            )
        risk_ids.add(cid)
        used.update(x["citation_ids"])
        require(sorted(x["risk_labels"]) == sorted(b["label"] for b in x["risk_basis"]), "basis")
        if x.get("needs_review"):
            require(x["evidence_status"] == "INSUFFICIENT_EVIDENCE", "review")
            continue
        levels = [severity_for(b["label"], b["basis_type"], d["role"]) for b in x["risk_basis"]]
        require(None not in levels, "invalid label for role")
        if x["evidence_status"] == "SUPPORTED":
            require(x["severity"] == max((v.value for v in levels), key=["LOW", "MEDIUM", "HIGH"].index), "severity")
    require(pool == used, "unbound evidence")
    return gaps


def locate(d, anchor):
    text = d["canonical_text"]
    start = text.find(anchor)
    if start < 0 or text.find(anchor, start + 1) >= 0:
        return None
    return next((c["clause_id"] for c in d["clauses"] if c["start_char"] <= start and start + len(anchor) <= c["end_char"]), None)


def compare(d, targets, *, contexts=None):
    risks = {x["clause_id"]: x for x in d["risks"]}
    rows = []
    seen = set()
    for t in targets:
        cid = locate(d, t["anchor"])
        diff = []
        item = risks.get(cid)
        rows.append(dict(number=t["number"], id=cid, diff=diff, expected=t["level"], semantic_review=bool(item)))
        if not cid or cid in seen:
            diff.append("anchor")
            continue
        seen.add(cid)
        if t["link"] and contexts is not None:
            linked = [c["clause_id"] for c in d["clauses"] if c["original_text"].strip().startswith(t["link"] + ".")]
            if len(linked) != 1 or contexts.get(cid, {}).get(linked[0]) not in {
                "PREVIOUS",
                "NEXT",
                "REFERS_TO",
                "REFERRED_BY",
                "PARENT_OF",
                "CHILD_OF",
                "COMMON_JOB_INFO",
                "COMMON_CONTRACT_TERM",
            }:
                diff.append("input_context")
        if t["level"] == "NO_CARD":
            if item:
                diff.append("unexpected_card")
            continue
        if not item:
            diff.append("missing")
            continue
        if item.get("needs_review"):
            diff.append("review")
        elif item["evidence_status"] != "SUPPORTED":
            diff.append("insufficient")
        if item["risk_labels"] != [t["label"]]:
            diff.append("labels")
        if item["risk_basis"] != [{"label": t["label"], "basis_type": t["basis"]}]:
            diff.append("basis")
        if item["severity"] != t["level"]:
            diff.append("severity")
        sources = set(item["citation_ids"])
        if any(not sources.intersection(g) for g in t["sources"]):
            diff.append("source")
        if sources - set().union(*t["sources"]):
            diff.append("additional_source")
        if t["link"] and t["number"] == "4.4":
            links = {c["clause_id"] for c in d["clauses"] if c["original_text"].strip().startswith(t["link"] + ".")}
            if len(links) != 1 or links != set(item.get("related_clause_ids", [])):
                diff.append("contradiction_link")
        elif item.get("related_clause_ids"):
            diff.append("extra_link")
    return dict(rows=rows, extra=sorted(set(risks) - seen))


def evaluate(d, receipt, raw, targets, corpus, pins):
    """Supply independent expected pins and upload receipt, never copy them from the response."""
    case = receipt["case"]
    require(digest(raw) == INPUTS[case] == receipt["source_sha256"], "wrong contract")
    require(pins["corpus_version"] == corpus.corpus_version, "wrong corpus")
    control = dict(receipt, version_pins=pins, canonical_text=extract_bytes(raw, "docx").canonical_text)
    check_result(d, control, effective_provisions(corpus, date.fromisoformat(receipt["analysis_date"])))
    selected = [t for (k, role, _), t in targets.items() if k == case and role == receipt["role"]]
    require(len(selected) == 6, "incomplete targets")
    return compare(d, selected, contexts=receipt.get("contexts", {}))
