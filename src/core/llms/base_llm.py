"""base llm abstraction for standalone usage."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Final


DEFAULT_CONTEXT_WINDOW_SIZE: Final[int] = 4096
DEFAULT_SUPPORTS_STOP_WORDS: Final[bool] = True


class BaseLLM(ABC):
    """base class defining the llm interface."""

    def __init__(
        self,
        model: str,
        temperature: float | None = None,
        stop: list[str] | None = None,
    ) -> None:
        """initialize the llm with minimal configuration."""

        self.model = model
        self.temperature = temperature
        self.stop: list[str] = stop or []

    @abstractmethod
    def call(
        self,
        messages: str | list[dict[str, str]],
        tools: list[dict] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Any | None = None,
        from_agent: Any | None = None,
    ) -> str | Any:
        """issue a completion request to the llm."""

    def supports_stop_words(self) -> bool:
        """return true when the llm natively supports stop sequences."""

        return DEFAULT_SUPPORTS_STOP_WORDS

    def get_context_window_size(self) -> int:
        """return the default context window size for the llm."""

        return DEFAULT_CONTEXT_WINDOW_SIZE

