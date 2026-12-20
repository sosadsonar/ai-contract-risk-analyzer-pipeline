"""Offline A01–A05. Fixed Dev inputs only. No provider or pipeline settings."""

import argparse
import json
import platform
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import partial
from importlib.metadata import distributions
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from app.clause.taxonomy import LABEL_DEFINITIONS
from app.legal.baseline_retriever import BaselineRetriever
from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph, get_candidates

from scripts.x25_retrieval import audit_retrieval

from . import pins, report
from .metrics import MODES
from .report import read, require

DAY = date(2026, 12, 8)
V2 = pins.ROOT / "data/legal_corpus_v2_draft"
DEV = pins.ROOT / "evaluation/fixtures/retrieval_synthetic_v1/dev"
MANIFEST = "e35e0ec67834d6eb37c2ff49051c7870038fc67b9bbaea45507f2f9927dd221f"
# Fixed byte pins authorize case and group IDs independently of observed outputs.
FILES = {
    "X25": (
        pins.ROOT / "scripts/x25_retrieval_cases.json",
        pins.ROOT / "scripts/m8_dev_references.json",
        "940c5369a756c938fc362c2511113928fbff3740b21639ae03febfe6405ed1ad",
        "d9c82755fb8bb580689de890240d9118718c67930ed6e0be90bb08b1ed9aa9a9",
    ),
    "retrieval_synthetic_v1": (
        DEV / "queries.json",
        DEV / "references.json",
        "5cf782ee49c27741ff4904974a5986b902ee405af457228b87e85193c9d19e5a",
        "e7cfec8fe59e1c015df754064451485ff0644ee2294d676b055e7e7a243cb849",
    ),
}


def roster(spec, mode):
    require(spec["analysis_date"] == DAY.isoformat(), "DATE_MISMATCH")
    queries = []
    texts = {}
    for row in spec["cases"]:
        key = row["case"]
        require(key not in texts, "DUPLICATE_CASE")
        texts[key] = row["query"]
        label = "OTHER" if mode == "OTHER" else row["label"]
        require(label in LABEL_DEFINITIONS, "BAD_LABEL")
        queries.append(pins.Query(key, row.get("source_document_id"), mode, (label,)))
    return tuple(queries), texts


def configure(enabled):
    return SimpleNamespace(
        DATA_GRAPH_ENABLED=enabled,
        RETRIEVAL_SEED_K=3,
        RETRIEVAL_FINAL_K=8,
        GRAPH_MAX_NEIGHBORS_PER_SEED=4,
        GRAPH_MAX_CHILDREN_PER_SEED=2,
    )


def retrieve(engine, graph, text, labels, cfg):
    pool, fallback = get_candidates(engine, graph, text, labels, DAY, cfg)
    return tuple(p.citation_id for p in pool), "GRAPH_ERROR" if fallback else None


def observe(corpus, queries, texts, env):
    engine = BaselineRetriever(corpus)
    graph = DataGraph(corpus)
    results = {}
    for q in queries:
        pair = results[q.case_id] = {}
        for enabled, mode in enumerate(MODES):
            callback = partial(
                retrieve,
                engine,
                graph if enabled else None,
                texts[q.case_id],
                q.labels,
                configure(bool(enabled)),
            )
            pair[mode] = report.measure(
                callback, warmup=env["warmup_iterations"], iterations=env["measured_iterations"]
            )
    return results


def accepted_edges(graph, pool):
    # Replay the bounded one-hop walk for provenance only. Check against live audit.
    scores = {p.citation_id: p.baseline_score for p in pool}
    seeds = list(scores)[:3]
    for seed in seeds:
        neighbors = sorted(
            graph.neighbors(seed, as_of=DAY),
            key=lambda n: (
                not (n.edge_type == "REFERS_TO" and n.direction == "FORWARD"),
                -scores.get(n.citation_id, 0),
                n.citation_id,
            ),
        )
        used = children = 0
        for n in neighbors:
            if used == 4:
                break
            if n.citation_id in seeds:
                continue
            if n.edge_type == "PARENT_OF" and n.direction == "FORWARD":
                if children == 2:
                    continue
                children += 1
            used += 1
            yield dict(from_id=seed, to_id=n.citation_id, type=n.edge_type, direction=n.direction)


