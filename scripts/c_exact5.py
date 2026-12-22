"""Pinned synthetic Exact5 DOCX, local Ollama and V3 only. No content in reports."""

import asyncio
import gc
import json
import sys
from copy import deepcopy
from datetime import date, datetime
from time import perf_counter
from uuid import uuid4
from zipfile import ZipFile

if __name__ == "__main__":
    from retrieval_env import ROOT, bootstrap

    bootstrap()
    sys.path.insert(0, str(ROOT / "runtime/ort-gpu"))

from app import pipeline as p
from app.ai.dev_local_client import DevLocalClient, _requests_transport
from app.ai.provider import InMemoryLedger
from app.core.config import Settings
from app.legal.data_graph import _dev_wage_exit_query

from ai_pipeline.evaluation.retrieval_benchmark.hybrid import Hybrid
from ai_pipeline.evaluation.retrieval_benchmark.semantic import REV, Encoder, Index
from scripts import b_dev as b
from scripts.c_build import MODEL, V3, V3_CACHE

DAY = date(2026, 12, 18)
LLM = "qwen2.5:7b-instruct"
DOC_HASH = "8cde116f9cb59402d3ba5afe39daa1a4ed0d25bada22a640e5100f1822b1cb25"
CASES = [
    ("2.2.", "DEPOSIT_DOCUMENT_HELD", "17:cl1"),
    ("4.1.", "PROBATION", "25:cl2"),
    ("6.2.", "WORKING_HOURS_OVERTIME", "107:cl2:pta"),
    ("7.3.", "WAGE_AMOUNT_COMPONENTS", "98:cl1:pta"),
    ("10.3.", "PENALTY_DEDUCTION_DAMAGES", "127:cl2"),
]


def document():
    path = b.pins.ROOT / ".local/n2/N2_To_Tu_Exact5_20261219/received.zip"
    with ZipFile(path) as z:
        (name,) = [n for n in z.namelist() if n.endswith("/HDLD-042-2026.docx")]
        data = z.read(name)
    b.require(b.pins.digest(data) == DOC_HASH, "DOC_DRIFT")
    return data


class Prepared:
    """The lexical branch uses live classifier labels. Only masked semantic queries are prepared."""

    def __init__(self, corpus, art, cfg):
        base = b.a.BaselineRetriever(corpus, allow_draft=True, other_parent_bm25=True)
        self.base = b.Experiment(corpus, b.GRID["candidate_fast"], base, allow_draft=True)
        self.has_active = self.base.has_active
        self.final_k = self.base.final_k
        items = p.masked_items_from_segmentation(art.segmentation, art.masking.masked_text)
        texts = [item.masked_text for item in items]
        # Dev can append a query hint when there is label budget. Cover both
        # forms before loading Qwen so the two models do not compete for VRAM.
        for item in items:
            expanded, _ = p._dev_retrieval_query(cfg, item.masked_text, ["JOB_INFO"])
            for query in (expanded, _dev_wage_exit_query(expanded), _dev_wage_exit_query(item.masked_text)):
                if query not in texts:
                    texts.append(query)
        if any(t.endswith(" " + p._WEEKDAY_PAY_QUERY) for t in texts):
            texts.append(p._WEEKDAY_PAY_QUERY)
        index = Index(V3_CACHE, corpus)
        encoder = Encoder(MODEL, cuda=True)
        self.hits = {}
        self.sizes = []
        for i in range(0, len(texts), 4):
            batch = texts[i : i + 4]
            self.sizes.append(len(batch))
            for text, v in zip(batch, encoder.encode(batch), strict=True):
                self.hits[text] = index.search(v, DAY)
        print("CUDA", len(items), "eligible", self.sizes, flush=True)

    def retrieve(self, text, clause_labels, *, as_of):
        b.require(as_of == DAY and text in self.hits, "UNPREPARED_QUERY")
        return Hybrid(self.base, "protected", self.hits[text], None).retrieve(text, clause_labels, as_of=as_of)


def score(art, role):
    result = art.final_result
    b.require(result["status"] == "COMPLETED" and result["role"] == role and not art.graph_fallbacks)
    covered = set()
    rows = []
    for marker, label, ref in CASES:
        (cid,) = [c["clause_id"] for c in result["clauses"] if marker in c["original_text"]]
        covered.add(cid)
        target = "BLLD2019:art" + ref
        pool = art.candidates.get(cid, [])
        alarms = [r for r in result["risks"] if r["clause_id"] == cid]
        correct = [r for r in alarms if label in r["risk_labels"]]
        supported = [r for r in correct if r["evidence_status"] == "SUPPORTED"]
        exact = any(target in r["citation_ids"] for r in supported)
        article = any(law.split(":cl")[0] == target.split(":cl")[0] for r in supported for law in r["citation_ids"])
        b.require(not exact or target in pool)
        rows.append(
            dict(
                marker=marker,
                target=target,
                label=label,
                rank=pool.index(target) + 1 if target in pool else None,
                detected=bool(correct),
                article=article,
                exact=exact,
                final=[{k: r[k] for k in ("risk_labels", "citation_ids", "evidence_status")} for r in alarms],
                before=[list(x.citation_ids) for x in art.risk_output.items if x.clause_id == cid],
            )
        )
    b.require(len(covered) == 5)
    return dict(
        cases=rows,
        extra=sum(r["clause_id"] not in covered for r in result["risks"]),
        **{k: sum(bool(r[k]) for r in rows) for k in ("rank", "detected", "article", "exact")},
    )


