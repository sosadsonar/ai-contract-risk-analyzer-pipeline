from copy import deepcopy

import pytest

from ai_pipeline.evaluation.retrieval_benchmark import a10, pins
from scripts import a07_dev as d
from scripts import a10_lock, b_dev


def test_lock_is_data_only_and_detects_edited_snapshot(tmp_path, monkeypatch):
    lock = a10.load()
    assert not {"files", "source_sha256"} & lock.keys()
    assert "local_receipt" not in lock["restricted"]
    assert set(lock["control_sha256"]) == {"X25_PROVIDED", "X25_OTHER", "AI_ASSIGNED", "OTHER"}
    monkeypatch.setattr(a10, "ROOT", tmp_path)
    a10_lock.save(lock, lock)
    assert a10.load() == lock
    (tmp_path / "lock.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="A10_DRIFT"):
        a10.load()


def test_package_selection(tmp_path, monkeypatch):
    monkeypatch.setattr(pins, "ROOT", tmp_path)
    monkeypatch.delenv("CRA_M8_DEV_PACKAGE", raising=False)
    for name in ("first", "second"):
        path = tmp_path / "temp" / name / "data/processed/clauses_v06.csv"
        path.parent.mkdir(parents=True)
        path.touch()
        if name == "first":
            assert d.find_package() == tmp_path / "temp/first"
    assert d.find_package() is None
    monkeypatch.setenv("CRA_M8_DEV_PACKAGE", str(tmp_path))
    assert d.find_package() == tmp_path


def test_module_entry_without_shell_pythonpath():
    import subprocess
    import sys

    subprocess.run(
        [sys.executable, "-B", "-E", "-m", "ai_pipeline.evaluation.retrieval_benchmark.milestone_a", "--help"],
        cwd=pins.ROOT,
        check=True,
    )


def test_dotenv_package_is_relative_to_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(pins, "ROOT", tmp_path)
    monkeypatch.delenv("CRA_M8_DEV_PACKAGE", raising=False)
    (tmp_path / "hand-off").mkdir()
    assert d.find_package() == tmp_path / "hand-off"
    (tmp_path / ".env").write_text('CRA_M8_DEV_PACKAGE="other location"\n', encoding="utf-8")
    assert d.find_package() == tmp_path / "other location"
    monkeypatch.setenv("CRA_M8_DEV_PACKAGE", "override")
    assert d.find_package() == tmp_path / "override"


def test_bootstrap_reads_only_import_paths(tmp_path, monkeypatch):
    import os
    import sys

    from scripts import retrieval_env

    monkeypatch.setattr(retrieval_env, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.delenv("UNRELATED_TEST_VALUE", raising=False)
    (tmp_path / ".env").write_text("PYTHONPATH=local_backend\nUNRELATED_TEST_VALUE=test\n", encoding="utf-8")
    retrieval_env.bootstrap()
    retrieval_env.bootstrap()
    assert sys.path[:2] == [str(tmp_path), str(tmp_path / "local_backend")]
    assert sys.path.count(str(tmp_path)) == 1
    assert "UNRELATED_TEST_VALUE" not in os.environ


def test_package_hash_follows_data_only(tmp_path, monkeypatch):
    monkeypatch.setattr(d, "PACKAGE", tmp_path)
    paths = d.m.input_paths(tmp_path)
    assert len(set(paths)) == 31
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")
    expected = d.package_hash()
    monkeypatch.setattr(a10, "load", lambda: {"restricted": {"package_sha256": expected}})
    (tmp_path / "README.md").write_text("updated")
    (tmp_path / "run.py").write_text("# updated")
    assert d.verify() == expected
    paths[0].write_bytes(b"changed")
    with pytest.raises(ValueError, match="PACKAGE_DRIFT"):
        d.verify()


def test_control_preserves_order_rank_and_modes():
    pair = [dict(ids=("a", "b"), rank=1), dict(ids=("b", "a"), rank=2)]
    expected = a10.pool_hash({"one": [(row["ids"], row["rank"]) for row in pair]})
    assert expected != a10.pool_hash({"one": [(row["ids"], row["rank"]) for row in reversed(pair)]})
    lock = {"control_sha256": dict.fromkeys(("AI_ASSIGNED", "OTHER", "X25_PROVIDED", "X25_OTHER"), expected), "dev50": {"qwen_ranks": {}}}
    out = {name: {"one": pair} for name in lock["control_sha256"]}
    out["QWEN_LOCAL"] = {}
    b_dev.check(out, {}, lock, False)
    for field, value in [("ids", ("b", "a")), ("rank", None)]:
        bad = deepcopy(out)
        bad["AI_ASSIGNED"]["one"][0][field] = value
        with pytest.raises(ValueError, match="POOL_DRIFT"):
            b_dev.check(bad, {}, lock, False)


@pytest.mark.parametrize("section,key", [("control_sha256", "OTHER"), ("control_sha256", "X25_OTHER"), ("restricted", "receipt_sha256")])
def test_refresh_cannot_bless_changed_controls(tmp_path, monkeypatch, section, key):
    original = a10.load()
    changed = deepcopy(original)
    changed[section][key] = "0" * 64
    monkeypatch.setattr(a10, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="DRIFT"):
        a10_lock.save(original, changed)
    assert not list(tmp_path.iterdir())
