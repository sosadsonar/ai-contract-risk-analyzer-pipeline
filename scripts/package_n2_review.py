"""Pin and export an allowlisted N2 review payload; never include raw contracts or secrets."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def payload_paths(root):
    names = json.loads((root / "PAYLOAD_ALLOWLIST.json").read_bytes())
    if not isinstance(names, list) or any(not isinstance(n, str) for n in names) or len(names) != len(set(names)):
        raise ValueError("invalid explicit payload allowlist")
    return sorted(names)


def canonical_payload_bytes(name, body):
    # Evidence receipts retain externally pinned exact bytes. Source/config text
    # uses LF, independent of the checkout's core.autocrlf setting.
    return body if name.startswith("review/") else body.replace(b"\r\n", b"\n")


def reject_unexpected_review_files(root, names):
    actual = {p.relative_to(root).as_posix() for p in (root / "review").rglob("*") if p.is_file()}
    unexpected = actual - set(names)
    if unexpected:
        raise ValueError(f"unexpected review payload: {sorted(unexpected)}")


SECRET = re.compile(rb"(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AIza[A-Za-z0-9_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")


def collect(root):
    files = {}
    names = payload_paths(root)
    reject_unexpected_review_files(root, names)
    for name in names:
        path = root / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"missing or unsafe payload: {name}")
        if path.suffix.lower() in {".docx", ".pdf", ".sqlite3", ".db", ".env", ".pem", ".key"}:
            raise ValueError(f"disallowed payload: {name}")
        body = path.read_bytes()
        if SECRET.search(body):
            raise ValueError(f"possible credential in payload: {name}")
        files[name] = canonical_payload_bytes(name, body)
    return files


def write_pin(root):
    files = collect(root)
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"]).decode().strip()
    pin = {
        "status": "LOCAL_REVIEW_CANDIDATE_NOT_RELEASED", "baseline": "0ac46520109531a01e1e3d625fb1ed5da2925aba",
        "implementation_commit": commit, "dev_corpus": "data/legal_corpus_n2_review_20261208",
        "default_runtime_corpus": "data/legal_corpus", "clause_prompt": "clause_prompt_v1+v05+fb57629b",
        "risk_prompt": "risk_prompt_v2+risk_taxonomy_v01+3dc0065b",
        "byte_policy": "LF source/config; exact bytes for explicit review evidence; review/** -text in Git",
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
                      "files": len(files) + 1, "inventory": "exact reviewed allowlist; no contract-document files",
                      "secret_scan": "PASS", "model_calls": 0}, indent=2))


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
