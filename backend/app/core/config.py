"""Runtime configuration for the N4 development API and future pipeline."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_ENV: Literal["dev", "demo", "eval"] = "dev"
    UPLOAD_REPLAY_ENABLED: bool = False
    PDF_EXPORT_ENABLED: bool = False
    GEMINI_API_KEY: str | None = Field(default=None, repr=False)
    OPENROUTER_API_KEY: str | None = Field(default=None, repr=False)
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    GEMINI_MODEL_ID: str | None = None
    # fake: provider tất định offline (smoke/CI/ghép frontend), chỉ dev; không dùng để đo chất lượng.
    DEV_LLM_PROVIDER: Literal["gemini", "local", "fake"] = "gemini"
    OLLAMA_BASE_URL: str | None = Field(default=None, repr=False)
    DEV_QWEN_LOW_MEMORY: bool = False
    DEV_QWEN_COMPACT: bool = False
    DEV_QWEN_BATCH: int = Field(default=128, ge=128, le=512, multiple_of=128)
    N2_FINAL_372: bool = False
    DEV_LOCAL_PROTECTED: bool = False
    LLM_TIMEOUT_SECONDS: int = Field(default=30, gt=0)
    LLM_AUTO_RETRY: int = Field(default=1, ge=0, le=1)
    CLAUSE_BATCH_SIZE: int = Field(default=20, gt=0)
    RISK_BATCH_SIZE: int = Field(default=6, gt=0)
    LLM_PARALLELISM: int = Field(default=2, gt=0)
    MAX_PDF_PAGES: int = Field(default=30, gt=0)
    MAX_UPLOAD_MB: int = Field(default=10, gt=0)
    MAX_DOCX_CHARS: int = Field(default=100000, gt=0)
    MAX_CLAUSES: int = Field(default=150, gt=0)
    SESSION_TTL_MINUTES: int = Field(default=60, gt=0)
    EXPIRED_TOMBSTONE_HOURS: int = Field(default=24, gt=0)
    DAILY_LLM_CALL_QUOTA: int | None = Field(default=None, gt=0)
    SESSION_CALL_RESERVE: int | None = Field(default=None, gt=0)
    RATE_LIMIT_UPLOADS: int = Field(default=5, gt=0)
    OPS_DB_PATH: str = "./runtime/ops_metadata.sqlite3"
    RATE_LIMIT_HMAC_SALT: str | None = None
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=600, gt=0)
    DATA_GRAPH_ENABLED: bool = True
    DEV_EVIDENCE_FOLLOWUP: bool = False
    CLAUSE_GRAPH_ENABLED: bool = True
    RETRIEVAL_SEED_K: int = Field(default=3, gt=0)
    RETRIEVAL_FINAL_K: int = Field(default=8, gt=0)
    GRAPH_MAX_NEIGHBORS_PER_SEED: int = Field(default=4, gt=0)
    GRAPH_MAX_CHILDREN_PER_SEED: int = Field(default=2, gt=0)
    # Review-only experiments; OI-09 one-hop runtime default remains unchanged.
    GRAPH_STEM_UNFOLD_ENABLED: bool = False
    GRAPH_UNFOLD_GUIDED_CLAUSES: bool = False
    GRAPH_MIN_BASELINE_BACKUPS: int = Field(default=0, ge=0)
    GRAPH_MAX_STEM_CHILDREN_PER_STEM: int | None = Field(default=None, gt=0)
    GRAPH_MAX_STEM_CHILDREN_PER_QUERY: int | None = Field(default=None, gt=0)
    CLAUSE_GRAPH_MAX_RELATED: int = Field(default=3, gt=0)
    CLAUSE_GRAPH_MAX_CONTEXT_CHARS: int = Field(default=6000, gt=0)
    SCOPE_TITLE_SCAN_CHARS: int = Field(default=1000, gt=0)
    TEMPERATURE: float = Field(default=0.0, ge=0)
    # OI-05 §2.4: giá model có nguồn (URL + ngày hiệu lực trong LLM_PRICE_SOURCE). Không có default:
    # giá chưa kiểm chứng thì để trống, cost ghi 0.0 = chưa biết.
    LLM_PRICE_INPUT_USD_PER_MTOK: float | None = Field(default=None, ge=0)
    LLM_PRICE_OUTPUT_USD_PER_MTOK: float | None = Field(default=None, ge=0)
    LLM_PRICE_SOURCE: str | None = None
    WEB_CONCURRENCY: int = Field(default=1, ge=1)
    LEGAL_CORPUS_DIR: str | None = None  # Explicit overrides win over provider defaults.
    EMBEDDING_DEVICE: Literal["auto", "cpu", "cuda"] = "auto"
    EMBEDDING_BATCH_SIZE: int = Field(default=4, ge=1, le=150)
    EMBEDDING_CACHE_PATH: str = "runtime/legal_embeddings_v3.sqlite3"
    EMBEDDING_MODEL_DIR: str | None = None
    # EV-07: SHA 40 ký tự; trống ⇒ `resolve_app_commit` đọc `git rev-parse HEAD` (không có .git ⇒ "dev-unpinned").
    APP_COMMIT: str | None = None


def load_settings() -> Settings:
    """Load current environment; never cache credentials at import time."""
    return Settings()


def validate_for_env(s: Settings) -> None:
    """Reject invalid deployment configuration before serving requests."""
    if s.DEV_EVIDENCE_FOLLOWUP and not (
        s.APP_ENV == "dev" and s.DEV_LLM_PROVIDER == "gemini"
        and ((s.GEMINI_API_KEY or "").strip() or (s.OPENROUTER_API_KEY or "").strip())
        and (s.GEMINI_MODEL_ID or "").strip()
    ):
        raise ValueError("Evidence followup requires a configured Gemini provider in dev")
    if s.N2_FINAL_372 and not (
        s.APP_ENV == "dev" and s.DEV_LLM_PROVIDER == "local" and s.DEV_LOCAL_PROTECTED
        and s.DEV_QWEN_LOW_MEMORY and s.DATA_GRAPH_ENABLED and s.CLAUSE_GRAPH_ENABLED
        and s.GRAPH_MIN_BASELINE_BACKUPS == 2 and s.LEGAL_CORPUS_DIR
    ):
        raise ValueError("N2 372 requires protected local Qwen, both graphs and two baseline backups")
    if s.DEV_QWEN_COMPACT and not s.DEV_QWEN_LOW_MEMORY:
        raise ValueError("The compact clause prompt requires the local Qwen profile")
    if s.APP_ENV == "dev" and s.DEV_LLM_PROVIDER == "local" and not (s.GEMINI_MODEL_ID or "").strip():
        raise ValueError("Local inference requires GEMINI_MODEL_ID")
    if s.DEV_QWEN_LOW_MEMORY or s.DEV_LOCAL_PROTECTED:
        if s.APP_ENV != "dev" or s.DEV_LLM_PROVIDER != "local":
            raise ValueError("Local inference options require the local dev provider")
    if s.DEV_QWEN_LOW_MEMORY and (
        s.GEMINI_MODEL_ID != "qwen3.5:4b" or s.RISK_BATCH_SIZE != 1 or s.LLM_PARALLELISM != 1
    ):
        raise ValueError("The low-memory profile requires qwen3.5:4b, one clause per Risk request and concurrency 1")
    if s.APP_ENV != "dev":
        if s.DEV_LLM_PROVIDER in ("local", "fake"):
            raise ValueError("Local/fake provider is only available in dev")
        if s.WEB_CONCURRENCY != 1:
            raise ValueError("Demo/eval require exactly one worker")
        if not all((s.GEMINI_API_KEY, s.GEMINI_MODEL_ID,
                    s.DAILY_LLM_CALL_QUOTA, s.SESSION_CALL_RESERVE,
                    s.RATE_LIMIT_HMAC_SALT)):
            raise ValueError("Demo/eval require Gemini key, model, daily quota, reserve and rate salt")
        if s.APP_ENV == "demo" and not s.CLAUSE_GRAPH_ENABLED:
            raise ValueError("Demo requires CLAUSE_GRAPH_ENABLED=true")
