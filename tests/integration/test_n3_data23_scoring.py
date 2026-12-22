"""Synthetic boundary cases for the unchanged, separately distributed N2 scorer."""

import hashlib
import json
import os
from pathlib import Path
from shutil import copyfile

import pytest

from evaluation.nhom6.benchmark_data23_gemini import score


@pytest.mark.parametrize("followup", [False, True])
def test_n2_alignment(tmp_path, followup):
    folder = os.environ.get("DATA23_DIR")
    if not folder:
        pytest.skip("set DATA23_DIR to the N2 handoff")
    copyfile(Path(folder) / "score.py", tmp_path / "score.py")

    def write(file, obj):
        file.write_text(json.dumps(obj), encoding="utf8")
        return hashlib.sha256(file.read_bytes()).hexdigest()

    text = "ế" * 80
    ref = dict(canonical=hashlib.sha256(text.encode()).hexdigest(), spans=[[i, i + 10] for i in range(0, 70, 10)])
    inputs = {f"X{i:02}": ref for i in range(1, 19)}
    results = tmp_path / "results"
    results.mkdir()
    rows = []
    for index, doc in enumerate(inputs):
        for role in ("EMPLOYEE", "EMPLOYER"):
            for j in range(1, 8):
                label = "NONE" if j == 7 else f"L{(index * 6 + j - 1) % 21}"
                rows.append(dict(doc=doc, role=role, pos=j, label=label))
    gold = write(tmp_path / "gold_AI.json", dict(rows=rows))
    write(tmp_path / "manifest.json", dict(inputs=inputs, gold=gold))
    write(tmp_path / "predictions.json", {})
    clauses = [
        dict(clause_id=k, start_char=x, end_char=y, original_text=text[x:y])
        for k, x, y in [("z", 0, 5), ("a", 5, 10), ("b", 10, 14), ("c", 20, 40), ("d", 40, 50), ("e", 60, 70)]
    ]
    risks = [
        dict(
            clause_id=k,
            risk_labels=labels,
            evidence_status="SUPPORTED" if k != "d" else "INSUFFICIENT_EVIDENCE",
            citation_ids=["ref"] if k != "d" else [],
        )
        for k, labels in [("z", ["L0"]), ("a", ["L0", "L0"]), ("b", ["L1"]), ("c", ["L2", "L3"]), ("d", ["L4"]), ("e", ["L6"])]
    ]
    audits = []
    for doc in inputs:
        for role in ("EMPLOYEE", "EMPLOYER"):
            key = f"{doc}_{role}"
            hit = key == "X01_EMPLOYEE"
            audits.append(json.dumps(dict(
                key=key, status="COMPLETED", sha256="test", added_sources=["c"] if hit else [],
                missing_before=2 if hit else 0, unsupported=int(hit), citations=dict(invalid_retained=0),
            )))
            write(
                results / (key + ".json"),
                dict(role=role, status="COMPLETED", canonical_text=text, clauses=clauses, risks=risks if key == "X01_EMPLOYEE" else []),
            )
    if followup:
        write(tmp_path / "config.json", dict(followup=True))
        (tmp_path / "calls.jsonl").write_text("\n".join(audits))
    score(tmp_path, results, tmp_path)
    report = json.loads((tmp_path / "metrics.json").read_bytes())["all"]
    assert report["actual"]["micro"]["tp"] == 3
    assert report["supported"]["micro"]["tp"] == 2
    if followup:
        prior = json.loads((tmp_path / "metrics_before.json").read_bytes())["all"]
        assert prior["actual"] == report["actual"]
        assert prior["supported"]["micro"]["tp"] == 1
        assert prior["supported"]["micro"]["fp"] == report["supported"]["micro"]["fp"] - 1
    errors = json.loads((tmp_path / "errors.json").read_bytes())
    assert {(e["pos"], e["label"]) for e in errors if e["mode"] == "actual" and e["kind"] == "FP"} == {("z", "L0"), ("b", "L1"), (3, "L3"), (7, "L6")}
