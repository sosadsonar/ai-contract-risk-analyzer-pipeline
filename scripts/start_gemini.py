"""Start the main API with Gemini and V3 for a manual test. Never edit .env."""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Gemini model ID (without models/)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not args.model.startswith("gemini-") or "/" in args.model:
        parser.error("Expected a Gemini model ID")

    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.update(DEV_LLM_PROVIDER="gemini", GEMINI_MODEL_ID=args.model, LEGAL_CORPUS_DIR="data/legal_corpus_v3_draft")
    import uvicorn
    from app.legal.corpus_loader import load_corpus
    from app.main import app, settings

    if not settings.GEMINI_API_KEY:
        parser.error("GEMINI_API_KEY is missing")
    # Dev normally permits a missing corpus. This explicit V3 test must not
    # start a paid session without any retrieval candidates.
    load_corpus(ROOT / settings.LEGAL_CORPUS_DIR, allow_draft=settings.APP_ENV == "dev")
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
