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


def test_draft_cutoff_preserves_history_and_excludes_old_text(tmp_path):
    import hashlib
    import json
    from dataclasses import asdict

    import yaml
    from app.legal.corpus_loader import load_corpus
    from app.risk.citation_validator import effective_provisions

    item = snapshot(date(2027, 2, 28)).provisions[0]
    files = {"provisions.jsonl": json.dumps(asdict(item), default=str), "edges.jsonl": "", "label_map.yaml": "OTHER: {}"}
    for name, content in files.items():
        (tmp_path / name).write_bytes(content.encode())
    manifest = dict(corpus_version="dev", graph_version="dev", timezone="Asia/Ho_Chi_Minh", release_status="DRAFT",
                    apply_text_cutoffs=True, checksums={k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()})
    (tmp_path / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    corpus = load_corpus(tmp_path, allow_draft=True)
    assert item.citation_id in effective_provisions(corpus, date(2026, 6, 30))
    for day in (date(2026, 7, 1), date(2027, 2, 28), date(2027, 3, 1)):
        corpus.require_runtime(day)
        assert item.citation_id not in effective_provisions(corpus, day)
