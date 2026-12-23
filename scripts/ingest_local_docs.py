"""Drop-in local statutory document importer for ACRA 2018-2026 Multi-Era Corpus.

Drop any official `.docx`, `.txt`, or text-layer `.pdf` file named `<DOCUMENT_ID>.docx`
(matching `document_id` in `data/legal_corpus_2018_2026/registry.yaml`, e.g.,
`BHXH2014.docx`, `VL2025.docx`, `ND219_2025.docx`, `TTNCN2025.docx`) into:
    data/legal_corpus_2018_2026/drop_docx/

Then run:
    python scripts/ingest_local_docs.py

This script parses verbatim `Điều -> Khoản` into `data/legal_corpus_2018_2026/ingested/<DOCUMENT_ID>.jsonl`,
rebuilds the validated corpus via `scripts/build_corpus_2018_2026.py`, and verifies all invariants.
"""

from __future__ import annotations

import hashlib
import json
import sys
import unicodedata
from pathlib import Path

import docx
import fitz
import yaml
from lxml import html as lxml_html

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from ingest_chinhphu import PARSED_DIR, parse_provisions_from_text  # noqa: E402

CORPUS_DIR = ROOT / "data/legal_corpus_2018_2026"
DROP_DIR = CORPUS_DIR / "drop_docx"


def read_local_file(path: Path) -> str:
    ext = path.suffix.lower()
    raw = path.read_bytes()
    if ext == ".txt":
        return unicodedata.normalize("NFC", raw.decode("utf-8", errors="replace"))
    if ext == ".doc" and (b"<html" in raw[:2048].lower() or b"<p" in raw[:2048].lower() or raw.startswith(b"\xef\xbb\xbf")):
        text_html = raw.decode("utf-8", errors="replace")
        doc = lxml_html.fromstring(text_html)
        for bad in doc.xpath(".//script|.//style"):
            bad.drop_tree()
        lines = [
            " ".join(el.text_content().replace("\xa0", " ").split())
            for el in doc.xpath(".//p|.//div[not(.//p) and not(.//div)]|.//li")
        ]
        lines = [l for l in lines if l]
        return unicodedata.normalize("NFC", "\n".join(lines))
    if ext == ".docx" and raw.startswith(b"PK"):
        d = docx.Document(str(path))
        lines = [p.text for p in d.paragraphs if p.text and p.text.strip()]
        return unicodedata.normalize("NFC", "\n".join(lines))
    if ext == ".pdf":
        pdf = fitz.open(str(path))
        txt = "\n".join(page.get_text("text") or "" for page in pdf)
        pdf.close()
        return unicodedata.normalize("NFC", txt)
    raise ValueError(f"Unsupported file format: {path.name}")


def main() -> None:
    DROP_DIR.mkdir(parents=True, exist_ok=True)
    PARSED_DIR.mkdir(parents=True, exist_ok=True)
    reg = yaml.safe_load((CORPUS_DIR / "registry.yaml").read_text(encoding="utf-8"))
    by_id = {d["document_id"]: d for c in reg["clusters"] for d in c["documents"]}

    files = sorted(p for p in DROP_DIR.iterdir() if p.is_file() and p.suffix.lower() in {".docx", ".doc", ".txt", ".pdf"})
    if not files:
        print(f"No files in {DROP_DIR}. Drop <DOCUMENT_ID>.docx/.txt/.pdf matching registry.yaml and re-run.")
        return

    receipts = []
    for path in files:
        doc_id = path.stem.strip()
        meta = by_id.get(doc_id)
        if not meta:
            print(f"[SKIP] {path.name}: document_id '{doc_id}' not found in registry.yaml")
            continue
        text = read_local_file(path)
        recs = parse_provisions_from_text(
            text,
            document_id=doc_id,
            document_name=meta["document_name"],
            version=meta["version"],
            effective_from=meta["effective_from"],
            effective_to=meta["effective_to"],
        )
        if not recs:
            print(f"[EMPTY] {path.name}: 0 provisions parsed (check text layer / Điều format)")
            continue
        out_path = PARSED_DIR / f"{doc_id}.jsonl"
        out_path.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        receipts.append({"document_id": doc_id, "file": path.name, "sha256": sha, "provisions": len(recs)})
        print(f"[OK] {doc_id}: {len(recs)} provisions <- {path.name}")

    if receipts:
        (DROP_DIR / "local_receipts.json").write_text(
            json.dumps(receipts, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        import build_corpus_2018_2026

        build_corpus_2018_2026.build()


if __name__ == "__main__":
    main()
