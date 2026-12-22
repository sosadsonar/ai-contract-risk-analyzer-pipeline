import hashlib
import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml
from app import main
from app.core.config import Settings
from app.domain.errors import LegalCorpusConflict
from app.legal.corpus_loader import load_corpus
from app.pipeline import PipelineDeps, analyze


def write_snapshot(root, **kwargs):
    hashes = {}
    for src in (Path(__file__).parents[1] / "fixtures/legal_corpus/valid").iterdir():
        shutil.copyfile(src, root / src.name)
        hashes[src.name] = hashlib.sha256(src.read_bytes()).hexdigest()
    manifest = dict(corpus_version="fixture_v1", graph_version="fixture_graph_v1", timezone="Asia/Ho_Chi_Minh",
                    release_status="DRAFT", checksums=hashes, **kwargs)
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", DEV_LOCAL_PROTECTED=True,
                    GEMINI_MODEL_ID="test", LEGAL_CORPUS_DIR=str(root), DATA_GRAPH_ENABLED=False)


@pytest.mark.parametrize("meta", [{"analysis_until": None}, {"analysis_until": "2027-02-29"},
                                  {"runtime_policy": "research only"}, {"analysis_until": "2027-W01-1"}])
def test_malformed_window_cannot_silently_become_unbounded(tmp_path, meta):
    cfg = write_snapshot(tmp_path, **meta)
    with pytest.raises(LegalCorpusConflict):
        main.load_legal(cfg)


@pytest.mark.parametrize("meta", [{"runtime_policy": "research_only"}, {"analysis_until": "2001-01-01"}])
def test_study_and_archives_are_readable_offline_only(tmp_path, meta):
    cfg = write_snapshot(tmp_path, **meta)
    assert load_corpus(tmp_path, allow_draft=True).provisions
    with pytest.raises(LegalCorpusConflict):
        main.load_legal(cfg)


@pytest.mark.asyncio
async def test_long_running_process_checks_new_session_before_extraction(tmp_path):
    cfg = write_snapshot(tmp_path, analysis_until="2027-02-28")
    snapshot = load_corpus(tmp_path, allow_draft=True)
    deps = PipelineDeps(cfg, None, None, corpus=snapshot)
    stages = []
    with pytest.raises(LegalCorpusConflict):
        await analyze(b"", "empty", "EMPLOYEE", session_id="s", analysis_date=date(2027, 3, 1), deps=deps, on_stage=stages.append)
    assert not stages
    snapshot.require_runtime(date(2027, 2, 28))


def test_explicit_protected_profile_must_not_serve_without_law(tmp_path):
    cfg = write_snapshot(tmp_path)
    (tmp_path / "edges.jsonl").write_text("bad", encoding="utf-8")
    with pytest.raises(LegalCorpusConflict):
        main.load_legal(cfg)


def test_explicit_protected_profile_rejects_wrong_index(tmp_path):
    cfg = write_snapshot(tmp_path)
    with pytest.raises(LegalCorpusConflict):
        main.load_legal(cfg.model_copy(update={"EMBEDDING_CACHE_PATH":str(tmp_path / "missing.sqlite3")}))


def test_future_window_and_reversed_dates(tmp_path):
    write_snapshot(tmp_path, analysis_from="2027-03-01")
    snapshot = load_corpus(tmp_path, allow_draft=True)
    with pytest.raises(LegalCorpusConflict):
        snapshot.require_runtime(date(2027, 2, 28))
    snapshot.require_runtime(date(2027, 3, 1))
    write_snapshot(tmp_path, analysis_from="2027-03-01", analysis_until="2027-02-28")
    with pytest.raises(LegalCorpusConflict):
        load_corpus(tmp_path, allow_draft=True)
