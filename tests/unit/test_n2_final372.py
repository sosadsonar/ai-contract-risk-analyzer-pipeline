from pathlib import Path

import pytest
from app.core.config import Settings, validate_for_env
from app.domain.errors import LegalCorpusConflict
from app.main import load_legal

ROOT = Path(__file__).resolve().parents[2]


def profile(**changes):
    return Settings(_env_file=ROOT / "evaluation/n2_372.env.example", **changes)


def test_profile():
    cfg = profile()
    validate_for_env(cfg)
    assert cfg.N2_FINAL_372 and cfg.DEV_LOCAL_PROTECTED
    assert cfg.GEMINI_MODEL_ID == "qwen3.5:4b"
    assert cfg.LEGAL_CORPUS_DIR == "data/legal_corpus_n2_372_draft"


@pytest.mark.parametrize("change", [
    {"DATA_GRAPH_ENABLED": False}, {"DEV_LOCAL_PROTECTED": False},
    {"GRAPH_MIN_BASELINE_BACKUPS": 0}, {"DEV_LLM_PROVIDER": "fake", "DEV_QWEN_LOW_MEMORY": False, "DEV_LOCAL_PROTECTED": False},
])
def test_no_silent_fallback(change):
    with pytest.raises(ValueError, match="N2"):
        validate_for_env(profile(**change))


def test_reject_other_valid_corpus():
    with pytest.raises(LegalCorpusConflict, match="372"):
        load_legal(profile(LEGAL_CORPUS_DIR="data/legal_corpus"))


def test_cli_and_backend_refuse_changed_manifest_with_same_counts(tmp_path):
    from shutil import copytree

    from scripts.c_build import n2_inputs

    subdir = Path("data/legal_corpus_n2_372_draft")
    folder = copytree(ROOT / subdir, tmp_path / subdir)
    manifest = folder / "manifest.yaml"
    manifest.write_bytes(manifest.read_bytes().replace(b"2027-02-28", b"2027-03-31"))
    with pytest.raises(LegalCorpusConflict, match="372"):
        n2_inputs(tmp_path)
    with pytest.raises(LegalCorpusConflict, match="372"):
        load_legal(profile(LEGAL_CORPUS_DIR=str(folder)))


def test_builder_respects_process_model_path_before_env_file(tmp_path, monkeypatch):
    from scripts.c_build import n2_inputs

    monkeypatch.setenv("EMBEDDING_MODEL_DIR", str(tmp_path))
    _, cache, model = n2_inputs(ROOT)
    assert model == tmp_path
    assert cache == ROOT / "runtime/legal_embeddings_372.sqlite3"


def test_n2_repeated_letter_lists_and_retry_pin():
    import asyncio
    from datetime import date
    from io import BytesIO

    from app.pipeline import PipelineDeps, Stage, analyze, resume_state
    from docx import Document

    doc = Document()
    doc.add_paragraph("HỢP ĐỒNG LAO ĐỘNG")
    doc.add_paragraph("Người sử dụng lao động và người lao động thống nhất mức lương như sau.")
    doc.add_paragraph("Điều 3. Công việc")
    lines = [f"{x}) Kiểm kê thiết bị theo phiếu bàn giao số {i}." for i, x in enumerate("abcab", 1)]
    for line in lines:
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    cfg = profile()
    deps = PipelineDeps(cfg, None, None)
    art = asyncio.run(analyze(buf.getvalue(), "test.docx", "EMPLOYEE", session_id="test",
                              analysis_date=date(2026, 12, 21), deps=deps, stop_after=Stage.CLAUSE_GRAPH))
    assert art.segmentation.segmentation_version == "rules_v1.12_dev"
    assert [c.original_text for c in art.segmentation.clauses[-5:]] == lines
    saved = resume_state(art, deps)
    assert saved.matches(deps)
    assert not saved.matches(PipelineDeps(profile(N2_FINAL_372=False), None, None))
