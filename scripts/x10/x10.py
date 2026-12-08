#!/usr/bin/env python3
"""Local X-10 toolkit for PII scanning, redaction, verification, deduplication,
manifest registration, and validation of Vietnamese labor contract templates.

Absolute privacy rule:
- NEVER print matched PII strings, text excerpts, or raw file names.
- Only output file_id (first 8 hex chars of SHA-256), pattern types, counts,
  positions/pages, similarity scores, and manifest candidate IDs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import docx
import pymupdf
from docx.oxml.ns import qn

# Support both `python scripts/x10/x10.py` and module import in pytest
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from pii_patterns import (  # noqa: E402
    MatchSpan,
    find_pii_spans,
    load_names_file,
    normalize_nfc,
    redact_text,
)

# ---------------------------------------------------------------------------
# Configuration constants
# ---------------------------------------------------------------------------

SUPPORTED_EXTS: frozenset[str] = frozenset({".txt", ".docx", ".pdf"})

# Dedicated receipt format. Join to intake by candidate_id and unit_id.
# Includes `verifier` next to `reporter` to enforce separation of duties in `check`.
DEFAULT_MANIFEST_COLUMNS: list[str] = [
    "candidate_id",
    "unit_id",
    "url",
    "doc_type",
    "rights_status",
    "rights_evidence",
    "contains_pii",
    "deid_status",
    "sha256_original",
    "sha256_redacted",
    "dup_group",
    "dedup_status",
    "reporter",
    "verifier",
    "date",
    "note",
]

REQUIRED_CHECK_COLUMNS: tuple[str, ...] = (
    "candidate_id",
    "rights_status",
    "deid_status",
    "sha256_original",
    "sha256_redacted",
    "reporter",
    "verifier",
)

ALLOWED_RIGHTS_STATUS: frozenset[str] = frozenset(
    {
        "GRANTED_WRITTEN",
        "PUBLISHED_FOR_REUSE",
        "PUBLIC_NO_LICENSE",
        "UNKNOWN",
        "DENIED",
    }
)

READY_RIGHTS_STATUS: frozenset[str] = frozenset(
    {
        "GRANTED_WRITTEN",
        "PUBLISHED_FOR_REUSE",
        "PUBLIC_NO_LICENSE",
    }
)

DEDUP_STATUSES = ("NOT_CHECKED", "CLEAR", "DUPLICATE")

ALLOWED_DEID_STATUS: frozenset[str] = frozenset(
    {
        "NONE",
        "REDACTED_BY_EDITOR",
        "VERIFIED_BY_SECOND_REVIEWER",
    }
)

_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_SOURCE_URL_RE = re.compile(r"https?://[^/\s?#]+(?:[/?#][^\s]*)?", re.IGNORECASE)

# PDF metadata keys that may leak identifying creator/author info (exclude `format`/`encryption`)
_PDF_SENSITIVE_META_KEYS: tuple[str, ...] = (
    "author",
    "creator",
    "producer",
    "title",
    "subject",
    "keywords",
    "creationDate",
    "modDate",
)

# XML namespaces for DOCX extended properties & drawing inspection
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_A_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
_V_IMAGEDATA = "{urn:schemas-microsoft-com:vml}imagedata"

# Metadata flags that fail verify (vs informational structural flags like headers_footers/text_boxes)
_BLOCKING_META_PREFIXES: tuple[str, ...] = (
    "author",
    "last_modified_by",
    "company",
    "comments",
    "tracked_changes",
    "pdf_metadata",
    "no_text_layer",
)


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    """Compute full lowercase SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def file_id_of(path: Path) -> str:
    """Privacy-safe 8-character file identifier derived from SHA-256 (never uses filename)."""
    return sha256_file(path)[:8]


def iter_supported_files(target: Path) -> list[Path]:
    """Return sorted list of supported (.txt/.docx/.pdf) files in target file or directory."""
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTS else []
    if not target.is_dir():
        raise FileNotFoundError("Input path does not exist")
    files = [
        p
        for p in target.rglob("*")
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
    ]
    files.sort()
    return files


# ---------------------------------------------------------------------------
# DOCX XML inspection & manipulation helpers
# ---------------------------------------------------------------------------


def _iter_unique_header_footer_parts(doc: docx.Document) -> list[tuple[str, object]]:
    """Collect deduplicated header/footer parts across all document sections."""
    seen: set[str] = set()
    parts: list[tuple[str, object]] = []
    for idx, section in enumerate(doc.sections, start=1):
        for attr in (
            "header",
            "footer",
            "first_page_header",
            "first_page_footer",
            "even_page_header",
            "even_page_footer",
        ):
            hf = getattr(section, attr, None)
            if hf is None or hf.is_linked_to_previous:
                continue
            part = hf.part
            pname = str(part.partname)
            if pname in seen:
                continue
            seen.add(pname)
            parts.append((f"s{idx}_{attr}", part))
    return parts


def _direct_text_nodes_in_paragraph(p_elem) -> list:
    """Return <w:t> elements belonging directly to paragraph p_elem,
    excluding any nested <w:p> inside text boxes (<w:txbxContent>).
    """
    nodes = []

    def _walk(elem) -> None:
        tag = elem.tag
        if tag == qn("w:txbxContent"):
            return
        if tag == qn("w:t"):
            nodes.append(elem)
            return
        for child in elem:
            _walk(child)

    for child in p_elem:
        _walk(child)
    return nodes


def _paragraph_text_from_xml(p_elem) -> str:
    """Extract concatenated text from direct <w:t> nodes of a <w:p> element."""
    return "".join((t.text or "") for t in _direct_text_nodes_in_paragraph(p_elem))


def _get_app_properties_part(doc: docx.Document):
    """Locate docProps/app.xml (extended-properties) part in the OPC package if present."""
    for rel in doc.part.package.rels.values():
        if "extended-properties" in rel.reltype:
            return rel.target_part
    return None


