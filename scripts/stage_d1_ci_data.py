"""Stage the verified D1 fixture without checking out the rest of the Data repo."""

import argparse
import csv
import hashlib
import io
import json
import shutil
import subprocess
from collections import Counter
from itertools import islice
from pathlib import Path

D1_PIN = "d9b393efa7b51eef55326bf808cea352891348c5"
D1_IDS = tuple(f"HDLD{i:03}" for i in range(1, 5))
D1_ROWS = 183
RELEASE_MANIFEST = "data/releases/v06-rc1/manifest.json"
SOURCE_FILES = (
    *(f"data/processed/raw_text/{doc_id}.txt" for doc_id in D1_IDS),
    "data/raw/contracts/HDLD004.docx",
)
SUPPORT_FILES = ("docs/clause_taxonomy_v03.md", "scripts/build_context_offsets.py")
TABLES = ("data/processed/clauses_v04.csv", "data/processed/clauses_v06.csv")


def copy_prefix(source, output, *, check_offsets):
    reader = csv.DictReader(source)
    rows = list(islice(reader, D1_ROWS))
    if len(rows) != D1_ROWS or {row.get("contract_id") for row in rows} != set(D1_IDS):
        raise ValueError("D1 CSV prefix changed")
    if check_offsets and Counter(row.get("offset_quality") for row in rows) != {"EXACT": 174, "CONTEXT": 9}:
        raise ValueError("D1 offset-quality inventory changed")
    writer = csv.DictWriter(output, fieldnames=reader.fieldnames)
    writer.writeheader()
    writer.writerows(rows)


def stage(source, target):
    head = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if head != D1_PIN:
        raise ValueError("No D1 fixture profile for this Data pin")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("The CI fixture directory must be empty")
    manifest = json.loads((source / RELEASE_MANIFEST).read_text(encoding="utf-8-sig"))
    if manifest["release_id"] != "v06-rc1":
        raise ValueError("Unexpected Data release")
    digests = {path: manifest["files"][path] for path in SOURCE_FILES}
    for name in SOURCE_FILES:
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != digests[name]:
            raise ValueError(f"D1 fixture hash changed: {name}")

    for name in (*SOURCE_FILES, *SUPPORT_FILES):
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, path)
    for name in TABLES:
        # Read only the recorded prefix. Keep the mixed release tables out of the test fixture.
        command = ["git", "-C", str(source), "show", f"{head}:{name}"]
        path = target / name
        with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
            with io.TextIOWrapper(process.stdout, encoding="utf-8-sig", newline="") as stream:
                with path.open("w", encoding="utf-8", newline="") as output:
                    copy_prefix(stream, output, check_offsets=name.endswith("v06.csv"))
    manifest_path = target / RELEASE_MANIFEST
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({"release_id": "v06-rc1", "files": digests}, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    inputs = parser.parse_args()
    stage(inputs.source, inputs.target)


if __name__ == "__main__":
    main()
