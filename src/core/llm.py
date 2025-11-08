"""standalone llm implementation leveraging litellm."""

from __future__ import annotations

import json
import logging
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import litellm
from litellm.exceptions import ContextWindowExceededError
from litellm.types.utils import ChatCompletionDeltaToolCall

from .llms.base_llm import BaseLLM
from .llms.utils import (
    CacheConfig,
    CacheFactory,
    FilteredStream,
    LLMContextLengthExceededError,
    LLMEmptyResponseError,
    LLMToolExecutionError,
    PricingResolver,
    build_prompt_hash,
    ensure_messages_list,
    extract_usage,
    format_messages_for_provider,
    run_listeners,
)


logger = logging.getLogger(__name__)


@dataclass
class LLMConfig:
    """configuration used to instantiate llm."""

    model: str
    temperature: float | None = None
    top_p: float | None = None
    n: int | None = None
    stop: list[str] | None = None
    max_completion_tokens: int | None = None
    max_tokens: int | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None
    logit_bias: dict[int, float] | None = None
    response_format: type[Any] | None = None
    seed: int | None = None
    logprobs: int | None = None
    top_logprobs: int | None = None
    base_url: str | None = None
    api_base: str | None = None
    api_version: str | None = None
    api_key: str | None = None
    reasoning_effort: str | None = None
    timeout: float | int | None = None
    stream: bool = False
    suppress_banners: bool = True
    allow_async_listeners: bool = False
    additional_params: dict[str, Any] = field(default_factory=dict)
    listeners: list[Callable[[str, dict[str, Any]], Any]] = field(default_factory=list)
    cache: CacheConfig = field(default_factory=CacheConfig)
    pricing_cache_path: Path | None = None
    pricing_overrides: dict[str, dict[str, Any]] | None = None
    dotenv_path: str | None = None


class AccumulatedToolArgs:
    """container storing partial tool call arguments."""

    def __init__(self) -> None:
        self.function_name: str | None = None
        self.arguments: str = ""