def _get_docx_company(doc: docx.Document) -> bool:
    """Return True if docProps/app.xml contains non-empty <Company> or <Manager>."""
    app_part = _get_app_properties_part(doc)
    if app_part is None:
        return False
    try:
        root = ET.fromstring(app_part.blob)
    except ET.ParseError:
        return False
    for elem in root.iter():
        local = elem.tag.split("}", 1)[-1]
        if local in ("Company", "Manager") and elem.text and elem.text.strip():
            return True
    return False


def _clear_docx_company(doc: docx.Document) -> None:
    """Clear <Company>, <Manager>, and <HyperlinkBase> in docProps/app.xml if present."""
    app_part = _get_app_properties_part(doc)
    if app_part is None:
        return
    try:
        root = ET.fromstring(app_part.blob)
    except ET.ParseError:
        return
    changed = False
    for elem in root.iter():
        local = elem.tag.split("}", 1)[-1]
        if local in ("Company", "Manager", "HyperlinkBase") and elem.text:
            elem.text = ""
            changed = True
    if changed:
        app_part._blob = ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _get_comments_part(doc: docx.Document):
    """Locate word/comments.xml part via main document relationships if present."""
    for rel in doc.part.rels.values():
        if rel.reltype.endswith("/comments"):
            return rel.target_part
    return None


def _count_images_in_elem(root_elem) -> int:
    """Count embedded image references (<a:blip> or <v:imagedata>) inside an XML subtree."""
    count = 0
    for elem in root_elem.iter():
        if elem.tag in (_A_BLIP, _V_IMAGEDATA):
            count += 1
    return count


def _count_text_boxes_in_elem(root_elem) -> int:
    return sum(1 for _ in root_elem.iter(qn("w:txbxContent")))


def _has_tracked_changes_in_elem(root_elem) -> bool:
    for tag in (qn("w:ins"), qn("w:del")):
        if next(root_elem.iter(tag), None) is not None:
            return True
    return False


def _redact_paragraph_xml(
    p_elem,
    custom_names: list[tuple[str, str]] | None,
) -> dict[str, int]:
    """Redact PII spans in a <w:p> across multiple <w:r>/<w:t> runs while preserving run formatting."""
    t_nodes = _direct_text_nodes_in_paragraph(p_elem)
    if not t_nodes:
        return {}

    # Normalize each text node to NFC so indices align 1:1 with NFC paragraph text
    segments: list[str] = []
    for t in t_nodes:
        val = normalize_nfc(t.text or "")
        t.text = val
        segments.append(val)

    full_text = "".join(segments)
    if not full_text.strip():
        return {}

    spans = find_pii_spans(full_text, include_labeled=False, custom_names=custom_names)
    if not spans:
        return {}

    # Build character offsets for each <w:t> node
    bounds: list[tuple[int, int]] = []
    pos = 0
    for seg in segments:
        bounds.append((pos, pos + len(seg)))
        pos += len(seg)

    counts: dict[str, int] = {}
    # Apply replacements right-to-left so earlier indices stay valid
    for sp in reversed(spans):
        counts[sp.pattern] = counts.get(sp.pattern, 0) + 1
        inserted = False
        for idx, (n_start, n_end) in enumerate(bounds):
            if n_end <= sp.start or n_start >= sp.end:
                continue
            cur = segments[idx]
            local_s = max(0, sp.start - n_start)
            local_e = min(len(cur), sp.end - n_start)
            if not inserted:
                segments[idx] = cur[:local_s] + sp.replacement + cur[local_e:]
                inserted = True
            else:
                segments[idx] = cur[:local_s] + cur[local_e:]

    for t, new_text in zip(t_nodes, segments):
        t.text = new_text
        if new_text.startswith(" ") or new_text.endswith(" "):
            t.set(_XML_SPACE, "preserve")

    return counts


def _accept_tracked_changes(root_elem) -> None:
    """Accept all tracked changes: remove <w:del> & revision metadata, unwrap <w:ins>."""
    # 1. Remove deleted runs/blocks and property-change records (carry author metadata)
    remove_tags = (
        qn("w:del"),
        qn("w:rPrChange"),
        qn("w:pPrChange"),
        qn("w:sectPrChange"),
        qn("w:tblPrChange"),
        qn("w:trPrChange"),
        qn("w:tcPrChange"),
        qn("w:tblGridChange"),
        qn("w:numberingChange"),
    )
    for tag in remove_tags:
        for elem in list(root_elem.iter(tag)):
            parent = elem.getparent()
            if parent is not None:
                parent.remove(elem)

    # 2. Unwrap <w:ins> elements bottom-up so nested insertions are also unwrapped
    ins_elems = list(root_elem.iter(qn("w:ins")))
    for ins in reversed(ins_elems):
        parent = ins.getparent()
        if parent is None:
            continue
        insert_pos = list(parent).index(ins)
        for offset, child in enumerate(list(ins)):
            parent.insert(insert_pos + offset, child)
        parent.remove(ins)


def _strip_comment_markers(root_elem) -> None:
    """Remove comment range markers and comment reference runs from an XML tree."""
    for tag in (qn("w:commentRangeStart"), qn("w:commentRangeEnd"), qn("w:commentReference")):
        for elem in list(root_elem.iter(tag)):
            parent = elem.getparent()
            if parent is not None:
                parent.remove(elem)


def _drop_images_in_elem(root_elem) -> int:
    """Remove <w:drawing> and <w:pict> elements that contain images but NOT text boxes."""
    removed = 0
    for tag in (qn("w:drawing"), qn("w:pict")):
        for elem in list(root_elem.iter(tag)):
            # Preserve text boxes wrapped inside w:drawing / w:pict
            if next(elem.iter(qn("w:txbxContent")), None) is not None:
                continue
            if _count_images_in_elem(elem) == 0:
                continue
            parent = elem.getparent()
            if parent is not None:
                parent.remove(elem)
                removed += 1
    return removed


# ---------------------------------------------------------------------------
# Scanning (shared by `scan` and `verify`)
# ---------------------------------------------------------------------------


