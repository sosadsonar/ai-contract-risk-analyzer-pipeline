import hashlib
import json

import pytest

from evaluation.nhom6 import benchmark_data23_gemini as benchmark
from evaluation.nhom6.benchmark_data23_gemini import valid

MODEL = "test-model"


def sample():
    stages = ["CLAUSE_CLASSIFICATION", "RISK_ANALYSIS"]
    return dict(starts=stages, ends=stages.copy(), errors=[None, None], http=[(200, MODEL)] * 2)


def test_complete_session():
    assert valid(sample(), MODEL)


def test_shared_classification_cache(tmp_path):
    cfg = benchmark.main.Settings(GEMINI_MODEL_ID=MODEL)
    items = [benchmark.clauses.ClauseMasked("cl_0001", "masked input")]
    cache = benchmark.ClauseCache(tmp_path)
    assert cache.load(items, cfg) is None
    labels = [dict(clause_id="cl_0001", clause_labels=["OTHER"])]
    assert cache.save(items, cfg, labels)
    other_run = benchmark.ClauseCache(tmp_path, readonly=True)
    assert other_run.load(items, cfg).to_dict()["items"] == labels
    path = next(cache.folder.glob("*.json"))
    assert json.loads(path.read_bytes()) == labels
    with pytest.raises(FileNotFoundError):
        other_run.load(items, cfg.model_copy(update={"GEMINI_MODEL_ID": "different"}))
    assert cache.load([benchmark.clauses.ClauseMasked("cl_0001", "changed")], cfg) is None
    path.write_text("[]")
    with pytest.raises(ValueError):
        cache.load(items, cfg)


def test_cached_session_still_requires_live_risk():
    audit = dict(starts=["RISK_ANALYSIS"], ends=["RISK_ANALYSIS"], errors=[None], http=[(200, MODEL)], clause_cache="a" * 64)
    assert valid(audit, MODEL)
    assert not valid(dict(audit, errors=["schema_invalid"]), MODEL)
    assert not valid(dict(audit, http=[(429, None)]), MODEL)


@pytest.mark.parametrize(
    "change",
    [
        dict(ends=["CLAUSE_CLASSIFICATION"]),
        dict(errors=["schema_invalid", None]),
        dict(errors=[None]),
        dict(http=[(200, None), (200, MODEL)]),
        dict(http=[(200, MODEL), (200, "other")]),
        dict(http=[(429, None), (200, MODEL)]),
        dict(starts=["RISK_ANALYSIS"] * 2, ends=["RISK_ANALYSIS"] * 2),
        dict(
            starts=["CLAUSE_CLASSIFICATION"] * 2 + ["RISK_ANALYSIS"],
            ends=["CLAUSE_CLASSIFICATION"] * 2 + ["RISK_ANALYSIS"],
            errors=["http:503", None, None],
            http=[(503, None), (200, MODEL), (200, MODEL)],
        ),
    ],
)
def test_invalid_session(change):
    assert not valid(dict(sample(), **change), MODEL)


def test_resume_checks_model_and_content(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "gettempdir", lambda: str(tmp_path))
    output = tmp_path / "run"
    config = dict(GEMINI_MODEL_ID=MODEL)
    folder, done = benchmark.checkpoint(output, config)
    assert not done
    result = folder / "X01_EMPLOYEE.json"
    result.write_bytes(b"{}")
    record = dict(sample(), key="X01_EMPLOYEE", status="COMPLETED", error=None, sha256=hashlib.sha256(b"{}").hexdigest())
    (output / "calls.jsonl").write_text(json.dumps(record))
    assert benchmark.checkpoint(output, config)[1] == {"X01_EMPLOYEE"}
    with pytest.raises(ValueError):
        benchmark.checkpoint(output, dict(GEMINI_MODEL_ID="other"))
    result.write_bytes(b"changed")
    with pytest.raises(ValueError):
        benchmark.checkpoint(output, config)
