"""Build the authorized Dev-only view of a pinned v2 source; never overwrite a corpus."""
import argparse
import hashlib
import json
from pathlib import Path

import yaml


def build(source: Path, target: Path):
    manifest_body = (source / "manifest.yaml").read_bytes().replace(b"\r\n", b"\n")
    reviewed_sources = {
        "eadec3cd856c03324445a9107aa8cc40e32f6ad66879d8b759f8cd49b06f06e4",  # Dec 8 draft
        "e35e0ec67834d6eb37c2ff49051c7870038fc67b9bbaea45507f2f9927dd221f",  # #46 owner approval
    }
    if hashlib.sha256(manifest_body).hexdigest() not in reviewed_sources:
        raise ValueError("source manifest pin mismatch")
    manifest = yaml.safe_load(manifest_body)
    payload = {}
    for name, expected in manifest["checksums"].items():
        body = (source / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError(f"reference checksum mismatch: {name}")
        payload[name] = body
    rows = [json.loads(line) for line in payload["provisions.jsonl"].splitlines() if line.strip()]
    excluded = {p["citation_id"] for p in rows if p["document_id"] == "ND293_2025"}
    if len(rows) != 192 or excluded != {"ND293_2025:art3:cl1"}:
        raise ValueError("reference is not the reviewed Dev192 pin")
    kept = [p for p in rows if p["citation_id"] not in excluded]
    edges = [json.loads(line) for line in payload["edges.jsonl"].splitlines() if line.strip()]
    kept_edges = [e for e in edges if e["from_citation_id"] not in excluded and e["to_citation_id"] not in excluded]
    mapping = yaml.safe_load(payload["label_map.yaml"])
    mapping = {label: {cid: weight for cid, weight in values.items() if cid not in excluded}
               for label, values in mapping.items()}
    def jsonl(records):
        return ("\n".join(json.dumps(row, ensure_ascii=False) for row in records) + "\n").encode("utf8")
    output = {"provisions.jsonl": jsonl(kept), "edges.jsonl": jsonl(kept_edges),
              "label_map.yaml": yaml.safe_dump(mapping, allow_unicode=True, sort_keys=False).encode("utf8")}
    result_manifest = dict(manifest, corpus_version="legal_corpus_2026-12-08_n2_dev191_no_nd293",
                           graph_version="data_graph_2026-12-08_n2_dev191_no_nd293", release_status="DRAFT",
                           checksums={name: hashlib.sha256(body).hexdigest() for name, body in output.items()})
    output["manifest.yaml"] = yaml.safe_dump(result_manifest, allow_unicode=True, sort_keys=False).encode("utf8")
    receipt = {"source_manifest_sha256_lf": hashlib.sha256(manifest_body).hexdigest(),
               "excluded_ids": sorted(excluded), "nodes": len(kept), "edges": len(kept_edges),
               "release_status": "DRAFT", "runtime_default_changed": False,
               "model_calls": 0, "C5": "INCOMPLETE", "C6": "OPEN", "HOLD_RUNTIME": 16}
    # All inputs are validated before the exclusive destination is created.
    target.mkdir(parents=True, exist_ok=False)
    for name, body in output.items():
        (target / name).write_bytes(body)
    (target / "BUILD_RECEIPT.json").write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf8"))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.target), indent=2))