def diagnose(corpus, queries, texts, observations, targets):
    wide = BaselineRetriever(corpus, final_k=len(corpus.provisions))
    graph = DataGraph(corpus)
    traces, audits = {}, {}
    for q in queries:
        key = q.case_id
        off, on = (observations[key][m][0] for m in MODES)
        if any(a.error_code or a.fallback_reason for a in (off, on)):
            continue
        result = wide.retrieve(texts[key], q.labels, as_of=DAY)
        pool = result.baseline_pool[:8]
        audit = {}
        expanded = graph.expand(
            result.seeds, pool, configure(True), as_of=DAY, query_text=texts[key], audit=audit
        )
        require(
            tuple(p.citation_id for p in pool) == off.ids
            and tuple(p.citation_id for p in expanded) == on.ids,
            "TRACE_DRIFT",
        )
        edges = list(accepted_edges(graph, pool))
        require(len(edges) == audit["neighbors_accepted"], "EDGE_DRIFT")
        target = targets[key]
        lexical = sorted(result.baseline_pool, key=lambda p: (-p.bm25_normalized, p.citation_id))
        item = next((p for p in lexical if p.citation_id == target), None)
        traces[key] = dict(
            bm25_rank=lexical.index(item) + 1 if item else None,
            baseline_rank=item.rank if item and item.rank <= 8 else None,
            label_score=corpus.label_map.get(q.labels[0], {}).get(target, 0.0) if item else None,
            bm25_normalized=item.bm25_normalized if item else None,
            seed_ids=list(off.ids[:3]),
            baseline_ids=list(off.ids),
            graph_before_postprocess_ids=list(on.ids),
            edges=edges,
            failure_stage=None,
            trace_status="COMPLETE",
        )
        audits[key] = {
            k: audit[k]
            for k in (
                "depth_reached",
                "neighbors_examined",
                "neighbors_accepted",
                "dedupe_skipped",
                "baseline_backups_reserved",
                "elapsed_ms",
            )
        }
        audits[key].update(
            full_baseline_rank=item.rank if item else None,
            added_ids=[i for i in on.ids if i not in off.ids],
        )
    return traces, audits


def prepare(name, mode):
    qp, rp, qhash, rhash = FILES[name]
    qb, rb = qp.read_bytes(), rp.read_bytes()
    require((pins.digest(qb), pins.digest(rb)) == (qhash, rhash), "INPUT_DRIFT")
    spec, ref = json.loads(qb), json.loads(rb)
    queries, texts = roster(spec, mode)
    require(
        ref["reference_type"] == "PROVISIONAL_DEV"
        and ref.get("analysis_date", DAY.isoformat()) == DAY.isoformat()
        and ref.get("corpus_manifest_sha256", MANIFEST) == MANIFEST,
        "REFERENCE_DRIFT",
    )
    targets = {a["case"]: a["citation_id"] for a in ref["annotations"]}
    require(
        len(targets) == len(ref["annotations"]) and targets.keys() == texts.keys(), "BAD_REFERENCE"
    )
    return build_plan(name, mode, queries, targets, qb, rb, ref, environment()), texts


def environment():
    deps = sorted(f"{d.name}=={d.version}" for d in distributions() if d.name)
    return dict(
        machine_id="DEV01",
        os=platform.system(),
        python_version=platform.python_version(),
        dependencies_sha256=pins.digest("\n".join(deps).encode()),
        device="CPU",
        warmup_iterations=1,
        measured_iterations=3,
        timing_scope="RETRIEVAL",
    )


def build_plan(name, mode, queries, targets, qb, rb, ref, env):
    groups = {q.source_group_id for q in queries}
    review = ref.get("review_status", "PROVISIONAL_DEV")
    experiment = f"A_{name}_{mode}"
    allowed = {
        experiment,
        name,
        "dev",
        review,
        "FIXED",
        mode,
        "BASELINE",
        "v1",
        env["machine_id"],
        env["os"],
        env["python_version"],
        "CPU",
        *(q.case_id for q in queries),
        *LABEL_DEFINITIONS,
        "legal_corpus_2026-12-08_n2_v2_rc1_draft",
        "data_graph_2026-12-08_n2_v2_rc1",
    } | (groups - {None})
    plan = pins.lock_plan(
        run=dict(
            run_id=str(uuid4()),
            milestone="A",
            experiment_id=experiment,
            timestamp_utc=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            analysis_date=DAY.isoformat(),
            baseline_run_id=None,
            acceptance_eligible=False,
        ),
        dataset=dict(
            name=name,
            split="dev",
            reference_type=ref["reference_type"],
            review_status=review,
            source_group_count=None if None in groups else len(groups),
            label_mode=mode,
            segmentation_mode="FIXED",
            model_id=None,
            prompt_sha256=None,
            role=None,
        ),
        environment=env,
        queries=queries,
        targets=targets,
        allowed_ids=allowed,
        query_bytes=qb,
        reference_bytes=rb,
    )
    require(plan.corpus.metadata["manifest_sha256"] == MANIFEST, "V2_DRIFT")
    report.metadata(plan)
    return plan


