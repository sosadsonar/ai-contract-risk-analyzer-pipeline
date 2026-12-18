import json
import shutil
from types import SimpleNamespace

import pytest

from scripts import x25_retrieval as retrieval
from scripts.prepare_x25_corpus_review import DEFAULT_CORPUS_DIR, audit_corpus_v2_draft


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(DEFAULT_CORPUS_DIR, tmp_path / "corpus")


def edit(folder, mutate):
    path = folder / "RECEIPT.json"
    receipt = json.loads(path.read_bytes())
    mutate(receipt, receipt["retrieval_checks"])
    path.write_bytes(json.dumps(receipt).encode())


@pytest.mark.parametrize("mutate", [
    lambda root, rows: rows.clear(),
    lambda root, rows: root.update(retrieval_checks=[{}]),
    lambda root, rows: rows.pop(),
    lambda root, rows: rows.append(rows[0]),
    lambda root, rows: rows[0].pop("query"),
    lambda root, rows: rows[0].pop("label"),
    lambda root, rows: rows[0].update(query="different query"),
    lambda root, rows: rows[0].update(graph_fallback="false"),
    lambda root, rows: rows[0].update(missing=None),
    lambda root, rows: rows[0].update(top8=["unknown"]),
    lambda root, rows: rows[0]["top8"].pop(0),
    lambda root, rows: root.update(manifest_sha256="0" * 64),
    lambda root, rows: root.update(corpus_version="stale"),
    lambda root, rows: root.update(graph_version="stale"),
])
def test_invalid_receipt_fails_closed(folder, mutate):
    edit(folder, mutate)
    assert not audit_corpus_v2_draft(folder)["all_technical_checks_passed"]


@pytest.mark.parametrize("failure", ["fallback", "missing", "rank"])
def test_clean_receipt_cannot_hide_retrieval_regression(folder, monkeypatch, failure):
    original = retrieval.get_candidates

    def broken(*args):
        pool, fallback = original(*args)
        if failure == "missing":
            return (), False
        if failure == "rank":
            return tuple(reversed(pool)), False
        return pool, True

    monkeypatch.setattr(retrieval, "get_candidates", broken)
    result = audit_corpus_v2_draft(folder)
    assert not result["all_technical_checks_passed"]
    assert result["retrieval"]["stored_receipt_valid"]
    assert not result["retrieval"]["retrieval_replay_passed"]
    assert result["retrieval"]["failed_cases"]


def test_all_cases_replayed_even_if_receipt_reordered(folder, monkeypatch):
    edit(folder, lambda root, rows: rows.reverse())
    original = retrieval.get_candidates
    calls = []

    def record(*args):
        calls.append(args[2])
        return original(*args)

    monkeypatch.setattr(retrieval, "get_candidates", record)
    result = audit_corpus_v2_draft(folder)
    assert len(set(calls)) == len(calls) == 5
    assert result["all_technical_checks_passed"]


def test_additional_case_from_external_spec(folder, tmp_path, monkeypatch):
    from app.legal.corpus_loader import load_corpus

    spec = json.loads(retrieval.DEFAULT_SPEC.read_bytes())
    extra = dict(spec["cases"][0], case="external", query="Synthetic additional query")
    spec["cases"].append(extra)
    path = tmp_path / "spec.json"
    path.write_bytes(json.dumps(spec).encode())
    edit(folder, lambda root, rows: rows.append(dict(rows[0], case=extra["case"], query=extra["query"])))
    original = retrieval.get_candidates

    def respond(*args):
        if args[2] == extra["query"]:
            return tuple(SimpleNamespace(citation_id=cid) for cid in extra["required_top8"]), False
        return original(*args)

    monkeypatch.setattr(retrieval, "get_candidates", respond)
    result = retrieval.audit_retrieval(folder, load_corpus(folder, allow_draft=True), path)
    assert result["cases_replayed"] == 6 and result["retrieval_replay_passed"]

def test_original_receipt_replays(folder):
    result = audit_corpus_v2_draft(folder)
    assert result["all_technical_checks_passed"]
    assert result["retrieval"]["cases_replayed"] == 5


@pytest.mark.parametrize("key", ["retrieval_checks", "query"])
@pytest.mark.parametrize("invalid_first", [True, False])
def test_duplicate_receipt_keys_fail_before_replay(folder, key, invalid_first):
    path = folder / "RECEIPT.json"
    receipt = json.loads(path.read_bytes())
    root = key == "retrieval_checks"
    value = receipt[key] if root else receipt["retrieval_checks"][0][key]
    valid = json.dumps(key) + ": " + json.dumps(value)
    invalid = json.dumps(key) + (": []" if root else ': ""')
    pair = (invalid, valid) if invalid_first else (valid, invalid)
    raw = json.dumps(receipt)
    assert valid in raw
    path.write_bytes(raw.replace(valid, ", ".join(pair), 1).encode())

    result = audit_corpus_v2_draft(folder)
    assert not result["all_technical_checks_passed"]
    assert not result["retrieval"]["stored_receipt_valid"]
    assert result["retrieval"]["cases_replayed"] == 0
