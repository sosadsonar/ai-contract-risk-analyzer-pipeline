"""Three bounded retrieval checks on the authorized Dev191 view, without model calls."""
import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def main():
    sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
    from app.legal.baseline_retriever import BaselineRetriever
    from app.legal.corpus_loader import load_corpus
    from app.legal.data_graph import DataGraph, get_candidates

    corpus = load_corpus(ROOT / "data/legal_corpus_n2_review_20261208", allow_draft=True)
    cfg = SimpleNamespace(RETRIEVAL_FINAL_K=8, DATA_GRAPH_ENABLED=True, GRAPH_MAX_NEIGHBORS_PER_SEED=4,
                          GRAPH_MAX_CHILDREN_PER_SEED=2, GRAPH_MIN_BASELINE_BACKUPS=2,
                          GRAPH_UNFOLD_GUIDED_CLAUSES=True, GRAPH_STEM_UNFOLD_ENABLED=True)
    cases = [
        ("DISCIPLINE", "Công ty kỷ luật bằng hình thức chuyển công tác. Người lao động tái phạm trong thời gian chưa xóa kỷ luật sẽ bị sa thải.",
         "EMPLOYEE_OBLIGATIONS_DISCIPLINE", ["BLLD2019:art125:cl3", "BLLD2019:art126"]),
        ("DAMAGE", "Khi gây thiệt hại tài sản, khoản bồi thường căn cứ vào lỗi, mức độ thiệt hại thực tế và hoàn cảnh của người lao động.",
         "EMPLOYEE_OBLIGATIONS_DISCIPLINE", ["BLLD2019:art130:cl1"]),
        ("WAGE_CONTROL", "Công ty phải trả lương đầy đủ đúng hạn vào ngày 05.",
         "COMPENSATION_BENEFITS", ["BLLD2019:art94:cl1"]),
    ]
    rows = []
    for name, text, label, required in cases:
        hits, fallback = get_candidates(BaselineRetriever(corpus, allow_draft=True),
                                       DataGraph(corpus, allow_draft=True), text, [label], date(2026, 12, 8), cfg)
        ids = [h.citation_id for h in hits]
        missing = sorted(set(required) - set(ids))
        rows.append({"case": name, "top8": ids, "required_missing": missing, "fallback": fallback})
        if missing or fallback or any(cid.startswith("ND293") for cid in ids):
            raise AssertionError(rows[-1])
    output = {"cases": rows, "scope": "RETRIEVAL_ONLY_NOT_RISK_OR_MODEL_ACCEPTANCE",
              "model_calls": 0, "HOLD_RUNTIME": 16}
    (ROOT / "review/n2_20261208/DEV191_RETRIEVAL_CHECK.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("3/3 bounded Dev191 retrieval checks passed; 0 model calls")


if __name__ == "__main__":
    main()
