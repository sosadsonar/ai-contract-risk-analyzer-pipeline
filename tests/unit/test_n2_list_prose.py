import pytest
from app.clause.segmenter import segment


@pytest.mark.parametrize("first,second", [("a)", "b)"), ("–", "–")])
def test_preserve_list_context_and_offsets(first, second):
    intro = f"Điều 3. Nghĩa vụ\n{first} Chuẩn bị hồ sơ.\n{second} Kiểm tra chứng từ."
    one = "Người lao động nhận bản sao của biên bản bàn giao vào ngày bắt đầu công việc."
    two = "Công ty có trách nhiệm trả lại hồ sơ cho người lao động khi kết thúc hợp đồng."

    def parse(text, enabled=True):
        return segment(text, text, [], enable_blank_line_paragraphs=True, enable_article_body=True,
                       enable_list_prose=enabled)

    text = "\n".join([intro, one, two])
    old = parse(text, False)
    new = parse(text)
    assert new.segmentation_version == "rules_v1.10_dev"
    assert len(new.clauses) == len(old.clauses) + 2
    assert [r.original_text for r in new.clauses[-2:]] == [one, two]
    assert all(text[r.start_char:r.end_char] == r.original_text for r in new.clauses)
    assert all(r.structure.parent_clause_id == new.clauses[-3].clause_id for r in new.clauses[-2:])
    for sep in ["\n", "\n\n"]:
        short = intro + sep + one
        assert parse(short).clauses == parse(short, False).clauses
    for text in [intro[:-1] + ":\n" + one + "\n" + two,
                 intro + "\nTrừ khi " + one + "\n" + two, intro + "\n\n" + one + "\n" + two]:
        assert parse(text).clauses == parse(text, False).clauses


def test_disabled_list_prose_keeps_actual_version():
    for flags in [{}, {"enable_blank_line_paragraphs": True, "enable_list_resets": True}]:
        text = "Điều 1. Điều khoản"
        assert segment(text, text, [], enable_list_prose=True, **flags) == segment(text, text, [], **flags)


def test_list_context_from_docx():
    import asyncio
    from datetime import date
    from io import BytesIO
    from pathlib import Path

    from app.clause.context_resolver import build_masked_clause_map, resolve_risk_context
    from app.core.config import Settings
    from app.pipeline import PipelineDeps, Stage, analyze
    from docx import Document

    doc = Document()
    lines = ["HỢP ĐỒNG LAO ĐỘNG", "Điều 3. Trách nhiệm của người sử dụng lao động",
             "a) Kiểm kê thiết bị.", "b) Lập biên bản bàn giao.",
             "Bảo đảm việc cấp tài khoản cho nhân viên trong thời hạn đã được thống nhất.",
             "Bàn giao toàn bộ thiết bị và công cụ vào ngày đầu tiên thực hiện công việc."]
    for line in lines:
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    cfg = Settings(_env_file=Path(__file__).resolve().parents[2] / "evaluation/n2_372.env.example")
    art = asyncio.run(analyze(buf.getvalue(), "check.docx", "EMPLOYEE", session_id="dev",
                             analysis_date=date(2026, 12, 21), deps=PipelineDeps(cfg, None, None),
                             stop_after=Stage.CLAUSE_GRAPH))
    clauses = art.segmentation.clauses
    assert [c.original_text for c in clauses[-2:]] == lines[-2:]
    masked = build_masked_clause_map(art.segmentation, art.masking.masked_text)
    target = clauses[-1].clause_id
    ctx, trace = resolve_risk_context(target, art.clause_graph, masked, {}, list_scope=True)
    assert lines[1] in [c.masked_text for c in ctx]
    assert lines[3] in [c.masked_text for c in ctx]
    assert trace.context_chars == sum(len(c.masked_text) for c in ctx)
    limited, _ = resolve_risk_context(target, art.clause_graph, masked, {}, list_scope=True, max_related=1)
    assert len(limited) == 1
