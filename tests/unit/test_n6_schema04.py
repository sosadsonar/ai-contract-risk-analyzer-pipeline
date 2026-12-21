"""The RAM extraction artifact must carry page count for all shipped PDF formats."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator


def test_pdf_v2_requires_page_count_even_for_one_page():
    path = Path(__file__).resolve().parents[2] / "ai_pipeline/schemas/extraction_v1.json"
    validator = Draft202012Validator(json.loads(path.read_text(encoding="utf8")))
    artifact = dict(
        schema_version="extraction_v1", filename="one.pdf", role="EMPLOYEE", canonical_text="abc", char_count=3, extraction_version="extract_pdf_v2"
    )
    assert not validator.is_valid(artifact)
    assert validator.is_valid(dict(artifact, page_count=1))
    assert not validator.is_valid(dict(artifact, extraction_version="extract_pdf_v1"))
    assert validator.is_valid(dict(artifact, extraction_version="extract_docx_v2", filename="a.docx"))
