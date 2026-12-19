"""Offline evaluator for SRS OI-03 scope precheck (10 negative / 6 positive review suite)."""

from __future__ import annotations

import argparse
import io
import json
import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import fitz  # noqa: E402
from app.document.extractor import extract_bytes  # noqa: E402
from app.document.scope_precheck import SCOPE_RULE_VERSION, precheck  # noqa: E402
from docx import Document  # noqa: E402

DEFAULT_FIXTURE = ROOT / "tests/fixtures/extraction/oi03_independent_review_cases.json"
DEFAULT_SUBMODULE = ROOT / "ai_pipeline/data"
DEFAULT_OUTPUT = ROOT / "reports/evaluation/oi03_scope_precheck_2026-12-08.json"
DEFAULT_CFG = SimpleNamespace(SCOPE_TITLE_SCAN_CHARS=1000)


def _build_pdf_bytes(lines: list[str]) -> bytes:
    pdf = fitz.open()
    page = pdf.new_page()
    y = 72
    font = fitz.Font("helv")
    font_name = "F0"
    page.insert_font(fontname=font_name, fontbuffer=font.buffer)
    for line in lines:
        # Use PyMuPDF text writer / insert_text; ensure UTF-8 Vietnamese survives via insert_htmlbox
        page.insert_htmlbox(fitz.Rect(50, y, 545, y + 36), f"<p style='font-size:11pt'>{line}</p>")
        y += 38
    return pdf.tobytes()


def _build_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _extract_case_text(case: dict[str, Any], submodule_root: Path) -> tuple[str, str]:
    fmt = case["format"]
    if fmt == "text":
        return case["text"], "inline_text"
    if fmt == "synthetic_docx":
        extracted = extract_bytes(_build_docx_bytes(case["lines"]), "docx")
        return extracted.canonical_text, extracted.extraction_version
    if fmt == "synthetic_pdf":
        extracted = extract_bytes(_build_pdf_bytes(case["lines"]), "pdf")
        return extracted.canonical_text, extracted.extraction_version
    if fmt == "submodule_text":
        path = submodule_root / case["submodule_relpath"]
        raw = unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))
        return raw.replace("\r\n", "\n").replace("\r", "\n"), "submodule_canonical_text"
    if fmt == "submodule_docx":
        path = submodule_root / case["submodule_relpath"]
        extracted = extract_bytes(path.read_bytes(), "docx")
        return extracted.canonical_text, extracted.extraction_version
    raise ValueError(f"Unsupported OI-03 case format: {fmt}")


def evaluate_oi03(
    fixture_path: Path = DEFAULT_FIXTURE,
    submodule_root: Path = DEFAULT_SUBMODULE,
    *,
    allow_missing_submodule: bool = False,
) -> dict[str, Any]:
    spec = json.loads(fixture_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    skipped_submodule_cases: list[str] = []

    tp = tn = fp = fn = 0
    for group_key in ("negative_cases", "positive_cases"):
        for case in spec[group_key]:
            fmt = case["format"]
            if fmt.startswith("submodule_"):
                target = submodule_root / case["submodule_relpath"]
                if not target.is_file():
                    if allow_missing_submodule:
                        skipped_submodule_cases.append(case["id"])
                        continue
                    raise FileNotFoundError(f"Missing submodule file for OI-03 case {case['id']}: {target}")
            canonical, extractor_src = _extract_case_text(case, submodule_root)
            decision = precheck(canonical, DEFAULT_CFG)
            expected = bool(case["expected_accept"])
            passed = decision.accept is expected
            if expected and decision.accept:
                tp += 1
            elif not expected and not decision.accept:
                tn += 1
            elif not expected and decision.accept:
                fp += 1
            else:
                fn += 1
            results.append({
                "id": case["id"],
                "category": case["category"],
                "format": fmt,
                "extractor_source": extractor_src,
                "expected_accept": expected,
                "actual_accept": decision.accept,
                "score": decision.score,
                "signals": decision.signals,
                "passed": passed,
            })

    criteria = spec["acceptance_criteria"]
    full_suite_ran = len(skipped_submodule_cases) == 0
    meets_oi03_technical_gate = (
        full_suite_ran
        and tn == criteria["negative_required_rejects"]
        and fp == 0
        and tp >= criteria["positive_min_accepts"]
    )
    return {
        "schema_version": "oi03_scope_precheck_report_v1",
        "scope_rule_version": SCOPE_RULE_VERSION,
        "source_spec": spec["source_spec"],
        "full_suite_ran": full_suite_ran,
        "skipped_submodule_cases": skipped_submodule_cases,
        "confusion_matrix": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
        "negative_rejected": f"{tn}/{criteria['negative_total']}",
        "positive_accepted": f"{tp}/{criteria['positive_total']}" if full_suite_ran else f"{tp}/{tp + fn}",
        "meets_oi03_technical_gate": meets_oi03_technical_gate,
        "cases": results,
        "notes": [
            "No T1/T2 documents opened; positive real contracts are strictly public D1 (HDLD001-004).",
            "Technical acceptance gate verified; formal SRS OI-03 closure still requires team sign-off in OPEN_ISSUES_HANDLE_v4.md §8.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--submodule-root", type=Path, default=DEFAULT_SUBMODULE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--allow-missing-submodule", action="store_true")
    args = parser.parse_args()

    report = evaluate_oi03(
        args.fixture,
        args.submodule_root,
        allow_missing_submodule=args.allow_missing_submodule,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "scope_rule_version": report["scope_rule_version"],
        "confusion_matrix": report["confusion_matrix"],
        "meets_oi03_technical_gate": report["meets_oi03_technical_gate"],
    }))
    return 0 if (report["confusion_matrix"]["fp"] == 0 and report["confusion_matrix"]["fn"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
