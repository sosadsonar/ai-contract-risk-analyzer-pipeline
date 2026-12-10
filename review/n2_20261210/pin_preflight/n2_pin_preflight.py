"""Read-only dual-pin preflight; compare metadata, never install a release or approve a gate."""
import argparse
import copy
import hashlib
import json
import subprocess
from pathlib import Path


def compare_pins(ev07, facts):
    findings = []

    def mismatch(code, actual, expected):
        if actual != expected:
            findings.append({"code": code, "saved_EV07": actual, "current_N2": expected})

    versions = ev07.get("runtime_versions", {})
    mismatch("CLAUSE_PROMPT_MISMATCH", versions.get("clause_prompt_pin"), facts["clause_prompt"])
    mismatch("RISK_PROMPT_MISMATCH", versions.get("risk_prompt_pin"), facts["risk_prompt"])
    mismatch("DATA_GITLINK_MISMATCH", ev07.get("data_submodule_commit"), facts["data_submodule_commit"])
    corpora = ev07.get("corpora", {})
    for key, code in [("runtime_v1_approved", "RUNTIME_V1_MISMATCH"), ("candidate_v2_draft", "REFERENCE_DRAFT_MISMATCH")]:
        mismatch(code, corpora.get(key), facts["corpora"][key])
    code = "AUTHORIZED_DEV_VIEW_MISMATCH" if "n2_authorized_dev" in corpora else "AUTHORIZED_DEV_VIEW_MISSING"
    mismatch(code, corpora.get("n2_authorized_dev"), facts["corpora"]["n2_authorized_dev"])
    mismatch("SCHEMA_HASHES_MISMATCH", ev07.get("schemas_sha256"), facts["schemas_sha256"])
    return findings


def proposed_overlay(ev07, facts):
    # A sidecar proposal only: preserve the default/runtime and reference corpus
    # declarations; any disagreement there remains a blocking finding.
    proposal = copy.deepcopy(ev07)
    proposal.setdefault("runtime_versions", {}).update(clause_prompt_pin=facts["clause_prompt"],
                                                      risk_prompt_pin=facts["risk_prompt"])
    proposal["data_submodule_commit"] = facts["data_submodule_commit"]
    proposal.setdefault("corpora", {})["n2_authorized_dev"] = copy.deepcopy(facts["corpora"]["n2_authorized_dev"])
    return {"status": "PROPOSAL_NOT_INSTALLED_OR_APPROVED", "proposed_ev07": proposal,
            "C5": "INCOMPLETE_FIRST_ATTEMPT", "C6": "OPEN", "X25": "PENDING_INDEPENDENT_SIGNOFF",
            "HOLD_RUNTIME": 16, "ATVSLD_HOLD_REPRODUCIBILITY": 2,
            "remaining_findings": compare_pins(proposal, facts),
            "limits": "Technical consistency only; not final revision freeze, independent legal review, signatures or model acceptance"}


def sha(body):
    return hashlib.sha256(body).hexdigest()


def collect_metadata(root):
    import yaml

    pin = json.loads((root / "INTEGRATION_PIN.json").read_bytes())
    facts = {key: pin[key] for key in ["clause_prompt", "risk_prompt"]}
    # Git index/tree metadata only: do not open the data submodule's corpus or any held-out files.
    entry = subprocess.check_output(["git", "-C", str(root), "ls-tree", "HEAD", "ai_pipeline/data"]).decode().split()
    if len(entry) < 3 or entry[0] != "160000":
        raise ValueError("missing pinned data gitlink")
    facts["data_submodule_commit"] = entry[2]
    facts["corpora"] = {}
    for name, directory in [("runtime_v1_approved", "data/legal_corpus"),
                            ("candidate_v2_draft", "data/legal_corpus_v2_draft"),
                            ("n2_authorized_dev", pin["dev_corpus"])]:
        folder = (root / directory).resolve()
        if not folder.is_relative_to(root.resolve()):
            raise ValueError("unsafe corpus path")
        manifest = yaml.safe_load((folder / "manifest.yaml").read_bytes())
        payload = {n: (folder / n).read_bytes().replace(b"\r\n", b"\n")
                   for n in ["manifest.yaml", "provisions.jsonl", "edges.jsonl", "label_map.yaml"]}
        if any(sha(payload[n]) != digest for n, digest in manifest["checksums"].items()):
            raise ValueError("corpus checksum mismatch: " + directory)
        rows = [json.loads(line) for line in payload["provisions.jsonl"].splitlines() if line.strip()]
        if name == "n2_authorized_dev" and (manifest["release_status"] != "DRAFT" or any(p["document_id"] == "ND293_2025" for p in rows)):
            raise ValueError("authorized Dev corpus boundary changed")
        facts["corpora"][name] = {
            **{k: manifest[k] for k in ["corpus_version", "graph_version", "release_status"]},
            "provisions_count": len(rows),
            "edges_count": len([line for line in payload["edges.jsonl"].splitlines() if line.strip()]),
            "labels_count": len(yaml.safe_load(payload["label_map.yaml"])),
            "files_sha256": {n: sha(body) for n, body in payload.items()}}
    facts["schemas_sha256"] = {p.name: sha(p.read_bytes().replace(b"\r\n", b"\n"))
                              for p in sorted((root / "ai_pipeline/schemas").glob("*.json"))}
    return facts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--ev07", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.output.resolve().is_relative_to(root):
        raise SystemExit("Output must be outside the reviewed checkout; no source writes")
    facts = collect_metadata(root)
    body = args.ev07.read_bytes()
    saved = json.loads(body)
    findings = compare_pins(saved, facts)
    args.output.mkdir(parents=True, exist_ok=False)
    result = {"scope": "READ_ONLY_CROSS_PIN_METADATA", "saved_EV07_sha256": sha(body),
              "current_integration_pin_sha256": sha((root / "INTEGRATION_PIN.json").read_bytes()),
              "head": subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"]).decode().strip(),
              "findings": findings, "status": "BLOCKED_CONFIGURATION_DRIFT" if findings else "CONSISTENT_METADATA_ONLY",
              "new_model_calls": 0, "scorer_or_D3_runs": 0, "runtime_or_Gold_writes": 0,
              "facts": facts}
    for name, data in [("PIN_PREFLIGHT.json", result), ("PROPOSED_EV07_OVERLAY.json", proposed_overlay(saved, facts))]:
        (args.output / name).write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())
    print(json.dumps({"status": result["status"], "finding_codes": [x["code"] for x in findings],
                      "proposal_installed": False, "new_model_calls": 0}, indent=2))