@dataclass
class FileScanResult:
    file_id: str
    ext: str
    findings: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    metadata_flags: list[str] = field(default_factory=list)
    image_count: int = 0
    no_text_layer: bool = False

    def total_pii_count(self) -> int:
        return sum(len(locs) for locs in self.findings.values())

    def blocking_metadata_flags(self) -> list[str]:
        return [
            flag
            for flag in self.metadata_flags
            if any(flag == p or flag.startswith(p + ":") for p in _BLOCKING_META_PREFIXES)
        ]

    def has_scan_issues(self) -> bool:
        return (
            self.total_pii_count() > 0
            or bool(self.blocking_metadata_flags())
            or self.image_count > 0
        )

    def is_verify_pass(self, *, fail_on_images: bool = False) -> bool:
        if self.total_pii_count() > 0:
            return False
        if self.blocking_metadata_flags():
            return False
        if fail_on_images and self.image_count > 0:
            return False
        return True


def _record_spans(result: FileScanResult, spans: list[MatchSpan], prefix: str) -> None:
    for sp in spans:
        result.findings[sp.pattern].append(f"{prefix}{sp.start}")


def scan_txt(path: Path) -> FileScanResult:
    res = FileScanResult(file_id=file_id_of(path), ext=".txt")
    text = normalize_nfc(path.read_text(encoding="utf-8-sig", errors="replace"))
    spans = find_pii_spans(text, include_labeled=True)
    _record_spans(res, spans, "char:")
    return res


def scan_docx(path: Path) -> FileScanResult:
    res = FileScanResult(file_id=file_id_of(path), ext=".docx")
    doc = docx.Document(str(path))

    # --- Metadata checks ---
    props = doc.core_properties
    if props.author and props.author.strip():
        res.metadata_flags.append("author")
    if props.last_modified_by and props.last_modified_by.strip():
        res.metadata_flags.append("last_modified_by")
    if _get_docx_company(doc):
        res.metadata_flags.append("company")

    # Comments part & markers
    comments_part = _get_comments_part(doc)
    has_comments = False
    if comments_part is not None:
        try:
            c_root = ET.fromstring(comments_part.blob)
            c_elems = list(c_root.iter(qn("w:comment")))
            if c_elems:
                has_comments = True
                for c_idx, c_elem in enumerate(c_elems, start=1):
                    c_text = normalize_nfc(
                        "".join(t.text or "" for t in c_elem.iter(qn("w:t")))
                    )
                    if c_text.strip():
                        _record_spans(
                            res,
                            find_pii_spans(c_text, include_labeled=True),
                            f"comment{c_idx}@",
                        )
        except ET.ParseError:
            has_comments = True
    if not has_comments and next(doc.element.body.iter(qn("w:commentReference")), None) is not None:
        has_comments = True
    if has_comments:
        res.metadata_flags.append("comments")

    # Collect body + unique header/footer XML trees
    xml_parts: list[tuple[str, object]] = [("body", doc.element.body)]
    hf_parts = _iter_unique_header_footer_parts(doc)
    has_hf_content = False
    for label, part in hf_parts:
        xml_parts.append((label, part._element))

    tracked = False
    total_images = 0
    total_textboxes = 0

    for part_label, root_elem in xml_parts:
        if _has_tracked_changes_in_elem(root_elem):
            tracked = True
        total_images += _count_images_in_elem(root_elem)
        total_textboxes += _count_text_boxes_in_elem(root_elem)

        # Scan paragraphs independently (body, tables, and text boxes via w:p)
        for p_idx, p_elem in enumerate(root_elem.iter(qn("w:p")), start=1):
            p_text = normalize_nfc(_paragraph_text_from_xml(p_elem))
            if not p_text.strip():
                continue
            if part_label != "body":
                has_hf_content = True
            _record_spans(
                res,
                find_pii_spans(p_text, include_labeled=True),
                f"{part_label}:p{p_idx}@",
            )

        # Also scan deleted text (<w:delText>) inside tracked changes
        for d_idx, d_elem in enumerate(root_elem.iter(qn("w:del")), start=1):
            del_text = normalize_nfc(
                "".join(t.text or "" for t in d_elem.iter(qn("w:delText")))
            )
            if del_text.strip():
                _record_spans(
                    res,
                    find_pii_spans(del_text, include_labeled=True),
                    f"{part_label}:del{d_idx}@",
                )

    if tracked:
        res.metadata_flags.append("tracked_changes")
    if total_images > 0:
        res.image_count = total_images
        res.metadata_flags.append(f"images:{total_images}")
    if has_hf_content:
        res.metadata_flags.append("headers_footers")
    if total_textboxes > 0:
        res.metadata_flags.append(f"text_boxes:{total_textboxes}")

    return res


def scan_pdf(path: Path) -> FileScanResult:
    res = FileScanResult(file_id=file_id_of(path), ext=".pdf")
    with pymupdf.open(str(path)) as doc:
        # Metadata check (ignore format/encryption fields)
        meta = doc.metadata or {}
        populated_meta = [
            k for k in _PDF_SENSITIVE_META_KEYS if meta.get(k) and str(meta.get(k)).strip()
        ]
        xml_meta = ""
        try:
            xml_meta = (doc.get_xml_metadata() or "").strip()
        except Exception:
            xml_meta = ""
        if populated_meta or xml_meta:
            res.metadata_flags.append("pdf_metadata")

        total_chars = 0
        total_images = 0
        for p_idx, page in enumerate(doc, start=1):
            text = normalize_nfc(page.get_text("text", sort=True) or "")
            total_chars += len("".join(text.split()))
            total_images += len(page.get_images(full=True))
            if text.strip():
                spans = find_pii_spans(text, include_labeled=True)
                _record_spans(res, spans, f"p{p_idx}@")

        if total_chars < 20:
            res.no_text_layer = True
            res.metadata_flags.append("no_text_layer")
        if total_images > 0:
            res.image_count = total_images
            res.metadata_flags.append(f"images:{total_images}")

    return res


