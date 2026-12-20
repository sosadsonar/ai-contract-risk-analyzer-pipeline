"""Dev only. Prebuild one lexical index for the active snapshot, never cache queries."""

from dataclasses import dataclass

from app.clause.taxonomy import validate_labels
from app.legal.baseline_retriever import BaselineCandidate, BaselineResult, BaselineRetriever, _tokens
from rank_bm25 import BM25Okapi


@dataclass(frozen=True)
class Variant:
    weight: float = 0.7
    fusion: bool = False
    title: bool = False
    other: bool = False
    backups: int = 0
    expansion: str = ""
    precompute: bool = False


GRID = {
    "bm25": Variant(0),
    "labels": Variant(1),
    "half": Variant(0.5),
    "lex70": Variant(0.3),
    "rrf": Variant(fusion=True),
    "title": Variant(title=True),
    "lex_title": Variant(0.3, title=True),
    "lex_n2": Variant(0.3, other=True),
    "combined": Variant(0.3, title=True, other=True),
    "rrf_title": Variant(fusion=True, title=True),
}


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


class Experiment(BaselineRetriever):
    def __init__(self, corpus, variant, n2=None):
        super().__init__(corpus)
        self.variant = variant
        self.n2 = n2
        self.indexes = {}

    def index(self, day):
        if day not in self.indexes:
            active = {p.citation_id: p for p in self._effective(day)}
            parents = {":".join(p.parent_path[:-1]) for p in active.values() if len(p.parent_path) > 2}
            index = BM25Okapi([_tokens(index_text(p, active, self.variant.title)) or [""] for p in active.values()]) if active else None
            if index and self.variant.precompute:
                index = TermScores(index)
            self.indexes[day] = active, parents, index
        return self.indexes[day]

    def retrieve(self, text, clause_labels, *, as_of):
        validate_labels(clause_labels)
        v = self.variant
        if v.other and clause_labels[0] == "OTHER":
            return self.n2.retrieve(text, clause_labels, as_of=as_of)
        active, parents, index = self.index(as_of)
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
        for pos, k in enumerate(sorted(combined, key=lambda k: (-combined[k], k))[:8], 1):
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


GRID.update({mode: Variant(expansion=mode) for mode in ("context", "hint", "keywords")})


def expand(text, labels, context, mode):
    import re

    from app.legal.data_graph import can_extend_query_labels

    q = " ".join(text.casefold().split())
    if mode == "context" and "thử việc" in q and not re.search(r"đại học|cao đẳng|chức danh|vị trí", q):
        # One unambiguous job description in this masked Clause Graph only.
        jobs = {
            m.group(0)
            for part in context
            if (m := re.search(r"\b(?:chức danh|vị trí|chức vụ)\s*(?:công việc)?\s*[:\-]\s*[^.;\n]{2,100}", part.casefold()))
        }
        if len(jobs) == 1:
            text += " " + next(iter(jobs))
    elif mode in ("hint", "keywords") and can_extend_query_labels(labels):
        if re.search(r"\b(?:không|chưa|cấm|bản sao|đối chiếu|hoàn trả)\b", q):
            return text, labels
        if re.search(r"\bgiữ bản (?:gốc|chính) (?:văn bằng|bằng tốt nghiệp|chứng chỉ|giấy tờ tùy thân)\b", q) or (
            re.search(r"\bgiao bản (?:gốc|chính) (?:văn bằng|bằng tốt nghiệp|chứng chỉ|giấy tờ tùy thân)\b.{0,60}\bgiữ\b", q)
        ):
            if mode == "hint" and "WORKING_CONDITIONS" not in labels:
                labels = (*labels, "WORKING_CONDITIONS")
            if mode == "keywords":
                text += " giữ bản chính giấy tờ tùy thân văn bằng chứng chỉ"
    return text, labels


GRID.update(
    reserve1=Variant(backups=1),
    reserve2=Variant(backups=2),
    rrf1=Variant(fusion=True, backups=1),
    rrf2=Variant(fusion=True, backups=2),
    combined1=Variant(0.3, title=True, other=True, backups=1),
    combined2=Variant(0.3, title=True, other=True, backups=2),
    lex2=Variant(0.3, backups=2),
    n2mix2=Variant(0.3, other=True, backups=2),
)
GRID.update(
    rrf_n2=Variant(fusion=True, other=True),
    rrf_n2_2=Variant(fusion=True, other=True, backups=2),
    rrf_title2=Variant(fusion=True, title=True, backups=2),
)
GRID.update(cached=Variant(), candidate=Variant(fusion=True, title=True, other=True, backups=2))

GRID["candidate_fast"] = Variant(fusion=True, title=True, other=True, backups=2, precompute=True)
