import hashlib

from ai_pipeline.evaluation import m10_d3_runner as runner


def test_runtime_source_hash_tracks_the_current_scorer_file(tmp_path, monkeypatch):
    source = tmp_path / "scorer.py"
    source.write_bytes(b"version one\n")
    monkeypatch.setattr(runner.scorer_module, "__file__", str(source))
    first = runner.runtime_sources()
    assert first["scorer_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert first["scorer_sha256"] != runner.EXPECTED_LOCKED_SCORER_SHA256
    source.write_bytes(b"version two\n")
    second = runner.runtime_sources()
    assert second["scorer_sha256"] != first["scorer_sha256"]
    assert second["runner_sha256"] == first["runner_sha256"]
