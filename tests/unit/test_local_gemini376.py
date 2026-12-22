import pytest
from app.core.config import Settings, validate_for_env


def test_followup_works_on_gemini_only():
    cfg=Settings(_env_file=None, DEV_LLM_PROVIDER='gemini',DEV_EVIDENCE_FOLLOWUP=True,GEMINI_MODEL_ID='gemini-3.5-flash-lite',GEMINI_API_KEY='unit-test')
    assert cfg.DEV_EVIDENCE_FOLLOWUP
    validate_for_env(cfg)
    for update in (dict(GEMINI_API_KEY=None),dict(DEV_LLM_PROVIDER='fake'),dict(GEMINI_MODEL_ID='')):
        with pytest.raises(ValueError,match='followup'):
            validate_for_env(cfg.model_copy(update=update))