def constrained(schema, item):
    """Encode existing evidence rules in the local decoder, before generation."""
    schema = deepcopy(schema)
    array = schema["properties"]["items"]
    if "anyOf" in array["items"]:
        # The single-clause local adapter has already scoped both evidence branches.
        return schema
    variants = []
    for supported in (True, False):
        if supported and not item["candidate_ids"]:
            continue
        variant = deepcopy(array["items"])
        fields = variant["properties"]
        fields["evidence_status"]["enum"] = ["SUPPORTED" if supported else "INSUFFICIENT_EVIDENCE"]
        if supported:
            fields["citation_ids"]["minItems"] = 1
            fields["citation_ids"]["items"]["enum"] = item["candidate_ids"]
        else:
            fields["citation_ids"] = {"const": []}
        allowed = [r["clause_id"] for r in item["related_clauses"] if not r["relation"].startswith("COMMON_")]
        if allowed:
            fields["related_clause_ids"]["items"]["enum"] = allowed
        else:
            fields["related_clause_ids"] = {"const": []}
        variants.append(variant)
    array["items"] = {"anyOf": variants}
    return schema


def transport(url, body, timeout):
    body["options"]["num_ctx"] = 8192
    request = json.loads(body["messages"][1]["content"])
    if request["schema_version"] == "risk_analysis_request_v2":
        (item,) = request["items"]
        body["format"] = constrained(body["format"], item)
        print("risk", item["clause_id"], "retry" if len(body["messages"]) > 2 else "", flush=True)
    return _requests_transport(url, body, timeout)


async def run():
    folder = b.pins.REPORTS / datetime.now().strftime("C_exact5_%Y%m%d_%H%M%S")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    cfg = Settings(
        _env_file=None,
        APP_ENV="dev",
        DEV_LLM_PROVIDER="local",
        GEMINI_MODEL_ID=LLM,
        CLAUSE_BATCH_SIZE=2,
        RISK_BATCH_SIZE=1,
        LLM_TIMEOUT_SECONDS=180,
        LLM_PARALLELISM=1,
        DATA_GRAPH_ENABLED=True,
        CLAUSE_GRAPH_ENABLED=True,
        GRAPH_MIN_BASELINE_BACKUPS=2,
        TEMPERATURE=0,
        LEGAL_CORPUS_DIR=str(V3),
    )
    provider = DevLocalClient(app_env="dev", base_url="http://127.0.0.1:11434", transport=transport)
    corpus = b.a.load_corpus(V3, allow_draft=True)
    graph = b.a.DataGraph(corpus, allow_draft=True)
    data = document()
    local = await p.analyze(
        data,
        "HDLD-042-2026.docx",
        "EMPLOYEE",
        session_id=str(uuid4()),
        analysis_date=DAY,
        deps=p.PipelineDeps(cfg, provider, InMemoryLedger()),
        stop_after=p.Stage.CLAUSE_GRAPH,
    )
    engine = Prepared(corpus, local, cfg)
    del local
    gc.collect()
    b.save_json(
        folder / "manifest.json",
        dict(
            doc=DOC_HASH,
            day=str(DAY),
            model=LLM,
            corpus=b.pins.corpus_pin(DAY, version="v3").metadata,
            embedding=REV,
            device="CUDA",
            batch_sizes=engine.sizes,
            mode="protected",
            decoder="local_evidence_anyOf_v1",
            backups=2,
            graph=True,
        ),
    )
    for role in ("EMPLOYEE", "EMPLOYER"):
        ledger = InMemoryLedger()
        deps = p.PipelineDeps(cfg, provider, ledger, corpus, engine, graph)

        def progress(stage):
            print(role, stage.value, ledger.calls, flush=True)

        start = perf_counter()
        try:
            art = await p.analyze(data, "HDLD-042-2026.docx", role, session_id=str(uuid4()), analysis_date=DAY, deps=deps, on_stage=progress)
            summary = score(art, role)
            summary.update(calls=ledger.calls, errors=ledger.errors, seconds=perf_counter() - start, pins=art.final_result["version_pins"])
            b.save_json(folder / (role + ".json"), summary)
            print(role, summary, flush=True)
        except Exception as exc:
            print(role, type(exc).__name__, ledger.calls, ledger.errors, flush=True)
            raise


if __name__ == "__main__":
    asyncio.run(run())
