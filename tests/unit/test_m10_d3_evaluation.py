"""Offline unit tests for X-27 M10 D3 contradiction runner."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from ai_pipeline.evaluation.m10_d3_runner import (
    DEFAULT_D3_DIR,
    run_m10_d3_evaluation,
)
from scripts.run_m10_d3_evaluation import DEFAULT_OUTPUT


def _write_mini_d3_pack(target: Path) -> None:
    files = {
        "CONFIG.json": json.dumps({"scorer_reference_sha256": "0" * 64}),
        "INFERENCE_INPUT.json": json.dumps({
            "schema_version": "d3_mini",
            "documents": [
                {"document_id": doc, "clauses": [{"clause_id": "cl_0001"}, {"clause_id": "cl_0002"}]}
                for doc in ("D3_MINI_001", "D3_MINI_002")
            ],
        }),
        "PAIR_OUTPUT.json": json.dumps({
            "predictions": [
                {"document_id": "D3_MINI_001", "contradictory": True},
                {"document_id": "D3_MINI_002", "contradictory": False},
            ]
        }),
        "PREDICTIONS.json": json.dumps([
            {
                "role": "EMPLOYEE",
                "mode": "graph_off",
                "documents": [
                    {"document_id": "D3_MINI_001", "risks": []},
                    {"document_id": "D3_MINI_002", "risks": []},
                ],
            },
            {
                "role": "EMPLOYEE",
                "mode": "graph_on",
                "documents": [
                    {
                        "document_id": "D3_MINI_001",
                        "risks": [{"clause_id": "cl_0002", "basis_type": "AMBIGUOUS", "related_clause_ids": ["cl_0001"]}],
                    },
                    {"document_id": "D3_MINI_002", "risks": []},
                ],
            },
        ]),
        "RESULT.json": json.dumps({
            "held_out_opened": False,
            "with_pair": {"EMPLOYEE/graph_off": [0, 0], "EMPLOYEE/graph_on": [1, 0]},
            "without_pair_same_risk_calls": {"EMPLOYEE/graph_off": [0, 0], "EMPLOYEE/graph_on": [0, 0]},
        }),
    }
    runs = json.loads(files["PREDICTIONS.json"])
    files["PREDICTIONS.json"] = json.dumps(runs + [dict(run, role="EMPLOYER") for run in runs])
    reference = json.loads(files["RESULT.json"])
    reference["with_pair"].update({"EMPLOYER/graph_off": [0, 0], "EMPLOYER/graph_on": [1, 0]})
    files["RESULT.json"] = json.dumps(reference)
    digests = {}
    for name, body in files.items():
        data = (body + "\n").encode("utf-8")
        (target / name).write_bytes(data)
        digests[name] = hashlib.sha256(data).hexdigest()
    (target / "MANIFEST.json").write_text(
        json.dumps({"scope": "MINI_SYNTHETIC", "files_sha256": digests}) + "\n", encoding="utf-8"
    )


def test_m10_d3_runner_on_inline_synthetic_pack(tmp_path: Path) -> None:
    _write_mini_d3_pack(tmp_path)
    report = run_m10_d3_evaluation(tmp_path, iterations=50, random_seed=0)
    assert report["evaluation_mode"] == "HANDOFF_REPRODUCTION"
    assert report["acceptance_eligible"] is False
    assert report["held_out_opened"] is False
    assert report["documents_count"] == 2
    assert report["m10_brd_primary"]["EMPLOYEE"]["graph_off"]["recall"] == pytest.approx(0.0)
    assert report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"] == pytest.approx(1.0)
    assert report["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["false_alarm_rate"] == pytest.approx(0.0)
    assert report["m10_fr32_strict_ambiguous"]["EMPLOYEE"]["graph_on"]["detected"] == 1


def test_m10_d3_runner_on_full_submodule_pack() -> None:
    if not (DEFAULT_D3_DIR / "MANIFEST.json").is_file():
        pytest.skip("ai_pipeline/data submodule not checked out")
    report = run_m10_d3_evaluation(DEFAULT_D3_DIR)
    assert report["documents_count"] == 20
    assert report["contradictory_pairs"] == 10
    assert report["control_pairs"] == 10
    assert report["expected_locked_scorer_sha256_match"] is True
    for role in ("EMPLOYEE", "EMPLOYER"):
        assert report["m10_brd_primary"][role]["graph_off"]["detected"] == 0
        assert report["m10_brd_primary"][role]["graph_on"]["detected"] == 10
        assert report["m10_brd_primary"][role]["graph_on"]["false_alarms"] == 0
        assert report["m10_fr32_strict_ambiguous"][role]["graph_on"]["detected"] == 10


def test_m10_d3_saved_report_contract_without_submodule() -> None:
    assert DEFAULT_OUTPUT.is_file()
    saved = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    assert saved["evaluation_mode"] == "HANDOFF_REPRODUCTION"
    assert saved["independent_gold"] is saved["acceptance_eligible"] is False
    assert saved["held_out_opened"] is False
    assert saved["documents_count"] == 20
    assert saved["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"] == pytest.approx(1.0)
    assert saved["m10_brd_primary"]["EMPLOYER"]["graph_on"]["recall"] == pytest.approx(1.0)


@pytest.mark.parametrize("case", ["missing_hash", "missing_control", "duplicate_mode", "no_predictions", "bad_bool"])
def test_d3_rejects_incomplete_or_ambiguous_evidence(tmp_path, case):
    _write_mini_d3_pack(tmp_path)
    manifest = tmp_path / "MANIFEST.json"
    meta = json.loads(manifest.read_bytes())
    hashes = meta["files_sha256"]
    if case == "missing_hash":
        del hashes["PREDICTIONS.json"]
    else:
        path = tmp_path / ("PAIR_OUTPUT.json" if case == "bad_bool" else "PREDICTIONS.json")
        data = json.loads(path.read_bytes())
        if case == "missing_control":
            data[0]["documents"].pop()
        elif case == "duplicate_mode":
            data.append(data[0])
        elif case == "no_predictions":
            data.clear()
        else:
            data["predictions"][0]["contradictory"] = "false"
        path.write_bytes(json.dumps(data).encode())
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest.write_bytes(json.dumps(meta).encode())
    with pytest.raises(ValueError):
        run_m10_d3_evaluation(tmp_path, iterations=10)


def _write_json(path, value):
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def independent_pack(tmp_path):
    docs, pairs, predictions = [], [], []
    for doc in ("north", "south"):
        docs.append({
            "document_id": doc,
            "clauses": [{"clause_id": cid} for cid in "abc"],
            "clause_graph": {"edges": [{"src": "a", "dst": cid} for cid in "bc"]},
        })
        for cid in "bc":
            pairs.append(dict(document_id=doc, pair_id=doc + cid, clause_a="a", clause_b=cid,
                              contradictory=cid == "b"))
    for role in ("EMPLOYEE", "EMPLOYER"):
        for mode in ("graph_off", "graph_on"):
            risks = [{"clause_id": "b", "related_clause_ids": ["a"], "basis_type": "AMBIGUOUS"},
                     {"clause_id": "a", "related_clause_ids": ["c"], "basis_type": "OTHER"}]
            predictions.append(dict(role=role, mode=mode, documents=[
                dict(document_id="north", risks=risks if mode == "graph_on" else []),
                dict(document_id="south", risks=[]),
            ]))
    return docs, pairs, predictions


def _score(tmp_path, pack):
    docs, pairs, predictions = pack
    hashes = {
        "CONFIG.json": _write_json(tmp_path / "CONFIG.json", {}),
        "INFERENCE_INPUT.json": _write_json(tmp_path / "INFERENCE_INPUT.json", {"documents": docs}),
        "PREDICTIONS.json": _write_json(tmp_path / "PREDICTIONS.json", predictions),
    }
    _write_json(tmp_path / "MANIFEST.json", {"files_sha256": hashes})
    gold = tmp_path / "external.json"
    digest = _write_json(gold, dict(schema_version="d3_independent_gold_v1", held_out_opened=False,
                                    inference_sha256=hashes["INFERENCE_INPUT.json"], pairs=pairs))
    return run_m10_d3_evaluation(tmp_path, gold_path=gold, gold_sha256=digest, iterations=100)


def test_external_gold_ignores_proxy_labels_and_result(tmp_path, independent_pack):
    report = _score(tmp_path, independent_pack)
    assert report["independent_gold"] and report["documents_count"] == 2
    assert report["contradictory_pairs"] == report["control_pairs"] == 2
    for role in ("EMPLOYEE", "EMPLOYER"):
        on = report["m10_brd_primary"][role]["graph_on"]
        assert on["cluster_count"] == 2
        assert on["recall"] == on["false_alarm_rate"] == 0.5
        assert report["m10_fr32_strict_ambiguous"][role]["graph_on"]["false_alarm_rate"] == 0
    for name in ("PAIR_OUTPUT.json", "RESULT.json"):
        (tmp_path / name).write_bytes(b"invalid JSON")
    assert _score(tmp_path, independent_pack) == report
    independent_pack[2][1]["documents"][0]["risks"].clear()
    changed = _score(tmp_path, independent_pack)
    assert changed["gold_sha256"] == report["gold_sha256"]
    assert changed["m10_brd_primary"]["EMPLOYEE"]["graph_on"]["recall"] == 0


@pytest.mark.parametrize("mutate", [
    lambda d, g, p: d.append(d[0]),
    lambda d, g, p: g.append(g[0]),
    lambda d, g, p: g.append(dict(g[0], pair_id="reverse", clause_a="b", clause_b="a")),
    lambda d, g, p: g[0].update(contradictory="false"),
    lambda d, g, p: d[0]["clause_graph"]["edges"].pop(),
    lambda d, g, p: g.clear(),
    lambda d, g, p: p.pop(),
    lambda d, g, p: p.append(p[0]),
    lambda d, g, p: p[0]["documents"].pop(),
    lambda d, g, p: p[0]["documents"][0].pop("risks"),
    lambda d, g, p: p[0]["documents"][0].update(status="FAILED"),
    lambda d, g, p: p[0]["documents"].append(p[0]["documents"][0]),
])
def test_bad_independent_pack_fails_closed(tmp_path, independent_pack, mutate):
    mutate(*independent_pack)
    with pytest.raises(ValueError):
        _score(tmp_path, independent_pack)


def test_missing_hash_or_wrong_gold_cannot_fall_back(tmp_path):
    _write_mini_d3_pack(tmp_path)
    with pytest.raises(ValueError, match="pinned"):
        run_m10_d3_evaluation(tmp_path, gold_path=tmp_path / "missing.json")
    with pytest.raises(ValueError, match="Gold SHA"):
        run_m10_d3_evaluation(tmp_path, gold_path=tmp_path / "PAIR_OUTPUT.json", gold_sha256="0" * 64)
    manifest = tmp_path / "MANIFEST.json"
    data = json.loads(manifest.read_bytes())
    del data["files_sha256"]["PREDICTIONS.json"]
    _write_json(manifest, data)
    with pytest.raises(ValueError, match="manifest digest"):
        run_m10_d3_evaluation(tmp_path)


@pytest.mark.parametrize("target", ["summary", "history", "input", "fresh"])
def test_cli_preserves_evidence(tmp_path, monkeypatch, capsys, target):
    from scripts import run_m10_d3_evaluation as cli

    _write_mini_d3_pack(tmp_path)
    history = tmp_path / "old-report.json"
    history.write_bytes(b"original")
    monkeypatch.setattr(cli, "DEFAULT_OUTPUT", history)
    output = {"history": history, "input": tmp_path / "CONFIG.json", "fresh": tmp_path / "new.json"}
    args = ["m10", "--d3-dir", str(tmp_path)]
    if target != "summary":
        args += ["--output", str(output[target])]
    monkeypatch.setattr("sys.argv", args)
    config = (tmp_path / "CONFIG.json").read_bytes()
    if target in ("history", "input"):
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == 2
    else:
        assert cli.main() == 0
        assert json.loads(capsys.readouterr().out)["documents"] == 2
        if target == "fresh":
            assert json.loads(output[target].read_bytes())["documents_count"] == 2
    assert history.read_bytes() == b"original"
    assert (tmp_path / "CONFIG.json").read_bytes() == config
