"""Public runtime metadata shared by the upload form and the report."""

from typing import Literal

from pydantic import BaseModel
from starlette.datastructures import State


class RuntimeInfo(BaseModel):
    mode: Literal["sample", "fake", "local", "gemini"]
    ttl_minutes: int

    @classmethod
    def from_state(cls, state: State) -> "RuntimeInfo":
        # Without an active runner the dev API returns a sample, even if a provider is configured.
        mode = state.settings.DEV_LLM_PROVIDER if state.pipeline_enabled else "sample"
        return cls(mode=mode, ttl_minutes=state.settings.SESSION_TTL_MINUTES)
