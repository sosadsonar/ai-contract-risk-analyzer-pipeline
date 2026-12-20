import json
from types import SimpleNamespace

import pytest

from ai_pipeline.evaluation.retrieval_benchmark import dev50, pins
from scripts import a07_dev as a


def test_overlap_guard():
    first = SimpleNamespace(start_char=1, end_char=5)
    last = SimpleNamespace(start_char=6, end_char=9)
    assert a.align([first, last], 2, 7) is first
    assert a.align([first, last], 4, 7) is None
    assert a.align([first, last], 9, 11) is None


def test_qwen_frozen_without_model(dev50_locked_mask):
    folder = pins.ROOT / "evaluation/milestone_a_v1"
    plan = json.loads((folder / "lock.json").read_bytes())["dev50"]
    raw = (folder / "qwen_dev50.json").read_bytes().replace(b"\r\n", b"\n")
    assert pins.digest(raw) == plan["labels_sha256"]
    frozen = json.loads(raw)
    lock, spec, _ = dev50.inputs()
    assert lock["query_sha256"] == frozen["query_sha256"]
    labels = frozen["labels"]
    corpus = a.m.load_corpus(a.V2)
    engine = a.m.BaselineRetriever(corpus)
    graph = a.m.DataGraph(corpus)
    pools = {}
    for row in spec["cases"]:
        k = row["case"]
        pools[k] = [
            dev50.a.retrieve(engine, graph if enabled else None, row["query"], labels[k], dev50.a.configure(enabled)) for enabled in (False, True)
        ]
    assert len(pools) == 50
    for item in json.loads((dev50.ROOT / "references.json").read_bytes())["annotations"]:
        k, t = item["case"], item["citation_id"]
        assert all(err is None for _, err in pools[k])
        assert [ids.index(t) + 1 if t in ids else None for ids, _ in pools[k]] == plan["qwen_ranks"][k]


@pytest.mark.skipif(a.PACKAGE is None or not a.PACKAGE.is_dir(), reason="internal N2 Dev package absent")
def test_a07_paired():
    data = a.run()
    lock = json.loads((pins.ROOT / "evaluation/milestone_a_v1/lock.json").read_bytes())["restricted"]
    assert data["package"] == lock["package_sha256"]
    assert pins.digest(a.receipt_bytes(data)) == lock["receipt_sha256"]
    assert data["historical_hits"] == [14, 15]
    for ds, expected in lock["metrics"].items():
        rows = [x for x in data["rows"] if x["dataset"] == ds]
        assert all(x["eligible"] and x["active"] for x in rows)
        if ds == "D2":
            assert len({r["locator"] for r in rows}) == 30
            assert all(x["oracle"] is None for x in rows)
        for name, counts in expected.items():
            assert [[sum((r[name][i] or 99) <= k for r in rows) for i in (0, 1)] for k in (5, 8)] == counts