def scan_file(path: Path) -> FileScanResult:
    ext = path.suffix.lower()
    if ext == ".txt":
        return scan_txt(path)
    if ext == ".docx":
        return scan_docx(path)
    if ext == ".pdf":
        return scan_pdf(path)
    raise ValueError(f"Unsupported file type: {ext}")


def cmd_scan(args: argparse.Namespace) -> int:
    target = Path(args.path)
    files = iter_supported_files(target)
    out_csv = Path(args.out)

    rows: list[dict[str, str]] = []
    any_issues = False

    for path in files:
        res = scan_file(path)
        flags_str = ";".join(res.metadata_flags)
        if res.has_scan_issues():
            any_issues = True
        if res.findings:
            for pattern in sorted(res.findings):
                locs = res.findings[pattern]
                rows.append(
                    {
                        "file_id": res.file_id,
                        "pattern": pattern,
                        "count": str(len(locs)),
                        "locations": ",".join(locs),
                        "metadata_flags": flags_str,
                    }
                )
        elif res.metadata_flags:
            rows.append(
                {
                    "file_id": res.file_id,
                    "pattern": "METADATA_ONLY",
                    "count": "0",
                    "locations": "",
                    "metadata_flags": flags_str,
                }
            )
        print(
            f"file_id={res.file_id} findings={res.total_pii_count()} "
            f"metadata_flags={flags_str or 'none'}"
        )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["file_id", "pattern", "count", "locations", "metadata_flags"],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Scanned {len(files)} file(s); report written to {out_csv}")
    return 1 if any_issues else 0


# ---------------------------------------------------------------------------
# Redaction (`redact`)
# ---------------------------------------------------------------------------


def redact_docx_file(
    in_path: Path,
    out_path: Path,
    *,
    custom_names: list[tuple[str, str]] | None = None,
    drop_images: bool = False,
) -> dict[str, int]:
    """Create a redacted copy of a DOCX file while preserving non-PII formatting."""
    doc = docx.Document(str(in_path))

    # 1. Clear core metadata & company/manager extended properties
    props = doc.core_properties
    props.author = ""
    props.last_modified_by = ""
    props.title = ""
    props.subject = ""
    props.comments = ""
    props.keywords = ""
    props.category = ""
    props.identifier = ""
    props.content_status = ""
    props.version = ""
    _clear_docx_company(doc)

    # 2. Remove comments part & relationship cleanly
    for r_id, rel in list(doc.part.rels.items()):
        if rel.reltype.endswith("/comments"):
            del doc.part.rels[r_id]

    # 3. Collect body + unique header/footer XML trees
    xml_parts: list[object] = [doc.element.body]
    for _, part in _iter_unique_header_footer_parts(doc):
        xml_parts.append(part._element)

    totals: dict[str, int] = defaultdict(int)
    dropped_images = 0

    for root_elem in xml_parts:
        _strip_comment_markers(root_elem)
        _accept_tracked_changes(root_elem)
        if drop_images:
            dropped_images += _drop_images_in_elem(root_elem)
        # Redact every paragraph (body, table cells, nested tables, text boxes)
        for p_elem in root_elem.iter(qn("w:p")):
            p_counts = _redact_paragraph_xml(p_elem, custom_names)
            for k, v in p_counts.items():
                totals[k] += v

    if dropped_images:
        totals["IMAGES_DROPPED"] = dropped_images

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return dict(totals)


def _find_pdf_rects_for_substring(page: pymupdf.Page, substr: str) -> list[pymupdf.Rect]:
    """Locate bounding rectangles on a PDF page for a matched substring."""
    rects = list(page.search_for(substr))
    if rects:
        return rects

    # Fallback 1: collapse internal whitespace/newlines
    collapsed = " ".join(substr.split())
    if collapsed and collapsed != substr:
        rects = list(page.search_for(collapsed))
        if rects:
            return rects

    # Fallback 2: line-by-line search for multi-line wrapped matches (e.g. long addresses)
    sub_rects: list[pymupdf.Rect] = []
    for line_part in (ln.strip() for ln in substr.splitlines() if ln.strip()):
        sub_rects.extend(page.search_for(line_part))
    if sub_rects:
        return sub_rects

    # Fallback 3: contiguous word-sequence matching via page.get_text("words")
    tokens = [normalize_nfc(t).casefold() for t in collapsed.split() if t]
    if not tokens:
        return []
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
    norm_words = [normalize_nfc(w[4]).casefold() for w in words]
    n = len(tokens)
    for i in range(len(norm_words) - n + 1):
        matched = True
        for j in range(n):
            if tokens[j] not in norm_words[i + j]:
                matched = False
                break
        if matched:
            for k in range(i, i + n):
                sub_rects.append(pymupdf.Rect(words[k][:4]))
    return sub_rects


