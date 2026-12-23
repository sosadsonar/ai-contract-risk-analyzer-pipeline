"""One-hop legal graph index: canonical hierarchy and reviewer-verified edges.

C-13(a) builds adjacency only. C-13(b) ranking, caps and runtime fallback are
separate to keep the graph index auditable before it affects retrieval.
"""

import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any, Sequence

from app.domain.errors import LegalCorpusConflict
from app.legal.baseline_retriever import BaselineCandidate, BaselineRetriever, _tokens
from app.legal.corpus_loader import LegalCorpus, LegalProvision
from app.legal.corpus_validator import validate_corpus


@dataclass(frozen=True)
class GraphRelation:
    from_citation_id: str
    to_citation_id: str
    edge_type: str
    origin: str


@dataclass(frozen=True)
class GraphNeighbor:
    citation_id: str
    edge_type: str
    origin: str
    direction: str  # FORWARD = outgoing, REVERSE = incoming


class DataGraph:
    """Build from validated records; suggestions never enter the adjacency index."""

    def __init__(self, corpus: LegalCorpus, *, allow_draft: bool = False) -> None:
        validate_corpus(corpus)
        if corpus.release_status != "APPROVED" and not allow_draft:
            raise LegalCorpusConflict("data graph: corpus awaits Data/Legal reviewer sign-off")

        self._versions = defaultdict(list)
        for provision in corpus.provisions:
            self._versions[provision.citation_id].append(provision)
        citation_ids = set(self._versions)

        structural = set()
        for provision in corpus.provisions:
            parent = ":".join(provision.parent_path[:-1])
            if parent in citation_ids:
                structural.add(GraphRelation(parent, provision.citation_id, "PARENT_OF", "AUTO"))

        verified = {
            GraphRelation(edge.from_citation_id, edge.to_citation_id, edge.edge_type, edge.origin)
            for edge in corpus.edges
        }
        self.relations = tuple(sorted(
            structural | verified,
            key=lambda edge: (edge.from_citation_id, edge.to_citation_id, edge.edge_type),
        ))
        adjacency = defaultdict(list)
        for relation in self.relations:
            adjacency[relation.from_citation_id].append(GraphNeighbor(
                relation.to_citation_id, relation.edge_type, relation.origin, "FORWARD",
            ))
            adjacency[relation.to_citation_id].append(GraphNeighbor(
                relation.from_citation_id, relation.edge_type, relation.origin, "REVERSE",
            ))
        self._adjacency = {
            citation_id: tuple(sorted(neighbors, key=lambda n: (n.edge_type, n.citation_id, n.direction)))
            for citation_id, neighbors in adjacency.items()
        }
        self._idf_cache: dict[date, dict[str, float]] = {}

    def _active(
        self,
        citation_id: str,
        as_of: date,
        allowed_doc_ids: frozenset[str] | None = None,
    ) -> bool:
        return any(
            p.effective_from <= as_of
            and (p.effective_to is None or as_of <= p.effective_to)
            and (allowed_doc_ids is None or p.document_id in allowed_doc_ids)
            for p in self._versions.get(citation_id, ())
        )

    def neighbors(
        self,
        citation_id: str,
        *,
        as_of: date,
        allowed_doc_ids: frozenset[str] | None = None,
    ) -> tuple[GraphNeighbor, ...]:
        """Both traversal directions, restricted to effective (and Venn-allowed) endpoints at analysis date."""
        if not isinstance(as_of, date) or isinstance(as_of, datetime):
            raise ValueError("data graph: as_of must be a date")
        if not isinstance(citation_id, str) or not self._active(citation_id, as_of, allowed_doc_ids):
            return ()
        return tuple(
            item for item in self._adjacency.get(citation_id, ())
            if self._active(item.citation_id, as_of, allowed_doc_ids)
        )

    def supersession_chain(self, citation_id: str) -> tuple[GraphRelation, ...]:
        """Return verified REPLACES/AMENDS relations involving `citation_id` across eras."""
        if not isinstance(citation_id, str):
            return ()
        return tuple(
            rel for rel in self.relations
            if rel.edge_type in {"REPLACES", "AMENDS"}
            and (rel.from_citation_id == citation_id or rel.to_citation_id == citation_id)
        )

    def _active_provision(self, citation_id: str, as_of: date) -> LegalProvision:
        """Return the single active provision version at `as_of`, raising on ambiguity."""
        active = [
            p for p in self._versions[citation_id]
            if p.effective_from <= as_of
            and (p.effective_to is None or as_of <= p.effective_to)
        ]
        if len(active) != 1:
            raise LegalCorpusConflict("data graph: ambiguous active neighbor version")
        return active[0]

    def _candidate_for(
        self,
        citation_id: str,
        pool_by_id: dict[str, BaselineCandidate],
        edge_type: str,
        as_of: date,
    ) -> BaselineCandidate:
        """Return the pool candidate if present, else construct a graph candidate."""
        candidate = pool_by_id.get(citation_id)
        if candidate is not None:
            return candidate
        provision = self._active_provision(citation_id, as_of)
        return BaselineCandidate(
            citation_id=provision.citation_id,
            content=provision.content,
            document_name=provision.document_name,
            article=provision.article,
            version=provision.version,
            effective_from=provision.effective_from,
            effective_to=provision.effective_to,
            origin=f"GRAPH_{edge_type}",
            rank=0,
            baseline_score=0.0,
            bm25_normalized=0.0,
        )

    def _idf_weights(self, as_of: date) -> dict[str, float]:
        """Compute and cache BM25-style IDF weights across provisions effective at `as_of`."""
        cached = self._idf_cache.get(as_of)
        if cached is not None:
            return cached
        doc_freq: Counter[str] = Counter()
        active_count = 0
        for citation_id in self._versions:
            if not self._active(citation_id, as_of):
                continue
            provision = self._active_provision(citation_id, as_of)
            active_count += 1
            for token in set(_tokens(provision.content)):
                doc_freq[token] += 1
        weights = {
            token: math.log((active_count - count + 0.5) / (count + 0.5) + 1.0)
            for token, count in doc_freq.items()
        }
        self._idf_cache[as_of] = weights
        return weights

    def _unfold_stem_children(
        self,
        stem_candidate: BaselineCandidate,
        stem_score: float,
        seed_ids: set[str],
        pass1_ids: set[str],
        unfolded_child_ids: set[str],
        pool_by_id: dict[str, BaselineCandidate],
        query_tokens: set[str],
        idf: dict[str, float],
        stem_child_cap: int,
        remaining_query_budget: int,
        as_of: date,
        graph_candidates: dict[str, tuple[float, BaselineCandidate]],
        telemetry: dict[str, Any],
        allow_guided_clause: bool = False,
        allowed_doc_ids: frozenset[str] | None = None,
    ) -> int:
        """Unfold up to `stem_child_cap` new children under one deduplicated REFERS_TO colon stem."""
        if remaining_query_budget <= 0 or (
            not stem_candidate.content.rstrip().endswith(":") and not allow_guided_clause
        ):
            return 0
        stem_id = stem_candidate.citation_id
        candidate_children = []
        for n in self.neighbors(stem_id, as_of=as_of, allowed_doc_ids=allowed_doc_ids):
            telemetry["ops_count"] += 1
            if n.edge_type != "PARENT_OF" or n.direction != "FORWARD":
                continue
            telemetry["stem_children_examined"] += 1
            if (
                n.citation_id == stem_id
                or n.citation_id in seed_ids
                or n.citation_id in pass1_ids
                or n.citation_id in unfolded_child_ids
            ):
                telemetry["dedupe_skipped"] += 1
                continue
            candidate_children.append(n)
        if not candidate_children:
            return 0

        ranked_children: list[tuple[int, float, float, str, BaselineCandidate]] = []
        for child_neighbor in candidate_children:
            child_cand = self._candidate_for(
                child_neighbor.citation_id, pool_by_id, "PARENT_OF", as_of
            )
            child_tokens = set(_tokens(child_cand.content))
            if query_tokens and child_tokens:
                total_idf = sum(idf.get(tok, 0.0) for tok in child_tokens)
                matched_idf = sum(idf.get(tok, 0.0) for tok in (query_tokens & child_tokens))
                idf_coverage = round(matched_idf / total_idf, 6) if total_idf > 0.0 else 0.0
            else:
                idf_coverage = 0.0
            in_pool = 1 if child_neighbor.citation_id in pool_by_id else 0
            pool_score = pool_by_id[child_neighbor.citation_id].baseline_score if in_pool else 0.0
            ranked_children.append(
                (in_pool, idf_coverage, pool_score, child_cand.citation_id, child_cand)
            )
        ranked_children.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))

        allow = min(stem_child_cap, remaining_query_budget)
        added_for_stem = 0
        for offset_idx, (_, _, _, _, child_cand) in enumerate(ranked_children[:allow], 1):
            child_score = stem_score - 0.005 * offset_idx
            prior = graph_candidates.get(child_cand.citation_id)
            if prior is None or child_score > prior[0]:
                graph_candidates[child_cand.citation_id] = (child_score, child_cand)
            unfolded_child_ids.add(child_cand.citation_id)
            added_for_stem += 1
        if added_for_stem > 0:
            telemetry["depth_reached"] = max(telemetry["depth_reached"], 2)
            telemetry["stems_unfolded"] += 1
            telemetry["stem_children_added"] += added_for_stem
            telemetry["per_stem_added"][stem_id] = added_for_stem
        return added_for_stem

    def expand(
        self,
        seeds: Sequence[BaselineCandidate],
        pool: Sequence[BaselineCandidate],
        cfg: Any,
        *,
        as_of: date,
        query_text: str = "",
        audit: dict[str, Any] | None = None,
        allowed_doc_ids: frozenset[str] | None = None,
    ) -> tuple[BaselineCandidate, ...]:
        """Keep one-hop defaults; depth-2 stem experiments require explicit opt-in (OI-09 stays closed)."""
        import time

        t_start = time.perf_counter()
        final_k = cfg.RETRIEVAL_FINAL_K
        neighbor_cap = cfg.GRAPH_MAX_NEIGHBORS_PER_SEED
        child_cap = cfg.GRAPH_MAX_CHILDREN_PER_SEED
        raw_stem_child_cap = getattr(cfg, "GRAPH_MAX_STEM_CHILDREN_PER_STEM", None)
        stem_child_cap = child_cap if raw_stem_child_cap is None else raw_stem_child_cap
        raw_query_stem_cap = getattr(cfg, "GRAPH_MAX_STEM_CHILDREN_PER_QUERY", None)
        baseline_reserve = getattr(cfg, "GRAPH_MIN_BASELINE_BACKUPS", 0)
        unfold_stems = getattr(cfg, "GRAPH_STEM_UNFOLD_ENABLED", False)
        unfold_guides = getattr(cfg, "GRAPH_UNFOLD_GUIDED_CLAUSES", False)
        if (
            isinstance(baseline_reserve, bool) or not isinstance(baseline_reserve, int)
            or baseline_reserve < 0
            or not isinstance(unfold_guides, bool) or not isinstance(unfold_stems, bool)
        ):
            raise ValueError("data graph: invalid opt-in reserve or guided-clause setting")

        required_positive = [final_k, neighbor_cap, child_cap, stem_child_cap]
        if raw_query_stem_cap is not None:
            required_positive.append(raw_query_stem_cap)
        if any(isinstance(cap, bool) or not isinstance(cap, int) or cap < 1 for cap in required_positive):
            raise ValueError("data graph: retrieval and graph caps must be positive integers")
        if baseline_reserve > final_k:
            raise ValueError("data graph: baseline reserve exceeds final-K")

        pool_by_id: dict[str, BaselineCandidate] = {}
        dedupe_skipped = 0
        for item in pool:
            prior_pool = pool_by_id.get(item.citation_id)
            if prior_pool is None:
                pool_by_id[item.citation_id] = item
            else:
                dedupe_skipped += 1
                if item.baseline_score > prior_pool.baseline_score:
                    pool_by_id[item.citation_id] = item

        raw_seeds = tuple(seeds)
        if len(raw_seeds) > final_k:
            raise ValueError("data graph: seeds cannot exceed retrieval final_k")
        if any(seed.citation_id not in pool_by_id for seed in raw_seeds):
            raise ValueError("data graph: seed must be in baseline pool")

        unique_seeds: list[BaselineCandidate] = []
        seed_ids: set[str] = set()
        for seed in raw_seeds:
            if seed.citation_id in seed_ids:
                dedupe_skipped += 1
                continue
            seed_ids.add(seed.citation_id)
            unique_seeds.append(seed)

        query_stem_cap = (
            raw_query_stem_cap
            if raw_query_stem_cap is not None
            else max(0, final_k - len(unique_seeds))
        )

        graph_candidates: dict[str, tuple[float, BaselineCandidate]] = {}
        unique_stems: dict[str, tuple[float, BaselineCandidate]] = {}
        guided_stem_ids: set[str] = set()
        edge_bonus = {"REFERS_TO": 0.30, "AMENDS": 0.28, "GUIDES": 0.25, "PARENT_OF": 0.15, "REPLACES": 0.0}
        telemetry: dict[str, Any] = {
            "depth_reached": 0,
            "neighbors_examined": 0,
            "neighbors_accepted": 0,
            "direct_children_accepted": 0,
            "stems_discovered": 0,
            "stems_unfolded": 0,
            "stem_children_examined": 0,
            "stem_children_added": 0,
            "per_stem_added": {},
            "dedupe_skipped": dedupe_skipped,
            "ops_count": 0,
        }

        # Depth 1: bounded 1-hop expansion per unique seed
        for seed in unique_seeds:
            neighbors = list(self.neighbors(seed.citation_id, as_of=as_of, allowed_doc_ids=allowed_doc_ids))
            neighbors.sort(key=lambda n: (
                0 if (n.edge_type == "REFERS_TO" and n.direction == "FORWARD") else 1,
                -pool_by_id[n.citation_id].baseline_score if n.citation_id in pool_by_id else 0.0,
                n.citation_id,
            ))
            children = 0
            used = 0
            for neighbor in neighbors:
                telemetry["ops_count"] += 1
                if used >= neighbor_cap:
                    break
                telemetry["neighbors_examined"] += 1
                if neighbor.citation_id in seed_ids or neighbor.citation_id == seed.citation_id:
                    telemetry["dedupe_skipped"] += 1
                    continue
                candidate = self._candidate_for(
                    neighbor.citation_id, pool_by_id, neighbor.edge_type, as_of
                )
                if neighbor.edge_type == "PARENT_OF" and neighbor.direction == "FORWARD":
                    if children >= child_cap:
                        continue
                    children += 1
                    telemetry["direct_children_accepted"] += 1
                used += 1
                telemetry["neighbors_accepted"] += 1
                telemetry["depth_reached"] = max(telemetry["depth_reached"], 1)
                direction_bonus = 0.05 if neighbor.direction == "FORWARD" else 0.0
                score = 0.60 * seed.baseline_score + edge_bonus[neighbor.edge_type] + direction_bonus
                prior = graph_candidates.get(candidate.citation_id)
                if prior is None:
                    graph_candidates[candidate.citation_id] = (score, candidate)
                else:
                    telemetry["dedupe_skipped"] += 1
                    if score > prior[0]:
                        graph_candidates[candidate.citation_id] = (score, candidate)
                guided = (
                    unfold_guides and bool(query_text.strip())
                    and neighbor.edge_type == "GUIDES" and neighbor.direction == "FORWARD"
                )
                if guided:
                    guided_stem_ids.add(candidate.citation_id)
                if guided or (neighbor.edge_type == "REFERS_TO" and candidate.content.rstrip().endswith(":")):
                    prior_stem = unique_stems.get(candidate.citation_id)
                    if prior_stem is None or score > prior_stem[0]:
                        unique_stems[candidate.citation_id] = (score, candidate)

        # Depth 2: deduplicated bounded unfolding of colon-ending REFERS_TO stems
        telemetry["stems_discovered"] = len(unique_stems)
        guided_children = []
        if unfold_stems and unique_stems and query_stem_cap > 0:
            pass1_ids = set(graph_candidates.keys())
            unfolded_child_ids: set[str] = set()
            query_tokens = set(_tokens(query_text))
            idf = self._idf_weights(as_of) if query_tokens else {}
            for stem_id, (stem_score, stem_cand) in sorted(
                unique_stems.items(), key=lambda kv: (-kv[1][0], kv[0])
            ):
                remaining = query_stem_cap - telemetry["stem_children_added"]
                if remaining <= 0:
                    break
                previous_children = set(unfolded_child_ids)
                self._unfold_stem_children(
                    stem_cand,
                    stem_score,
                    seed_ids,
                    pass1_ids,
                    unfolded_child_ids,
                    pool_by_id,
                    query_tokens,
                    idf,
                    stem_child_cap,
                    remaining,
                    as_of,
                    graph_candidates,
                    telemetry,
                    allow_guided_clause=stem_id in guided_stem_ids,
                    allowed_doc_ids=allowed_doc_ids,
                )
                if stem_id in guided_stem_ids:
                    added = unfolded_child_ids - previous_children
                    if added:
                        # Keep one query-ranked direct point with its guiding
                        # clause, subject to the same final-K budget.
                        best = min(added, key=lambda cid: (-graph_candidates[cid][0], cid))
                        guided_children.append(graph_candidates[best][1])

        backups: list[BaselineCandidate] = []
        seen_backups: set[str] = set()
        for item in pool:
            if (
                item.citation_id in seed_ids
                or item.citation_id in graph_candidates
                or item.citation_id in seen_backups
            ):
                continue
            seen_backups.add(item.citation_id)
            backups.append(pool_by_id[item.citation_id])

        merged = [(item.baseline_score, item.citation_id, item) for item in backups]
        merged.extend((score, item.citation_id, item) for score, item in graph_candidates.values())
        merged.sort(key=lambda row: (-row[0], row[1]))
        # Opt-in: preserve a small number of the original highest-ranked backups.
        # Reserve after seeds, then fill from the same bounded graph merge; do not
        # select by case ID, expected citation, user role or oracle.
        reserve = []
        reserve_ids = set(seed_ids)
        for item in pool:
            if len(reserve) >= min(baseline_reserve, max(0, final_k - len(unique_seeds))):
                break
            if item.citation_id not in reserve_ids:
                reserve.append(pool_by_id[item.citation_id])
                reserve_ids.add(item.citation_id)
        guided_reserve = []
        for item in guided_children:
            if len(unique_seeds) + len(reserve) + len(guided_reserve) >= final_k:
                break
            if item.citation_id not in reserve_ids:
                guided_reserve.append(item)
                reserve_ids.add(item.citation_id)
        result = tuple((*unique_seeds, *reserve, *guided_reserve, *(row[2] for row in merged if row[1] not in reserve_ids)))[:final_k]
        telemetry["baseline_backups_reserved"] = len(reserve)
        telemetry["guided_children_reserved"] = len(guided_reserve)
        telemetry["elapsed_ms"] = round((time.perf_counter() - t_start) * 1000.0, 3)
        if audit is not None:
            audit.clear()
            audit.update(telemetry)
        return tuple(replace(item, rank=position) for position, item in enumerate(result, 1))


