#!/usr/bin/env python3
"""SubQ API client encoding the competition's non-negotiable rules.

Every request from the scripts (and, by mirror, the web backend) goes through
this module so the constraints live in one place:

* Chat Completions only: ``POST /chat/completions``, never the Responses API.
* Pinned model IDs: ``subq-savant-1.4`` and ``subq-snap-1.3``.
* ``temperature`` is never sent (only ``1`` is accepted).
* ``reasoning_effort`` is one of ``low``/``high``/``max``; ``none`` is rejected
  locally instead of costing a round trip.
* ``max_tokens`` is omitted or ``>= 16000``; ``max_completion_tokens`` is never
  sent.
* No request mixes tool calling with structured JSON output.
* Streaming responses must end with ``data: [DONE]``.
* Concurrent input tokens are capped (default 5M) and 429/5xx are retried with
  full-jitter exponential backoff, because 429s carry no ``Retry-After``.
"""

from __future__ import annotations

import json
import os
import random
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

DEFAULT_BASE_URL = "https://api.subq.ai/v1"
SAVANT_MODEL = "subq-savant-1.4"
SNAP_MODEL = "subq-snap-1.3"
REASONING_EFFORTS = frozenset({"low", "high", "max"})
MIN_MAX_TOKENS = 16_000
DEFAULT_CONCURRENT_TOKENS = 5_000_000
RETRY_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504})
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def load_dotenv(path: Path = ENV_FILE) -> None:
    """Fill os.environ from a .env file. Real environment variables win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv()


class SubqError(RuntimeError):
    """HTTP or protocol failure from the SubQ API."""

    def __init__(self, status: int, body: Any, path: str) -> None:
        super().__init__(f"SubQ {path} failed (HTTP {status}): {body}")
        self.status = status
        self.body = body
        self.path = path


class TokenBudget:
    """Org-wide concurrent input-token budget.

    The default 5M limit means a single 3.5M-token request effectively
    serializes the archive runs, while small requests can still overlap.
    """

    def __init__(self, limit: int = DEFAULT_CONCURRENT_TOKENS) -> None:
        if limit <= 0:
            raise ValueError("limit must be positive")
        self._limit = limit
        self._used = 0
        self._cond = threading.Condition()

    @property
    def used(self) -> int:
        with self._cond:
            return self._used

    @contextmanager
    def reserve(self, tokens: int) -> Iterator[None]:
        tokens = max(1, int(tokens))
        if tokens > self._limit:
            raise ValueError(f"request reserves {tokens:,} tokens, over the {self._limit:,} limit")
        with self._cond:
            while self._used + tokens > self._limit:
                self._cond.wait()
            self._used += tokens
        try:
            yield
        finally:
            with self._cond:
                self._used -= tokens
                self._cond.notify_all()


def _full_jitter(attempt: int) -> float:
    """Exponential backoff with full jitter, capped at 60s."""
    return random.uniform(0.0, min(60.0, 2.0 ** attempt))


def build_messages(system_prompt: str, archive_block: str, query: str) -> list[dict[str, str]]:
    """Byte-stable prefix: system prompt + serialized archive, query last.

    Nothing dynamic (timestamps, run IDs, arm labels) may enter the prefix, or
    the provider's prompt cache stops matching.
    """
    return [
        {"role": "system", "content": f"{system_prompt}\n\n<archive>\n{archive_block}\n</archive>"},
        {"role": "user", "content": query},
    ]


def estimate_tokens(text: str) -> int:
    """Conservative pre-flight estimate; the real count comes from the tokenizer."""
    return int(len(text) / 3.5) + 1


def estimate_messages(messages: list[dict[str, str]]) -> int:
    return sum(estimate_tokens(m.get("content", "")) for m in messages) + 16


def _iter_sse(response: Any) -> Iterator[str]:
    for raw in response:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line or line.startswith(":"):
            continue
        if line.startswith("data:"):
            yield line[5:].strip()


@dataclass
class SubqClient:
    api_key: str = field(default_factory=lambda: os.environ.get("SUBQ_API_KEY", ""))
    base_url: str = field(default_factory=lambda: os.environ.get("SUBQ_BASE_URL", DEFAULT_BASE_URL))
    budget: TokenBudget = field(default_factory=TokenBudget)
    timeout: int = 900
    max_retries: int = 8

    def __post_init__(self) -> None:
        if not self.api_key:
            raise SubqError(401, "SUBQ_API_KEY is not set", "<config>")
        self.base_url = self.base_url.rstrip("/")

    # -- transport ---------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @contextmanager
    def _open(self, path: str, payload: dict[str, Any]) -> Iterator[Any]:
        body = json.dumps(payload).encode()
        url = f"{self.base_url}{path}"
        attempt = 0
        while True:
            request = urllib.request.Request(
                url, data=body, headers=self._headers(), method="POST"
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    yield response
                    return
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", errors="replace")
                try:
                    detail: Any = json.loads(raw)
                except json.JSONDecodeError:
                    detail = raw
                if exc.code in RETRY_STATUS and attempt < self.max_retries:
                    attempt += 1
                    time.sleep(_full_jitter(attempt))
                    continue
                raise SubqError(exc.code, detail, path) from exc
            except urllib.error.URLError as exc:
                if attempt < self.max_retries:
                    attempt += 1
                    time.sleep(_full_jitter(attempt))
                    continue
                raise SubqError(0, str(exc.reason), path) from exc
            except OSError as exc:
                # Connection resets and remote disconnects surface here, not as
                # URLError. Long 3.5M-token uploads do occasionally get reset.
                if attempt < self.max_retries:
                    attempt += 1
                    time.sleep(_full_jitter(attempt))
                    continue
                raise SubqError(0, f"{type(exc).__name__}: {exc}", path) from exc

    # -- Savant: chat completions -----------------------------------------

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        reasoning_effort: str = "low",
        max_tokens: int | None = MIN_MAX_TOKENS,
        input_tokens: int | None = None,
        model: str = SAVANT_MODEL,
        tools: list[dict[str, Any]] | None = None,
        response_format: dict[str, Any] | None = None,
        prompt_cache_key: str | None = None,
        seed: int | None = None,
        metadata: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        _validate_chat(messages, reasoning_effort, max_tokens)
        if tools and response_format:
            raise ValueError("never mix tool calling and structured outputs in one request")

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "reasoning_effort": reasoning_effort,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if tools:
            payload["tools"] = tools
        if response_format:
            payload["response_format"] = response_format
        if prompt_cache_key:
            payload["prompt_cache_key"] = prompt_cache_key
        if seed is not None:
            payload["seed"] = seed
        if metadata:
            if len(metadata) > 16 or any(
                len(key) > 64 or len(value) > 512 for key, value in metadata.items()
            ):
                raise ValueError("metadata allows 16 pairs, keys <= 64, values <= 512 chars")
            payload["metadata"] = metadata

        with self.budget.reserve(input_tokens or estimate_messages(messages)):
            with self._open("/chat/completions", payload) as response:
                return json.loads(response.read())

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        reasoning_effort: str = "low",
        max_tokens: int | None = MIN_MAX_TOKENS,
        input_tokens: int | None = None,
        model: str = SAVANT_MODEL,
        prompt_cache_key: str | None = None,
        seed: int | None = None,
    ) -> Iterator[str]:
        """Yield content deltas; raise if the stream closes without [DONE]."""
        _validate_chat(messages, reasoning_effort, max_tokens)
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "reasoning_effort": reasoning_effort,
            "stream": True,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if prompt_cache_key:
            payload["prompt_cache_key"] = prompt_cache_key
        if seed is not None:
            payload["seed"] = seed

        with self.budget.reserve(input_tokens or estimate_messages(messages)):
            with self._open("/chat/completions", payload) as response:
                saw_done = False
                for data in _iter_sse(response):
                    if data == "[DONE]":
                        saw_done = True
                        break
                    chunk = json.loads(data)
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    if delta.get("content"):
                        yield delta["content"]
                if not saw_done:
                    raise SubqError(
                        0, "stream closed without data: [DONE]", "/chat/completions"
                    )

    # -- Snap: systemone ---------------------------------------------------

    def systemone(
        self,
        *,
        questions: dict[str, dict[str, Any]],
        state: dict[str, Any] | None = None,
        input: str = "",
        model: str = SNAP_MODEL,
        input_tokens: int | None = None,
    ) -> dict[str, Any]:
        """Typed decision call used by the citation gate.

        ``questions`` maps a label to a decision:
          {"type": "noul",  "instructions": "..."}
          {"type": "score", "instructions": "...", "criteria": [level, level, ...]}

        Responses come back under ``answers``:
          noul  -> {"type": "noul", "noul": <probability>}
          score -> {"type": "score", "score": <level>, "legend": {...},
                    "probabilities": {...}, "confidence": <probability>}

        Quirk pinned against the live API: ``input`` is accepted but ignored by
        Snap 1.3 -- empty and 500-word inputs produce identical token counts and
        answers. Put the claim and cited passage in ``state``, which is
        serialized into the prompt.
        """
        payload: dict[str, Any] = {
            "model": model,
            "input": input,
            "state": state or {},
            "questions": questions,
        }
        if input_tokens is None:
            context = json.dumps({"state": state or {}, "questions": questions})
            input_tokens = estimate_tokens(context)
        with self.budget.reserve(input_tokens):
            with self._open("/systemone", payload) as response:
                return json.loads(response.read())

    # -- introspection -----------------------------------------------------

    def list_models(self) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}/models",
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read())


def _validate_chat(
    messages: list[dict[str, str]], reasoning_effort: str, max_tokens: int | None
) -> None:
    if reasoning_effort not in REASONING_EFFORTS:
        raise ValueError(
            f"reasoning_effort must be one of {sorted(REASONING_EFFORTS)}; "
            f"got {reasoning_effort!r} (never 'none')"
        )
    if max_tokens is not None and max_tokens < MIN_MAX_TOKENS:
        raise ValueError(
            f"max_tokens must be omitted or >= {MIN_MAX_TOKENS}; got {max_tokens}"
        )
    if not messages:
        raise ValueError("messages must not be empty")
    if messages[-1].get("role") != "user":
        raise ValueError("the last message must be the user query")


# -- response helpers ------------------------------------------------------


def first_message(response: dict[str, Any]) -> dict[str, Any]:
    return response["choices"][0]["message"]


def message_text(response: dict[str, Any]) -> str | None:
    return first_message(response).get("content")


def reasoning_text(response: dict[str, Any]) -> str:
    message = first_message(response)
    return message.get("reasoning") or message.get("reasoning_content") or ""


def cached_tokens(response: dict[str, Any]) -> int:
    usage = response.get("usage") or {}
    details = usage.get("prompt_tokens_details") or {}
    return int(details.get("cached_tokens") or 0)