def inventory(corpus):
    topics = defaultdict(set)
    for p in BaselineRetriever(corpus)._effective(DAY):
        topics[f"{p.document_id}:art{p.article}"].add(p.citation_id)
    active = set.union(*topics.values())
    mapping = {
        label: active.intersection(corpus.label_map.get(label, {})) for label in LABEL_DEFINITIONS
    }
    mapped = set.union(*mapping.values())
    return dict(
        active=len(active),
        unmapped=sorted(active - mapped),
        labels={
            k: dict(
                count=len(v),
                fills_top8=sum(corpus.label_map[k][i] * 0.7 > 0.3 for i in v) >= 8,
                ids=sorted(v),
            )
            for k, v in mapping.items()
        },
        topics={
            k: dict(
                count=len(v),
                unmapped=sorted(v - mapped),
                labels={label: len(v & ids) for label, ids in mapping.items() if v & ids},
            )
            for k, v in sorted(topics.items())
        },
    )


def regression(folder, corpus):
    cfg = read(folder / "config.json")
    path = folder / "queries.json"
    require(
        cfg["manifest_sha256"] == MANIFEST
        and cfg["date"] == DAY.isoformat()
        and pins.digest(path.read_bytes()) == cfg["query_sha256"]
        and [cfg[k] for k in ("seed_k", "final_k", "hops", "label_weight", "bm25_weight")]
        == [3, 8, 1, 0.7, 0.3],
        "N2_PIN",
    )
    cases = read(path)
    expected = read(folder / "baseline.json")
    require(len(cases) == 27 and len({r["query"] for r in cases.values()}) == 26, "N2_SIZE")
    engine, graph = BaselineRetriever(corpus), DataGraph(corpus)
    for mode in ("provided", "OTHER"):
        for enabled in (False, True):
            actual = {}
            for key, row in cases.items():
                ids, reason = retrieve(
                    engine,
                    graph if enabled else None,
                    row["query"],
                    (row["label"] if mode == "provided" else "OTHER",),
                    configure(enabled),
                )
                actual[key] = [list(ids), bool(reason)]
                require(not reason, "N2_FALLBACK")
            require(actual == expected[f"{mode}-{enabled}"], "N2_DRIFT")
    print("N2 108/108")


def run(corpus, name, mode, batch):
    plan, texts = prepare(name, mode)
    obs = observe(corpus, plan.queries, texts, plan.environment)
    traces, audits = diagnose(corpus, plan.queries, texts, obs, plan.targets)
    data = report.build(plan, obs, traces=traces)
    folder = report.write_internal(data, plan, root=batch, grouped=True)
    print(folder.relative_to(pins.ROOT), data["validation"]["status"])
    require(data["graph_comparison"]["comparison_valid"], "INVALID")
    if name == "X25":
        hits = 0 if mode == "OTHER" else 5
        require(all(data["metrics"][m]["hits_at_5"] == hits for m in MODES), "X25_DRIFT")
        if mode == "PROVIDED":
            require(data["graph_comparison"]["added_candidate_count"] == 7, "X25_ADDED")
    else:
        expected = read(DEV / "baseline.json")["runs"]["FORCE_OTHER" if mode == "OTHER" else mode][
            "ranks"
        ]
        require(
            {r["case_id"]: [r[m]["reference_rank"] for m in MODES] for r in data["cases"]}
            == expected,
            "DEV_DRIFT",
        )
    report.export(folder, plan)
    report._save(folder / "audit.json", audits)
    if mode == "PROVIDED":
        report._save(folder / "inventory.json", inventory(corpus))
    print(
        [
            (
                data["metrics"][m]["hits_at_5"],
                data["metrics"][m]["hits_at_8"],
                round(data["metrics"][m]["latency_p95_ms"], 3),
            )
            for m in MODES
        ],
        data["graph_comparison"],
    )

    return data


