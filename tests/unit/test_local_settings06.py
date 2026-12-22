"""Local-only configuration must agree with the startup file."""

import pytest
from app.ai.factory import make_provider
from app.core.config import Settings, validate_for_env


@pytest.mark.parametrize("url", ["http://127.0.0.1:11789", "http://[::1]:7001/"])
def test_local_dotenv_endpoint(tmp_path, monkeypatch, url):
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    path = tmp_path / "runtime.env"
    path.write_text("OLLAMA_BASE_URL=" + url, encoding="utf8")
    cfg = Settings(_env_file=path, APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="test-ollama")
    assert make_provider(cfg).base_url == url.rstrip("/")


def test_empty_endpoint_selects_local_default(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "")
    cfg = Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="test-ollama")
    assert make_provider(cfg).base_url == "http://localhost:11434"


def test_remote_endpoint_in_dotenv_cannot_be_ignored(tmp_path, monkeypatch):
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    path = tmp_path / "runtime.env"
    path.write_text("OLLAMA_BASE_URL=http://example.invalid", encoding="utf8")
    cfg = Settings(_env_file=path, APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID="test-ollama")
    with pytest.raises(ValueError, match="loopback"):
        make_provider(cfg)


@pytest.mark.parametrize("name", [None, "", " "])
def test_missing_model_blocks_upload_before_work(name):
    cfg = Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID=name)
    with pytest.raises(ValueError, match="GEMINI_MODEL_ID"):
        validate_for_env(cfg)
