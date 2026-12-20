"""Generate local, non-oracle D2 proposals. No contract text is exported."""

import csv
import json
from uuid import uuid4

from ai_pipeline.evaluation.retrieval_benchmark import pins
from ai_pipeline.evaluation.retrieval_benchmark.report import require
from scripts import a07_dev as a
from scripts.align_d2_source_labels import prepare


def generate(out):
    a.verify()
    stats = prepare(a.PACKAGE, out)
    root = a.PACKAGE / "data/intake/restricted"
    with (a.PACKAGE / "data/processed/clauses_v06.csv").open(encoding="utf-8-sig", newline="") as f:
        texts = {row["clause_id"]: row["clause_text"] for row in csv.DictReader(f)}
    docs = [f"HDLD00{i}" for i in range(1, 5)]
    labels = {
        x["clause_id"]: x["labels"] for doc in docs for x in a.m._json(root / "D1_clause_label_gold_v01" / f"{doc}.gold_clause_labels.json")["items"]
    }
    keys = sorted(texts)
    require(len(keys) == 183 and texts.keys() == labels.keys())
    model = a.m.DevTfidfBaseline.fit([texts[k] for k in keys], [labels[k] for k in keys])
    rows = a.m._json(out / "source_alignment_suggestions.json")
    require(len(rows) == len({(r["document_id"], r["d2_gold_clause_ref"]) for r in rows}) == 250)
    for doc in docs:
        raw = (root / "D2_candidate_v02" / f"{doc}.d2_candidate.txt").read_bytes()
        masked = a.m.mask(raw.decode()).masked_text
        for row in rows:
            if row["document_id"] != doc:
                continue
            require(pins.digest(raw) == row["d2_source_sha256"])
            t = masked[row["start_char"] : row["end_char"]]
            row["proposal_source"] = "D1_ALIGNMENT" if row["suggested_labels"] else "TFIDF"
            if not row["suggested_labels"]:
                row["suggested_labels"] = a.m.add_source_working_conditions([t], model.predict([t]))[0]
            require(bool(row["suggested_labels"]) and not row["human_decision"])
    with (out / "proposals.json").open("x", encoding="utf8") as f:
        json.dump(
            dict(
                status="PROPOSED_NOT_GOLD",
                oracle_eligible=False,
                human_reviews=0,
                aligned=stats["source_aligned_suggestions"],
                tfidf=250 - stats["source_aligned_suggestions"],
                rows=rows,
            ),
            f,
            indent=2,
        )


if __name__ == "__main__":
    folder = pins.REPORTS / f"D2_proposals_{uuid4().hex}"
    generate(folder)
    print(folder.name)
