"""Local, four-receipt comparator. Never contact providers. No raw clauses in output."""

import json
import sys
from pathlib import Path

from app.legal.corpus_loader import load_corpus
from compare import digest, evaluate, read_targets, require


def batch(spec, folder, runs):
    config = json.loads((runs / "protocol.json").read_bytes())
    pins = config["version_pins"]
    require(config["mode"] in {"SYNTHETIC", "REPLAY", "LIVE_DEV", "LIVE_DEMO"}, "mode")
    require(digest((folder / "manifest.yaml").read_bytes()) == config["manifest_sha256"], "wrong manifest")
    corpus = load_corpus(folder, allow_draft=config["mode"] != "LIVE_DEMO")
    targets = read_targets(spec / "kiem-tra/doi-chieu-24.csv")
    ids = set()
    result = {}
    for case, role in sorted({(c, r) for c, r, _ in targets}):
        key = f"{case}_{role}"
        receipt = json.loads((runs / key / "receipt.json").read_bytes())
        require(receipt["role"] == role and receipt["case"] == case and receipt["mode"] == config["mode"], "swapped run")
        require(receipt["analysis_date"] == config["analysis_date"], "wrong day")
        require(receipt["session_id"] not in ids, "reused session")
        ids.add(receipt["session_id"])
        data = (runs / key / "result.json").read_bytes()
        require(digest(data) == receipt["result_sha256"], "result mismatch")
        raw = (spec / "moc-quay" / f"HDLD-{case}-2026.docx").read_bytes()
        result[key] = evaluate(json.loads(data), receipt, raw, targets, corpus, pins)
    return dict(declared_mode=config["mode"], semantic_review_required=True, results=result)


if __name__ == "__main__":
    print(json.dumps(batch(*map(Path, sys.argv[1:])), indent=2))