def redact_pdf_file(
    in_path: Path,
    out_path: Path,
    *,
    custom_names: list[tuple[str, str]] | None = None,
    drop_images: bool = False,
) -> tuple[dict[str, int], bool]:
    """True-redact a PDF with PyMuPDF (removing underlying text) and strip metadata.

    Returns `(counts_by_pattern, is_scanned_warning)`.
    """
    totals: dict[str, int] = defaultdict(int)
    is_scanned = False

    with pymupdf.open(str(in_path)) as doc:
        total_chars = sum(
            len("".join((page.get_text("text") or "").split())) for page in doc
        )
        if total_chars < 20:
            is_scanned = True

        for page in doc:
            raw_text = page.get_text("text", sort=True) or ""
            nfc_text = normalize_nfc(raw_text)
            spans = find_pii_spans(
                nfc_text,
                include_labeled=False,
                custom_names=custom_names,
            )

            # Collect unique (substring, token, pattern) sorted longest first
            seen_targets: set[tuple[str, str]] = set()
            targets: list[tuple[str, str, str]] = []
            for sp in spans:
                substr = nfc_text[sp.start : sp.end]
                key = (substr, sp.replacement)
                if key not in seen_targets:
                    seen_targets.add(key)
                    targets.append((substr, sp.replacement, sp.pattern))
            targets.sort(key=lambda item: len(item[0]), reverse=True)

            # Also search custom names directly on the page in case line wraps broke text
            if custom_names:
                for kind, val in custom_names:
                    tok = f"[{kind}]"
                    if (val, tok) not in seen_targets:
                        seen_targets.add((val, tok))
                        targets.append((val, tok, kind))

            added_any = False
            for substr, replacement, pattern in targets:
                rects = _find_pdf_rects_for_substring(page, substr)
                if not rects:
                    continue
                for rect in rects:
                    fit_size = min(8.0, max(5.0, rect.height * 0.65))
                    page.add_redact_annot(
                        rect,
                        text=replacement,
                        fontsize=fit_size,
                        fill=(0.92, 0.92, 0.92),
                        text_color=(0.0, 0.0, 0.0),
                        cross_out=False,
                    )
                    added_any = True
                totals[pattern] += len(rects)

            if added_any:
                page.apply_redactions(
                    images=(
                        pymupdf.PDF_REDACT_IMAGE_REMOVE
                        if drop_images
                        else pymupdf.PDF_REDACT_IMAGE_NONE
                    )
                )

            if drop_images:
                imgs = page.get_images(full=True)
                for img in imgs:
                    page.delete_image(img[0])
                    totals["IMAGES_DROPPED"] += 1

        # Strip all metadata (Info dict + XMP stream + attachments/thumbnails)
        doc.set_metadata({})
        try:
            doc.del_xml_metadata()
        except Exception:
            pass
        doc.scrub(
            attached_files=True,
            clean_pages=True,
            embedded_files=True,
            hidden_text=False,
            javascript=True,
            metadata=True,
            redactions=False,
            remove_links=False,
            reset_fields=False,
            reset_responses=False,
            thumbnails=True,
            xml_metadata=True,
        )
        # Re-clear metadata dict right before saving so no producer/creator persists
        doc.set_metadata({})
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path), garbage=4, clean=True)

    return dict(totals), is_scanned


def redact_txt_file(
    in_path: Path,
    out_path: Path,
    *,
    custom_names: list[tuple[str, str]] | None = None,
) -> dict[str, int]:
    text = normalize_nfc(in_path.read_text(encoding="utf-8-sig", errors="replace"))
    redacted, counts = redact_text(text, custom_names=custom_names)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(redacted, encoding="utf-8", newline="\n")
    return counts


def cmd_redact(args: argparse.Namespace) -> int:
    in_path = Path(args.input)
    out_path = Path(args.output)
    if not in_path.is_file():
        print("ERROR: input file not found", file=sys.stderr)
        return 1
    if in_path.resolve() == out_path.resolve():
        print("ERROR: output path must differ from input path", file=sys.stderr)
        return 1

    custom_names = load_names_file(args.names) if args.names else None
    in_id = file_id_of(in_path)
    ext = in_path.suffix.lower()

    is_scanned = False
    if ext == ".docx":
        counts = redact_docx_file(
            in_path,
            out_path,
            custom_names=custom_names,
            drop_images=bool(args.drop_images),
        )
    elif ext == ".pdf":
        counts, is_scanned = redact_pdf_file(
            in_path,
            out_path,
            custom_names=custom_names,
            drop_images=bool(args.drop_images),
        )
    elif ext == ".txt":
        counts = redact_txt_file(in_path, out_path, custom_names=custom_names)
    else:
        print(f"ERROR: unsupported extension '{ext}' (expected .docx, .pdf, or .txt)", file=sys.stderr)
        return 1

    out_id = file_id_of(out_path)
    summary = ", ".join(f"{k}:{v}" for k, v in sorted(counts.items())) or "none"
    print(f"Redacted in_id={in_id} -> out_id={out_id} replacements={summary}")
    if is_scanned:
        print(
            f"WARNING: in_id={in_id} has no text layer (scanned PDF); manual OCR is required.",
            file=sys.stderr,
        )
    return 0


# ---------------------------------------------------------------------------
# Verification (`verify`)
# ---------------------------------------------------------------------------


def cmd_verify(args: argparse.Namespace) -> int:
    target = Path(args.path)
    files = iter_supported_files(target)
    if not files:
        print("FAIL: no supported files found")
        return 1

    all_passed = True
    for path in files:
        res = scan_file(path)
        passed = res.is_verify_pass(fail_on_images=bool(args.fail_on_images))
        if passed:
            warn_note = f" (WARN: images:{res.image_count})" if res.image_count > 0 else ""
            print(f"{res.file_id} PASS{warn_note}")
        else:
            all_passed = False
            reasons: list[str] = []
            for pat in sorted(res.findings):
                reasons.append(f"{pat}:{len(res.findings[pat])}")
            for flag in res.blocking_metadata_flags():
                reasons.append(f"meta:{flag}")
            if args.fail_on_images and res.image_count > 0:
                reasons.append(f"meta:images:{res.image_count}")
            print(f"{res.file_id} FAIL ({', '.join(reasons)})")

    return 0 if all_passed else 1


# ---------------------------------------------------------------------------
# Deduplication (`dedup`)
# ---------------------------------------------------------------------------


def extract_plain_text(path: Path) -> str:
    """Extract plain text from .txt, .docx, or .pdf strictly in RAM for dedup hashing/shingling."""
    ext = path.suffix.lower()
    if ext == ".txt":
        return path.read_text(encoding="utf-8-sig", errors="replace")
    if ext == ".docx":
        doc = docx.Document(str(path))
        chunks = [
            _paragraph_text_from_xml(p)
            for p in doc.element.body.iter(qn("w:p"))
        ]
        return "\n".join(c for c in chunks if c.strip())
    if ext == ".pdf":
        with pymupdf.open(str(path)) as doc:
            return "\n".join((page.get_text("text") or "") for page in doc)
    return ""


