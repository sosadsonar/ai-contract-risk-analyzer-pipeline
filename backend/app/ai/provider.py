"""LLMProvider abstraction, CallLedger và retry matrix (TDD §13.4, C-07).

Quy tắc cứng:
  * MỖI request thật tới provider — kể cả retry — gọi `ledger.before_call()` TRƯỚC khi gửi và
    `ledger.after_call()` đúng một lần sau response/lỗi/hủy (kể cả output sai schema).
  * Retry tự động tối đa `max_retries` (≤1) cho MỘT lần gọi, tính chung mọi loại lỗi:
    timeout/mạng, 429 (backoff + jitter), 5xx, response sai schema (kèm phản hồi lỗi validate).
    Không lặp 4xx với cùng cấu hình. Riêng Dev cục bộ có thể đổi cửa sổ cho một điều khoản quá dài.
  * Không bao giờ đưa nội dung prompt/response, API key vào message lỗi hoặc log.
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional, Protocol

from app.domain.errors import AiOutputInvalid, AiProviderError, AiTimeout, StageCancelled

MAX_AUTO_RETRY = 1  # TDD §4.1: LLM_AUTO_RETRY không vượt 1
BACKOFF_BASE_S = 1.0


@dataclass(frozen=True)
class LLMResponse:
    """Kết quả đã parse JSON từ provider. `data` chưa được tin: adapter phải validate."""

    data: dict
    model_id: str
    in_tokens: int = 0
    out_tokens: int = 0
    cost: float = 0.0
    # False khi provider không trả usage (ledger vẫn nhận 0, nhưng 0 này nghĩa là "không biết").
    usage_known: bool = True


class ProviderFailure(Exception):
    """Lỗi tầng provider (chưa phân loại theo domain). `kind` ∈ timeout|network|http|invalid_json|local_context."""

    def __init__(self, kind: str, *, status: Optional[int] = None, detail: str = "",
                 in_tokens: Optional[int] = None, out_tokens: Optional[int] = None,
                 cost: float = 0.0) -> None:
        super().__init__(f"{kind}:{status}" if status else kind)
        self.kind = kind
        self.status = status
        self.detail = detail  # đã lọc: không chứa key/nội dung hợp đồng
        # OI-05 §2.4: usage của response lỗi (vd. JSON hỏng, finishReason=MAX_TOKENS) vẫn bị tính
        # tiền nên phải vào ledger. None = provider không trả usage (khác với 0 token thật).
        self.in_tokens = in_tokens
        self.out_tokens = out_tokens
        self.cost = cost

    @property
    def usage_known(self) -> bool:
        return self.in_tokens is not None and self.out_tokens is not None

    @property
    def retryable(self) -> bool:
        if self.kind in ("timeout", "network", "invalid_json"):
            return True
        return self.kind == "http" and self.status is not None and (
            self.status == 429 or 500 <= self.status <= 599
        )


class LLMProvider(Protocol):
    async def generate_structured(
        self, *, model_id: str, messages: list[dict], response_schema: dict, timeout_s: int
    ) -> LLMResponse: ...


class LocalWindowAvailable(ProviderFailure):
    """Local runtime rejected a prompt before inference and offered a bounded larger window."""

    def __init__(self, larger: LLMProvider):
        super().__init__("local_context", status=400)
        self.larger = larger


class CallLedger(Protocol):
    def before_call(self) -> None: ...

    def after_call(
        self, in_tokens: int, out_tokens: int, cost: float, error_code: Optional[str] = None
    ) -> None: ...


@dataclass
class InMemoryLedger:
    """Ledger cho dev/test; bản thật (quota SQLite + RunLog) do N4 làm ở C-16."""

    calls: int = 0
    in_tokens: int = 0
    out_tokens: int = 0
    cost: float = 0.0
    errors: list[str] = field(default_factory=list)
    max_calls: Optional[int] = None

    def before_call(self) -> None:
        if self.max_calls is not None and self.calls >= self.max_calls:
            raise AiProviderError("QUOTA_EXHAUSTED")
        self.calls += 1

    def after_call(self, in_tokens, out_tokens, cost, error_code=None) -> None:
        self.in_tokens += in_tokens
        self.out_tokens += out_tokens
        self.cost += cost
        if error_code:
            self.errors.append(error_code)


class LocalContextExceeded(AiProviderError):
    """No output was generated. Only a smaller group of whole clauses can be attempted."""


def _domain_error(f: ProviderFailure) -> Exception:
    if f.kind == "local_context":
        return LocalContextExceeded(f.kind, status=f.status)
    if f.kind == "timeout":
        return AiTimeout()
    if f.kind == "invalid_json":
        return AiOutputInvalid("provider không trả JSON hợp lệ")
    return AiProviderError(f.kind, status=f.status)


async def call_with_retry(
    provider: LLMProvider,
    ledger: CallLedger,
    *,
    model_id: str,
    messages: list[dict],
    response_schema: dict,
    timeout_s: int,
    validate: Optional[Callable[[dict], Any]] = None,
    validate_final: Optional[Callable[[dict], Any]] = None,
    max_retries: int = MAX_AUTO_RETRY,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    rng: Callable[[], float] = random.random,
    allow_context_growth: bool = False,
    cancel: Optional[Callable[[], bool]] = None,
) -> tuple[LLMResponse, Any]:
    """Gọi provider theo retry matrix. Trả (response, kết quả `validate`).

    `validate(data)` raise ValueError nếu response sai nội dung; lần retry sau thêm một message
    `user` mô tả lỗi (không chứa nội dung hợp đồng) để model sửa theo CÙNG schema.
    """
    max_retries = min(max(max_retries, 0), MAX_AUTO_RETRY)
    attempt = 0
    required = response_schema.get("required", [])
    stage = "risk" if any(k in required for k in ("schema_version", "quote", "evidence")) else "clause"

    def record_invalid(reason):
        logging.getLogger(__name__).warning(
            "AI output rejected stage=%s reason=%s attempt=%d retry=%s",
            stage, reason, attempt + 1, attempt < max_retries,
        )

    msgs = list(messages)
    while True:
        if attempt and cancel is not None and cancel():
            raise StageCancelled()
        ledger.before_call()  # kể cả retry; có thể raise (quota) → không gửi
        try:
            resp = await provider.generate_structured(
                model_id=model_id, messages=msgs, response_schema=response_schema, timeout_s=timeout_s
            )
        except ProviderFailure as f:
            ledger.after_call(f.in_tokens or 0, f.out_tokens or 0, f.cost,
                              error_code=f"{f.kind}:{f.status}" if f.status else f.kind)
            if f.kind == "invalid_json":
                record_invalid("invalid_json")
            if isinstance(f, LocalWindowAvailable) and allow_context_growth and attempt < max_retries:
                provider = f.larger
                attempt += 1
                continue
            if f.retryable and attempt < max_retries:
                attempt += 1
                if f.status == 429:  # backoff + jitter
                    await sleep(BACKOFF_BASE_S * (1 + rng()))
                continue
            raise _domain_error(f) from None
        except asyncio.CancelledError:
            ledger.after_call(0, 0, 0.0, error_code="cancelled")
            raise
        except Exception:
            ledger.after_call(0, 0, 0.0, error_code="INTERNAL_ERROR")
            raise
        if validate is None:
            ledger.after_call(resp.in_tokens, resp.out_tokens, resp.cost)
            return resp, None
        try:
            check = validate_final if attempt >= max_retries and validate_final is not None else validate
            parsed = check(resp.data)
        except ValueError as e:
            record_invalid("schema_invalid")
            ledger.after_call(resp.in_tokens, resp.out_tokens, resp.cost, error_code="schema_invalid")
            if attempt < max_retries:
                attempt += 1
                msgs = list(messages) + [{
                    "role": "user",
                    "content": "Phản hồi trước không hợp lệ: " + str(e)[:1200]
                    + ". Trả lại JSON đúng schema, chỉ gồm các trường được yêu cầu.",
                }]
                continue
            raise AiOutputInvalid(str(e)[:200]) from None
        except AiOutputInvalid as exc:
            # The final semantic validator can reject an empty sanitized explanation.
            record_invalid("output_invalid")
            ledger.after_call(resp.in_tokens, resp.out_tokens, resp.cost, error_code=exc.code)
            raise
        except asyncio.CancelledError:
            ledger.after_call(resp.in_tokens, resp.out_tokens, resp.cost, error_code="cancelled")
            raise
        except Exception:
            ledger.after_call(resp.in_tokens, resp.out_tokens, resp.cost, error_code="INTERNAL_ERROR")
            raise
        ledger.after_call(resp.in_tokens, resp.out_tokens, resp.cost)
        return resp, parsed
