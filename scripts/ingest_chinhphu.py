"""Official Government Legal Portal (vanban.chinhphu.vn) downloader & ACRA provision parser.

Searches vanban.chinhphu.vn with exact document-number boundary matching, extracts
verbatim Unicode full-text from `#block_detail` (falling back to text-layer PDF if needed),
saves official provenance receipts (URL + SHA-256), and parses canonical Vietnamese
Điều -> Khoản records into ACRA's NFC `provisions.jsonl` schema.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import fitz  # PyMuPDF
import requests
import yaml
from lxml import html

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.legal.citation_id import make_citation_id  # noqa: E402

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
SEARCH_URL = "https://vanban.chinhphu.vn/he-thong-van-ban"
RAW_DIR = ROOT / "data/legal_corpus_2018_2026/raw_sources"
PARSED_DIR = ROOT / "data/legal_corpus_2018_2026/ingested"

_ARTICLE_RE = re.compile(r"^Điều\s+(\d+[a-z]?)\.\s*(.*)$", re.IGNORECASE)
_CLAUSE_RE = re.compile(r"^(\d{1,2})\.\s+(.+)$")
_STOP_RE = re.compile(
    r"^(?:TM\.\s*CHÍNH PHỦ|CHỦ TỊCH QUỐC HỘI|Nơi nhận:|KT\.\s*THỦ TƯỚNG|PHỤ LỤC|BỘ TRƯỞNG)",
    re.IGNORECASE,
)


def search_doc_url(session: requests.Session, keyword: str) -> str | None:
    """Search vanban.chinhphu.vn by exact document version number (word-boundary verified)."""
    r0 = session.get(SEARCH_URL, timeout=15, headers=HEADERS)
    doc0 = html.fromstring(r0.text)
    payload: dict[str, str] = {}
    for inp in doc0.xpath("//form[@action='/he-thong-van-ban']//input"):
        name = inp.get("name")
        if not name:
            continue
        itype = (inp.get("type") or "text").lower()
        if itype in ("hidden", "text"):
            payload[name] = inp.get("value") or ""
    payload["ctrl_191017_163$txtSearchKeyword"] = keyword
    payload["ctrl_191017_163$btnSearch"] = "Tìm kiếm"
    payload["ctrl_191017_163$hidIsSearch"] = "1"
    r1 = session.post(SEARCH_URL, data=payload, timeout=20, headers=HEADERS)
    doc1 = html.fromstring(r1.text)
    kw_pat = re.compile(r"(?<!\d)" + re.escape(keyword.strip().lower()) + r"(?![\w/])")

    for row in doc1.xpath("//tr[.//a[contains(@href, 'docid=')]]"):
        row_txt = " ".join(row.text_content().split()).lower()
        if kw_pat.search(row_txt):
            hrefs = row.xpath(".//a[contains(@href, 'docid=')]/@href")
            if hrefs:
                href = hrefs[0]
                return href if href.startswith("http") else "https://vanban.chinhphu.vn" + (href if href.startswith("/") else "/" + href)

    for a in doc1.xpath("//a[contains(@href, 'docid=')]"):
        txt = " ".join(a.text_content().split()).lower()
        if kw_pat.search(txt):
            href = a.get("href") or ""
            return href if href.startswith("http") else "https://vanban.chinhphu.vn" + (href if href.startswith("/") else "/" + href)
    return None


def extract_html_fulltext(doc_html: str) -> str:
    doc = html.fromstring(doc_html)
    nodes = doc.xpath('//*[@id="block_detail"]') or doc.xpath('//*[contains(@class,"document-detail")]')
    if not nodes:
        return ""
    for bad in nodes[0].xpath(".//script|.//style"):
        bad.drop_tree()
    lines: list[str] = []
    for p in nodes[0].xpath(".//p|.//div[not(.//p)]|.//li"):
        t = re.sub(r"\s+", " ", p.text_content()).strip()
        if t:
            lines.append(t)
    if len("\n".join(lines)) < 400:
        lines = [re.sub(r"\s+", " ", l).strip() for l in nodes[0].text_content().splitlines() if l.strip()]
    return unicodedata.normalize("NFC", "\n".join(lines))


def extract_pdf_text(pdf_path: Path) -> str:
    doc = fitz.open(pdf_path)
    parts = [page.get_text("text") or "" for page in doc]
    doc.close()
    return unicodedata.normalize("NFC", "\n".join(parts))


def parse_provisions_from_text(
    text: str,
    *,
    document_id: str,
    document_name: str,
    version: str,
    effective_from: str,
    effective_to: str | None,
) -> list[dict]:
    """Parse canonical Vietnamese Điều -> Khoản records from official statutory text."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    lines = [l for l in lines if l and not re.fullmatch(r"\d{1,3}", l)]

    articles: list[tuple[str, str, list[str]]] = []
    cur_art: str | None = None
    cur_title = ""
    cur_body: list[str] = []

    for line in lines:
        if cur_art is not None and _STOP_RE.match(line):
            break
        m_art = _ARTICLE_RE.match(line)
        if m_art:
            if cur_art is not None:
                articles.append((cur_art, cur_title, cur_body))
            cur_art = m_art.group(1)
            cur_title = m_art.group(2).strip()
            cur_body = []
        elif cur_art is not None:
            if re.match(r"^Chương\s+[IVXLC]+", line, re.I) or re.match(r"^Mục\s+\d+", line, re.I):
                continue
            cur_body.append(line)
    if cur_art is not None:
        articles.append((cur_art, cur_title, cur_body))

    records: list[dict] = []
    seen: set[str] = set()
    for art_num, art_title, body_lines in articles:
        if not art_num.isdigit():
            continue
        clauses: list[tuple[str, list[str]]] = []
        preamble: list[str] = []
        for bl in body_lines:
            m_cl = _CLAUSE_RE.match(bl)
            if m_cl and int(m_cl.group(1)) <= 30:
                clauses.append((m_cl.group(1), [bl]))
            elif clauses:
                clauses[-1][1].append(bl)
            else:
                preamble.append(bl)

        if clauses:
            for cl_num, cl_lines in clauses:
                content = unicodedata.normalize("NFC", " ".join(cl_lines).strip())
                if len(content) < 20:
                    continue
                try:
                    cid = make_citation_id(document_id, art_num, cl_num, None)
                except ValueError:
                    continue
                if cid in seen:
                    continue
                seen.add(cid)
                records.append({
                    "citation_id": cid,
                    "document_id": document_id,
                    "document_name": unicodedata.normalize("NFC", document_name),
                    "version": unicodedata.normalize("NFC", version),
                    "article": art_num,
                    "clause": cl_num,
                    "point": None,
                    "parent_path": cid.split(":"),
                    "content": content,
                    "effective_from": effective_from,
                    "effective_to": effective_to,
                })
        else:
            full_art = " ".join([f"Điều {art_num}. {art_title}".strip(), *preamble]).strip()
            content = unicodedata.normalize("NFC", full_art)
            if len(content) < 20:
                continue
            try:
                cid = make_citation_id(document_id, art_num, None, None)
            except ValueError:
                continue
            if cid in seen:
                continue
            seen.add(cid)
            records.append({
                "citation_id": cid,
                "document_id": document_id,
                "document_name": unicodedata.normalize("NFC", document_name),
                "version": unicodedata.normalize("NFC", version),
                "article": art_num,
                "clause": None,
                "point": None,
                "parent_path": cid.split(":"),
                "content": content,
                "effective_from": effective_from,
                "effective_to": effective_to,
            })
    return records


