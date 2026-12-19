"""Paired Dev diagnostics. Reference annotations never enter retrieval."""

import json
from pathlib import Path

from ai_pipeline.evaluation.metrics.retrieval import RetrievalCase, evaluate_retrieval
from scripts.x25_retrieval import DEFAULT_SPEC, load_cases, replay

DEFAULT_REFERENCES = Path(__file__).with_name("m8_dev_references.json")


def score_paired(inputs, off, on, annotations):
    refs = {}
    for row in annotations:
        key = row["case"]
        if key in refs:
            raise ValueError("Duplicate M8 annotation")
        refs[key] = row["citation_id"]
    if not inputs or not (inputs.keys() == refs.keys() == off.keys() == on.keys()):
        raise ValueError("M8 requires complete paired coverage")
    cases = []
    fallbacks = []
    for key, item in inputs.items():
        if off[key][1] is not False or on[key][1] is not False:
            fallbacks.append(key)
        cases.append(RetrievalCase(key, refs[key], off[key][0], on[key][0], item.get("source_document_id", key)))
    result = evaluate_retrieval(cases, final_k=8, k=5)
    return {
        "k": result.k, "final_k": result.final_k,
        "input_cases": len(inputs), "cases": len(cases),
        "case_ids": sorted(inputs), "coverage": len(cases) / len(inputs),
        "fallback_case_ids": sorted(fallbacks),
        "graph_off_recall_at_5": result.graph_off.recall,
        "graph_on_recall_at_5": result.graph_on.recall if not fallbacks else None,
        "delta_recall_at_5": result.graph_on.recall - result.graph_off.recall if not fallbacks else None,
        "graph_added_candidate_count": result.graph_added_candidate_count,
    }


def evaluate_dev(corpus, spec_path=DEFAULT_SPEC, reference_path=DEFAULT_REFERENCES):
    as_of, cases = load_cases(spec_path)
    inputs = {key: {k: item[k] for k in ("query", "label", "source_document_id") if k in item}
              for key, item in cases.items()}
    off = replay(corpus, inputs, as_of, enabled=False)
    on = replay(corpus, inputs, as_of, enabled=True)
    reference = json.loads(reference_path.read_bytes())
    known = {p.citation_id for p in corpus.provisions
             if p.effective_from <= as_of and (p.effective_to is None or as_of <= p.effective_to)}
    if reference["reference_type"] != "PROVISIONAL_DEV" or any(
        row["citation_id"] not in known for row in reference["annotations"]
    ):
        raise ValueError("Invalid Dev citation reference")
    return {
        "scope": "DEV_OFFLINE_CORPUS_V2_DRAFT_RECEIPT_QUERIES",
        "corpus_version": corpus.corpus_version,
        "reference_type": reference["reference_type"],
        "acceptance_eligible": False,
        "analysis_date": as_of.isoformat(),
        **score_paired(inputs, off, on, reference["annotations"]),
    }
