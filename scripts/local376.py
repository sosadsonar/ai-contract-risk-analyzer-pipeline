"""Run the opt-in Gemini D/376 Dev profile with separately supplied assets."""
import getpass
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def configure():
    from app.legal.corpus_loader import load_corpus
    from app.legal.semantic import REV, Index

    assets = ROOT / "runtime/gemini376"
    folder = Path(os.getenv("N6_CORPUS_DIR", assets)).resolve()
    cache = Path(os.getenv("N6_EMBEDDINGS", assets / "legal.sqlite3")).resolve()
    encoder = Path(os.getenv("EMBEDDING_MODEL_DIR", ROOT / "runtime" / f"ait-{REV}")).resolve()
    ref = ROOT / "evaluation/nhom6/gemini376"
    if not (folder / "manifest.yaml").is_file():
        raise SystemExit("Supply the private 376/380 corpus as described in evaluation/nhom6/gemini376")
    if os.getenv("N6_ALLOW_CUSTOM_CORPUS", "").strip().lower() not in {"1", "true", "yes"}:
        for filename in ("manifest.yaml", "label_map.yaml"):
            if (folder / filename).read_bytes() != (ref / filename).read_bytes():
                raise SystemExit(f"Profile mismatch: {filename} (set N6_ALLOW_CUSTOM_CORPUS=1 for candidate380)")
    corpus = load_corpus(folder, allow_draft=True)
    corpus.require_runtime(date.today())
    Index(cache, corpus)
    use_openrouter = bool(os.getenv("OPENROUTER_API_KEY"))
    model_id = os.getenv("GEMINI_MODEL_ID") or ("google/gemini-3.5-flash-lite" if use_openrouter else "gemini-3.5-flash-lite")
    os.environ.update(
        APP_ENV="dev", DEV_LLM_PROVIDER="gemini", DEV_EVIDENCE_FOLLOWUP="true",
        GEMINI_MODEL_ID=model_id, DEV_LOCAL_PROTECTED="false", N2_FINAL_372="false",
        DEV_QWEN_COMPACT="false", DEV_QWEN_LOW_MEMORY="false",
        LEGAL_CORPUS_DIR=str(folder), EMBEDDING_CACHE_PATH=str(cache), EMBEDDING_DEVICE="cpu",
        EMBEDDING_MODEL_DIR=str(encoder), DATA_GRAPH_ENABLED="true", CLAUSE_GRAPH_ENABLED="true",
        GRAPH_MIN_BASELINE_BACKUPS="2",
        CLAUSE_BATCH_SIZE=os.getenv("CLAUSE_BATCH_SIZE", "25" if use_openrouter else "50"),
        RISK_BATCH_SIZE=os.getenv("RISK_BATCH_SIZE", "10" if use_openrouter else "15"),
        LLM_TIMEOUT_SECONDS="90", LLM_AUTO_RETRY="1",
        LLM_PARALLELISM=os.getenv("LLM_PARALLELISM", "2" if use_openrouter else "1"),
        TEMPERATURE="0",
        OPS_DB_PATH=":memory:", UPLOAD_REPLAY_ENABLED="true",
        PDF_EXPORT_ENABLED=os.getenv("PDF_EXPORT_ENABLED", "true"),
        RATE_LIMIT_UPLOADS=os.getenv("RATE_LIMIT_UPLOADS", "120"),
        HF_HUB_OFFLINE="1",
    )


if __name__ == "__main__":
    os.chdir(ROOT)
    configure()
    if not os.getenv("GEMINI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"):
        if not sys.stdin.isatty():
            raise SystemExit("Set GEMINI_API_KEY or OPENROUTER_API_KEY in the backend process")
        os.environ["GEMINI_API_KEY"] = getpass.getpass("GEMINI_API_KEY (hidden): ").strip()
    if not os.getenv("GEMINI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"):
        raise SystemExit("Missing Gemini or OpenRouter API key")
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8138, access_log=False)