def can_extend_query_labels(labels: Sequence[str]) -> bool:
    """Keep OI-10 and the classifier label budget during Dev query expansion."""
    from app.clause.taxonomy import MAX_LABELS_PER_CLAUSE, OTHER_LABEL

    return OTHER_LABEL not in labels and 0 < len(labels) < MAX_LABELS_PER_CLAUSE


def get_candidates(
    retriever: BaselineRetriever,
    graph: DataGraph | None,
    masked_text: str,
    labels: Sequence[str],
    analysis_date: date,
    cfg: Any,
    *,
    allowed_doc_ids: frozenset[str] | None = None,
) -> tuple[tuple[BaselineCandidate, ...], bool]:
    """Retrieve a baseline pool, optionally graph-expand it, and safely fallback."""
    if cfg.RETRIEVAL_FINAL_K != retriever.final_k:
        raise ValueError("data graph: RETRIEVAL_FINAL_K must match baseline retriever")
    if getattr(cfg, "APP_ENV", None) == "dev" and getattr(cfg, "DEV_LLM_PROVIDER", None) == "local":
        expanded = _dev_wage_exit_query(masked_text)
        if expanded != masked_text and retriever.has_active("BLLD2019:art35:cl2:ptb", analysis_date):
            masked_text = expanded
            if "TERMINATION" not in labels and can_extend_query_labels(labels):
                labels = [*labels, "TERMINATION"]
            if (_invokes_force_majeure(masked_text)
                    and retriever.has_active("BLLD2019:art97:cl4", analysis_date)):
                masked_text += " trả lương chậm biện pháp khắc phục không thể trả lương đúng hạn"
                if "COMPENSATION_BENEFITS" not in labels and can_extend_query_labels(labels):
                    labels = [*labels, "COMPENSATION_BENEFITS"]
    if allowed_doc_ids is not None:
        try:
            baseline = retriever.retrieve(masked_text, labels, as_of=analysis_date, allowed_doc_ids=allowed_doc_ids)
        except TypeError:
            baseline = retriever.retrieve(masked_text, labels, as_of=analysis_date)
    else:
        baseline = retriever.retrieve(masked_text, labels, as_of=analysis_date)
    if graph is None or not getattr(cfg, "DATA_GRAPH_ENABLED", True):
        return baseline.baseline_pool, False
    try:
        return graph.expand(
            baseline.seeds,
            baseline.baseline_pool,
            cfg,
            as_of=analysis_date,
            query_text=masked_text,
            allowed_doc_ids=allowed_doc_ids,
        ), False
    except Exception:
        return baseline.baseline_pool, True


