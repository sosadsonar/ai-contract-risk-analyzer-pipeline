"""FR-25: disclaimer/data notice backend (final_result, export) trùng chữ với frontend (Upload/Result)."""

import re
from pathlib import Path

from app.result.notices import DATA_NOTICE, DISCLAIMER

TS = (Path(__file__).resolve().parents[2] / "frontend/src/lib/notices.ts").read_text(encoding="utf-8")


def _ts_const(name: str) -> str:
    block = re.search(rf"export const {name} =(.*?);", TS, re.S).group(1)
    return "".join(re.findall(r'"([^"]*)"', block))


def test_notices_match_frontend():
    assert _ts_const("DISCLAIMER") == DISCLAIMER
    assert _ts_const("DATA_NOTICE") == DATA_NOTICE
    assert "an toàn" not in DISCLAIMER + DATA_NOTICE


def test_dev_session_and_export_use_full_notices():
    import io

    from app.core.enums import Role
    from app.result.export_docx import export_docx
    from app.result.report_model import build_report_model
    from app.session.mock import sample_result
    from app.session.store import InMemorySessionStore
    from docx import Document

    result = sample_result(InMemorySessionStore().create(Role.EMPLOYER))
    assert (result["disclaimer"], result["data_notice"]) == (DISCLAIMER, DATA_NOTICE)
    doc = Document(io.BytesIO(export_docx(build_report_model(result))))
    paragraphs = [p.text for p in doc.paragraphs]
    assert paragraphs.count(DISCLAIMER) == paragraphs.count(DATA_NOTICE) == 1
    assert "không kiểm tra rủi ro do điều khoản bị thiếu" in DISCLAIMER


def test_processing_notice_describes_configured_mode_and_retention():
    from app.result import notices

    for mode, destination in (("gemini", "Gemini"), ("local", "Ollama"), ("fake", "giả lập"), ("sample", "mẫu")):
        text = notices.processing_notice(mode, 37)
        assert destination in text and "37 phút không hoạt động" in text
        if mode != "sample":
            assert "đã che" in text
