"""Fail-fast deployment guards for demo/eval: per-variable checks, worker count, and corpus gate."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from app.core.config import Settings, validate_for_env
from app.domain.errors import LegalCorpusConflict
from app.main import load_legal

FIXTURE_CORPUS = Path(__file__).resolve().parents[1] / "fixtures/legal_corpus/valid"


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)


def _valid_demo_config(**overrides) -> dict:
    base = {
        "APP_ENV": "demo",
        "DEV_LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "paid-key",
        "GEMINI_MODEL_ID": "gemini-2.5-flash",
        "DAILY_LLM_CALL_QUOTA": 300,
        "SESSION_CALL_RESERVE": 40,
        "RATE_LIMIT_HMAC_SALT": "stable-demo-salt",
        "WEB_CONCURRENCY": 1,
        "CLAUSE_GRAPH_ENABLED": True,
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize("env_name", ["demo", "eval"])
@pytest.mark.parametrize(
    "missing_field",
    [
        "GEMINI_API_KEY",
        "GEMINI_MODEL_ID",
        "DAILY_LLM_CALL_QUOTA",
        "SESSION_CALL_RESERVE",
        "RATE_LIMIT_HMAC_SALT",
    ],
)
def test_demo_and_eval_reject_each_missing_required_variable_individually(env_name, missing_field):
    config = _valid_demo_config(APP_ENV=env_name)
    config.pop(missing_field)
    with pytest.raises(ValueError, match="require Gemini key, model, daily quota, reserve and rate salt"):
        validate_for_env(Settings(**config))


@pytest.mark.parametrize("env_name", ["demo", "eval"])
@pytest.mark.parametrize(
    ("override", "expected_msg"),
    [
        ({"WEB_CONCURRENCY": 2}, "exactly one worker"),
        ({"DEV_LLM_PROVIDER": "fake"}, "only available in dev"),
        ({"DEV_LLM_PROVIDER": "local"}, "only available in dev"),
    ],
)
def test_demo_and_eval_reject_multi_worker_and_dev_providers(env_name, override, expected_msg):
    config = _valid_demo_config(APP_ENV=env_name, **override)
    with pytest.raises(ValueError, match=expected_msg):
        validate_for_env(Settings(**config))


@pytest.mark.parametrize(
    "missing_var",
    ["GEMINI_MODEL_ID", "DAILY_LLM_CALL_QUOTA", "SESSION_CALL_RESERVE", "WEB_CONCURRENCY_2"],
)
def test_app_main_startup_fails_fast_in_demo_process(missing_var):
    env = {
        k: v for k, v in os.environ.items() if k not in Settings.model_fields
    }
    env.update(
        APP_ENV="demo",
        DEV_LLM_PROVIDER="gemini",
        GEMINI_API_KEY="paid-key",
        GEMINI_MODEL_ID="gemini-2.5-flash",
        DAILY_LLM_CALL_QUOTA="300",
        SESSION_CALL_RESERVE="40",
        RATE_LIMIT_HMAC_SALT="stable-demo-salt",
        WEB_CONCURRENCY="1",
    )
    if missing_var == "WEB_CONCURRENCY_2":
        env["WEB_CONCURRENCY"] = "2"
    else:
        env.pop(missing_var)

    # Disable .env file loading inside subprocess so local machine .env cannot mask missing vars.
    code = (
        "import sys; sys.path.insert(0, 'backend'); "
        "from app.core.config import Settings; Settings.model_config['env_file'] = None; "
        "import app.main"
    )
    result = subprocess.run([sys.executable, "-c", code], env=env, text=True, capture_output=True)
    assert result.returncode != 0


def test_demo_fails_fast_when_legal_corpus_is_draft(tmp_path):
    draft_dir = tmp_path / "draft_corpus"
    shutil.copytree(FIXTURE_CORPUS, draft_dir)
    manifest = {
        "corpus_version": "draft_v0",
        "graph_version": "draft_graph_v0",
        "timezone": "Asia/Ho_Chi_Minh",
        "release_status": "DRAFT",
        "checksums": {},
    }
    (draft_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")

    cfg = Settings(**_valid_demo_config(LEGAL_CORPUS_DIR=str(draft_dir)))
    with pytest.raises(LegalCorpusConflict):
        load_legal(cfg)


@pytest.mark.parametrize("env_name", ["demo", "eval"])
def test_demo_and_eval_default_to_approved_runtime_corpus(env_name):
    cfg = Settings(**_valid_demo_config(APP_ENV=env_name))
    corpus, retriever, graph = load_legal(cfg)
    assert corpus is not None and corpus.release_status == "APPROVED"
    assert retriever is not None and graph is not None
