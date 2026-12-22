"""DevLocalClient — Qwen/Ollama cục bộ, CHỈ `APP_ENV=dev` và dữ liệu đã de-identify (TDD §13.4).

Không dùng cho demo/eval; `validate_for_env` (core/config) đã chặn `DEV_LLM_PROVIDER=local` ngoài dev,
constructor chặn thêm một lớp nữa.
"""

from __future__ import annotations

import asyncio
import json
import re
from copy import copy
from typing import Callable, Optional

from app.ai.provider import LLMResponse, LocalWindowAvailable, ProviderFailure

Transport = Callable[[str, dict, float], tuple]


def _requests_transport(url: str, body: dict, timeout_s: float):
    import requests

    try:
        with requests.Session() as session:
            # Local prompts must not be passed to system proxies or redirect targets.
            session.trust_env = False
            r = session.post(url, json=body, timeout=timeout_s, allow_redirects=False)
    except requests.Timeout:
        raise ProviderFailure("timeout") from None
    except requests.RequestException:
        raise ProviderFailure("network") from None
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, None


def _reported_token_count(payload, key):
    """Keep zero as known usage and represent missing or invalid usage as None."""
    if not isinstance(payload, dict):
        return None

    value = payload.get(key)

    if type(value) is int and value >= 0:
        return value

    return None


def _unique_fields(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("duplicate field")
        data[key] = value
    return data


class DevLocalClient:
    def __init__(
        self,
        *,
        app_env: str,
        base_url: str = "http://localhost:11434",
        temperature: float = 0.0,
        transport: Optional[Transport] = None,
        low_memory: bool = False,
        prefill_batch: int = 128,
    ) -> None:
        if app_env != "dev":
            raise ValueError("DevLocalClient chỉ được dùng khi APP_ENV=dev")
        endpoint = re.fullmatch(r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?/?", base_url, re.I | re.ASCII)
        if not endpoint or (endpoint[1] and not 1 <= int(endpoint[1]) <= 65535):
            raise ValueError("OLLAMA_BASE_URL must be a loopback HTTP(S) origin")
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.low_memory = low_memory
        self.prefill_batch = prefill_batch
        self.context_size = 6144
        self.output_limit = None
        self._isolated_window = False
        self._transport = transport or _requests_transport

    def for_risk_analysis(self):
        """Keep window selection local to one sequential analysis, never on the shared transport."""
        scoped = copy(self)
        scoped._isolated_window = True
        return scoped

    async def generate_structured(self, *, model_id: str, messages: list[dict], response_schema: dict, timeout_s: int) -> LLMResponse:
        body = {
            "model": model_id,
            "messages": messages,
            "stream": False,
            "format": response_schema,  # Ollama structured outputs nhận JSON Schema
            "options": {"temperature": self.temperature},
        }
        if self.low_memory:
            # Avoid reloading between clause and risk calls during CPU retrieval on long inputs.
            body.update(think=False, keep_alive="180s" if self.prefill_batch > 128 else "45s", truncate=False)
            body["options"].update(num_ctx=self.context_size, num_batch=self.prefill_batch)
            if self.output_limit is not None:
                body["options"]["num_predict"] = self.output_limit
        try:
            status, payload = await asyncio.wait_for(
                asyncio.to_thread(self._transport, f"{self.base_url}/api/chat", body, float(timeout_s)),
                timeout=timeout_s + 2,
            )
        except asyncio.TimeoutError:
            raise ProviderFailure("timeout") from None
        # Match only the structured length rejection seen with truncate=false.
        # Never put arbitrary server text in retry feedback, exceptions or accounting.
        if self.low_memory and status == 400 and isinstance(payload, dict):
            error = payload.get("error")
            match = re.fullmatch(
                r"request \(([0-9]{1,10}) tokens\) exceeds the available context size \(([0-9]{1,10}) tokens\), try increasing it",
                error if isinstance(error, str) else "",
            )
            if match:
                # Keep at least 512 tokens for output. Do not resize the shared provider across sessions.
                if (model_id == "qwen3.5:4b" and self.context_size == int(match[2]) == 6144
                        and 6144 < int(match[1]) <= 7680):
                    if self._isolated_window:
                        # Later clauses can stay on the loaded runner. Only this retry has an exact output budget.
                        self.context_size = 8192
                    larger = copy(self)
                    larger.context_size = 8192
                    if int(match[1]) > 7168:
                        larger.output_limit = larger.context_size - int(match[1])
                    raise LocalWindowAvailable(larger)
                raise ProviderFailure("local_context", status=400)
        if status != 200:
            raise ProviderFailure("http", status=status)
        in_tokens = _reported_token_count(payload, "prompt_eval_count")
        out_tokens = _reported_token_count(payload, "eval_count")
        if self.low_memory and in_tokens is not None and out_tokens is not None and in_tokens + out_tokens > self.context_size:
            raise ProviderFailure("local_context", in_tokens=in_tokens, out_tokens=out_tokens)
        try:
            if not isinstance(payload, dict) or payload.get("done", True) is not True or payload.get("done_reason", "stop") != "stop":
                raise ValueError("incomplete local generation")
            data = json.loads(payload["message"]["content"], object_pairs_hook=_unique_fields)
            if not isinstance(data, dict):
                raise TypeError("local response must be a JSON object")
        except (KeyError, TypeError, ValueError, RecursionError):
            raise ProviderFailure("invalid_json", in_tokens=in_tokens, out_tokens=out_tokens) from None
        return LLMResponse(
            data=data,
            model_id=model_id,
            in_tokens=in_tokens or 0,
            out_tokens=out_tokens or 0,
            usage_known=in_tokens is not None and out_tokens is not None,
        )
