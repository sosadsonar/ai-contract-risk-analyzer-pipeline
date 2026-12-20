"""Offline B09 from locked canonical D2 to final_result_v1, no external models."""

import asyncio
import json
from collections import Counter
from datetime import datetime
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

if __name__ == "__main__":
    if __package__:
        from scripts.retrieval_env import bootstrap
    else:
        from retrieval_env import bootstrap
    bootstrap()

from app import pipeline
from app.ai.provider import InMemoryLedger, LLMResponse
from app.ai.source_grounded_dev_provider import SourceGroundedDevProvider
from app.core.config import Settings
from app.document.extractor import ExtractionResult

from ai_pipeline.evaluation.metrics.risk_classification import map_dev_candidate_to_risk_labels
from scripts.audit_source_grounded_dev_runner import _fit_clause_model
from scripts.b_dev import GRID, Experiment, a, d, percentile, pins, prepare, require, save_json


class FrozenProvider(SourceGroundedDevProvider):
    """Keep A10 labels, including OTHER. Reuse the frozen Dev risk detector unchanged."""

    async def generate_structured(self, *, model_id, messages, **kwargs):
        req = json.loads(messages[1]["content"])
        if req["schema_version"] != "clause_classification_request_v1":
            return await super().generate_structured(model_id=model_id, messages=messages, **kwargs)
        items = []
        for item in req["items"]:
            texts = [item["masked_text"]]
            labels = d.m.add_source_working_conditions(texts, self.clause_model.predict(texts))[0]
            items.append(dict(clause_id=item["clause_id"], clause_labels=list(labels)))
        return LLMResponse(dict(items=items), model_id)


def documents():
    root = d.PACKAGE / "data/intake/restricted"
    seen = set()
    for i in range(1, 5):
        name = f"HDLD{i:03}"
        geom = d.m._json(root / "D2_segmentation_gold_v02" / f"{name}.gold_segmentation.json")
        source = d.m._source(root / "D2_candidate_v02" / f"{name}.d2_candidate.txt", geom["source_sha256"])
        cases = d.m._json(root / "D2_injection_gold_v01" / f"{name}.injected_error_gold.json")["injections"]
        for x in cases:
            require(x["injection_id"] not in seen and x["role"] in ("EMPLOYEE", "EMPLOYER"))
            seen.add(x["injection_id"])
        yield source, cases
    require(len(seen) == 30)


def score_session(art, role, cases, active):
    result = art.final_result
    require(result["status"] == "COMPLETED" and result["role"] == role and result["analysis_date"] == d.DAY.isoformat())
    risks = result["risks"]
    counts = Counter(fallback=art.graph_fallbacks, risks=len(risks))
    predicted = {}
    for r in risks:
        cid = r["clause_id"]
        for label in r["risk_labels"]:
            predicted[cid, label] = r["citation_ids"]
        for law in r["citation_ids"]:
            counts["citations"] += 1
            counts["valid"] += int(law in active and law in art.candidates[cid])
    ranks = []
    for x in cases:
        if x["role"] != role:
            continue
        counts["n"] += 1
        span = x["insertion_span"]
        c = d.align(art.segmentation.clauses, span["start_char"], span["end_char"])
        cid = c.clause_id if c else None
        ids = art.candidates.get(cid, [])
        target = x["gold_citation_id"]
        ranks.append(ids.index(target) + 1 if target in ids else None)
        counts["m8"] += int(target in ids[:5])
        counts["r8"] += int(target in ids)
        _, label = map_dev_candidate_to_risk_labels(((role, x["risk_label"]),))[0]
        citations = predicted.pop((cid, label), None)
        counts["m5"] += int(citations is not None)
        counts["exact_support"] += int(target in (citations or []))
    return counts, ranks


async def run():
    _, _, _, expected, _, provenance = prepare()
    corpus = a.load_corpus(a.V2)
    graph = a.DataGraph(corpus)
    active = pins.corpus_pin(d.DAY).active
    model = _fit_clause_model(d.PACKAGE)
    docs = list(documents())
    output = {}
    for name, engine in [
        ("baseline", a.BaselineRetriever(corpus)),
        ("candidate_fast", Experiment(corpus, GRID["candidate_fast"], a.BaselineRetriever(corpus, other_parent_bm25=True))),
    ]:
        cfg = Settings(
            _env_file=None,
            APP_ENV="dev",
            DEV_LLM_PROVIDER="fake",
            GEMINI_MODEL_ID="source-grounded-dev",
            DATA_GRAPH_ENABLED=True,
            GRAPH_MIN_BASELINE_BACKUPS=0 if name == "baseline" else 2,
            LLM_PARALLELISM=1,
            TEMPERATURE=0,
        )
        output[name] = {}
        for role in ("EMPLOYEE", "EMPLOYER"):
            totals = Counter()
            times = []
            for group, (source, cases) in enumerate(docs, 1):
                extraction = ExtractionResult(source, "A10_CANONICAL", None, len(source))
                with (
                    patch.object(pipeline, "detect_kind_bytes", return_value="docx"),
                    patch.object(pipeline, "extract_bytes", return_value=extraction),
                ):
                    for iteration in range(4):
                        deps = pipeline.PipelineDeps(cfg, FrozenProvider(model), InMemoryLedger(), corpus, engine, graph)
                        start = perf_counter()
                        art = await pipeline.analyze(b"", "dev.docx", role, session_id=str(uuid4()), analysis_date=d.DAY, deps=deps)
                        elapsed = (perf_counter() - start) * 1000
                        counts, ranks = score_session(art, role, cases, active)
                        if not iteration:
                            first = counts, ranks
                            totals.update(counts)
                            if name == "baseline":
                                require(
                                    ranks == [expected["D2", f"{group}.{i + 1}"]["runtime"][1] for i, x in enumerate(cases) if x["role"] == role],
                                    "RUNTIME_DRIFT",
                                )
                        else:
                            require(first == (counts, ranks), "UNSTABLE")
                            times.append(elapsed)
            require(totals["n"] == 15)
            times.sort()
            row = dict(totals, p50_ms=percentile(times, 0.5), p95_ms=percentile(times, 0.95), samples_ms=times)
            output[name][role] = row
            print(name, role, totals, round(row["p50_ms"], 2), round(row["p95_ms"], 2), flush=True)
    folder = pins.REPORTS / datetime.now().strftime("B09_hai_vai_D2_%Y%m%d_%H%M%S")
    folder.mkdir(parents=True)
    import psutil

    memory = psutil.Process().memory_info()
    save_json(
        folder / "summary.json",
        dict(
            **provenance,
            run_id=folder.name,
            mode="D2_CANONICAL_DEV_RULES_GRAPH_ON",
            api_cost=0,
            llm_calls=0,
            process_peak_bytes=getattr(memory, "peak_wset", None),
            results=output,
        ),
    )
    print(folder.name, getattr(memory, "peak_wset", None))


if __name__ == "__main__":
    asyncio.run(run())
