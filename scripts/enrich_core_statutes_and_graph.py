"""Ingest missing substantive verbatim articles from official Công Báo full texts
(BLLD2019, BHXH2024, ATVSLD2015, BVDLCN2025), add verified multi-era & cross-statute
Data Graph edges, enrich label_map.yaml, sync manifest.yaml checksums, and run
incremental atomic ONNX vector update on legal.sqlite3.

Zero mutation to existing provisions; strictly verbatim official text only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

CORPUS_DIR = ROOT / "data" / "legal_corpus_2018_2026"
SRC_DIR = Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_35")
MODEL_DIR = Path(
    os.environ.get(
        "ACRA_EMBEDDING_MODEL",
        r"D:\ACRA17\Work\Tu_B_review\admin_ce2e1ed\runtime\ait-dea33aa1ab339f38d66ae0a40e6c40e0a9249568",
    )
)

TARGETS: list[tuple[str, str, str, str, str, set[str]]] = [
    (
        "BLLD2019",
        "Bộ luật Lao động số 45/2019/QH14",
        "2021-01-01",
        "vbhn_cong_bao_2026",
        "BLLD2019_pages_private.json",
        {
            "44",
            "52", "53", "54", "55", "56", "57", "58",
            "118", "119", "120", "121",
            "170", "171", "172", "175",
            "179", "180", "187", "188", "189", "190",
        },
    ),
    (
        "BHXH2024",
        "Luật Bảo hiểm xã hội số 41/2024/QH15",
        "2025-07-01",
        "cong_bao_2024",
        "BHXH2024_pages_private.json",
        {
            "38", "39", "40", "41",
            "42", "43", "44", "45", "46",
            "64", "65", "66", "68", "70", "71",
            "84", "85", "86", "88",
        },
    ),
    (
        "ATVSLD2015",
        "Luật An toàn, vệ sinh lao động số 84/2015/QH13",
        "2016-07-01",
        "cong_bao_2015",
        "ATVSLD2015_pages_private.json",
        {"6", "7", "12", "14", "21", "23", "24", "38", "39"},
    ),
    (
        "BVDLCN2025",
        "Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15",
        "2026-01-01",
        "cong_bao_2025",
        "BVDLCN2025_pages_private.json",
        {"3", "4", "7", "9", "10", "14", "15", "17", "19", "20", "26", "31", "32"},
    ),
]

_HEADER_NOISE = re.compile(r"(?m)^\s*(?:CÔNG BÁO/Số[^\n]*|\d{1,3}\s*)$")
_ART_HEAD = re.compile(r"(?m)^Điều\s+(\d+)\.\s+(.+)$")


def _clean_pages(raw) -> str:
    pages = raw["pages"] if isinstance(raw, dict) else raw
    cleaned = []
    for p in pages:
        txt = p["text"] if isinstance(p, dict) else str(p)
        txt = txt.replace("\r\n", "\n").replace("\r", "\n")
        txt = _HEADER_NOISE.sub("", txt)
        cleaned.append(txt.strip())
    joined = "\n".join(cleaned)
    return re.sub(r"\n{3,}", "\n\n", joined)


def _extract_articles(full_text: str, target_arts: set[str]) -> dict[str, tuple[str, str]]:
    matches = list(_ART_HEAD.finditer(full_text))
    found: dict[str, tuple[str, str]] = {}
    for idx, m in enumerate(matches):
        art_no = m.group(1)
        if art_no not in target_arts or art_no in found:
            continue
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(full_text)
        body = full_text[start:end].strip()
        body = re.split(r"\n(?:Chương\s+[IVXLC]+|Mục\s+\d+)\b", body, maxsplit=1)[0].strip()
        title = re.sub(r"\s+", " ", m.group(2).strip())
        title = re.sub(r"\d+$", "", title).strip()
        found[art_no] = (title, body)
    return found


def _split_clauses(
    doc_id: str, doc_name: str, eff_from: str, version: str, art_no: str, title: str, body: str
) -> list[dict]:
    body_norm = re.sub(r"[ \t]+", " ", body)
    lines = [ln.strip() for ln in body_norm.split("\n") if ln.strip()]
    rebuilt: list[str] = []
    for ln in lines:
        if re.match(r"^(?:\d+\.\s+|[a-zđ]\)\s+)", ln):
            rebuilt.append(ln)
        elif rebuilt:
            rebuilt[-1] = rebuilt[-1] + " " + ln
        else:
            rebuilt.append(ln)

    clauses: list[tuple[str | None, str]] = []
    cur_cl: str | None = None
    cur_parts: list[str] = []
    for ln in rebuilt:
        m_cl = re.match(r"^(\d+)\.\s+(.*)$", ln)
        if m_cl and int(m_cl.group(1)) <= 20:
            if cur_parts:
                clauses.append((cur_cl, "\n".join(cur_parts).strip()))
            cur_cl = m_cl.group(1)
            cur_parts = [ln]
        else:
            cur_parts.append(ln)
    if cur_parts:
        clauses.append((cur_cl, "\n".join(cur_parts).strip()))

    records: list[dict] = []
    numbered = [c for c in clauses if c[0] is not None]
    if numbered:
        seen_cl: set[str] = set()
        for cl_no, cl_text in numbered:
            if cl_no in seen_cl:
                # Merge duplicate numbered sub-item into previous clause
                records[-1]["content"] += "\n" + cl_text
                continue
            seen_cl.add(cl_no)
            cid = f"{doc_id}:art{art_no}:cl{cl_no}"
            records.append({
                "citation_id": cid,
                "document_id": doc_id,
                "document_name": doc_name,
                "version": version,
                "article": art_no,
                "clause": cl_no,
                "point": None,
                "parent_path": [doc_id, f"art{art_no}", f"cl{cl_no}"],
                "content": f"Điều {art_no}. {title}\n{cl_text}",
                "effective_from": eff_from,
                "effective_to": None,
            })
    else:
        cid = f"{doc_id}:art{art_no}"
        records.append({
            "citation_id": cid,
            "document_id": doc_id,
            "document_name": doc_name,
            "version": version,
            "article": art_no,
            "clause": None,
            "point": None,
            "parent_path": [doc_id, f"art{art_no}"],
            "content": (f"Điều {art_no}. {title}\n" + "\n".join(rebuilt)).strip(),
            "effective_from": eff_from,
            "effective_to": None,
        })
    return records


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _first_matching(existing_cids: set[str], prefix: str) -> str | None:
    if prefix in existing_cids:
        return prefix
    matches = sorted(c for c in existing_cids if c.startswith(prefix + ":"))
    return matches[0] if matches else None


def main() -> int:
    prov_path = CORPUS_DIR / "provisions.jsonl"
    existing_lines = [ln for ln in prov_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    existing_cids = {json.loads(ln)["citation_id"] for ln in existing_lines}
    existing_art_keys = {
        (json.loads(ln)["document_id"], str(json.loads(ln)["article"]))
        for ln in existing_lines
    }

    new_records: list[dict] = []
    for doc_id, doc_name, eff_from, version, json_name, target_arts in TARGETS:
        raw = json.loads((SRC_DIR / json_name).read_text(encoding="utf-8"))
        full_text = _clean_pages(raw)
        arts = _extract_articles(full_text, target_arts)
        added_doc = 0
        for art_no in sorted(arts, key=int):
            # Do not duplicate articles that already exist in corpus
            if (doc_id, art_no) in existing_art_keys:
                continue
            title, body = arts[art_no]
            for rec in _split_clauses(doc_id, doc_name, eff_from, version, art_no, title, body):
                if rec["citation_id"] not in existing_cids:
                    existing_cids.add(rec["citation_id"])
                    new_records.append(rec)
                    added_doc += 1
        print(f"  {doc_id:12s}: extracted {len(arts)}/{len(target_arts)} target arts, added {added_doc} new provisions")

    if new_records:
        all_lines = existing_lines + [json.dumps(r, ensure_ascii=False) for r in new_records]
        prov_path.write_text("\n".join(all_lines) + "\n", encoding="utf-8")
        print(f"Appended {len(new_records)} new verbatim provisions -> total {len(all_lines)}")

    # --- Label Map Enrichment ---
    lm_path = CORPUS_DIR / "label_map.yaml"
    lm = yaml.safe_load(lm_path.read_text(encoding="utf-8"))

    label_rules: dict[tuple[str, str], list[tuple[str, float]]] = {}
    # BLLD2019
    label_rules[("BLLD2019", "44")] = [("TERMINATION", 0.94), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.90)]
    for a in ("52", "53", "54", "55", "56", "57", "58"):
        label_rules[("BLLD2019", a)] = [("CONTRACT_TERM", 0.93), ("JOB_INFO", 0.92), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.90)]
    for a in ("118", "119", "120", "121"):
        label_rules[("BLLD2019", a)] = [("EMPLOYEE_OBLIGATIONS_DISCIPLINE", 0.94), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.90)]
    for a in ("170", "171", "172", "175"):
        label_rules[("BLLD2019", a)] = [("EMPLOYEE_OBLIGATIONS_DISCIPLINE", 0.92), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.93)]
    for a in ("179", "180", "187", "188", "189", "190"):
        label_rules[("BLLD2019", a)] = [("OTHER", 0.95), ("TERMINATION", 0.90)]
    # BHXH2024
    for a in ("38", "39", "40", "41"):
        label_rules[("BHXH2024", a)] = [("INSURANCE_SAFETY", 0.96), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.92)]
    for a in ("42", "43", "44", "45", "46"):
        label_rules[("BHXH2024", a)] = [("INSURANCE_SAFETY", 0.97), ("LEAVE", 0.95)]
    for a in ("64", "65", "66", "68", "70", "71"):
        label_rules[("BHXH2024", a)] = [("INSURANCE_SAFETY", 0.97), ("CONTRACT_TERM", 0.88)]
    for a in ("84", "85", "86", "88"):
        label_rules[("BHXH2024", a)] = [("INSURANCE_SAFETY", 0.94)]
    # ATVSLD2015
    for a in ("6", "7", "12", "14", "21", "23", "24", "38", "39"):
        label_rules[("ATVSLD2015", a)] = [("INSURANCE_SAFETY", 0.96), ("WORKING_CONDITIONS", 0.95), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.92)]
    # BVDLCN2025
    for a in ("3", "4", "7", "9", "10", "14", "15", "17", "19", "20", "26", "31", "32"):
        label_rules[("BVDLCN2025", a)] = [("EMPLOYER_RIGHTS_OBLIGATIONS", 0.95), ("EMPLOYEE_OBLIGATIONS_DISCIPLINE", 0.92), ("OTHER", 0.90)]

    lm_added = 0
    for rec in new_records:
        key = (rec["document_id"], str(rec["article"]))
        for lbl, w in label_rules.get(key, []):
            bucket = lm.setdefault(lbl, {})
            if rec["citation_id"] not in bucket:
                bucket[rec["citation_id"]] = w
                lm_added += 1
    lm_path.write_text(yaml.safe_dump(lm, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"Added {lm_added} label_map weights.")

    # --- Data Graph Edge Enrichment ---
    edges_path = CORPUS_DIR / "edges.jsonl"
    edge_records = [json.loads(ln) for ln in edges_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    edge_keys = {(e["from_citation_id"], e["to_citation_id"], e["edge_type"]) for e in edge_records}

    candidate_edges: list[tuple[str, str, str]] = [
        # Multi-era BLLD2012 <-> ND05_2015 (2018-2020 core guidance!)
        ("ND05_2015:art4", "BLLD2012:art23", "GUIDES"),
        ("ND05_2015:art7", "BLLD2012:art27", "GUIDES"),
        ("ND05_2015:art11", "BLLD2012:art38", "GUIDES"),
        ("ND05_2015:art12", "BLLD2012:art38", "GUIDES"),
        ("ND05_2015:art13", "BLLD2012:art44", "GUIDES"),
        ("ND05_2015:art14", "BLLD2012:art48", "GUIDES"),
        ("ND05_2015:art21", "BLLD2012:art90", "GUIDES"),
        ("ND05_2015:art24", "BLLD2012:art96", "GUIDES"),
        ("ND05_2015:art25", "BLLD2012:art97", "GUIDES"),
        ("ND05_2015:art28", "BLLD2012:art118", "GUIDES"),
        ("ND05_2015:art30", "BLLD2012:art123", "GUIDES"),
        ("ND05_2015:art31", "BLLD2012:art126", "GUIDES"),
        ("ND05_2015:art32", "BLLD2012:art130", "GUIDES"),
        # BLLD2019 Special Worker Groups <-> Implementing Decrees / Laws
        ("BHXH2024:art53:cl1", "BLLD2019:art139:cl1", "GUIDES"),
        ("BHXH2024:art53:cl2", "BLLD2019:art139:cl1", "REFERS_TO"),
        ("BHXH2024:art51:cl1", "BLLD2019:art137:cl1", "REFERS_TO"),
        ("BHXH2024:art58:cl1", "BLLD2019:art139:cl4", "GUIDES"),
        ("TT09_2020:art3", "BLLD2019:art146:cl1", "GUIDES"),
        ("TT09_2020:art8", "BLLD2019:art147:cl1", "GUIDES"),
        ("ND135_2020:art4", "BLLD2019:art148:cl1", "GUIDES"),
        ("ND135_2020:art4", "BLLD2019:art149:cl1", "GUIDES"),
        ("ND219_2025:art7", "BLLD2019:art151:cl1", "GUIDES"),
        ("ND219_2025:art18", "BLLD2019:art154:cl1", "GUIDES"),
        ("ND152_2020:art7", "BLLD2019:art154:cl1", "GUIDES"),
        ("ND152_2020:art9", "BLLD2019:art151:cl1", "GUIDES"),
        # BLLD2019 Core Cross-Statute Links
        ("ND337_2025:art1", "BLLD2019:art14:cl1", "GUIDES"),
        ("BLLD2019:art44:cl1", "BLLD2019:art42:cl1", "REFERS_TO"),
        ("BLLD2019:art52:cl1", "BLLD2019:art53:cl1", "REFERS_TO"),
        ("BLLD2019:art55:cl1", "BLLD2019:art52:cl1", "REFERS_TO"),
        ("BLLD2019:art58:cl1", "BLLD2019:art56:cl1", "REFERS_TO"),
        ("BLLD2019:art119:cl1", "BLLD2019:art118:cl1", "REFERS_TO"),
        ("BLLD2019:art188:cl1", "BLLD2019:art187:cl1", "REFERS_TO"),
        ("BLLD2019:art190:cl1", "BLLD2019:art188:cl1", "REFERS_TO"),
        ("BLTTDS2015:art32", "BLLD2019:art188:cl1", "REFERS_TO"),
        ("CD2024:art5", "BLLD2019:art170:cl1", "GUIDES"),
        ("CD2024:art29", "BLLD2019:art170:cl1", "REFERS_TO"),
        # BHXH2024 <-> ND158_2025 (Sickness, Pension, One-time BHXH, Late Payment)
        ("BHXH2024:art43:cl1", "BHXH2024:art42:cl1", "REFERS_TO"),
        ("BHXH2024:art45:cl1", "BHXH2024:art43:cl1", "REFERS_TO"),
        ("BHXH2024:art66:cl1", "BHXH2024:art64:cl1", "REFERS_TO"),
        ("BHXH2024:art70:cl1", "BHXH2024:art64:cl1", "REFERS_TO"),
        ("BHXH2024:art40:cl1", "BHXH2024:art38:cl1", "REFERS_TO"),
        ("BHXH2024:art41:cl1", "BHXH2024:art39:cl1", "REFERS_TO"),
        ("ND158_2025:art13", "BHXH2024:art64:cl1", "GUIDES"),
        ("ND158_2025:art17", "BHXH2024:art70:cl1", "GUIDES"),
        ("ND158_2025:art34", "BHXH2024:art42:cl1", "GUIDES"),
        # ATVSLD2015 <-> ND39_2016 / ND44_2016
        ("ND44_2016:art17", "ATVSLD2015:art14:cl1", "GUIDES"),
        ("ND39_2016:art10", "ATVSLD2015:art38:cl1", "GUIDES"),
        ("ATVSLD2015:art39:cl1", "ATVSLD2015:art38:cl1", "REFERS_TO"),
        ("ATVSLD2015:art23:cl1", "ATVSLD2015:art7:cl2", "REFERS_TO"),
        ("ATVSLD2015:art21:cl1", "ATVSLD2015:art7:cl2", "REFERS_TO"),
        # BVDLCN2025 <-> ND356_2025
        ("BVDLCN2025:art9:cl1", "BVDLCN2025:art4:cl1", "REFERS_TO"),
        ("BVDLCN2025:art19:cl1", "BVDLCN2025:art9:cl1", "REFERS_TO"),
        ("BVDLCN2025:art20:cl1", "BVDLCN2025:art17:cl1", "REFERS_TO"),
        ("BVDLCN2025:art25:cl1", "BVDLCN2025:art9:cl1", "REFERS_TO"),
        ("BVDLCN2025:art32:cl1", "BVDLCN2025:art25:cl1", "REFERS_TO"),
        ("ND356_2025:art16", "BVDLCN2025:art25:cl1", "GUIDES"),
        ("ND356_2025:art14", "BVDLCN2025:art20:cl1", "GUIDES"),
        # TTNCN2025 <-> ND253_2026 & VL2025 <-> ND374_2025
        ("ND253_2026:art1", "TTNCN2025:art1", "GUIDES"),
        ("ND374_2025:art1", "VL2025:art1", "GUIDES"),
        ("ND188_2025:art1", "BHYT2024:art1:cl1", "GUIDES"),
    ]

    edges_added = 0
    for src_pref, dst_pref, etype in candidate_edges:
        src = _first_matching(existing_cids, src_pref)
        dst = _first_matching(existing_cids, dst_pref)
        if not src or not dst or src == dst:
            continue
        k = (src, dst, etype)
        if k not in edge_keys:
            edge_keys.add(k)
            edge_records.append({
                "from_citation_id": src,
                "to_citation_id": dst,
                "edge_type": etype,
                "origin": "MANUAL",
            })
            edges_added += 1

    edges_path.write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in edge_records) + "\n",
        encoding="utf-8",
    )
    print(f"Added {edges_added} verified Data Graph edges -> total {len(edge_records)} edges.")

    # --- Update manifest.yaml checksums ---
    mf_path = CORPUS_DIR / "manifest.yaml"
    mf = yaml.safe_load(mf_path.read_text(encoding="utf-8"))
    mf["checksums"]["provisions.jsonl"] = _sha256(prov_path)
    mf["checksums"]["edges.jsonl"] = _sha256(edges_path)
    mf["checksums"]["label_map.yaml"] = _sha256(lm_path)
    mf_path.write_text(yaml.safe_dump(mf, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print("Updated manifest.yaml checksums.")

    # --- Incremental Atomic ONNX Vector Index Update ---
    from app.legal import pipeline_de
    from app.legal.semantic import Encoder, Index
    from app.legal.corpus_loader import load_corpus

    enc = Encoder(MODEL_DIR, cuda=False)
    stats = pipeline_de.incremental_atomic_index_update(CORPUS_DIR, CORPUS_DIR / "legal.sqlite3", enc)
    print("Incremental vector index update:", stats)

    # Verify clean corpus + index open
    corpus = load_corpus(CORPUS_DIR, allow_draft=True)
    idx = Index(CORPUS_DIR / "legal.sqlite3", corpus)
    print(f"Verified Index open cleanly: {len(corpus.provisions)} provisions, {len(corpus.edges)} edges.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
