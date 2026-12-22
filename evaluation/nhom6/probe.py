"""Offline reachability probe. No encoder or server. Fake classification, empty Risk control."""

import asyncio
import csv
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from uuid import uuid4

from app.ai.provider import InMemoryLedger, LLMResponse
from app.core.config import Settings
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph
from app.legal.ranking import CANDIDATE_FAST, RankedRetriever
from app.pipeline import PipelineDeps, analyze
from app.risk.citation_validator import effective_provisions
from app.risk.taxonomy import severity_for
from compare import INPUTS, check_result, compare, digest, locate, read_targets, require

DAY = date(2026, 12, 20)


def offline_config():
    defaults = {k: v.default for k, v in Settings.model_fields.items() if not v.is_required() and not v.default_factory}
    defaults.update(APP_ENV="dev", DEV_LLM_PROVIDER="fake", GEMINI_MODEL_ID="offline-null", GRAPH_MIN_BASELINE_BACKUPS=2)
    return Settings(_env_file=None, **defaults)


def labels(text):
    patterns = {
        "COMPENSATION_BENEFITS": "lương|thưởng|phụ cấp",
        "WORKING_TIME": "làm thêm|giờ làm|tăng ca",
        "LEAVE": "nghỉ hằng năm|phép năm",
        "CONTRACT_TERM": "thử việc|thời hạn hợp đồng",
        "JOB_INFO": "vị trí|địa điểm làm việc|chức danh",
        "EMPLOYEE_OBLIGATIONS_DISCIPLINE": "phạt tiền|kỷ luật|đặt cọc",
        "EMPLOYER_RIGHTS_OBLIGATIONS": "giữ bản chính|đặt cọc|phí chuyển",
    }
    return [k for k, v in patterns.items() if re.search(v, text, re.I)][:3] or ["OTHER"]


def pay_days(*texts):
    matches = [re.search(r"(?:trả|chuyển) lương[^.]*?vào ngày (\d{1,2}) của tháng kế tiếp", t, re.I) for t in texts]
    days = {int(m[1]) for m in matches if m and 1 <= int(m[1]) <= 31}
    return sorted(days) if len(days) > 1 else []


class Sink:
    def __init__(self, role):
        self.role = role
        self.requests = {}
        self.calls = 0

    async def generate_structured(self, *, model_id, messages, **kwargs):
        req = json.loads(messages[1]["content"])
        self.calls += 1
        if req["schema_version"].startswith("clause_"):
            data = {"items": [dict(clause_id=x["clause_id"], clause_labels=labels(x["masked_text"])) for x in req["items"]]}
        else:
            require(req["role"] == self.role, "request role")
            for x in req["items"]:
                self.requests[x["clause_id"]] = x
            data = dict(schema_version="risk_output_v2", items=[])
        return LLMResponse(data, model_id)


def run(raw, name, role, corpus):
    sink = Sink(role)
    cfg = offline_config()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    require(not subprocess.check_output(["git", "status", "--porcelain", "--", "backend/app"]), "uncommitted backend")
    bm = BaselineRetriever(corpus, other_parent_bm25=True, allow_draft=True)
    ranker = RankedRetriever(corpus, CANDIDATE_FAST, bm, allow_draft=True)
    deps = PipelineDeps(cfg, sink, InMemoryLedger(), corpus, ranker, DataGraph(corpus, allow_draft=True), commit)
    sid = str(uuid4())
    art = asyncio.run(analyze(raw, name, role, session_id=sid, analysis_date=DAY, deps=deps))
    d = art.final_result
    require(not d["risks"] and sink.requests, "empty control failed")
    pins = d["version_pins"]
    require(pins["model_id"] == "offline-null" and pins["app_commit"] == commit and pins["corpus_version"] == corpus.corpus_version, "pin")
    sink.gaps = check_result(
        d,
        dict(role=role, session_id=sid, version_pins=pins, canonical_text=art.extraction.canonical_text, analysis_date=str(DAY)),
        effective_provisions(corpus, DAY),
        diagnostic=True,
    )
    return d, sink, len(art.masking.pii_spans)


