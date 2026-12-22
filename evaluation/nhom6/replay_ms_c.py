"""CLI for MS-C. Load archived preprocessing in this process only. Never export its inputs."""

import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import app

REVISION = "db548869f34b4df7674fcfcd92e3163f20aaeffc"


def main(path):
    # b.prepare checks A07 against its signed-off input digest. Today's segmenter
    # has different boundaries. Only the archived clause and privacy packages are needed.
    archive = subprocess.check_output(["git", "archive", "--format=zip", REVISION, "backend/app/clause", "backend/app/privacy"])
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(io.BytesIO(archive)) as source:
        source.extractall(tmp)
        app.__path__.insert(0, str(Path(tmp) / "backend/app"))
        try:
            from scripts import b_dev

            prepared = b_dev.prepare()
        finally:
            app.__path__.pop(0)
            for name in list(sys.modules):
                if name.startswith(("app.clause", "app.privacy")):
                    del sys.modules[name]
    from evaluation.nhom6.n3_retrieval import run

    print(json.dumps(run(path, prepared)))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
