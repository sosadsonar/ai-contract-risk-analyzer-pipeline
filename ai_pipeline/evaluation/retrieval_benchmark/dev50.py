"""Offline Dev50 v1. Run both label modes before the scorer opens the answers."""

import json
import unicodedata
from datetime import datetime, timedelta, timezone

from app.privacy.masker import PII_MASKING_VERSION, mask

from . import milestone_a as a
from . import pins, report
from .metrics import MODES
from .report import require

ROOT = pins.ROOT / "evaluation/ground_truth_v1/dev50_v1"
LOCK_SHA = "62e4cda33afcafb0e51f2fae2d2d5c09f3968d012eb315644aca4c82e173d222"
LABELS = ("AI_ASSIGNED", "OTHER")


def checked(path, expected):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    require(pins.digest(data) == expected, "DEV50_DRIFT")
    return data


def inputs():
    lock = json.loads(checked(ROOT / "lock.json", LOCK_SHA))
    require(
        pins.corpus_pin(a.DAY).metadata == lock["corpus"]
        and lock["baseline_config_sha256"] == pins.baseline()["config_sha256"]
        and lock["mask_version"] == PII_MASKING_VERSION,
        "DEV50_VERSION",
    )
    cases = []
    for source in lock["sources"]:
        data = json.loads(checked(pins.ROOT / source["path"], source["lf_sha256"]))
        require(
            data["split"] == "dev"
            and data["analysis_date"] == lock["analysis_date"]
            and data["label_source"] == lock["label_source"]
            and len(data["cases"]) == source["count"],
            "DEV50_SOURCE",
        )
        for row in data["cases"]:
            key = row["case"]
            context = row.get("context")
            require(bool(context) == (key in lock["context_first_lf"]), "DEV50_CONTEXT")
            text = context + "\n" + row["query"] if context else row["query"]
            masked = mask(text).masked_text
            require(unicodedata.is_normalized("NFC", text) and len(masked) == len(text), "DEV50_TEXT")
            cases.append(dict(case=key, source_document_id=row["source_document_id"], label=row["label"], query=masked))
    spec = dict(analysis_date=lock["analysis_date"], split="dev", cases=cases)
    qb = json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    require(pins.digest(qb) == lock["query_sha256"], "DEV50_QUERY")
    return lock, spec, qb


def score_run(corpus, lock, spec, qb, env, observations, mode, rb):
    queries, texts = a.roster(spec, mode)
    ref = json.loads(rb)
    targets = {x["case"]: x["citation_id"] for x in ref["annotations"]}
    require(
        len(targets) == len(ref["annotations"]) == lock["case_count"]
        and targets.keys() == texts.keys() == observations.keys()
        and len(set(targets.values())) == lock["distinct_targets"]
        and len({q.source_group_id for q in queries}) == lock["source_group_count"],
        "DEV50_JOIN",
    )
    plan = a.build_plan(lock["dataset"], mode, queries, targets, qb, rb, ref, env)
    traces, audits = a.diagnose(corpus, queries, texts, observations, targets)
    data = report.build(plan, observations, traces=traces)
    require(data["validation"]["status"] == "PASS" and data["graph_comparison"]["comparison_valid"], "DEV50_INVALID")
    return plan, data, audits


def measure(corpus):
    lock, spec, qb = inputs()
    env = a.environment()
    source = pins.source_hash()
    observations = {}
    for mode in LABELS:
        queries, texts = a.roster(spec, mode)
        observations[mode] = a.observe(corpus, queries, texts, env)
    rb = checked(ROOT / "references.json", lock["reference_sha256"])
    results = [score_run(corpus, lock, spec, qb, env, observations[mode], mode, rb) for mode in LABELS]
    require(all(p.run["source_sha256"] == source for p, _, _ in results), "DEV50_SOURCE_DRIFT")
    return results


def main():
    results = measure(a.load_corpus(a.V2))
    batch = pins.REPORTS / datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d_%H-%M-%S_ICT_Dev50")
    batch.mkdir(parents=True, exist_ok=False)
    lines = ["# Dev50 v1 · PROVISIONAL_DEV", "", "OFF → ON · 50 ca · 38 nhóm · Không dùng cho nghiệm thu.", ""]
    for plan, data, audits in results:
        folder = report.write_internal(data, plan, root=batch, grouped=True)
        report._save(folder / "audit.json", audits)
        report.validate(report.read(folder / "benchmark.json"), plan)
        pair = [data["metrics"][m] for m in MODES]
        counts = [" → ".join(str(m[f"hits_at_{k}"]) for m in pair) for k in (5, 8)]
        lines.append(
            f"- [{plan.dataset['label_mode']}]({folder.name}/benchmark.json) · Top 5 {counts[0]} · Top 8 {counts[1]}"
            f" · [Trace]({folder.name}/audit.json)"
        )
    (batch / "README.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(batch.relative_to(pins.ROOT))


if __name__ == "__main__":
    main()
