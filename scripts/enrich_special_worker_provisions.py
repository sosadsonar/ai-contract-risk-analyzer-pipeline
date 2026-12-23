"""Ingest missing verbatim special-worker provisions from official Công Báo full texts
(BLLD2019 Ch. X-XI: Maternity, Minor, Elderly, Foreign, Disabled, Domestic; BHXH2024 Ch. V: Maternity)
into data/legal_corpus_2018_2026 with zero mutation to existing provisions, then sync manifest & vectors.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "data" / "legal_corpus_2018_2026"
BLLD_JSON = Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_35\BLLD2019_pages_private.json")
BHXH_JSON = Path(r"D:\ACRA17\Return\Admin_N2delta372\n2_35\BHXH2024_pages_private.json")

BLLD_TARGET_ARTS = {
    "138", "139", "140", "141", "142",
    "143", "144", "145", "146", "147",
    "148", "149",
    "151", "152", "154", "155",
    "158", "159", "160",
    "161", "162", "163", "164", "165",
}
BHXH_TARGET_ARTS = {"50", "51", "52", "53", "54", "55", "58", "59", "60"}

_HEADER_NOISE = re.compile(r"(?m)^\s*(?:CÔNG BÁO/Số[^\n]*|\d{1,3}\s*)$")
_ART_HEAD = re.compile(r"(?m)^Điều\s+(\d+)\.\s+(.+)$")
_CLAUSE_HEAD = re.compile(r"(?m)^(\d+)\.\s+")


def _clean_pages(pages: list[str]) -> str:
    cleaned = []
    for p in pages:
        txt = p.replace("\r\n", "\n").replace("\r", "\n")
        txt = _HEADER_NOISE.sub("", txt)
        # Drop footnote markers like "123 Điều này được sửa đổi..." only if at page bottom
        cleaned.append(txt.strip())
    joined = "\n".join(cleaned)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined


def _extract_articles(full_text: str, target_arts: set[str]) -> dict[str, tuple[str, str]]:
    """Return {article_num: (title, body)} for exact target articles."""
    matches = list(_ART_HEAD.finditer(full_text))
    found: dict[str, tuple[str, str]] = {}
    for idx, m in enumerate(matches):
        art_no = m.group(1)
        if art_no not in target_arts or art_no in found:
            continue
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(full_text)
        body = full_text[start:end].strip()
        # Trim trailing Chapter/Section headings if the next article started a new chapter
        body = re.split(r"\n(?:Chương\s+[IVXLC]+|Mục\s+\d+)\b", body, maxsplit=1)[0].strip()
        title = re.sub(r"\s+", " ", m.group(2).strip())
        # Remove inline footnote numbers attached to title end
        title = re.sub(r"\d+$", "", title).strip()
        found[art_no] = (title, body)
    return found


def _split_clauses(doc_id: str, doc_name: str, eff_from: str, art_no: str, title: str, body: str) -> list[dict]:
    body_norm = re.sub(r"[ \t]+", " ", body)
    # Rejoin wrapped lines within the same clause while preserving numbered clause starts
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
    # Only emit clause-level records if we got valid numbered clauses; otherwise whole article
    numbered = [c for c in clauses if c[0] is not None]
    if numbered:
        for cl_no, cl_text in numbered:
            cid = f"{doc_id}:art{art_no}:cl{cl_no}"
            content = f"Điều {art_no}. {title}\n{cl_text}"
            records.append({
                "citation_id": cid,
                "document_id": doc_id,
                "document_name": doc_name,
                "version": "vbhn_cong_bao_2026" if doc_id == "BLLD2019" else "cong_bao_2024",
                "article": art_no,
                "clause": cl_no,
                "point": None,
                "parent_path": [doc_id, f"art{art_no}", f"cl{cl_no}"],
                "content": content,
                "effective_from": eff_from,
                "effective_to": None,
            })
    else:
        cid = f"{doc_id}:art{art_no}"
        full_content = f"Điều {art_no}. {title}\n" + "\n".join(rebuilt)
        records.append({
            "citation_id": cid,
            "document_id": doc_id,
            "document_name": doc_name,
            "version": "vbhn_cong_bao_2026" if doc_id == "BLLD2019" else "cong_bao_2024",
            "article": art_no,
            "clause": None,
            "point": None,
            "parent_path": [doc_id, f"art{art_no}"],
            "content": full_content.strip(),
            "effective_from": eff_from,
            "effective_to": None,
        })
    return records


def main() -> None:
    prov_path = CORPUS_DIR / "provisions.jsonl"
    existing_lines = prov_path.read_text(encoding="utf-8").splitlines()
    existing_cids = {json.loads(ln)["citation_id"] for ln in existing_lines if ln.strip()}

    blld_text = _clean_pages(json.loads(BLLD_JSON.read_text(encoding="utf-8")))
    bhxh_text = _clean_pages(json.loads(BHXH_JSON.read_text(encoding="utf-8")))

    blld_arts = _extract_articles(blld_text, BLLD_TARGET_ARTS)
    bhxh_arts = _extract_articles(bhxh_text, BHXH_TARGET_ARTS)
    print(f"Extracted official articles: BLLD2019={len(blld_arts)}/{len(BLLD_TARGET_ARTS)}, BHXH2024={len(bhxh_arts)}/{len(BHXH_TARGET_ARTS)}")

    new_records: list[dict] = []
    for art_no in sorted(blld_arts, key=int):
        title, body = blld_arts[art_no]
        for rec in _split_clauses("BLLD2019", "Bộ luật Lao động số 45/2019/QH14", "2021-01-01", art_no, title, body):
            if rec["citation_id"] not in existing_cids:
                existing_cids.add(rec["citation_id"])
                new_records.append(rec)

    for art_no in sorted(bhxh_arts, key=int):
        title, body = bhxh_arts[art_no]
        for rec in _split_clauses("BHXH2024", "Luật Bảo hiểm xã hội số 41/2024/QH15", "2025-07-01", art_no, title, body):
            if rec["citation_id"] not in existing_cids:
                existing_cids.add(rec["citation_id"])
                new_records.append(rec)

    print(f"Appending {len(new_records)} new verbatim official provisions...")
    if new_records:
        all_lines = existing_lines + [json.dumps(r, ensure_ascii=False) for r in new_records]
        prov_path.write_text("\n".join(all_lines) + "\n", encoding="utf-8")

    # Add discriminative label_map weights for every newly added provision
    lm_path = CORPUS_DIR / "label_map.yaml"
    lm = yaml.safe_load(lm_path.read_text(encoding="utf-8"))

    art_to_labels: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for a in ("138", "139", "140", "141", "142"):
        art_to_labels[("BLLD2019", a)] = [("LEAVE", 0.94), ("WORKING_CONDITIONS", 0.92), ("TERMINATION", 0.90)]
    for a in ("143", "144", "145", "146", "147"):
        art_to_labels[("BLLD2019", a)] = [("WORKING_TIME", 0.94), ("WORKING_CONDITIONS", 0.94), ("CONTRACT_TERM", 0.90)]
    for a in ("148", "149"):
        art_to_labels[("BLLD2019", a)] = [("CONTRACT_TERM", 0.95), ("WORKING_TIME", 0.92), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.90)]
    for a in ("151", "152", "154", "155"):
        art_to_labels[("BLLD2019", a)] = [("CONTRACT_TERM", 0.95), ("JOB_INFO", 0.90)]
    for a in ("158", "159", "160"):
        art_to_labels[("BLLD2019", a)] = [("WORKING_TIME", 0.95), ("WORKING_CONDITIONS", 0.95), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.92)]
    for a in ("161", "162", "163", "164", "165"):
        art_to_labels[("BLLD2019", a)] = [("CONTRACT_TERM", 0.90), ("TERMINATION", 0.90), ("EMPLOYER_RIGHTS_OBLIGATIONS", 0.88)]
    for a in ("50", "51", "52", "53", "54", "55", "58", "59", "60"):
        art_to_labels[("BHXH2024", a)] = [("LEAVE", 0.95), ("INSURANCE_SAFETY", 0.95)]

    lm_added = 0
    for rec in new_records:
        cid = rec["citation_id"]
        for lbl, weight in art_to_labels.get((rec["document_id"], rec["article"]), []):
            lm.setdefault(lbl, {})
            if lm[lbl].get(cid, 0.0) < weight:
                lm[lbl][cid] = weight
                lm_added += 1

    lm_path.write_text(yaml.safe_dump(lm, allow_unicode=True, sort_keys=True), encoding="utf-8")

    # Update manifest checksums
    mp = CORPUS_DIR / "manifest.yaml"
    m = yaml.safe_load(mp.read_text(encoding="utf-8"))
    m["checksums"]["provisions.jsonl"] = hashlib.sha256(prov_path.read_bytes()).hexdigest()
    m["checksums"]["label_map.yaml"] = hashlib.sha256(lm_path.read_bytes()).hexdigest()
    mp.write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"Updated label_map (+{lm_added} entries) and manifest.yaml checksums.")


if __name__ == "__main__":
    main()
