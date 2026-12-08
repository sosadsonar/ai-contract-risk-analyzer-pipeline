"""Verify a pinned local N2 review bundle; no inference, scorer or runtime installation."""
import hashlib
import json
import sys
from pathlib import Path


def verify(root: Path):
    pin = json.loads((root / "INTEGRATION_PIN.json").read_bytes())
    for name, expected in pin["files"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError(f"unsafe or missing pinned file: {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"checksum mismatch: {name}")
    sys.path[:0] = [str(root / "backend"), str(root)]
    from app.ai.prompts.clause_v1 import prompt_pin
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