def ingest_from_registry(limit_ids: list[str] | None = None) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PARSED_DIR.mkdir(parents=True, exist_ok=True)
    reg = yaml.safe_load((ROOT / "data/legal_corpus_2018_2026/registry.yaml").read_text(encoding="utf-8"))
    docs = [d for c in reg["clusters"] for d in c["documents"]]
    if limit_ids:
        docs = [d for d in docs if d["document_id"] in set(limit_ids)]

    sess = requests.Session()
    receipts: list[dict] = []

    for d in docs:
        doc_id = d["document_id"]
        ver = d["version"]
        out_jsonl = PARSED_DIR / f"{doc_id}.jsonl"
        try:
            doc_url = search_doc_url(sess, ver)
            if not doc_url:
                print(f"[MISS] {doc_id} ({ver}): not found on vanban.chinhphu.vn")
                receipts.append({"document_id": doc_id, "version": ver, "status": "NOT_FOUND", "provisions": 0})
                continue
            r_doc = sess.get(doc_url, timeout=20, headers=HEADERS)
            text = extract_html_fulltext(r_doc.text)
            source_kind = "HTML_BLOCK_DETAIL"
            source_url = doc_url
            raw_bytes = text.encode("utf-8")

            recs = parse_provisions_from_text(
                text,
                document_id=doc_id,
                document_name=d["document_name"],
                version=ver,
                effective_from=d["effective_from"],
                effective_to=d["effective_to"],
            )

            if not recs:
                pdfs = re.findall(r'https?://datafiles\.chinhphu\.vn[^"\'\s]+\.pdf', r_doc.text, re.I)
                if pdfs:
                    pdf_url = pdfs[0]
                    pdf_file = RAW_DIR / f"{doc_id}.pdf"
                    pr = sess.get(pdf_url, timeout=30, headers=HEADERS)
                    pr.raise_for_status()
                    pdf_file.write_bytes(pr.content)
                    raw_bytes = pr.content
                    source_kind = "PDF_TEXT"
                    source_url = pdf_url
                    pdf_txt = extract_pdf_text(pdf_file)
                    if len(pdf_txt.strip()) >= 300:
                        recs = parse_provisions_from_text(
                            pdf_txt,
                            document_id=doc_id,
                            document_name=d["document_name"],
                            version=ver,
                            effective_from=d["effective_from"],
                            effective_to=d["effective_to"],
                        )

            sha = hashlib.sha256(raw_bytes).hexdigest()
            if recs:
                (RAW_DIR / f"{doc_id}.txt").write_text(text if source_kind == "HTML_BLOCK_DETAIL" else "", encoding="utf-8")
                out_jsonl.write_text(
                    "\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
                print(f"[OK] {doc_id} ({ver}): {len(recs)} provisions [{source_kind}] <- {source_url}")
                receipts.append({"document_id": doc_id, "version": ver, "source_kind": source_kind, "source_url": source_url, "sha256": sha, "status": "INGESTED", "provisions": len(recs)})
            else:
                print(f"[EMPTY] {doc_id} ({ver}): 0 provisions ({doc_url})")
                receipts.append({"document_id": doc_id, "version": ver, "source_url": doc_url, "sha256": sha, "status": "NO_TEXT_LAYER", "provisions": 0})
        except Exception as exc:
            print(f"[ERR] {doc_id} ({ver}): {exc}")
            receipts.append({"document_id": doc_id, "version": ver, "status": f"ERR:{exc}", "provisions": 0})

    (RAW_DIR / "receipts.json").write_text(json.dumps(receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    ok_docs = [r for r in receipts if r["provisions"] > 0]
    print(f"DONE: {sum(r['provisions'] for r in ok_docs)} total parsed provisions across {len(ok_docs)}/{len(receipts)} docs.")


if __name__ == "__main__":
    targets = sys.argv[1:] if len(sys.argv) > 1 else None
    ingest_from_registry(targets)
