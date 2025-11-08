"""core utilities supporting the standalone llm implementation."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import logging
import os
import threading
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any, Final

from dotenv import load_dotenv


logger = logging.getLogger(__name__)

MIN_CONTEXT: Final[int] = 1024
MAX_CONTEXT: Final[int] = 2_097_152
DEFAULT_CONTEXT_WINDOW_SIZE: Final[int] = 8_192
CONTEXT_WINDOW_USAGE_RATIO: Final[float] = 0.85


class LLMContextLengthExceededError(Exception):
    """error raised when the request exceeds the model context window."""


class LLMEmptyResponseError(Exception):
    """error raised when the llm returns no meaningful content."""


class LLMToolExecutionError(Exception):
    """error raised when executing a tool callable fails."""


class FilteredStream(io.TextIOBase):
    """stdout/stderr wrapper hiding noisy litellm banners."""

    _lock: threading.Lock | None

    def __init__(self, original_stream: io.TextIOBase) -> None:
        """store the original stream and prepare locking."""

        self._original_stream = original_stream
        self._lock = threading.Lock()

    def write(self, data: str) -> int:
        """write to the wrapped stream filtering noisy lines."""

        if not self._lock:
            self._lock = threading.Lock()

        with self._lock:
            lower_data = data.lower()
            if (
                "litellm.info:" in lower_data
                or "consider using a smaller input" in lower_data
            ):
                return 0
            return self._original_stream.write(data)

    def flush(self) -> Any:
        """flush the wrapped stream."""

        if not self._lock:
            self._lock = threading.Lock()
        with self._lock:
            return self._original_stream.flush()

    def __getattr__(self, name: str) -> Any:
        """delegate attribute access to the wrapped stream."""

        return getattr(self._original_stream, name)

    @property
    def encoding(self) -> str:
        """mirror the wrapped stream encoding attribute."""

        return getattr(self._original_stream, "encoding", "utf-8")

    def isatty(self) -> bool:
        """mirror the wrapped stream tty status."""

        return self._original_stream.isatty()

    def fileno(self) -> int:
        """mirror the wrapped stream file descriptor."""

        return self._original_stream.fileno()

    def writable(self) -> bool:
        """report that the wrapper is writable."""

        return True


@contextmanager
def suppress_warnings() -> None:
    """temporarily silence litellm warnings/errors."""

    logger_ref = logging.getLogger("litellm")
    level = logger_ref.level
    logger_ref.setLevel(logging.ERROR)
    try:
        yield
    finally:
        logger_ref.setLevel(level)


def ensure_messages_list(messages: str | list[dict[str, str]]) -> list[dict[str, str]]:
    """normalize input into a litellm-compatible message list."""

    if isinstance(messages, str):
        return [{"role": "user", "content": messages}]
    return messages


ANTHROPIC_PREFIXES: tuple[str, ...] = ("anthropic/", "claude-", "claude/")


def format_messages_for_provider(model: str, messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """adjust messages according to provider requirements."""

    if model.lower().startswith("o1"):
        formatted: list[dict[str, str]] = []
        for message in messages:
            if message.get("role") == "system":
                formatted.append({"role": "assistant", "content": message.get("content", "")})
            else:
                formatted.append(message)
        return formatted

    if "mistral" in model.lower() and messages and messages[-1].get("role") == "assistant":
        return [*messages, {"role": "user", "content": "please continue."}]

    if "ollama" in model.lower() and messages and messages[-1].get("role") == "assistant":
        return [*messages, {"role": "user", "content": ""}]

    if not is_anthropic_model(model):
        return messages

    if not messages or messages[0].get("role") == "system":
        return [{"role": "user", "content": "."}, *messages]

    return messages


def is_anthropic_model(model: str) -> bool:
    """return true if the model belongs to anthropic."""

    lower = model.lower()
    return any(prefix in lower for prefix in ANTHROPIC_PREFIXES)


def build_prompt_hash(model: str, messages: list[dict[str, str]], params: dict[str, Any]) -> str:
    """produce a stable hash for caching purposes."""

    relevant = {
        "model": model,
        "messages": messages,
        "params": params,
    }
    serialized = json.dumps(relevant, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def run_listeners(
    listeners: list[Callable[[str, dict[str, Any]], Any]],
    event: str,
    payload: dict[str, Any],
    allow_async: bool = False,
) -> None:
    """dispatch events to listeners handling async/sync variants."""

    for listener in listeners:
        try:
            result = listener(event, payload)
            if allow_async and asyncio.iscoroutine(result):
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                if loop and not loop.is_closed():
                    loop.create_task(result)
                else:
                    asyncio.run(result)
        except Exception as exc:  # noqa: BLE001
            logger.exception("listener error on event %s: %s", event, exc)


def load_environment(dotenv_path: str | None = None) -> None:
    """load environment variables optionally from a dotenv file."""

    load_dotenv(dotenv_path)


def get_env(key: str, default: str | None = None) -> str | None:
    """helper to fetch environment variables."""

    return os.environ.get(key, default)


def extract_usage(data: Any) -> dict[str, Any] | None:
    """extract usage payload from litellm response chunk."""

    usage = None
    if isinstance(data, dict):
        usage = data.get("usage")
    elif hasattr(data, "usage") and not isinstance(getattr(data, "usage"), type):
        usage = getattr(data, "usage")
    if usage and isinstance(usage, dict):
        details = usage.get("prompt_tokens_details")
        if isinstance(details, dict):
            usage.setdefault("cached_tokens", details.get("cached_tokens", 0))
        else:
            usage.setdefault("cached_tokens", 0)
    return usage

