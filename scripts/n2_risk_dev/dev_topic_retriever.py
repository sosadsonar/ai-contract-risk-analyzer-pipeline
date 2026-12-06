"""Dev-only topic scope for closed, unambiguous synthetic query profiles."""

import re
import unicodedata
from dataclasses import replace

from app.legal.baseline_retriever import BaselineResult

_NOTICE = re.compile(r"báo trước")
_EMPLOYEE_NOTICE = re.compile(r"người lao động[^.!?\n]{0,80}báo trước")
_EMPLOYER_NOTICE = re.compile(r"(?:người sử dụng lao động|nsdlđ|công ty)[^.!?\n]{0,60}(?:phải |sẽ )?báo trước")
_PROBATION = re.compile(r"thử việc")
_PROBATION_PAY = re.compile(r"lương thử việc[^.!?\n]{0,45}\d{1,3}\s*%")
_FINE = re.compile(r"phạt\s+(?:tiền|\d)|cắt lương")
_OTHER_TOPICS = re.compile(
    r"làm thêm|tăng ca|lương tối thiểu vùng|bảo hiểm|nghỉ phép|khấu trừ|bồi thường|nội quy thử việc"
)


def query_topic(text: str) -> str | None:
    """Resolve a single narrow topic, or keep the original pool for review."""
    text = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    notice, probation, fine = (bool(pattern.search(text)) for pattern in (_NOTICE, _PROBATION, _FINE))
    if sum((notice, probation, fine)) != 1 or _OTHER_TOPICS.search(text):
        return None
    if notice and "đơn phương chấm dứt" in text and _EMPLOYEE_NOTICE.search(text) and not _EMPLOYER_NOTICE.search(text):
        return "employee_notice"
    if probation and "cao đẳng" in text and _PROBATION_PAY.search(text):
        return "probation_pay"
    if fine and ("kỷ luật" in text or "đi muộn" in text or "đến muộn" in text):
        return "disciplinary_fine"
    return None


class DevTopicRetriever:
    def __init__(self, full_retriever, *, final_k: int, seed_k: int, topic_index: dict[str, set[str]]):
        self.full_retriever = full_retriever
        self.final_k = final_k
        self.seed_k = seed_k
        self.topic_index = topic_index

    def retrieve(self, text, clause_labels, *, as_of):
        full = self.full_retriever.retrieve(text, clause_labels, as_of=as_of)
        scope = self.topic_index.get(query_topic(text))
        if scope:
            matched = tuple(candidate for candidate in full.baseline_pool if candidate.citation_id in scope)
            if matched:
                pool = tuple(replace(c, rank=i, origin="DEV_TOPIC_SCOPE")
                             for i, c in enumerate(matched[:self.final_k], start=1))
                return BaselineResult(pool, pool[:self.seed_k])
        pool = full.baseline_pool[:self.final_k]
        return BaselineResult(pool, pool[:self.seed_k])