def probe(spec, folder, out):
    corpus = load_corpus(folder, allow_draft=True)
    law = effective_provisions(corpus, DAY)
    targets = read_targets(spec / "kiem-tra/doi-chieu-24.csv")
    summary = dict(
        mode="OFFLINE_NULL_RISK_SURROGATE_LABELS_B09_NO_ENCODER",
        network_calls=0,
        cost=0,
        analysis_date=str(DAY),
        release=corpus.release_status,
        manifest=digest((folder / "manifest.yaml").read_bytes()),
        graph=offline_config().DATA_GRAPH_ENABLED,
        k=offline_config().RETRIEVAL_FINAL_K,
        records=[],
        active=len(law),
        sources={},
    )
    rows = []
    for case, sha in INPUTS.items():
        raw = (spec / "moc-quay" / f"HDLD-{case}-2026.docx").read_bytes()
        require(digest(raw) == sha, "wrong sample")
        for role in ["EMPLOYEE", "EMPLOYER"]:
            d, sink, spans = run(raw, "renamed.docx", role, corpus)
            selected = [v for (doc, who, _), v in targets.items() if doc == case and role == who]
            null = compare(d, selected)
            require(all(row["diff"] == ([] if row["expected"] == "NO_CARD" else ["missing"]) for row in null["rows"]), "anchor")
            summary["records"].append(
                dict(
                    case=case,
                    role=role,
                    sha=sha,
                    clauses=len(d["clauses"]),
                    masked=spans,
                    pins=d["version_pins"],
                    whitespace_gaps=sink.gaps,
                    fake_calls=sink.calls,
                    negative_control=null,
                )
            )
            for t in selected:
                cid = locate(d, t["anchor"])
                x = sink.requests[cid]
                pool = x["candidate_ids"]
                links = [q["clause_id"] for q in x["related_clauses"]]
                src = t["sources"]
                for group in src:
                    for k in group:
                        p = law.get(k)
                        summary["sources"][k] = dict(
                            active=bool(p),
                            start=str(p.effective_from) if p else None,
                            end=str(p.effective_to) if p and p.effective_to else None,
                            text_digest=digest(p.content.encode()) if p else None,
                        )
                ranked = [min((pool.index(k) + 1 for k in g if k in pool), default=None) for g in src]
                status = (
                    "NO_CARD"
                    if not src
                    else "ABSENT_OR_INACTIVE"
                    if any(not set(g).intersection(law) for g in src)
                    else "OUTSIDE_K"
                    if None in ranked
                    else "IN_POOL"
                )
                linked = "NA"
                if t["link"]:
                    (other,) = [c for c in d["clauses"] if c["original_text"].strip().startswith(t["link"] + ".")]
                    linked = other["clause_id"] in links
                rows.append(
                    dict(
                        case=case,
                        role=role,
                        number=t["number"],
                        id=cid,
                        level=t["level"],
                        label=t["label"],
                        basis=t["basis"],
                        source_groups=json.dumps(src),
                        ranks=json.dumps(ranked),
                        status=status,
                        context=t["link"],
                        context_present=linked,
                        labels="|".join(x["clause_labels"]),
                        pool="|".join(pool),
                        after_validation="NOT_OBSERVED",
                    )
                )
                if src:
                    require(severity_for(t["label"], t["basis"], role).value == t["level"], "severity mismatch")
    with out.with_suffix(".csv").open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    out.with_suffix(".json").write_text(json.dumps(summary, indent=2), "utf8")
    for row in rows:
        if row["role"] == "EMPLOYEE":
            print(row["case"], row["number"], row["status"], row["ranks"], row["context_present"])


if __name__ == "__main__":
    probe(*map(Path, sys.argv[1:]))
