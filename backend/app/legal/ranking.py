"""Shared lexical and semantic ranking for the API and offline evaluation."""

from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.clause.taxonomy import validate_labels
from app.legal.baseline_retriever import BaselineCandidate, BaselineResult, BaselineRetriever, _tokens


@dataclass(frozen=True)
class Variant:
    weight: float = 0.7
    fusion: bool = False
    title: bool = False
    other: bool = False
    backups: int = 0
    expansion: str = ""
    precompute: bool = False


def rrf(*branches):
    """At most 15 distinct positive IDs per branch. Missing votes contribute zero."""
    votes = {}
    for branch in branches:
        seen = set()
        for key, value in sorted(branch, key=lambda x: (-x[1], x[0])):
            if value <= 0 or len(seen) == 15:
                break
            if key not in seen:
                seen.add(key)
                votes[key] = votes.get(key, 0) + 1 / (60 + len(seen))
    return {k: v * 61 / len(branches) for k, v in votes.items()}


def index_text(p, active, title):
    if title and len(p.parent_path) > 2:
        head = active.get(":".join(p.parent_path[:2]))
        if head and (head.document_id, head.article, head.version) == (p.document_id, p.article, p.version):
            first = head.content.strip().splitlines()[0]
            if first.startswith("Điều ") and first not in p.content:
                return first + " " + p.content
    return p.content


class TermScores:
    """Static BM25 contributions for legal vocabulary only. Sum in original token order."""

    def __init__(self, index):
        self.size = index.corpus_size
        self.terms = {word: index.get_scores([word]) for word in index.idf}

    def get_scores(self, tokens):
        import numpy as np

        scores = np.zeros(self.size)
        for token in tokens:
            if token in self.terms:
                scores += self.terms[token]
        return scores


class RankedRetriever(BaselineRetriever):
    def __init__(self, corpus, variant, n2=None, *, allow_draft=False):
        super().__init__(corpus, allow_draft=allow_draft)
        self.variant = variant
        self.n2 = n2
        self.indexes = {}

    def index(self, day, allowed_doc_ids=None):
        cache_key = (day, frozenset(allowed_doc_ids) if allowed_doc_ids is not None else None)
        cached = self.indexes.get(cache_key)
        if cached is None:
            active = {p.citation_id: p for p in self._effective(day, allowed_doc_ids=allowed_doc_ids)}
            parents = {":".join(p.parent_path[:-1]) for p in active.values() if len(p.parent_path) > 2}
            index = BM25Okapi([_tokens(index_text(p, active, self.variant.title)) or [""] for p in active.values()]) if active else None
            if index and self.variant.precompute:
                index = TermScores(index)
            # The server can see many analysis dates. Retain only the current law snapshot.
            snapshot = active, parents, index
            self.indexes = {cache_key: snapshot}
            return snapshot
        return cached

    def retrieve(self, text, clause_labels, *, as_of, allowed_doc_ids=None):
        validate_labels(clause_labels)
        v = self.variant
        if v.other and clause_labels[0] == "OTHER":
            return self.n2.retrieve(text, clause_labels, as_of=as_of, allowed_doc_ids=allowed_doc_ids)
        active, parents, index = self.index(as_of, allowed_doc_ids=allowed_doc_ids)
        if not active:
            return BaselineResult((), ())
        scores = index.get_scores(_tokens(text))
        peak = max(scores, default=0)
        lex = {k: float(max(0, s) / peak) if peak > 0 and k not in parents else 0.0 for k, s in zip(active, scores, strict=True)}
        maps = [self._corpus.label_map.get(label, {}) for label in clause_labels]
        labels = {k: max(m.get(k, 0.0) for m in maps) for k in active}
        if v.fusion:
            combined = rrf(labels.items(), lex.items())
        else:
            combined = {k: v.weight * labels[k] + round(1 - v.weight, 2) * lex[k] for k in active}
        pool = []
        for pos, k in enumerate(sorted(combined, key=lambda k: (-combined[k], k))[:self.final_k], 1):
            p = active[k]
            origin = "SEED_LABEL" if labels[k] and v.weight else "SEED_LEXICAL"
            pool.append(
                BaselineCandidate(
                    k,
                    p.content,
                    p.document_name,
                    p.article,
                    p.version,
                    p.effective_from,
                    p.effective_to,
                    origin if pos <= 3 else "BASELINE_BACKUP",
                    pos,
                    combined[k],
                    lex[k],
                )
            )
        return BaselineResult(tuple(pool), tuple(pool[:3]))


CANDIDATE_FAST = Variant(fusion=True, title=True, other=True, backups=2, precompute=True)


class Hybrid:
    def __init__(self, base, mode, hits, error, allowed_doc_ids=None):
        self.base = base
        self.final_k = base.final_k
        self.has_active = base.has_active
        self.mode = mode
        self.hits = hits
        self.error = error
        self.allowed_doc_ids = allowed_doc_ids

    def retrieve(self, text, clause_labels, *, as_of):
        if self.error:
            return self.base.retrieve(text, clause_labels, as_of=as_of, allowed_doc_ids=self.allowed_doc_ids)
        if self.mode == "dense":
            order = [k for k, _ in self.hits]
            scores = dict(self.hits)
        else:
            pool = self.base.retrieve(text, clause_labels, as_of=as_of, allowed_doc_ids=self.allowed_doc_ids).baseline_pool
            ids = [p.citation_id for p in pool]
            scores = rrf([(k, 8 - i) for i, k in enumerate(ids)], self.hits)
            fixed = ids[:3] if self.mode == "protected" else []
            order = fixed + sorted(scores.keys() - set(fixed), key=lambda k: (-scores[k], k))
        active = {p.citation_id: p for p in self.base._effective(as_of, allowed_doc_ids=self.allowed_doc_ids)}
        candidates = []
        for rank, key in enumerate(order[:8], 1):
            p = active[key]
            candidates.append(
                BaselineCandidate(
                    key,
                    p.content,
                    p.document_name,
                    p.article,
                    p.version,
                    p.effective_from,
                    p.effective_to,
                    "SEED_LEXICAL" if rank <= 3 else "BASELINE_BACKUP",
                    rank,
                    scores[key],
                    0.0,
                )
            )
        return BaselineResult(tuple(candidates), tuple(candidates[:3]))
