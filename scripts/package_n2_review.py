"""Pin and export an allowlisted N2 review payload; never include raw contracts or secrets."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def payload_paths(root):
    names = {".gitattributes", "pyproject.toml", "README_N2_REVIEW.md", "docs/CLAUSE_TAXONOMY_FREEZE.md",
             "docs/N2_INTEGRATION_LEDGER_20261208.md", "docs/superpowers/plans/2026-12-08-n2-integration.md",
             "scripts/build_n2_review_corpus.py", "scripts/verify_n2_review.py", "scripts/probe_n2_review.py",
             "scripts/package_n2_review.py", "tests/integration/test_n2_masked_source.py",
             "tests/unit/test_n2_review_corpus.py", "tests/unit/test_n2_retained_patches.py",
             "tests/unit/test_clause_taxonomy_freeze.py", "ai_pipeline/__init__.py"}
    for directory, suffixes in [
        ("backend/app", {".py", ".json"}), ("ai_pipeline/schemas", {".json"}),
        ("ai_pipeline/evaluation", {".py"}), ("ai_pipeline/services", {".py"}),
        ("data/legal_corpus", {".json", ".jsonl", ".yaml"}),
        ("data/legal_corpus_v2_draft", {".json", ".jsonl", ".yaml", ".md"}),
        ("data/legal_corpus_n2_review_20261208", {".json", ".jsonl", ".yaml"}),
        ("review/n2_20261208", {".json", ".jsonl", ".csv", ".md", ".py"}),
    ]:
        names.update(p.relative_to(root).as_posix() for p in (root / directory).rglob("*")
                     if p.is_file() and p.suffix in suffixes and "__pycache__" not in p.parts)
    return sorted(names)


SECRET = re.compile(rb"(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AIza[A-Za-z0-9_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")


def collect(root):
    files = {}
    for name in payload_paths(root):
        path = root / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"missing or unsafe payload: {name}")
        if path.suffix.lower() in {".docx", ".pdf", ".sqlite3", ".db", ".env", ".pem", ".key"}:
            raise ValueError(f"disallowed payload: {name}")
        body = path.read_bytes()
        if SECRET.search(body):
            raise ValueError(f"possible credential in payload: {name}")
        files[name] = body
    return files


def write_pin(root):
    files = collect(root)
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"]).decode().strip()
    pin = {
        "status": "LOCAL_REVIEW_CANDIDATE_NOT_RELEASED", "baseline": "0ac46520109531a01e1e3d625fb1ed5da2925aba",
        "implementation_commit": commit, "dev_corpus": "data/legal_corpus_n2_review_20261208",
        "default_runtime_corpus": "data/legal_corpus", "clause_prompt": "clause_prompt_v1+v05+f1446409",
        "risk_prompt": "risk_prompt_v2+risk_taxonomy_v01+3dc0065b",
        "C5": "INCOMPLETE_FIRST_ATTEMPT", "C6": "OPEN", "HOLD_RUNTIME": 16,
        "model_requests_this_session": 0, "model_acceptance": "NOT_ESTABLISHED_ON_THIS_COMBINED_CANDIDATE",
        "files": {name: hashlib.sha256(body).hexdigest() for name, body in files.items()},
    }
    (root / "INTEGRATION_PIN.json").write_bytes((json.dumps(pin, ensure_ascii=False, indent=2) + "\n").encode("utf8"))
    print(f"Pinned {len(files)} allowlisted files")


def export(root, output):
    pin = json.loads((root / "INTEGRATION_PIN.json").read_bytes())
    files = collect(root)
    if {name: hashlib.sha256(body).hexdigest() for name, body in files.items()} != pin["files"]:
        raise ValueError("payload changed since pin; regenerate and review the pin before export")
    files["INTEGRATION_PIN.json"] = (root / "INTEGRATION_PIN.json").read_bytes()
    sums = "".join(f"{hashlib.sha256(body).hexdigest()}  {name}\n" for name, body in sorted(files.items()))
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for name, body in sorted(files.items()):
            archive.writestr(name, body)
        archive.writestr("SHA256SUMS", sums.encode("utf8"))
    print(json.dumps({"archive": str(output), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                      "files": len(files) + 1, "raw_contracts": 0, "model_calls": 0}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pin", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    if args.pin:
        write_pin(project)
    elif args.output:
        export(project, args.output)
    else:
        parser.error("choose --pin or --output")
