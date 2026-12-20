"""Dev experiment grid. Runtime and benchmarks share scoring code."""

from app.legal.ranking import CANDIDATE_FAST, RankedRetriever, TermScores, Variant, index_text, rrf

Experiment = RankedRetriever
__all__ = ["GRID", "Experiment", "TermScores", "Variant", "expand", "index_text", "rrf"]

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

GRID["candidate_fast"] = CANDIDATE_FAST
