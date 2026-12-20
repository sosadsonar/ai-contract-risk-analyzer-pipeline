from types import SimpleNamespace

import pytest

from ai_pipeline.evaluation.retrieval_benchmark import semantic
from scripts.c_batch import batches, quality, timing


def test_batches_stop_at_document_boundaries():
    keys = ["1.1", "1.2", "1.3", "2.1", "2.2"]
    assert list(batches("D2_runtime", keys, 2)) == [keys[:2], keys[2:3], keys[3:]]
    assert list(batches("AI_ASSIGNED", keys, 4)) == [keys[:4], keys[4:]]


def test_batch_cost_is_distinct_from_request_latency():
    result = timing([(4, 8.0, 12.0), (1, 2.0, 3.0)])
    assert result["queries"] == 5
    assert result["encode_per_query"] == 2
    assert result["ms_per_query"] == 3
    assert result["query_wait"] == [12.0, 12.0]
    assert result["total_batch"][0] == 7.5


def test_quality_detects_order_rank_and_hit_changes():
    pool = list("abcdefgh")
    cpu = {"D2": {"1.1": [pool, pool], "2.1": [pool, pool]}}
    gpu = {"D2": {"1.1": [list("bacdefgh"), list("abcdfgeh")], "2.1": [pool, list("abcdefgi")]}}
    targets = {"D2": {"1.1": "e", "2.1": "h"}}
    off, on = quality(gpu, cpu, targets)["D2"]
    assert off["changed"] == ["1.1"]
    assert off["rank_changes"] == []
    assert on["rank_changes"] == ["1.1", "2.1"]
    assert on["5"]["lost"] == ["1.1"]
    assert on["8"]["lost"] == ["2.1"]


def test_gpu_does_not_silently_time_cpu(monkeypatch, tmp_path):
    import sys

    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(get_available_providers=lambda: ["CPUExecutionProvider"]))
    monkeypatch.setitem(sys.modules, "tokenizers", SimpleNamespace(Tokenizer=None))
    with pytest.raises(RuntimeError, match="CUDA_UNAVAILABLE"):
        semantic.Encoder(tmp_path, cuda=True)
