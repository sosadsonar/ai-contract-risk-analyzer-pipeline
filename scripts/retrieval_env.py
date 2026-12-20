"""Resolve local paths before importing the offline retrieval runners."""

import os
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def setting(root, key):
    # Don't export unrelated .env settings (API keys, LLM provider, etc.) to a benchmark.
    return dotenv_values(root / ".env", encoding="utf-8-sig", interpolate=False).get(key)


def bootstrap():
    # Python has already processed the shell's PYTHONPATH by the time a runner starts.
    extra = setting(ROOT, "PYTHONPATH") or "backend"
    paths = [ROOT, *(ROOT / Path(part).expanduser() for part in extra.split(os.pathsep) if part)]
    for path in reversed(paths):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
