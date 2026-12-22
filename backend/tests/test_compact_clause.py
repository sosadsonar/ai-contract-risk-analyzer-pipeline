import asyncio
import json

import pytest
from app.ai.clause_adapter import ClauseMasked, classify_clauses
from app.ai.dev_local_client import DevLocalClient
from app.ai.prompts.clause_v1 import RESPONSE_SCHEMA, build_messages, prompt_pin
from app.ai.provider import InMemoryLedger
from app.core.config import Settings, validate_for_env

MODEL = "qwen3.5:4b"


@pytest.mark.parametrize("compact", [True, False])
def test_compact_only_changes_local_json_format(compact):
    cfg = Settings(
        _env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="local", GEMINI_MODEL_ID=MODEL,
        DEV_QWEN_LOW_MEMORY=True, RISK_BATCH_SIZE=1, LLM_PARALLELISM=1, DEV_QWEN_COMPACT=compact,
    )
    validate_for_env(cfg)
    row = ClauseMasked("cl_0001", 'Dòng 1.  Giữ khoảng trắng.\n"ý kiến"')
    standard = build_messages([(row.clause_id, row.masked_text)])

    def transport(url, body, timeout):
        messages = body["messages"]
        assert (messages != standard) == compact
        assert json.loads(messages[1]["content"]) == json.loads(standard[1]["content"])
        assert body["format"] == RESPONSE_SCHEMA
        data = {"items": [{"clause_id": row.clause_id, "clause_labels": ["OTHER"]}]}
        return 200, {"message": {"content": json.dumps(data)}, "done_reason": "stop", "done": True}

    client = DevLocalClient(app_env="dev", low_memory=True, transport=transport)
    result = asyncio.run(classify_clauses([row], client, InMemoryLedger(), cfg))
    assert (result.prompt_version != prompt_pin()) == compact
    assert result.items[0].clause_labels == ["OTHER"]


def test_compact_rejects_other_profiles():
    with pytest.raises(ValueError, match="compact"):
        validate_for_env(Settings(_env_file=None, APP_ENV="dev", DEV_LLM_PROVIDER="fake", DEV_QWEN_COMPACT=True))
