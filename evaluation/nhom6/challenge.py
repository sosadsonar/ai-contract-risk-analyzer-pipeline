"""Inject stale/role-specific *test responses* only at the mock provider boundary.

Never loaded by backend. The input CSV is used exclusively by this evaluation script.
"""

import asyncio
import io
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from uuid import uuid4

from app.ai.provider import InMemoryLedger, LLMResponse
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph
from app.legal.ranking import CANDIDATE_FAST, RankedRetriever
from app.pipeline import PipelineDeps, analyze
from app.result.export_docx import export_docx
from app.result.report_model import build_report_model
from compare import INPUTS, digest, evaluate, locate, read_targets, require
from controls import changed
from docx import Document
from probe import Sink, offline_config


class Challenge(Sink):
    def __init__(self, role, targets):
        super().__init__(role)
        self.targets = targets
        self.injected = {}
        self.traces = {}

    async def generate_structured(self, **kwargs):
        response = await super().generate_structured(**kwargs)
        req = json.loads(kwargs["messages"][1]["content"])
        if "role" not in req:
            return response
        items = []
        for x in req["items"]:
            k = x["clause_id"]
            self.traces[k] = {v["clause_id"]: v["relation"] for v in x["related_clauses"]}
            for t in self.targets:
                if not x["masked_text"].strip().startswith(t["number"] + "."):
                    continue
                ref = t["sources"][0][0]
                links = []
                if t["link"]:
                    links = [c["clause_id"] for c in x["related_clauses"] if c["masked_text"].strip().startswith(t["link"] + ".")]
                    require(len(links) == 1, "missing link")
                item = dict(
                    clause_id=k,
                    risk_labels=[t["label"]],
                    basis_type=t["basis"],
                    evidence_status="SUPPORTED",
                    citation_ids=[ref],
                    explanation=t["explanation"],
                )
                if links:
                    item["related_clause_ids"] = links
                self.injected[k] = item
                items.append(item)
        return LLMResponse(dict(schema_version="risk_output_v2", items=items), kwargs["model_id"])


def injection_ids(d, chosen, injected, fixed):
    ids = {t["number"]: locate(d, "Bên A trả lương vào ngày 05" if fixed and t["number"] == "4.4" else t["anchor"]) for t in chosen}
    require(None not in ids.values() and set(ids.values()) == set(injected) and len(ids) == len(injected), "anchor mismatch")
    expected = {cid for num, cid in ids.items() if not (fixed and num == "4.4")}
    require({r["clause_id"] for r in d["risks"]} == expected, "unexpected risk set")
    return ids


def exercise(spec, folder, control_file, out):
    import csv

    corpus = load_corpus(folder, allow_draft=True)
    expectations = read_targets(spec / "kiem-tra/doi-chieu-24.csv")
    with (spec / "kiem-tra/doi-chieu-24.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in list(csv.reader(f))[1:]:
            expectations[row[0][:3], row[1], row[2].split()[-1]]["explanation"] = row[9]
    records = []
    cfg = offline_config().model_copy(update={"GEMINI_MODEL_ID": "offline-challenge"})
    bm = BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=True)
    ranker = RankedRetriever(corpus, CANDIDATE_FAST, bm, allow_draft=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    require(not subprocess.check_output(["git", "status", "--porcelain", "--", "backend/app"]), "dirty backend")
    pins = json.loads(control_file.read_bytes())["records"][0]["pins"]
    pins.update(app_commit=commit, model_id="offline-challenge")
    for case in ("042", "043", "fixed"):
        original = "043" if case == "fixed" else case
        raw = (spec / "moc-quay" / f"HDLD-{original}-2026.docx").read_bytes()
        require(digest(raw) == INPUTS[original], "source")
        if case == "fixed":
            raw = changed(raw)
        for role in ("EMPLOYEE", "EMPLOYER"):
            chosen = [
                v
                for (k, who, num), v in expectations.items()
                if k == original and who == role and num in ({"7.5"} if original == "042" else {"4.3", "4.4"})
            ]
            sink = Challenge(role, chosen)
            deps = PipelineDeps(cfg, sink, InMemoryLedger(), corpus, ranker, DataGraph(corpus, allow_draft=True), commit)
            sid = str(uuid4())
            d = asyncio.run(analyze(raw, "sample.docx", role, session_id=sid, analysis_date=date(2026, 12, 20), deps=deps)).final_result
            require(len(sink.injected) == len(chosen), "injection")
            receipt = dict(case=case, role=role, session_id=sid, source_sha256=digest(raw), analysis_date="2026-12-20", contexts=sink.traces)
            if case != "fixed":
                diff = evaluate(d, receipt, raw, expectations, corpus, pins)
                require(not diff["extra"], "extra")
                for row in diff["rows"]:
                    if row["number"] in {t["number"] for t in chosen}:
                        expected = ["insufficient", "severity", "source"] if row["number"] == "4.4" else []
                        require(row["diff"] == expected, "unexplained challenge difference " + str(row["diff"]))
            ids = injection_ids(d, chosen, sink.injected, case == "fixed")
            by_id = {x["clause_id"]: x for x in d["risks"]}
            model = build_report_model(d)
            word = Document(io.BytesIO(export_docx(model)))
            body = "\n".join(p.text for p in word.paragraphs)
            require(model.general_info.role_label in body, "role")
            checks = []
            for t in chosen:
                cid = ids[t["number"]]
                risk = by_id.get(cid)
                if t["number"] == "4.4":
                    if case == "fixed":
                        require(risk is None, "stale date retained")
                    else:
                        require(risk and risk["severity"] is None and not risk["citation_ids"], "outside pool")
                else:
                    require(risk and risk["severity"] == t["level"] and risk["citation_ids"] == t["sources"][0][:1], "severity/source")
                if risk:
                    require(risk["explanation"] in body, "word")
                checks.append(
                    dict(
                        number=t["number"],
                        status=risk["evidence_status"] if risk else "REMOVED",
                        severity=risk["severity"] if risk else None,
                        ids=risk["citation_ids"] if risk else [],
                    )
                )
            records.append(dict(case=case, role=role, word=True, checks=checks))
            print(case, role, checks)
    out.write_text(json.dumps(dict(mode="SYNTHETIC_INJECTED_FROM_REFERENCE_NOT_AI", pins=pins, cost=0, records=records), indent=2), "utf8")


if __name__ == "__main__":
    exercise(*map(Path, sys.argv[1:]))