def normalize_for_dedup(text: str) -> str:
    """Normalize text for dedup: NFC, lowercase, strip punctuation, collapse whitespace."""
    nfc = normalize_nfc(text).lower()
    no_punct = re.sub(r"[^\w\s]|_", " ", nfc, flags=re.UNICODE)
    return " ".join(no_punct.split())


def text_shingles(normalized_text: str, k: int = 5) -> set[tuple[str, ...]]:
    """Build set of k-word shingles from normalized text."""
    words = normalized_text.split()
    if not words:
        return set()
    if len(words) < k:
        return {tuple(words)}
    return {tuple(words[i : i + k]) for i in range(len(words) - k + 1)}


def jaccard_similarity(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a and not b:
        return 0.0
    union = len(a | b)
    if union == 0:
        return 0.0
    return len(a & b) / union


@dataclass
class DedupDoc:
    file_id: str
    norm_hash: str
    shingles: set[tuple[str, ...]]
    non_empty: bool


def _load_dedup_docs(folder: Path) -> list[DedupDoc]:
    docs: list[DedupDoc] = []
    for path in iter_supported_files(folder):
        fid = file_id_of(path)
        norm = normalize_for_dedup(extract_plain_text(path))
        norm_hash = hashlib.sha256(norm.encode("utf-8")).hexdigest()
        docs.append(
            DedupDoc(
                file_id=fid,
                norm_hash=norm_hash,
                shingles=text_shingles(norm, k=5),
                non_empty=bool(norm),
            )
        )
    return docs


def find_duplicate_pairs(
    primary_docs: list[DedupDoc],
    against_docs: list[DedupDoc] | None = None,
    threshold: float = 0.8,
) -> list[tuple[str, str, float, bool, str]]:
    """Find near-duplicate pairs (>= threshold) and assign connected-component dup_group IDs.

    Returns list of `(file_id_a, file_id_b, score, exact_match, dup_group)`.
    """
    raw_pairs: list[tuple[str, str, float, bool]] = []

    def _compare(a: DedupDoc, b: DedupDoc) -> None:
        if not a.non_empty or not b.non_empty:
            return
        exact = a.norm_hash == b.norm_hash
        score = 1.0 if exact else jaccard_similarity(a.shingles, b.shingles)
        if score >= threshold:
            raw_pairs.append((a.file_id, b.file_id, score, exact))

    # Internal pairs within primary folder
    for i in range(len(primary_docs)):
        for j in range(i + 1, len(primary_docs)):
            _compare(primary_docs[i], primary_docs[j])

    # Cross-folder pairs against reference folder (if provided)
    if against_docs:
        for a in primary_docs:
            for b in against_docs:
                _compare(a, b)

    if not raw_pairs:
        return []

    # Connected components via Union-Find to assign deterministic dup_group IDs
    parent: dict[str, str] = {}

    def _find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(x: str, y: str) -> None:
        rx, ry = _find(x), _find(y)
        if rx != ry:
            if rx < ry:
                parent[ry] = rx
            else:
                parent[rx] = ry

    for fa, fb, _, _ in raw_pairs:
        _union(fa, fb)

    roots = sorted({_find(fid) for fa, fb, _, _ in raw_pairs for fid in (fa, fb)})
    root_to_group = {root: f"DUP-{idx:03d}" for idx, root in enumerate(roots, start=1)}

    results = [
        (fa, fb, score, exact, root_to_group[_find(fa)])
        for fa, fb, score, exact in raw_pairs
    ]
    results.sort(key=lambda row: (row[4], -row[2], row[0], row[1]))
    return results


def cmd_dedup(args: argparse.Namespace) -> int:
    primary_docs = _load_dedup_docs(Path(args.path))
    against_docs = _load_dedup_docs(Path(args.against)) if args.against else None
    pairs = find_duplicate_pairs(primary_docs, against_docs, threshold=float(args.threshold))

    if not pairs:
        print(f"No duplicate pairs >= {args.threshold:.2f} found.")
        return 0

    print("dup_group,file_id_a,file_id_b,score,exact")
    for fa, fb, score, exact, group in pairs:
        print(f"{group},{fa},{fb},{score:.4f},{str(exact).lower()}")
    return 0


# ---------------------------------------------------------------------------
# Manifest registration (`register`) and validation (`check`)
# ---------------------------------------------------------------------------


def cmd_register(args: argparse.Namespace) -> int:
    csv_path = Path(args.csv)
    orig_path = Path(args.file)
    candidate_id = args.candidate_id.strip()
    unit_id = (args.unit_id or "").strip()
    if not candidate_id:
        print("ERROR: candidate ID must not be blank", file=sys.stderr)
        return 1
    if not orig_path.is_file():
        print("ERROR: original file not found", file=sys.stderr)
        return 1

    sha_orig = sha256_file(orig_path)
    sha_redacted = ""
    if args.redacted:
        red_path = Path(args.redacted)
        if not red_path.is_file():
            print("ERROR: redacted file not found", file=sys.stderr)
            return 1
        sha_redacted = sha256_file(red_path)

    rows: list[dict[str, str]] = []
    if csv_path.is_file():
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or DEFAULT_MANIFEST_COLUMNS)
            if not set(REQUIRED_CHECK_COLUMNS).issubset(fieldnames):
                print("ERROR: expected a dedicated X-10 receipt CSV", file=sys.stderr)
                return 1
            for col in DEFAULT_MANIFEST_COLUMNS:
                if col not in fieldnames:
                    fieldnames.append(col)
            for row in reader:
                rows.append({col: (row.get(col) or "") for col in fieldnames})
    else:
        fieldnames = list(DEFAULT_MANIFEST_COLUMNS)

    source_rows = [row for row in rows if row["candidate_id"].strip() == candidate_id]
    if any(bool(row["unit_id"].strip()) != bool(unit_id) for row in source_rows):
        print("ERROR: source-level and unit-level receipts must not be mixed", file=sys.stderr)
        return 1
    matching_rows = [row for row in source_rows if row["unit_id"].strip() == unit_id]
    if len(matching_rows) > 1:
        print("ERROR: repeated receipt key", file=sys.stderr)
        return 1

    updates: dict[str, str] = {
        "candidate_id": candidate_id,
        "unit_id": unit_id,
        "sha256_original": sha_orig,
    }
    if sha_redacted:
        updates["sha256_redacted"] = sha_redacted

    optional_cli_map = {
        "url": args.url,
        "doc_type": args.doc_type,
        "rights_status": args.rights_status,
        "rights_evidence": args.rights_evidence,
        "contains_pii": args.contains_pii,
        "deid_status": args.deid_status,
        "dup_group": args.dup_group,
        "dedup_status": args.dedup_status,
        "reporter": args.reporter,
        "verifier": args.verifier,
        "date": args.date,
        "note": args.note,
    }
    for col, val in optional_cli_map.items():
        if val is not None:
            updates[col] = val

    existing = matching_rows[0] if matching_rows else None
    if existing is not None:
        original_changed = existing["sha256_original"] != sha_orig
        redacted_changed = bool(sha_redacted and existing["sha256_redacted"] != sha_redacted)
        if original_changed or redacted_changed:
            existing.update(sha256_redacted="", deid_status="NONE", verifier="", dedup_status="NOT_CHECKED", dup_group="")
        for k, v in updates.items():
            if k in fieldnames:
                existing[k] = v
        if not existing.get("date"):
            existing["date"] = date.today().isoformat()
        action = "updated"
    else:
        new_row = {col: "" for col in fieldnames}
        new_row["date"] = date.today().isoformat()
        for k, v in updates.items():
            if k in fieldnames:
                new_row[k] = v
        rows.append(new_row)
        action = "added"

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    red_short = sha_redacted[:8] if sha_redacted else "none"
    unit_label = f" unit_id={unit_id}" if unit_id else ""
    print(
        f"Registered ({action}) candidate_id={candidate_id}{unit_label} "
        f"orig={sha_orig[:8]} redacted={red_short}"
    )
    return 0


