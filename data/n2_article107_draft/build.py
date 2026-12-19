"""Build a review-only corpus in a new directory without editing V2."""
import hashlib
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "legal_corpus_v2_draft"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(dest: Path) -> None:
    manifest = yaml.safe_load((HERE / "manifest.yaml").read_bytes())
    source = json.loads((HERE / "source107.json").read_bytes())
    rows = (HERE / "article107.jsonl").read_bytes().replace(b"\r\n", b"\n")
    items = [json.loads(line) for line in rows.splitlines()]
    if manifest["release_status"] != "DRAFT" or source["status"] != "PENDING":
        raise ValueError("Only pending draft inputs are supported")
    if len(items) != 13 or [x["citation_id"] for x in items] != source["ids"]:
        raise ValueError("Unexpected Article 107 IDs")
    files = {name: (BASE / name).read_bytes().replace(b"\r\n", b"\n")
             for name in ("provisions.jsonl", "edges.jsonl", "label_map.yaml")}
    files["provisions.jsonl"] = files["provisions.jsonl"].rstrip(b"\n") + b"\n" + rows
    mapping = "".join("  " + x["citation_id"] + ": 1.0\n" for x in items
                      if x["point"] or x["clause"] in ("1", "4", "5"))
    key = b"WORKING_TIME:\n"
    files["label_map.yaml"] = files["label_map.yaml"].replace(key, key + mapping.encode(), 1)
    if {name: digest(data) for name, data in files.items()} != manifest["checksums"]:
        raise ValueError("V2 or delta changed. Reconcile before rebuilding")
    dest.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (dest / name).write_bytes(data)
    for name in ("source107.json", "manifest.yaml"):
        (dest / name).write_bytes((HERE / name).read_bytes().replace(b"\r\n", b"\n"))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
