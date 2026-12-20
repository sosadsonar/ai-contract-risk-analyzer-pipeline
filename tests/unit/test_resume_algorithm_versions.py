from types import SimpleNamespace

import app.pipeline as pipeline


def test_changed_algorithm_versions_invalidate_resume_state(monkeypatch):
    deps=pipeline.PipelineDeps(SimpleNamespace(GEMINI_MODEL_ID='test',CLAUSE_GRAPH_ENABLED=True),None,None)
    before=pipeline._resume_pins(deps)
    state=pipeline.ResumeState(pipeline.PipelineArtifacts(),before)
    assert state.matches(deps)
    monkeypatch.setattr(pipeline,'CITATION_VALIDATOR_VERSION','changed-citation-version',raising=False)
    assert not state.matches(deps)


def test_changed_segmentation_version_invalidates_resume_state(monkeypatch):
    deps=pipeline.PipelineDeps(SimpleNamespace(GEMINI_MODEL_ID='test',CLAUSE_GRAPH_ENABLED=True),None,None)
    state=pipeline.ResumeState(pipeline.PipelineArtifacts(),pipeline._resume_pins(deps))
    monkeypatch.setattr(pipeline,'BLANK_PARAGRAPH_SEGMENTATION_VERSION','changed-segmentation-version',raising=False)
    assert not state.matches(deps)