def write_index(batch, results):
    lines = [
        f"# Benchmark {batch.name} (UTC+7)",
        "",
        "| Tập | Nhãn | Top 5 OFF | Top 5 ON | Top 8 OFF | Top 8 ON | Chi tiết |",
        "|---|---|---|---|---|---|---|",
    ]
    for data in results:
        ds = data["dataset"]
        folder = data["run"]["experiment_id"]
        cells = [ds["name"], ds["label_mode"]]
        for k in (5, 8):
            for mode in MODES:
                metrics = data["metrics"][mode]
                cells.append(f"{metrics[f'hits_at_{k}']}/{metrics['scored_cases']}")
        cells.append(f"[Kết quả]({folder}/benchmark.json) · [Trace]({folder}/audit.json)")
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(
        [
            "",
            "Đọc nhãn gốc trước. OTHER là phép thử ép nhãn.",
            "[Kiểm kê V2](A_X25_PROVIDED/inventory.json) liệt kê ánh xạ và ID còn thiếu.",
            "n2_export.json chỉ dùng khi cần chia sẻ với N2.",
        ]
    )
    with (batch / "README.md").open("x", encoding="utf8") as stream:
        stream.write("\n".join(lines) + "\n")

    write_history(batch.parent)


def write_history(root):
    """Rebuild from completed batches, newest first, without accumulating duplicate rows."""
    lines = [
        "# Lịch sử benchmark retrieval",
        "",
        "Giờ Việt Nam (UTC+7), mới nhất ở trên. Bấm vào thời điểm để xem chi tiết.",
        "Mỗi cặp số theo thứ tự Graph OFF → ON. M8 là số ca trúng Top 5 trên tổng số ca.",
        "Hai cột OTHER đo độ nhạy khi ép nhãn. p95 tính bằng ms trên Dev với nhãn gốc.",
        "",
        "[Phân tích đường cơ sở và kiểm kê V2](../../../evaluation/MILESTONE_A_BASELINE.md)",
        "",
        "| Thời điểm | M8 Dev | M8 X-25 | Dev OTHER | X-25 OTHER | p95 Dev | Mã nguồn |",
        "|---|---|---|---|---|---|---|",
    ]
    experiments = (
        "A_retrieval_synthetic_v1_AI_ASSIGNED",
        "A_X25_PROVIDED",
        "A_retrieval_synthetic_v1_OTHER",
        "A_X25_OTHER",
    )
    for index in sorted(root.glob("*_ICT_A/README.md"), reverse=True):
        batch = index.parent
        try:
            stamp = datetime.strptime(batch.name, "%Y-%m-%d_%H-%M-%S_ICT_A")
        except ValueError:
            continue
        paths = [batch / experiment / "benchmark.json" for experiment in experiments]
        if not all(path.is_file() for path in paths):
            continue
        results = [read(path) for path in paths]
        cells = [f"[{stamp:%d/%m/%Y %H:%M:%S}]({batch.name}/README.md)"]
        for data in results:
            pair = [data["metrics"][mode] for mode in MODES]
            cells.append(" → ".join(f"{m['hits_at_5']}/{m['scored_cases']}" for m in pair))
        dev = results[0]
        cells.append(" → ".join(f"{dev['metrics'][m]['latency_p95_ms']:.2f}" for m in MODES))
        cells.append(f"`{dev['run']['source_sha256'][:10]}`")
        lines.append("| " + " | ".join(cells) + " |")
    pending = root / f".README-{uuid4()}.tmp"
    pending.write_text("\n".join(lines) + "\n", encoding="utf8")
    pending.replace(root / "README.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regression", type=Path)
    parser.add_argument("--reindex", action="store_true", help="Refresh history without measuring")
    args = parser.parse_args()
    if args.reindex:
        pins.REPORTS.mkdir(parents=True, exist_ok=True)
        write_history(pins.REPORTS)
        return
    corpus = load_corpus(V2)
    require(pins.digest((V2 / "manifest.yaml").read_bytes()) == MANIFEST, "V2_DRIFT")
    require(audit_retrieval(V2, corpus)["retrieval_replay_passed"], "X25_RECEIPT")
    batch = pins.REPORTS / datetime.now(timezone(timedelta(hours=7))).strftime(
        "%Y-%m-%d_%H-%M-%S_ICT_A"
    )
    batch.mkdir(parents=True, exist_ok=False)
    results = []
    for name in FILES:
        for mode in ("PROVIDED" if name == "X25" else "AI_ASSIGNED", "OTHER"):
            results.append(run(corpus, name, mode, batch))
    if args.regression:
        regression(args.regression, corpus)
    write_index(batch, results)


if __name__ == "__main__":
    main()