@dataclass
class CheckRowResult:
    row_index: int
    candidate_id: str
    status: str  # "READY" | "NOT_READY" | "ERROR"
    reasons: list[str]


def check_manifest_csv(csv_path: Path) -> tuple[list[str], list[CheckRowResult]]:
    """Validate a manifest CSV. Returns `(header_errors, row_results)`."""
    if not csv_path.is_file():
        return (["CSV file not found"], [])

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        missing_cols = [c for c in REQUIRED_CHECK_COLUMNS if c not in fieldnames]
        if missing_cols:
            return ([f"Missing required column(s): {', '.join(missing_cols)}"], [])

        rows = list(reader)
        scopes: dict[str, set[bool]] = defaultdict(set)
        for row in rows:
            candidate_id = (row.get("candidate_id") or "").strip()
            unit_id = (row.get("unit_id") or "").strip()
            scopes[candidate_id].add(bool(unit_id))

        row_results: list[CheckRowResult] = []
        seen_keys: set[tuple[str, str]] = set()
        for idx, row in enumerate(rows, start=2):
            cid = (row.get("candidate_id") or "").strip()
            unit_id = (row.get("unit_id") or "").strip()
            label = f"{cid}/{unit_id}" if cid and unit_id else cid or f"row:{idx}"
            rights = (row.get("rights_status") or "").strip()
            deid = (row.get("deid_status") or "").strip()
            sha_orig = (row.get("sha256_original") or "").strip().lower()
            sha_red = (row.get("sha256_redacted") or "").strip().lower()
            reporter = (row.get("reporter") or "").strip()
            verifier = (row.get("verifier") or "").strip()

            errors: list[str] = []
            not_ready_reasons: list[str] = []

            if not cid:
                errors.append("missing_candidate_id")
            elif (cid, unit_id) in seen_keys:
                errors.append("duplicate_receipt_key" if unit_id else "duplicate_candidate_id")
            seen_keys.add((cid, unit_id))
            if cid and len(scopes[cid]) > 1:
                errors.append("ambiguous_unit_scope")

            if rights not in ALLOWED_RIGHTS_STATUS:
                errors.append(f"invalid_rights_status:{rights or 'EMPTY'}")
            elif rights not in READY_RIGHTS_STATUS:
                not_ready_reasons.append(f"rights_status={rights}")
            elif rights in {"GRANTED_WRITTEN", "PUBLISHED_FOR_REUSE"} and not (row.get("rights_evidence") or "").strip():
                not_ready_reasons.append("missing_rights_evidence")

            if deid not in ALLOWED_DEID_STATUS:
                errors.append(f"invalid_deid_status:{deid or 'EMPTY'}")
            elif deid != "VERIFIED_BY_SECOND_REVIEWER":
                not_ready_reasons.append(f"deid_status={deid}")

            source_url = (row.get("url") or "").strip()
            if not source_url:
                not_ready_reasons.append("missing_source_url")
            elif not _SOURCE_URL_RE.fullmatch(source_url):
                not_ready_reasons.append("invalid_source_url")

            if not sha_orig:
                not_ready_reasons.append("missing_sha256_original")
            elif not _SHA256_HEX_RE.fullmatch(sha_orig):
                errors.append("invalid_sha256_original")

            dedup_status = (row.get("dedup_status") or "").strip() or "NOT_CHECKED"
            if dedup_status not in DEDUP_STATUSES:
                errors.append("invalid_dedup_status")
            elif dedup_status != "CLEAR":
                not_ready_reasons.append(f"dedup_status={dedup_status}")
            elif (row.get("dup_group") or "").strip():
                errors.append("clear_with_dup_group")

            if sha_red:
                if not _SHA256_HEX_RE.match(sha_red):
                    errors.append("invalid_sha256_redacted")
            else:
                not_ready_reasons.append("missing_sha256_redacted")

            # Separation of duties: reporter (redactor) and verifier must be distinct people
            if reporter and verifier and reporter.casefold() == verifier.casefold():
                errors.append("reporter_equals_verifier")
            if deid == "VERIFIED_BY_SECOND_REVIEWER":
                if not reporter:
                    errors.append("missing_reporter")
                if not verifier:
                    errors.append("missing_verifier")

            if errors:
                row_results.append(CheckRowResult(idx, label, "ERROR", errors))
            elif not_ready_reasons:
                row_results.append(CheckRowResult(idx, label, "NOT_READY", not_ready_reasons))
            else:
                row_results.append(CheckRowResult(idx, label, "READY", []))

    return ([], row_results)


