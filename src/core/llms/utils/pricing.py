"""pricing resolver for estimating llm call costs."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import httpx


logger = logging.getLogger(__name__)

PRICE_TABLE_URL: Final[str] = (
    "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
)
DEFAULT_STALE_THRESHOLD_SECONDS: Final[int] = 30 * 24 * 60 * 60

DEFAULT_PRICE_SNAPSHOT: dict[str, dict[str, Any]] = {
    "openai/gpt-4o": {
        "prompt": 5.0e-6,
        "completion": 15.0e-6,
    },
    "openai/gpt-4o-mini": {
        "prompt": 3.0e-7,
        "completion": 6.0e-7,
    },
    "anthropic/claude-3-5-sonnet": {
        "prompt": 1.5e-6,
        "completion": 2.0e-6,
    },
    "anthropic/claude-3-5-haiku": {
        "prompt": 8.0e-7,
        "completion": 1.0e-6,
    },
    "gemini/gemini-1.5-pro": {
        "prompt": 3.5e-6,
        "completion": 10.5e-6,
    },
    "groq/llama-3.2-90b-text-preview": {
        "prompt": 2.5e-6,
        "completion": 2.5e-6,
    },
}


@dataclass
class PricingResolver:
    """resolve model pricing with remote refresh and local caching."""

    cache_path: Path = field(
        default_factory=lambda: Path.home() / ".llm_cache" / "model_prices.json"
    )
    stale_threshold_seconds: int = DEFAULT_STALE_THRESHOLD_SECONDS
    overrides: dict[str, dict[str, Any]] | None = None

    def __post_init__(self) -> None:
        """ensure the cache directory exists."""

        self.cache_path.parent.mkdir(parents=True, exist_ok=True)

    def load(self, force_refresh: bool = False) -> dict[str, dict[str, Any]]:
        """load pricing data with optional remote refresh."""

        if force_refresh or self._should_refresh():
            self._refresh()

        if self.cache_path.exists():
            try:
                with self.cache_path.open("r", encoding="utf-8") as handle:
                    data = json.load(handle)
            except json.JSONDecodeError as exc:
                logger.warning("failed to decode pricing cache: %s", exc)
                data = DEFAULT_PRICE_SNAPSHOT.copy()
        else:
            data = DEFAULT_PRICE_SNAPSHOT.copy()

        if self.overrides:
            data.update(self.overrides)
        return data

    def estimate_cost(self, model: str, usage: dict[str, Any]) -> dict[str, float] | None:
        """compute prompt/completion/total cost given usage metrics."""

        if not usage:
            return None

        prices = self.load()
        pricing = self._match_model(model, prices)
        if not pricing:
            return None

        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)
        cached_tokens = usage.get("cached_tokens", 0)
        prompt_price = pricing.get("prompt", 0.0)
        completion_price = pricing.get("completion", 0.0)

        prompt_cost = (prompt_tokens - cached_tokens) * prompt_price
        cached_cost = cached_tokens * prompt_price * pricing.get("cached_multiplier", 0.0)
        completion_cost = completion_tokens * completion_price
        total_cost = prompt_cost + cached_cost + completion_cost

        return {
            "prompt": prompt_cost,
            "cached": cached_cost,
            "completion": completion_cost,
            "total": total_cost,
        }

    def _match_model(
        self, model: str, prices: dict[str, dict[str, Any]]
    ) -> dict[str, Any] | None:
        """attempt to resolve pricing entry using flexible matching."""

        key = model.lower()
        if key in prices:
            return prices[key]

        for candidate, value in prices.items():
            if candidate.lower() in key:
                return value

        normalized = key.split(":")[0]
        if normalized in prices:
            return prices[normalized]

        return None

    def _should_refresh(self) -> bool:
        """return true when the cached data is stale."""

        if not self.cache_path.exists():
            return True
        age = time.time() - self.cache_path.stat().st_mtime
        return age > self.stale_threshold_seconds

    def _refresh(self) -> None:
        """download remote pricing data and persist it locally."""

        try:
            response = httpx.get(PRICE_TABLE_URL, timeout=10.0)
            response.raise_for_status()
            data = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("unable to refresh pricing table: %s", exc)
            return

        try:
            with self.cache_path.open("w", encoding="utf-8") as handle:
                json.dump(data, handle)
        except OSError as exc:
            logger.warning("failed to write pricing cache: %s", exc)

    def set_override(self, model: str, pricing: dict[str, Any]) -> None:
        """set or update a pricing override for a model."""

        if self.overrides is None:
            self.overrides = {}
        self.overrides[model.lower()] = pricing

    def clear_cache(self) -> None:
        """remove the cached pricing file."""

        try:
            if self.cache_path.exists():
                self.cache_path.unlink()
        except OSError as exc:
            logger.warning("failed to delete pricing cache: %s", exc)