def _dev_wage_exit_query(text: str) -> str:
    """Expand masked worker-exit queries only. No IDs or changes to the classified labels."""
    q = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    if not re.search(r"\b(?:người lao động|nhân viên|nlđ|công nhân)\b", q):
        return text
    if not re.search(r"\b(?:nghỉ việc|thôi việc|nghỉ ngang|chấm dứt)\b", q):
        return text
    if re.search(
        r"hai bên (?:cùng )?(?:đồng ý|thỏa thuận|thống nhất)|cho (?:nhân viên|người lao động|nlđ) nghỉ|"
        r"(?:công ty|doanh nghiệp|nsdlđ|người sử dụng lao động) (?:được |có quyền )?(?:đơn phương )?chấm dứt|"
        r"không (?:bị |còn )?(?:nợ|chậm|khất) (?:trả )?(?:tiền )?lương", q
    ):
        return text
    if not re.search(
        r"\b(?:(?:nợ|khất|chậm trả|chậm|trả thiếu|không được trả đủ|không trả đủ) (?:tiền )?lương|"
        r"(?:tiền )?lương (?:bị )?(?:thanh toán |trả )?(?:chậm|muộn|trễ|không đúng (?:hạn|thời hạn))|"
        r"không (?:được trả|nhận được) (?:tiền )?lương đúng (?:hạn|hẹn)|giữ lại (?:một phần )?(?:tiền )?lương)\b", q
    ):
        return text
    return text + " không được trả đủ lương hoặc trả lương không đúng thời hạn"


def _invokes_force_majeure(text: str) -> bool:
    phrase = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    return "bất khả kháng" in phrase and not re.search(
        r"không (?:(?:phải )?do |có (?:sự kiện |lý do )?|vì (?:lý do )?|phải là )?bất khả kháng", phrase
    )