def cmd_check(args: argparse.Namespace) -> int:
    header_errors, row_results = check_manifest_csv(Path(args.csv))
    if header_errors:
        for err in header_errors:
            print(f"ERROR: {err}")
        return 1

    if args.require_all_ready and not row_results:
        print("ERROR: no receipt rows to hand off", file=sys.stderr)
        return 1

    ready_n = 0
    not_ready_n = 0
    error_n = 0

    for rr in row_results:
        if rr.status == "READY":
            ready_n += 1
            print(f"{rr.candidate_id} READY")
        elif rr.status == "NOT_READY":
            not_ready_n += 1
            print(f"{rr.candidate_id} NOT_READY ({', '.join(rr.reasons)})")
        else:
            error_n += 1
            print(f"{rr.candidate_id} ERROR ({', '.join(rr.reasons)})")

    print(f"Summary: total={len(row_results)} ready={ready_n} not_ready={not_ready_n} errors={error_n}")
    if error_n > 0:
        return 1
    if args.require_all_ready and not_ready_n > 0:
        return 1
    return 0


# ---------------------------------------------------------------------------
# Argument parser & entry point
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="x10.py",
        description="X-10 local toolkit for PII scan, redaction, verification, dedup, and manifest checks.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. scan
    p_scan = sub.add_parser("scan", help="Scan .txt/.docx/.pdf files for PII and metadata.")
    p_scan.add_argument("path", help="Directory or file to scan.")
    p_scan.add_argument(
        "--out",
        default="scan_report.csv",
        help="Output CSV path (default: scan_report.csv).",
    )
    p_scan.set_defaults(func=cmd_scan)

    # 2. redact
    p_red = sub.add_parser("redact", help="Redact PII and metadata from a DOCX or PDF file.")
    p_red.add_argument("input", help="Input .docx/.pdf/.txt path.")
    p_red.add_argument("output", help="Output redacted file path.")
    p_red.add_argument(
        "--names",
        default=None,
        help="Optional UTF-8 file listing custom entities as 'TYPE|value' (PERSON_NAME, ORG_NAME, ADDRESS).",
    )
    p_red.add_argument(
        "--drop-images",
        action="store_true",
        help="Remove embedded images from DOCX/PDF during redaction.",
    )
    p_red.set_defaults(func=cmd_redact)

    # 3. verify
    p_ver = sub.add_parser("verify", help="Verify redacted files and print PASS/FAIL per file_id.")
    p_ver.add_argument("path", help="Directory or file to verify.")
    p_ver.add_argument(
        "--fail-on-images",
        action="store_true",
        help="Also fail verification if embedded images remain.",
    )
    p_ver.set_defaults(func=cmd_verify)

    # 4. dedup
    p_ded = sub.add_parser("dedup", help="Detect exact and near-duplicate contracts (5-word Jaccard).")
    p_ded.add_argument("path", help="Directory of contracts to check.")
    p_ded.add_argument(
        "--against",
        default=None,
        help="Optional reference directory to compare against.",
    )
    p_ded.add_argument(
        "--threshold",
        type=float,
        default=0.8,
        help="Jaccard similarity threshold (default: 0.8).",
    )
    p_ded.set_defaults(func=cmd_dedup)

    # 5. register
    p_reg = sub.add_parser("register", help="Compute SHA-256 hashes and upsert a manifest CSV row.")
    p_reg.add_argument("csv", help="Manifest CSV path.")
    p_reg.add_argument("file", help="Original contract file path (for SHA-256 only).")
    p_reg.add_argument("--candidate-id", required=True, help="Candidate ID (e.g. SRC-001).")
    p_reg.add_argument("--unit-id", help="Unit ID from the review queue for a unit-level receipt.")
    p_reg.add_argument("--redacted", default=None, help="Redacted contract file path (for SHA-256 only).")
    p_reg.add_argument("--url", default=None, help="Source URL.")
    p_reg.add_argument("--doc-type", default=None, help="Document type.")
    p_reg.add_argument("--rights-status", default=None, help="Rights status enum.")
    p_reg.add_argument("--rights-evidence", default=None, help="Short rights evidence note.")
    p_reg.add_argument("--contains-pii", default=None, help="Whether original contained PII (yes/no).")
    p_reg.add_argument("--deid-status", default=None, help="De-identification status enum.")
    p_reg.add_argument("--dup-group", default=None, help="Duplicate group ID (e.g. DUP-001).")
    p_reg.add_argument("--dedup-status", choices=DEDUP_STATUSES, help="Confirmed local dedup result.")
    p_reg.add_argument("--reporter", default=None, help="Person who redacted/submitted.")
    p_reg.add_argument("--verifier", default=None, help="Second reviewer who verified.")
    p_reg.add_argument("--date", default=None, help="Date YYYY-MM-DD (default: today).")
    p_reg.add_argument("--note", default=None, help="Short note (no contract content).")
    p_reg.set_defaults(func=cmd_register)

    # 6. check
    p_chk = sub.add_parser("check", help="Validate manifest CSV schema, enums, readiness, and reviewer separation.")
    p_chk.add_argument("csv", help="Manifest CSV path.")
    p_chk.add_argument(
        "--require-all-ready",
        action="store_true",
        help="Exit non-zero if any valid row is still NOT_READY.",
    )
    p_chk.set_defaults(func=cmd_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
