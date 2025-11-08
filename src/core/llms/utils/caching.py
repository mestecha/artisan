"""caching utilities for prompt-response storage."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any


try:
    import diskcache
except ImportError:  # pragma: no cover
    diskcache = None

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None


logger = logging.getLogger(__name__)


class CacheBackend(ABC):
    """abstract base class for cache backends."""

    @abstractmethod
    def read(self, key: str) -> Any | None:
        """fetch a value from cache."""

    @abstractmethod
    def write(self, key: str, value: Any, ttl: int | None = None) -> None:
        """store a value in cache with optional ttl."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """delete a value from cache."""


class NoopCache(CacheBackend):
    """no-op cache backend used when caching disabled."""

    def read(self, key: str) -> Any | None:
        """always miss."""

        return None

    def write(self, key: str, value: Any, ttl: int | None = None) -> None:
        """ignore writes."""

    def delete(self, key: str) -> None:
        """ignore deletes."""


class MemoryCache(CacheBackend):
    """simple in-memory cache backend."""

    def __init__(self) -> None:
        """initialize internal store and lock."""

        self._store: dict[str, Any] = {}
        self._lock = threading.Lock()

    def read(self, key: str) -> Any | None:
        """read from the in-memory store."""

        with self._lock:
            return self._store.get(key)

    def write(self, key: str, value: Any, ttl: int | None = None) -> None:
        """write to the in-memory store ignoring ttl."""

        with self._lock:
            self._store[key] = value

    def delete(self, key: str) -> None:
        """remove the key from the in-memory store."""

        with self._lock:
            self._store.pop(key, None)


class SQLiteCache(CacheBackend):
    """sqlite based cache backend."""

    def __init__(self, path: Path, namespace: str, ttl: int | None = None) -> None:
        """initialize sqlite connection and ensure schema."""

        self.path = path
        self.namespace = namespace
        self.ttl = ttl
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.execute("pragma journal_mode=WAL;")
        self._connection.execute(
            """
            create table if not exists cache (
                namespace text,
                key text,
                value text,
                expires_at integer,
                primary key(namespace, key)
            )
            """
        )
        self._connection.commit()
        self._lock = threading.Lock()

    def read(self, key: str) -> Any | None:
        """read cached value from sqlite."""

        with self._lock:
            row = self._connection.execute(
                "select value, expires_at from cache where namespace=? and key=?",
                (self.namespace, key),
            ).fetchone()
            if not row:
                return None
            value, expires_at = row
            if expires_at and expires_at < int(self._current_time()):
                self.delete(key)
                return None
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value

    def write(self, key: str, value: Any, ttl: int | None = None) -> None:
        """write value to sqlite cache."""

        ttl_to_use = ttl if ttl is not None else self.ttl
        expires_at = int(self._current_time() + ttl_to_use) if ttl_to_use else None
        payload = self._serialize(value)
        with self._lock:
            self._connection.execute(
                "replace into cache(namespace, key, value, expires_at) values(?,?,?,?)",
                (self.namespace, key, payload, expires_at),
            )
            self._connection.commit()

    def delete(self, key: str) -> None:
        """delete key from sqlite cache."""

        with self._lock:
            self._connection.execute(
                "delete from cache where namespace=? and key=?",
                (self.namespace, key),
            )
            self._connection.commit()

    @staticmethod
    def _current_time() -> float:
        """return current time for ttl calculations."""

        return time.time()

    @staticmethod
    def _serialize(value: Any) -> str:
        """serialize value to json, fallback to string."""

        try:
            return json.dumps(value)
        except TypeError:
            return json.dumps(str(value))


class DiskCacheBackend(CacheBackend):
    """diskcache backend wrapper."""

    def __init__(self, path: Path, ttl: int | None = None) -> None:
        """initialize diskcache backend."""

        if diskcache is None:  # pragma: no cover
            raise ImportError("diskcache is not installed. install with caching-disk extra.")
        self._cache = diskcache.Cache(path)
        self.ttl = ttl

    def read(self, key: str) -> Any | None:
        """read from diskcache."""

        return self._cache.get(key)

    def write(self, key: str, value: Any, ttl: int | None = None) -> None:
        """write to diskcache with ttl."""

        ttl_to_use = ttl if ttl is not None else self.ttl
        self._cache.set(key, value, expire=ttl_to_use)

    def delete(self, key: str) -> None:
        """delete from diskcache."""

        self._cache.delete(key)


class RedisCache(CacheBackend):
    """redis cache backend."""

    def __init__(self, url: str, namespace: str, ttl: int | None = None) -> None:
        """initialize redis connection."""

        if redis is None:  # pragma: no cover
            raise ImportError("redis is not installed. install with caching-redis extra.")
        self.namespace = namespace
        self.ttl = ttl
        self._client = redis.Redis.from_url(url)

    def read(self, key: str) -> Any | None:
        """read cached value from redis."""

        raw = self._client.get(self._namespaced(key))
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    def write(self, key: str, value: Any, ttl: int | None = None) -> None:
        """write value to redis."""

        ttl_to_use = ttl if ttl is not None else self.ttl
        payload = json.dumps(value)
        self._client.set(self._namespaced(key), payload, ex=ttl_to_use)

    def delete(self, key: str) -> None:
        """delete key from redis."""

        self._client.delete(self._namespaced(key))

    def _namespaced(self, key: str) -> str:
        """return namespaced redis key."""

        return f"{self.namespace}:{key}"


@dataclass
class CacheConfig:
    """configuration holder for cache factory."""

    enabled: bool = True
    backend: str = "memory"
    ttl: int | None = 24 * 60 * 60
    namespace: str = "default"
    path: Path | None = None
    redis_url: str | None = None


class CacheFactory:
    """factory used to instantiate cache backends."""

    @staticmethod
    def create(config: CacheConfig) -> CacheBackend:
        """return a cache backend instance based on configuration."""

        if not config.enabled:
            return NoopCache()

        backend = config.backend.lower()
        if backend == "memory":
            return MemoryCache()
        if backend == "sqlite":
            path = config.path or Path.home() / ".llm_cache" / "responses.sqlite"
            return SQLiteCache(path, namespace=config.namespace, ttl=config.ttl)
        if backend == "diskcache":
            path = config.path or Path.home() / ".llm_cache" / "diskcache"
            return DiskCacheBackend(path, ttl=config.ttl)
        if backend == "redis":
            if not config.redis_url:
                raise ValueError("redis backend selected but redis_url missing")
            return RedisCache(config.redis_url, namespace=config.namespace, ttl=config.ttl)
        raise ValueError(f"unknown cache backend: {config.backend}")

