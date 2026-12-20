"""EV-07 MS-3 version pin lock generator and verifier.

Captures all runtime module versions, prompt pins, legal corpus v1 + v2 candidate hashes,
JSON schema SHA-256 digests, and pinned data submodule commit without embedding a
self-referential HEAD commit hash inside the committed manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from app.ai.prompts.clause_v1 import CLAUSE_PROMPT_VERSION  # noqa: E402
from app.ai.prompts.clause_v1 import prompt_pin as clause_prompt_pin  # noqa: E402
from app.ai.prompts.risk_v1 import RISK_PROMPT_VERSION  # noqa: E402
from app.ai.prompts.risk_v1 import prompt_pin as risk_prompt_pin  # noqa: E402
from app.clause.segmenter import (  # noqa: E402
    BLANK_PARAGRAPH_SEGMENTATION_VERSION,
    LIST_RESET_SEGMENTATION_VERSION,
    SEGMENTATION_SCHEMA_VERSION,
    SEGMENTATION_VERSION,
)
from app.clause.structure_parser import STRUCTURE_PARSER_VERSION  # noqa: E402
from app.clause.taxonomy import DATA_TAXONOMY_VERSION, TAXONOMY_VERSION  # noqa: E402
from app.document.extractor import (  # noqa: E402
    DOCX_EXTRACTION_VERSION,
    PDF_EXTRACTION_VERSION,
)
from app.document.scope_precheck import SCOPE_RULE_VERSION  # noqa: E402
from app.legal.corpus_loader import load_corpus  # noqa: E402
from app.pipeline import PIPELINE_VERSION  # noqa: E402
from app.privacy.masker import PII_MASKING_VERSION  # noqa: E402
from app.risk.citation_validator import CITATION_VALIDATOR_VERSION  # noqa: E402
from app.risk.taxonomy import (  # noqa: E402
    RISK_TAXONOMY_VERSION,
    SEVERITY_RUBRIC_VERSION,
)

DEFAULT_OUTPUT = ROOT / "reports/evaluation/ms3_version_pins_2026-12-20_f1_r2.json"
PINNED_DATA_SUBMODULE_COMMIT = "34dea228500229f6f2b1c1d536cfd140e0da2a69"


def _sha256_canonical(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _corpus_pin(corpus_dir: Path, *, allow_draft: bool) -> dict[str, Any]:
    corpus = load_corpus(corpus_dir, allow_draft=allow_draft)
    files = {}
    for fname in ("manifest.yaml", "provisions.jsonl", "edges.jsonl", "label_map.yaml", "review_receipts.json"):
        fpath = corpus_dir / fname
        if fpath.is_file():
            files[fname] = _sha256_canonical(fpath)
    return {
        "corpus_version": corpus.corpus_version,
        "graph_version": corpus.graph_version,
        "release_status": corpus.release_status,
        "provisions_count": len(corpus.provisions),
        "edges_count": len(corpus.edges),
        "labels_count": len(corpus.label_map),
        "files_sha256": files,
    }


def collect_version_pins(root: Path = ROOT) -> dict[str, Any]:
    entry = subprocess.check_output(
        ["git", "-C", str(root), "ls-tree", "HEAD", "--", "ai_pipeline/data"], text=True
    ).split()
    if entry != ["160000", "commit", PINNED_DATA_SUBMODULE_COMMIT, "ai_pipeline/data"]:
        raise ValueError("Data gitlink does not match the reviewed MS-3 release pin")
    schemas_dir = root / "ai_pipeline/schemas"
    schema_hashes = {
        p.name: _sha256_canonical(p) for p in sorted(schemas_dir.glob("*.json"))
    }
    return {
        "schema_version": "ms3_version_pins_v1",
        "milestone": "MS-3 (Week 8 technical freeze, EV-07)",
        "data_submodule_commit": PINNED_DATA_SUBMODULE_COMMIT,
        "runtime_versions": {
            "pipeline_version": PIPELINE_VERSION,
            "pdf_extraction_version": PDF_EXTRACTION_VERSION,
            "docx_extraction_version": DOCX_EXTRACTION_VERSION,
            "scope_rule_version": SCOPE_RULE_VERSION,
            "pii_masking_version": PII_MASKING_VERSION,
            "structure_parser_version": STRUCTURE_PARSER_VERSION,
            "segmentation_schema_version": SEGMENTATION_SCHEMA_VERSION,
            "segmentation_default_base_version": SEGMENTATION_VERSION,
            "segmentation_runtime_version": BLANK_PARAGRAPH_SEGMENTATION_VERSION,
            "citation_validator_version": CITATION_VALIDATOR_VERSION,
            "segmentation_opt_in_list_reset_version": LIST_RESET_SEGMENTATION_VERSION,
            "clause_data_taxonomy_version": DATA_TAXONOMY_VERSION,
            "clause_definition_version": TAXONOMY_VERSION,
            "clause_prompt_base_version": CLAUSE_PROMPT_VERSION,
            "clause_prompt_pin": clause_prompt_pin(),
            "risk_taxonomy_version": RISK_TAXONOMY_VERSION,
            "severity_rubric_version": SEVERITY_RUBRIC_VERSION,
            "risk_prompt_base_version": RISK_PROMPT_VERSION,
            "risk_prompt_pin": risk_prompt_pin(),
        },
        "corpora": {
            "runtime_v1_approved": _corpus_pin(root / "data/legal_corpus", allow_draft=False),
            "candidate_v2_draft": _corpus_pin(root / "data/legal_corpus_v2_draft", allow_draft=False),
        },
        "schemas_sha256": schema_hashes,
        "notes": [
            "EV-07 deterministic pin manifest; git HEAD is stamped dynamically at runtime via resolve_app_commit().",
            "candidate_v2_draft is owner-approved for internal evaluation. Runtime remains v1.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    pins = collect_version_pins(ROOT)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pins, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "pipeline_version": pins["runtime_versions"]["pipeline_version"],
        "scope_rule_version": pins["runtime_versions"]["scope_rule_version"],
        "clause_prompt_pin": pins["runtime_versions"]["clause_prompt_pin"],
        "risk_prompt_pin": pins["runtime_versions"]["risk_prompt_pin"],
        "data_submodule_commit": pins["data_submodule_commit"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
