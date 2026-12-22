"""OpenRouter / OpenAI-compatible structured-output client (opt-in via OPENROUTER_API_KEY)."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Callable, Optional

from app.ai.gemini_client import Price
from app.ai.provider import LLMResponse, ProviderFailure

DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1"

Transport = Callable[[str, dict, dict, float], tuple]


def _clean_schema(schema: dict) -> dict:
    """Inline local $defs/$ref and strip JSON Schema meta keys for OpenAI-compatible json_schema."""
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(x) for x in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            ref = node["$ref"]
            if not ref.startswith("#/$defs/") or ref[len("#/$defs/"):] not in defs:
                raise ValueError(f"Unsupported $ref: {ref}")
            return walk(defs[ref[len("#/$defs/"):]])
        out: dict[str, Any] = {}
        for k, v in node.items():
            if k in ("$schema", "$id", "$defs", "title"):
                continue
            if k == "const":
                out["enum"] = [v]
            elif k == "properties" and isinstance(v, dict):
                out[k] = {pk: walk(pv) for pk, pv in v.items()}
            else:
                out[k] = walk(v)
        return out

    return walk(schema)


def to_openrouter_request(
    model_id: str, messages: list[dict], response_schema: dict, *, temperature: float
) -> dict:
    return {
        "model": model_id,
        "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
        "temperature": temperature,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "acra_structured_output",
                "strict": False,
                "schema": _clean_schema(response_schema),
            },
        },
    }


def _normalize_clause_payload(data: dict, response_schema: Optional[dict]) -> dict:
    """Clean minor non-strict OpenRouter quirks for clause-classification batches without inventing IDs."""
    if not isinstance(response_schema, dict):
        return data
    props = response_schema.get("properties")
    if not isinstance(props, dict) or set(props) != {"items"}:
        return data
    item_props = ((props.get("items") or {}).get("items") or {}).get("properties")
    if not isinstance(item_props, dict) or "clause_labels" not in item_props:
        return data
    items = data.get("items")
    if not isinstance(items, list):
        return data
    enum_set = set((((item_props.get("clause_labels") or {}).get("items") or {}).get("enum")) or [])
    cleaned_items = []
    for it in items:
        if not isinstance(it, dict) or "clause_id" not in it or not isinstance(it.get("clause_labels"), list):
            cleaned_items.append(it)
            continue
        seen: list[str] = []
        for lbl in it["clause_labels"]:
            if isinstance(lbl, str) and (not enum_set or lbl in enum_set) and lbl not in seen:
                seen.append(lbl)
        if len(seen) > 1 and "OTHER" in seen:
            seen = [x for x in seen if x != "OTHER"]
        if not seen:
            seen = ["OTHER"]
        cleaned_items.append({"clause_id": it["clause_id"], "clause_labels": seen[:3]})
    return {"items": cleaned_items}


def parse_openrouter_response(
    payload: dict,
    model_id: str,
    price: Optional[Price] = None,
    response_schema: Optional[dict] = None,
) -> LLMResponse:
    usage = payload.get("usage") if isinstance(payload, dict) else None
    in_tokens = int(usage["prompt_tokens"]) if isinstance(usage, dict) and "prompt_tokens" in usage else None
    out_tokens = int(usage["completion_tokens"]) if isinstance(usage, dict) and "completion_tokens" in usage else None
    cost = price.cost(in_tokens, out_tokens) if price and in_tokens is not None and out_tokens is not None else 0.0

    def fail(detail: str) -> ProviderFailure:
        return ProviderFailure("invalid_json", detail=detail, in_tokens=in_tokens, out_tokens=out_tokens, cost=cost)

    try:
        choice = payload["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise fail("missing choices/message/content") from None
    if choice.get("finish_reason") not in (None, "stop", "end_turn"):
        raise fail(f"finish_reason={choice.get('finish_reason')}")
    if not isinstance(content, str):
        raise fail("content is not string")
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise fail("content is not valid JSON") from None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            raise fail("content is not valid JSON") from None
    if not isinstance(data, dict):
        raise fail("root JSON is not object")
    data = _normalize_clause_payload(data, response_schema)
    return LLMResponse(
        data=data,
        model_id=model_id,
        in_tokens=in_tokens or 0,
        out_tokens=out_tokens or 0,
        cost=cost,
        usage_known=in_tokens is not None,
    )


def _requests_transport(url: str, headers: dict, body: dict, timeout_s: float):
    import requests

    try:
        r = requests.post(url, headers=headers, json=body, timeout=timeout_s)
    except requests.Timeout:
        raise ProviderFailure("timeout") from None
    except requests.RequestException:
        raise ProviderFailure("network") from None
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, None


class OpenRouterClient:
    def __init__(
        self,
        api_key: Optional[str],
        *,
        temperature: float = 0.0,
        base_url: str = DEFAULT_OPENROUTER_URL,
        transport: Optional[Transport] = None,
        price: Optional[Price] = None,
    ) -> None:
        if not api_key:
            raise ValueError("Missing OPENROUTER_API_KEY")
        self._api_key = api_key
        self.temperature = temperature
        self.base_url = base_url.rstrip("/")
        self._transport = transport or _requests_transport
        self.price = price

    def __repr__(self) -> str:
        return f"OpenRouterClient(temperature={self.temperature})"

    async def generate_structured(
        self, *, model_id: str, messages: list[dict], response_schema: dict, timeout_s: int
    ) -> LLMResponse:
        if not model_id:
            raise ValueError("model_id is required")
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        temp = 0.15 if len(messages) > 2 and self.temperature == 0.0 else self.temperature
        body = to_openrouter_request(model_id, messages, response_schema, temperature=temp)
        try:
            status, payload = await asyncio.wait_for(
                asyncio.to_thread(self._transport, url, headers, body, float(timeout_s)),
                timeout=timeout_s + 2,
            )
        except asyncio.TimeoutError:
            raise ProviderFailure("timeout") from None
        if status != 200:
            raise ProviderFailure("http", status=status)
        if not isinstance(payload, dict):
            raise ProviderFailure("invalid_json", detail="body is not JSON")
        return parse_openrouter_response(payload, model_id, self.price, response_schema=response_schema)
