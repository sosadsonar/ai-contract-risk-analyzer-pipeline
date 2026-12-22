"""Resolve local paths before importing the offline retrieval runners."""

import os
import sys
from pathlib import Path

try:
    from dotenv import dotenv_values
except ModuleNotFoundError:  # pragma: no cover - stdlib fallback under isolated `-E` Python
    dotenv_values = None

ROOT = Path(__file__).resolve().parents[1]


def _parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        if k:
            out[k] = v
    return out


def setting(root, key):
    # Don't export unrelated .env settings (API keys, LLM provider, etc.) to a benchmark.
    if dotenv_values is not None:
        return dotenv_values(root / ".env", encoding="utf-8-sig", interpolate=False).get(key)
    return _parse_env_file(root / ".env").get(key)


def bootstrap():
    # Python has already processed the shell's PYTHONPATH by the time a runner starts.
    extra = setting(ROOT, "PYTHONPATH") or "backend"
    paths = [ROOT, *(ROOT / Path(part).expanduser() for part in extra.split(os.pathsep) if part)]
    for path in reversed(paths):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
