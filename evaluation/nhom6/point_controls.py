"""New synthetic retrieval controls, no model calls except the local embedding encoder."""

import json
import sys
from pathlib import Path

from app.legal.corpus_loader import load_corpus
from app.legal.data_graph import DataGraph, get_candidates
from app.legal.protected_retriever import ProtectedRetriever
from app.risk.citation_validator import effective_provisions
from compare import require
from point_probe import audit_pool
from probe import DAY, labels, offline_config

# Expected IDs are scored only after both candidate sets have been built.
CASES = [
    ("Tiền lương làm thêm vào ngày thường được trả bằng 125% mức cơ bản.", "98:cl1:pta"),
    ("Người làm thêm trong ngày nghỉ hằng tuần chỉ nhận lương như ngày công tiêu chuẩn.", "98:cl1:ptb"),
    ("Tiền làm thêm vào ngày lễ được tính hệ số 1,25.", "98:cl1:ptc"),
    ("Nhân viên làm thêm vào ngày làm việc bình thường nhận lương theo sản lượng.", "98:cl1:pta"),
    ("Nhân viên làm việc đủ 12 tháng trong điều kiện bình thường được nghỉ hằng năm 9 ngày.", "113:cl1:pta"),
    ("Sau đủ 12 tháng ở điều kiện bình thường, số ngày nghỉ hàng năm được ấn định là mười.", "113:cl1:pta"),
    ("Lương làm thêm từ 23h đến 24h ngày thường có phụ cấp.", None),
    ("Lương làm thêm được tính theo tiền lương ngày làm việc bình thường.", None),
    ("Nghỉ hằng năm cho nhân viên chưa đủ 12 tháng làm trong điều kiện bình thường.", None),
    ("Lương làm thêm cho ngày thường hoặc ngày lễ do hai bên thống nhất.", None),
    ("Nghỉ hằng năm cho lao động khuyết tật trong điều kiện bình thường sau đủ 12 tháng.", None),
    ("Tiền lương trả vào ngày làm việc bình thường cuối kỳ.", None),
]


def run(folder, runtime_root):
    cfg = offline_config().model_copy(update={"EMBEDDING_DEVICE": "cpu"})
    corpus = load_corpus(folder, allow_draft=True)
    active = effective_provisions(corpus, DAY)
    graph = DataGraph(corpus, allow_draft=True)
    retriever = ProtectedRetriever(corpus, cfg, runtime_root)
    require(retriever.device == "cpu" and cfg.DATA_GRAPH_ENABLED, "protected CPU required")
    rankers, fallback = retriever.prepare([text for text, _ in CASES], DAY)
    require(not fallback, "embedding fallback")
    rows = []
    for (text, expected), ranker in zip(CASES, rankers, strict=True):
        items, failed = get_candidates(ranker, graph, text, labels(text), DAY, cfg)
        pool = [x.citation_id for x in items]
        require(not failed and len(set(pool)) == len(pool) == 8, "invalid graph pool")
        after, child = audit_pool(text, pool, active)
        target = "BLLD2019:art" + expected if expected else None
        rows.append(dict(target=target, before=target in pool, after=target in after, point=child, pool=pool))
    return rows


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2))
