"""Trusted inputs for an offline run. Never derive these pins from the report."""

from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from json import dumps
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports/evaluation/retrieval"
SOURCES = (
    "scripts/x25_retrieval.py",
    "backend/app/clause/taxonomy.py",
    "ai_pipeline/evaluation/retrieval_benchmark/milestone_a.py",
    "ai_pipeline/evaluation/retrieval_benchmark/dev50.py",
    "backend/app/privacy/masker.py",
    "backend/app/privacy/detector.py",
    "backend/app/privacy/pii_types.py",
    "backend/app/core/config.py",
    "backend/app/legal/baseline_retriever.py",
    "backend/app/legal/data_graph.py",
    "backend/app/clause/dev_tfidf_baseline.py",
    "backend/app/risk/closed_clause_controls.py",
    "backend/app/risk/citation_validator.py",
    "backend/app/ai/risk_adapter.py",
    "backend/app/ai/source_grounded_dev_provider.py",
    "backend/app/pipeline.py",
    "backend/app/legal/corpus_loader.py",
    "backend/app/legal/citation_id.py",
    "ai_pipeline/evaluation/metrics/retrieval.py",
    "ai_pipeline/evaluation/metrics/bootstrap.py",
    "ai_pipeline/evaluation/retrieval_benchmark/metrics.py",
    "ai_pipeline/evaluation/retrieval_benchmark/pins.py",
    "ai_pipeline/evaluation/retrieval_benchmark/report.py",
    "ai_pipeline/evaluation/retrieval_benchmark/schemas.py",
)


def digest(data):
    return sha256(data).hexdigest()


def source_hash(root=ROOT):
    h = sha256(b"cra-source-v3\0")
    for name in sorted(SOURCES):
        h.update(name.encode() + b"\0" + sha256((root / name).read_bytes()).digest())
    return h.hexdigest()


def config_hash(algorithm):
    effective = {key: value for key, value in algorithm.items() if key != "config_sha256"}
    payload = dict(
        version=1,
        algorithm=effective,
        tie=["-score", "citation_id"],
        neighbors=["forward_refers_first", "-pool_score", "citation_id"],
        seed_factor=0.60,
        forward_bonus=0.05,
        edge_bonus=dict(REFERS_TO=0.30, GUIDES=0.25, PARENT_OF=0.15),
    )
    return digest(dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def baseline():
    config = dict(
        name="BASELINE",
        version="v1",
        label_weight=0.7,
        bm25_weight=0.3,
        seed_k=3,
        final_k=8,
        query_expansion=False,
        expansion_policy_id=None,
        graph=dict(
            modes=["OFF", "ON"],
            hops=1,
            max_neighbors_per_seed=4,
            max_children_per_seed=2,
            min_baseline_backups=0,
            stem_unfold=False,
            unfold_guides=False,
        ),
        rrf=None,
        embedding=None,
        reranker=None,
    )
    return dict(config, config_sha256=config_hash(config))


@dataclass(frozen=True)
class Corpus:
    metadata: dict
    known: frozenset[str]
    active: frozenset[str]
    as_of: date


def corpus_pin(as_of: date, *, version="v2", root=ROOT):
    from app.legal.corpus_loader import load_corpus

    folder = root / "data" / {"v2": "legal_corpus_v2_draft", "v3": "legal_corpus_v3_draft"}[version]
    corpus = load_corpus(folder, allow_draft=version == "v3")
    known = frozenset(p.citation_id for p in corpus.provisions)
    active = frozenset(
        p.citation_id
        for p in corpus.provisions
        if p.effective_from <= as_of and (p.effective_to is None or as_of <= p.effective_to)
    )
    hashes = {
        Path(name).stem + "_sha256": digest((folder / name).read_bytes())
        for name in ("manifest.yaml", "provisions.jsonl", "label_map.yaml", "edges.jsonl")
    }
    metadata = dict(
        version=corpus.corpus_version,
        graph_version=corpus.graph_version,
        release_status=corpus.release_status,
        provision_count=len(corpus.provisions),
        active_provision_count=len(active),
        edge_count=len(corpus.edges),
        **hashes,
    )
    return Corpus(metadata, known, active, as_of)


@dataclass(frozen=True)
class Query:
    case_id: str
    source_group_id: str | None
    label_source: str
    labels: tuple[str, ...]


@dataclass(frozen=True)
class Plan:
    run: dict
    dataset: dict
    environment: dict
    algorithm: dict
    corpus: Corpus
    queries: tuple[Query, ...]
    targets: dict[str, str]
    allowed_ids: frozenset[str]
    independent: bool = False
    share_quality: bool = False
    required_resources: tuple[str, ...] = ()
    n2_27: bool = False
    doc_pair: tuple[str, str] | None = None


def lock_plan(
    *,
    run,
    dataset,
    environment,
    queries,
    targets,
    allowed_ids,
    query_bytes,
    reference_bytes=None,
    corpus_version="v2",
    algorithm=None,
    **policy,
):
    """Capture actual bytes before measurement. Retain only hashes and approved IDs."""
    from copy import deepcopy
    from subprocess import check_output

    def git(*args):
        return check_output(["git", *args], cwd=ROOT).strip()

    corpus = corpus_pin(date.fromisoformat(run["analysis_date"]), version=corpus_version)
    run = dict(
        run,
        source_sha256=source_hash(),
        git_commit=git("rev-parse", "HEAD").decode("ascii"),
        working_tree_dirty=bool(git("status", "--porcelain")),
    )
    dataset = dict(
        dataset,
        query_sha256=digest(query_bytes),
        reference_sha256=None if reference_bytes is None else digest(reference_bytes),
        case_count=len(queries),
    )
    config = baseline() if algorithm is None else dict(algorithm, config_sha256=config_hash(algorithm))
    return deepcopy(
        Plan(
            run,
            dataset,
            environment,
            config,
            corpus,
            tuple(queries),
            targets,
            frozenset(allowed_ids),
            **policy,
        )
    )
