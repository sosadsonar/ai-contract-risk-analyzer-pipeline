"""Verify a pinned local N2 review bundle; no inference, scorer or runtime installation."""
import hashlib
import json
import sys
from pathlib import Path


def verify(root: Path):
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(root / "backend"), str(root)]
    from scripts.package_n2_review import canonical_payload_bytes, reject_unexpected_review_files

    pin = json.loads((root / "INTEGRATION_PIN.json").read_bytes())
    reject_unexpected_review_files(root, pin["files"])
    sums_path = root / "SHA256SUMS"
    if sums_path.exists():
        expected_names = {*pin["files"], "INTEGRATION_PIN.json", "SHA256SUMS"}
        actual_names = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        if actual_names != expected_names:
            raise ValueError(f"unexpected portable payload: {sorted(actual_names ^ expected_names)}")
        entries = {}
        for line in sums_path.read_text(encoding="utf8").splitlines():
            digest, name = line.split("  ", 1)
            path = (root / name).resolve()
            if name in entries or not path.is_relative_to(root.resolve()) or name not in expected_names - {"SHA256SUMS"}:
                raise ValueError("invalid SHA256SUMS inventory")
            entries[name] = digest
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"archive checksum mismatch: {name}")
        if set(entries) != expected_names - {"SHA256SUMS"}:
            raise ValueError("SHA256SUMS is incomplete")
    for name, expected in pin["files"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError(f"unsafe or missing pinned file: {name}")
        if hashlib.sha256(canonical_payload_bytes(name, path.read_bytes())).hexdigest() != expected:
            raise ValueError(f"checksum mismatch: {name}")
    from app.ai.prompts.clause_v1 import prompt_pin
    from app.ai.prompts.risk_v1 import prompt_pin as risk_prompt_pin
    from app.domain.errors import LegalCorpusConflict
    from app.legal.corpus_loader import load_corpus
    from app.legal.corpus_validator import validate_corpus

    corpus = load_corpus(root / pin["dev_corpus"], allow_draft=True)
    validate_corpus(corpus)
    if len(corpus.provisions) != 191 or len(corpus.edges) != 71:
        raise ValueError("unexpected authorized Dev corpus geometry")
    if any(p.document_id == "ND293_2025" for p in corpus.provisions):
        raise ValueError("ND293 admitted to authorized execution corpus")
    if prompt_pin() != pin["clause_prompt"]:
        raise ValueError("prompt pin mismatch")
    if risk_prompt_pin() != pin["risk_prompt"]:
        raise ValueError("risk prompt pin mismatch")
    try:
        load_corpus(root / pin["dev_corpus"])
    except LegalCorpusConflict:
        pass
    else:
        raise ValueError("DRAFT guard is not fail-closed")
    if pin["C5"] != "INCOMPLETE_FIRST_ATTEMPT" or pin["C6"] != "OPEN" or pin["HOLD_RUNTIME"] != 16:
        raise ValueError("gate status changed")
    return {"integrity": "PASS", "files": len(pin["files"]), "nodes": len(corpus.provisions),
            "edges": len(corpus.edges), "scope": "LOCAL_TECHNICAL_ONLY",
            "model_calls": 0, "C5": pin["C5"], "C6": pin["C6"], "HOLD_RUNTIME": 16}


if __name__ == "__main__":
    print(json.dumps(verify(Path(__file__).resolve().parents[1]), indent=2))
