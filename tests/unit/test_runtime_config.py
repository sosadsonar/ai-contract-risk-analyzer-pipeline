"""Deployment guards keep sample routes out of demo/eval."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from app.core.config import Settings, load_settings, validate_for_env


# sẽ cho vào conftest nếu cần
@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch):
    monkeypatch.setitem(Settings.model_config, "env_file", None)  # không đọc .env
    for name in Settings.model_fields:                            # xóa biến môi trường của máy
        monkeypatch.delenv(name, raising=False)

def test_dev_optional_quota_and_env_reload(monkeypatch):
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.delenv("DAILY_LLM_CALL_QUOTA", raising=False)
    assert load_settings().DAILY_LLM_CALL_QUOTA is None
    monkeypatch.setenv("DAILY_LLM_CALL_QUOTA", "37")
    assert load_settings().DAILY_LLM_CALL_QUOTA == 37


@pytest.mark.parametrize("override", [
    {}, {"GEMINI_API_KEY": "key", "GEMINI_MODEL_ID": "model"},
    {"WEB_CONCURRENCY": 2}, {"DEV_LLM_PROVIDER": "local"},
    {"CLAUSE_GRAPH_ENABLED": False},
])
def test_demo_rejects_missing_or_unsafe_configuration(override):
    complete = dict(APP_ENV="demo", GEMINI_API_KEY="key", GEMINI_MODEL_ID="model",
                    DAILY_LLM_CALL_QUOTA=30, SESSION_CALL_RESERVE=4, RATE_LIMIT_HMAC_SALT="test-salt")
    if not override or "GEMINI_API_KEY" in override:
        complete.pop("DAILY_LLM_CALL_QUOTA")
        complete.pop("SESSION_CALL_RESERVE")
    complete.update(override)
    with pytest.raises(ValueError):
        validate_for_env(Settings(**complete))


def _demo_import(tmp_path, provider, check=""):
    # The parent fixture cannot disable dotenv in a new interpreter.
    # Import the real app from the repo, but resolve .env in an empty directory.
    root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env.update(APP_ENV="demo", GEMINI_API_KEY="test", GEMINI_MODEL_ID="test",
               DAILY_LLM_CALL_QUOTA="30", SESSION_CALL_RESERVE="4",
               RATE_LIMIT_HMAC_SALT="test-salt", DEV_LLM_PROVIDER=provider)
    code = (f"import sys; sys.path[:0] = {list(map(str, (root / 'backend', root)))!r}; "
            "from app.main import app, pipeline_enabled, settings; " + check)
    return subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, text=True, capture_output=True)


def test_demo_never_uses_mock_runner_with_valid_config(tmp_path):
    """X-19: demo/eval luôn chạy pipeline thật; fixture mẫu chỉ còn ở dev không có provider."""
    result = _demo_import(tmp_path, "gemini", "assert pipeline_enabled(settings)")
    assert result.returncode == 0, result.stderr


def test_demo_rejects_fake_provider(tmp_path):
    result = _demo_import(tmp_path, "fake")
    assert result.returncode != 0 and "only available in dev" in result.stderr
