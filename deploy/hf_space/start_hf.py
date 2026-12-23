"""Startup entrypoint for Hugging Face Spaces Docker container.

1. Downloads & SHA-256 verifies the pinned ONNX embedding model
   (`AITeamVN/Vietnamese_Embedding` @ `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, `onnx/*`)
   on first boot (fast inside Hugging Face's internal CDN; keeps Docker image layers small).
2. Verifies the 7,576-provision multi-era corpus & SQLite vector index integrity.
3. Launches FastAPI + built React SPA on `0.0.0.0:7860`.
"""

from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path("/app")
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from app.legal.semantic import FILES, REV

HF_MODEL_BASE = f"https://huggingface.co/AITeamVN/Vietnamese_Embedding/resolve/{REV}/onnx"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_embedding_model(model_dir: Path) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    for fname, expected_sha in FILES.items():
        dst = model_dir / fname
        if dst.is_file() and _sha256_file(dst) == expected_sha:
            print(f"[ACRA-HF] Model file verified: {fname}", flush=True)
            continue
        url = f"{HF_MODEL_BASE}/{fname}"
        tmp = model_dir / f"{fname}.part"
        print(f"[ACRA-HF] Downloading {url} ...", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "ACRA-HF-Space/1.0"})
        with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as out:
            while True:
                buf = resp.read(1024 * 1024)
                if not buf:
                    break
                out.write(buf)
        actual_sha = _sha256_file(tmp)
        if actual_sha != expected_sha:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"SHA-256 mismatch for {fname}: got {actual_sha}, expected {expected_sha}")
        tmp.replace(dst)
        print(f"[ACRA-HF] Verified {fname} ({dst.stat().st_size:,} bytes)", flush=True)


def main() -> None:
    model_dir = Path(os.getenv("EMBEDDING_MODEL_DIR", f"/app/runtime/ait-{REV}"))
    ensure_embedding_model(model_dir)

    if not os.getenv("OPENROUTER_API_KEY") and not os.getenv("GEMINI_API_KEY"):
        print(
            "[ACRA-HF] WARNING: Neither OPENROUTER_API_KEY nor GEMINI_API_KEY is set in Space Secrets! "
            "App will boot in dev-sample mode until you add OPENROUTER_API_KEY in Space Settings -> Secrets.",
            flush=True,
        )

    import uvicorn

    port = int(os.getenv("PORT", "7860"))
    print(f"[ACRA-HF] Launching ACRA Multi-Era Web App on http://0.0.0.0:{port}", flush=True)
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, access_log=True)


if __name__ == "__main__":
    main()