class LLM(BaseLLM):
    """primary interface for issuing llm requests."""

    def __init__(self, **kwargs: Any) -> None:
        config = self._load_config(kwargs)
        super().__init__(config.model, config.temperature, config.stop)
        self.config = config
        litellm.drop_params = True
        if self.config.suppress_banners:
            if not isinstance(sys.stdout, FilteredStream):
                sys.stdout = FilteredStream(sys.stdout)
            if not isinstance(sys.stderr, FilteredStream):
                sys.stderr = FilteredStream(sys.stderr)
        self.listeners = config.listeners
        self.cache_backend = CacheFactory.create(config.cache)
        self.pricing_resolver = PricingResolver(
            cache_path=config.pricing_cache_path
            if config.pricing_cache_path
            else Path.home() / ".llm_cache" / "model_prices.json",
            overrides=config.pricing_overrides,
        )

    @staticmethod
    def from_config(config: dict[str, Any], profile: str | None = None) -> "LLM":
        """instantiate an llm from config dict."""

        profile_data = config.copy()
        if profile:
            profile_data.update(config.get("profiles", {}).get(profile, {}))
        return LLM(**profile_data)

    def call(
        self,
        messages: str | list[dict[str, str]],
        tools: list[dict] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Any | None = None,
        from_agent: Any | None = None,
    ) -> Any:
        """execute a completion request."""

        normalized_messages = format_messages_for_provider(
            self.model, ensure_messages_list(messages)
        )
        cache_key = build_prompt_hash(self.model, normalized_messages, self._cache_params())
        cached = self.cache_backend.read(cache_key)
        if cached is not None:
            run_listeners(
                self.listeners,
                "cache_hit",
                {"model": self.model, "cache_key": cache_key},
                self.config.allow_async_listeners,
            )
            return cached
        run_listeners(
            self.listeners,
            "cache_miss",
            {"model": self.model, "cache_key": cache_key},
            self.config.allow_async_listeners,
        )
        params = self._prepare_completion_params(normalized_messages, tools)
        run_listeners(
            self.listeners,
            "request_started",
            {"model": self.model, "params": params},
            self.config.allow_async_listeners,
        )
        try:
            if self.config.stream:
                result = self._handle_streaming_response(
                    params,
                    callbacks,
                    available_functions,
                    from_task,
                    from_agent,
                )
            else:
                result = self._handle_non_streaming_response(
                    params,
                    callbacks,
                    available_functions,
                    from_task,
                    from_agent,
                )
            self.cache_backend.write(cache_key, result, ttl=self.config.cache.ttl)
            return result
        except ContextWindowExceededError as exc:
            raise LLMContextLengthExceededError(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            run_listeners(
                self.listeners,
                "request_failed",
                {"model": self.model, "error": str(exc)},
                self.config.allow_async_listeners,
            )
            raise

    def _prepare_completion_params(
        self, messages: list[dict[str, str]], tools: list[dict] | None
    ) -> dict[str, Any]:
        """prepare parameters for litellm completion call."""

        params = {
            "model": self.model,
            "messages": messages,
            "timeout": self.config.timeout,
            "temperature": self.config.temperature,
            "top_p": self.config.top_p,
            "n": self.config.n,
            "stop": self.stop if self.stop else None,
            "max_tokens": self.config.max_tokens or self.config.max_completion_tokens,
            "presence_penalty": self.config.presence_penalty,
            "frequency_penalty": self.config.frequency_penalty,
            "logit_bias": self.config.logit_bias,
            "response_format": self.config.response_format,
            "seed": self.config.seed,
            "logprobs": self.config.logprobs,
            "top_logprobs": self.config.top_logprobs,
            "api_base": self.config.api_base,
            "base_url": self.config.base_url,
            "api_version": self.config.api_version,
            "api_key": self.config.api_key,
            "stream": self.config.stream,
            "tools": tools,
            "reasoning_effort": self.config.reasoning_effort,
            **self.config.additional_params,
        }
        return {key: value for key, value in params.items() if value is not None}

    def _handle_streaming_response(
        self,
        params: dict[str, Any],
        callbacks: list[Any] | None,
        available_functions: dict[str, Any] | None,
        from_task: Any | None,
        from_agent: Any | None,
    ) -> Any:
        """process streaming results from litellm."""

        params["stream"] = True
        params["stream_options"] = {"include_usage": True}
        full_response = ""
        last_chunk = None
        usage_info = None
        accumulated_tool_args: defaultdict[int, AccumulatedToolArgs] = defaultdict(
            AccumulatedToolArgs
        )
        try:
            for chunk in litellm.completion(**params):
                last_chunk = chunk
                usage_candidate = extract_usage(chunk)
                if usage_candidate:
                    usage_info = usage_candidate
                text_chunk, tool_result = self._extract_stream_chunk(
                    chunk, accumulated_tool_args, available_functions
                )
                if text_chunk:
                    full_response += text_chunk
                    run_listeners(
                        self.listeners,
                        "stream_chunk",
                        {"model": self.model, "chunk": text_chunk},
                        self.config.allow_async_listeners,
                    )
                if tool_result is not None:
                    run_listeners(
                        self.listeners,
                        "request_completed",
                        {
                            "model": self.model,
                            "response": tool_result,
                            "usage": usage_info,
                            "cost": self.pricing_resolver.estimate_cost(
                                self.model, usage_info or {}
                            ),
                        },
                        self.config.allow_async_listeners,
                    )
                    return tool_result
            if not full_response.strip() and last_chunk is not None:
                full_response = self._extract_content_from_last_chunk(last_chunk)
            if not full_response.strip() and not accumulated_tool_args:
                raise LLMEmptyResponseError("no content received from streaming response")
            if available_functions:
                tool_result = self._finalize_tool_calls(
                    last_chunk, accumulated_tool_args, available_functions
                )
                if tool_result is not None:
                    return tool_result
            run_listeners(
                self.listeners,
                "request_completed",
                {
                    "model": self.model,
                    "response": full_response,
                    "usage": usage_info,
                    "cost": self.pricing_resolver.estimate_cost(
                        self.model, usage_info or {}
                    ),
                },
                self.config.allow_async_listeners,
            )
            return full_response
        except ContextWindowExceededError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"failed streaming response: {exc}") from exc

    def _handle_non_streaming_response(
        self,
        params: dict[str, Any],
        callbacks: list[Any] | None,
        available_functions: dict[str, Any] | None,
        from_task: Any | None,
        from_agent: Any | None,
    ) -> Any:
        """process non-streaming response."""

        try:
            response = litellm.completion(**params)
        except ContextWindowExceededError:
            raise
        response_message = getattr(response.choices[0], "message", None)
        text_response = getattr(response_message, "content", "")
        tool_calls = getattr(response_message, "tool_calls", [])
        usage_info = getattr(response, "usage", None)
        if (not tool_calls or not available_functions) and text_response:
            run_listeners(
                self.listeners,
                "request_completed",
                {
                    "model": self.model,
                    "response": text_response,
                    "usage": usage_info,
                    "cost": self.pricing_resolver.estimate_cost(
                        self.model, usage_info or {}
                    ),
                },
                self.config.allow_async_listeners,
            )
            return text_response
        if tool_calls and not available_functions and not text_response:
            return tool_calls
        tool_result = self._handle_tool_call(tool_calls, available_functions)
        if tool_result is not None:
            return tool_result
        run_listeners(
            self.listeners,
            "request_completed",
            {
                "model": self.model,
                "response": text_response,
                "usage": usage_info,
                "cost": self.pricing_resolver.estimate_cost(
                    self.model, usage_info or {}
                ),
            },
            self.config.allow_async_listeners,
        )
        return text_response

    def _handle_tool_call(
        self,
        tool_calls: list[Any],
        available_functions: dict[str, Any] | None,
    ) -> Any:
        """execute a tool call if supported."""

        if not tool_calls or not available_functions:
            return None
        tool_call = tool_calls[0]
        function_name = getattr(tool_call.function, "name", None)
        if not function_name:
            return None
        function_args = {}
        try:
            function_args = json.loads(tool_call.function.arguments)
        except json.JSONDecodeError as exc:
            raise LLMToolExecutionError(
                f"invalid tool call arguments: {exc}"
            ) from exc
        if function_name not in available_functions:
            raise LLMToolExecutionError(f"tool {function_name} not registered")
        try:
            run_listeners(
                self.listeners,
                "tool_call_started",
                {"tool_name": function_name, "args": function_args},
                self.config.allow_async_listeners,
            )
            result = available_functions[function_name](**function_args)
            run_listeners(
                self.listeners,
                "tool_call_finished",
                {"tool_name": function_name, "result": result},
                self.config.allow_async_listeners,
            )
            return result
        except Exception as exc:  # noqa: BLE001
            run_listeners(
                self.listeners,
                "tool_call_error",
                {"tool_name": function_name, "error": str(exc)},
                self.config.allow_async_listeners,
            )
            raise LLMToolExecutionError(str(exc)) from exc

    def _extract_stream_chunk(
        self,
        chunk: Any,
        accumulated: defaultdict[int, AccumulatedToolArgs],
        available_functions: dict[str, Any] | None,
    ) -> tuple[str, Any | None]:
        """extract content and tool results from streaming chunk."""

        if isinstance(chunk, dict):
            choices = chunk.get("choices")
        else:
            choices = getattr(chunk, "choices", None)
        if not choices:
            return "", None
        choice = choices[0]
        delta = getattr(choice, "delta", None) or choice.get("delta")
        if not delta:
            return "", None
        content = getattr(delta, "content", None)
        if content is None and isinstance(delta, dict):
            content = delta.get("content")
        tool_calls = delta.get("tool_calls") if isinstance(delta, dict) else None
        if tool_calls:
            return self._handle_streaming_tool_calls(
                tool_calls, accumulated, available_functions
            )
        return content or "", None

    def _extract_content_from_last_chunk(self, chunk: Any) -> str:
        """attempt to recover content from final chunk."""

        if isinstance(chunk, dict):
            choices = chunk.get("choices")
        else:
            choices = getattr(chunk, "choices", None)
        if not choices:
            return ""
        choice = choices[0]
        message = getattr(choice, "message", None)
        if message is None and isinstance(choice, dict):
            message = choice.get("message")
        if not message:
            return ""
        content = getattr(message, "content", None)
        if content is None and isinstance(message, dict):
            content = message.get("content")
        return content or ""

    def _handle_streaming_tool_calls(
        self,
        tool_calls: list[ChatCompletionDeltaToolCall],
        accumulated: defaultdict[int, AccumulatedToolArgs],
        available_functions: dict[str, Any] | None,
    ) -> tuple[str, Any | None]:
        """process tool calls emitted during streaming."""

        chunk_text = ""
        tool_result: Any | None = None
        for tool_call in tool_calls:
            current = accumulated[tool_call.index]
            if tool_call.function.name:
                current.function_name = tool_call.function.name
            if tool_call.function.arguments:
                current.arguments += tool_call.function.arguments
                chunk_text += tool_call.function.arguments
            if current.function_name and current.arguments:
                try:
                    json.loads(current.arguments)
                    if available_functions:
                        synthetic_call = self._make_tool_call(
                            current.function_name, current.arguments
                        )
                        tool_result = self._handle_tool_call(
                            [synthetic_call], available_functions
                        )
                        if tool_result is not None:
                            break
                except json.JSONDecodeError:
                    continue
        return chunk_text, tool_result

    def _finalize_tool_calls(
        self,
        last_chunk: Any,
        accumulated: defaultdict[int, AccumulatedToolArgs],
        available_functions: dict[str, Any],
    ) -> Any:
        """evaluate tool calls accumulated during streaming."""

        if not last_chunk:
            return None
        if isinstance(last_chunk, dict):
            choices = last_chunk.get("choices")
        else:
            choices = getattr(last_chunk, "choices", None)
        if not choices:
            return None
        choice = choices[0]
        message = getattr(choice, "message", None)
        if message is None and isinstance(choice, dict):
            message = choice.get("message")
        if not message:
            return None
        tool_calls = getattr(message, "tool_calls", None)
        if tool_calls is None and isinstance(message, dict):
            tool_calls = message.get("tool_calls")
        if not tool_calls:
            return None
        return self._handle_tool_call(tool_calls, available_functions)

    @staticmethod
    def _make_tool_call(name: str, arguments: str) -> Any:
        """create a minimal tool call structure for invocation."""

        function = type("Function", (), {"name": name, "arguments": arguments})
        return type("ToolCall", (), {"function": function()})()

    def _cache_params(self) -> dict[str, Any]:
        """collect parameters relevant for cache hashing."""

        return {
            "temperature": self.config.temperature,
            "top_p": self.config.top_p,
            "max_tokens": self.config.max_tokens,
            "stop": self.stop,
            "stream": self.config.stream,
        }

    def _load_config(self, kwargs: dict[str, Any]) -> LLMConfig:
        """validate and construct llm configuration."""

        config_kwargs = kwargs.copy()
        stop = config_kwargs.get("stop")
        if isinstance(stop, str):
            config_kwargs["stop"] = [stop]
        listeners = config_kwargs.get("listeners")
        if listeners is None:
            config_kwargs["listeners"] = []
        cache_cfg = config_kwargs.get("cache")
        if isinstance(cache_cfg, dict):
            config_kwargs["cache"] = CacheConfig(**cache_cfg)
        else:
            config_kwargs["cache"] = cache_cfg or CacheConfig()
        return LLMConfig(**config_kwargs)

