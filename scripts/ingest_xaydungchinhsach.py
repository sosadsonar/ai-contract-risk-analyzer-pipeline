"""Official Government Portal (xaydungchinhsach.chinhphu.vn) TOAN VAN legal ingestor.

Searches official 'TOÀN VĂN' publications on xaydungchinhsach.chinhphu.vn, verifies exact
document number match, extracts clean verbatim Unicode HTML text, saves provenance receipts
(URL + SHA-256), and parses canonical ACRA `provisions.jsonl` records.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

import requests
import yaml
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from ingest_chinhphu import PARSED_DIR, RAW_DIR, parse_provisions_from_text  # noqa: E402

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
BASE_URL = "https://xaydungchinhsach.chinhphu.vn"


def search_toan_van_url(session: requests.Session, version: str) -> str | None:
    """Search xaydungchinhsach.chinhphu.vn for the official TOÀN VĂN article matching `version`."""
    kw_pat = re.compile(r"(?<!\d)" + re.escape(version.strip().lower()) + r"(?![\w/])")
    for q in (f"TOÀN VĂN {version}", version):
        r = session.get(f"{BASE_URL}/tim-kiem.htm", params={"keywords": q}, timeout=15, headers=HEADERS)
        doc = html.fromstring(r.text)
        candidates: list[tuple[int, str]] = []
        for a in doc.xpath("//a[contains(@href, '.htm')]"):
            href = a.get("href") or ""
            title = " ".join(a.text_content().split())
            tl = title.lower()
            if not kw_pat.search(tl):
                continue
            score = 0
            if "toàn văn" in tl or "toan-van" in href.lower():
                score += 10
            if "dự thảo" in tl or "du-thao" in href.lower():
                score -= 20
            candidates.append((score, urljoin(BASE_URL, href)))
        if candidates:
            candidates.sort(key=lambda x: -x[0])
            if candidates[0][0] >= 0:
                return candidates[0][1]
    return None


def extract_xdcs_text(page_html: str) -> str:
    doc = html.fromstring(page_html)
    body = doc.xpath('//*[contains(@class,"detail-content")]')
    if not body:
        return ""
    for bad in body[0].xpath(".//script|.//style|.//figure|.//figcaption"):
        bad.drop_tree()
    lines: list[str] = []
    for node in body[0].xpath(".//p|.//h2|.//h3|.//h4|.//li|.//div[not(.//p) and not(.//div)]"):
        txt = re.sub(r"\s+", " ", node.text_content().replace("\xa0", " ")).strip()
        if txt:
            lines.append(txt)
    return unicodedata.normalize("NFC", "\n".join(lines))


def ingest_remaining(limit_ids: list[str] | None = None) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PARSED_DIR.mkdir(parents=True, exist_ok=True)
    reg = yaml.safe_load((ROOT / "data/legal_corpus_2018_2026/registry.yaml").read_text(encoding="utf-8"))
    docs = [d for c in reg["clusters"] for d in c["documents"]]
    if limit_ids:
        docs = [d for d in docs if d["document_id"] in set(limit_ids)]
    else:
        docs = [d for d in docs if d["status"] != "ingested"]

    sess = requests.Session()
    receipts: list[dict] = []
    for d in docs:
        doc_id = d["document_id"]
        ver = d["version"]
        try:
            url = search_toan_van_url(sess, ver)
            if not url:
                print(f"[MISS] {doc_id} ({ver})", flush=True)
                receipts.append({"document_id": doc_id, "version": ver, "status": "NOT_FOUND", "provisions": 0})
                continue
            r = sess.get(url, timeout=20, headers=HEADERS)
            txt = extract_xdcs_text(r.text)
            recs = parse_provisions_from_text(
                txt,
                document_id=doc_id,
                document_name=d["document_name"],
                version=ver,
                effective_from=d["effective_from"],
                effective_to=d["effective_to"],
            )
            sha = hashlib.sha256(txt.encode("utf-8")).hexdigest()
            if recs:
                (RAW_DIR / f"{doc_id}.txt").write_text(txt, encoding="utf-8")
                (PARSED_DIR / f"{doc_id}.jsonl").write_text(
                    "\n".join(json.dumps(x, ensure_ascii=False) for x in recs) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
                print(f"[OK] {doc_id} ({ver}): {len(recs)} provisions <- {url}", flush=True)
                receipts.append({"document_id": doc_id, "version": ver, "source_url": url, "sha256": sha, "status": "INGESTED", "provisions": len(recs)})
            else:
                print(f"[EMPTY] {doc_id} ({ver}): len={len(txt)} <- {url}", flush=True)
                receipts.append({"document_id": doc_id, "version": ver, "source_url": url, "sha256": sha, "status": "PARSE_EMPTY", "provisions": 0})
        except Exception as exc:
            print(f"[ERR] {doc_id} ({ver}): {exc}", flush=True)
            receipts.append({"document_id": doc_id, "version": ver, "status": f"ERR:{exc}", "provisions": 0})

    (RAW_DIR / "receipts_xdcs.json").write_text(json.dumps(receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = [r for r in receipts if r["provisions"] > 0]
    print(f"DONE XDCS: {sum(r['provisions'] for r in ok)} provisions across {len(ok)}/{len(receipts)} docs.", flush=True)


if __name__ == "__main__":
    targets = sys.argv[1:] if len(sys.argv) > 1 else None
    ingest_remaining(targets)
