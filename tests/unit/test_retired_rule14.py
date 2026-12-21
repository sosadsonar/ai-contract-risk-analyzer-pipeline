from dataclasses import replace
from datetime import date

import pytest
from app.domain.errors import LegalCorpusConflict
from app.legal.corpus_loader import LegalCorpus, LegalProvision

TEXT = ("4. Bên thuê lại lao động không được chuyển người lao động thuê lại cho người sử dụng lao động khác; "
        "không được sử dụng người lao động thuê lại được cung cấp bởi doanh nghiệp không có Giấy phép hoạt động cho thuê lại lao động.")


def snapshot(until):
    c = LegalCorpus("unit", "unit", "Asia/Ho_Chi_Minh", "DRAFT", (), (), {})
    p = LegalProvision(
        document_name="Bộ luật Lao động số 45/2019/QH14", version="45/2019/QH14",
        citation_id="BLLD2019:art53:cl4", document_id="BLLD2019", article="53", clause="4",
                point=None, content=TEXT,
                parent_path=("BLLD2019", "art53", "cl4"), effective_from=date(2021, 1, 1), effective_to=until)
    return replace(c, provisions=(p,), analysis_until=None, analysis_from=None, research_only=False)


def test_stale_licensing_text_cannot_be_served_after_resolution():
    old = snapshot(date(2027, 2, 28))
    old.require_runtime(date(2026, 6, 30))
    with pytest.raises(LegalCorpusConflict):
        old.require_runtime(date(2026, 7, 1))
    with pytest.raises(LegalCorpusConflict):
        old.require_runtime(date(2026, 12, 21))


def test_expired_text_remains_available_for_historical_audit():
    fixed = snapshot(date(2026, 6, 30))
    fixed.require_runtime(date(2026, 12, 21))
    assert fixed.provisions[0].content == TEXT
