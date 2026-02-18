"""
Caching Proxy for OpenHelm Smart Network.

Squid-style caching proxy to reduce repeated downloads over expensive
satellite connections. Caches weather data, chart tiles, and common requests.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Set
import threading
import aiohttp
from aiohttp import web

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cached response entry."""
    url: str
    status_code: int
    headers: Dict[str, str]
    content_type: str
    size_bytes: int
    cache_key: str
    created_at: float
    expires_at: float
    last_accessed: float
    access_count: int = 0
    etag: Optional[str] = None
    last_modified: Optional[str] = None


@dataclass
class CacheRule:
    """Caching rule for URL patterns."""
    pattern: str
    ttl_seconds: int
    enabled: bool = True
    max_size_mb: float = 100.0  # Max size to cache
    revalidate: bool = False  # Always revalidate with origin


@dataclass
class CacheConfig:
    """Cache proxy configuration."""
    cache_dir: str = "/var/cache/openhelm/proxy"
    max_size_mb: float = 500.0
    max_entry_size_mb: float = 50.0
    default_ttl_seconds: int = 3600
    listen_port: int = 8888
    listen_host: str = "0.0.0.0"
    rules: List[CacheRule] = field(default_factory=list)
    index_file: str = "/var/cache/openhelm/proxy/index.json"

    def __post_init__(self):
        if not self.rules:
            # Default caching rules
            self.rules = [
                # Weather data - cache for 1 hour
                CacheRule(pattern=r".*\.grb2?$", ttl_seconds=3600),
                CacheRule(pattern=r".*/grib/.*", ttl_seconds=3600),
                CacheRule(pattern=r".*saildocs\.com.*", ttl_seconds=3600),

                # Chart tiles - cache for 24 hours
                CacheRule(pattern=r".*/tiles/.*\.png$", ttl_seconds=86400),
                CacheRule(pattern=r".*openstreetmap\.org.*", ttl_seconds=86400),
                CacheRule(pattern=r".*openseamap\.org.*", ttl_seconds=86400),

                # Package repositories - cache for 6 hours
                CacheRule(pattern=r".*\.deb$", ttl_seconds=21600),
                CacheRule(pattern=r".*/dists/.*", ttl_seconds=21600),

                # Static assets - cache for 7 days
                CacheRule(pattern=r".*\.(js|css|woff2?|ttf)$", ttl_seconds=604800),

                # Images - cache for 24 hours
                CacheRule(pattern=r".*\.(jpg|jpeg|png|gif|svg|webp)$", ttl_seconds=86400),
            ]


class CacheStats:
    """Cache statistics."""

    def __init__(self):
        self.hits = 0
        self.misses = 0
        self.bytes_saved = 0
        self.bytes_served = 0
        self.requests_total = 0
        self.evictions = 0
        self._lock = threading.Lock()

    def record_hit(self, size_bytes: int) -> None:
        with self._lock:
            self.hits += 1
            self.bytes_saved += size_bytes
            self.bytes_served += size_bytes
            self.requests_total += 1

    def record_miss(self, size_bytes: int) -> None:
        with self._lock:
            self.misses += 1
            self.bytes_served += size_bytes
            self.requests_total += 1

    def record_eviction(self) -> None:
        with self._lock:
            self.evictions += 1

    @property
    def hit_rate(self) -> float:
        if self.requests_total == 0:
            return 0.0
        return (self.hits / self.requests_total) * 100

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_percent": round(self.hit_rate, 2),
            "bytes_saved": self.bytes_saved,
            "bytes_saved_mb": round(self.bytes_saved / (1024 * 1024), 2),
            "bytes_served": self.bytes_served,
            "requests_total": self.requests_total,
            "evictions": self.evictions,
        }


class CacheProxy:
    """
    HTTP caching proxy.

    Intercepts HTTP requests and serves cached responses when available,
    reducing bandwidth usage on expensive connections.
    """

    def __init__(
        self,
        config: CacheConfig,
        mqtt_client: Optional[Any] = None,
    ):
        """
        Initialize cache proxy.

        Args:
            config: Cache configuration
            mqtt_client: Optional MQTT client for publishing stats
        """
        self.config = config
        self.mqtt = mqtt_client

        self.index: Dict[str, CacheEntry] = {}
        self.stats = CacheStats()

        self._running = False
        self._lock = threading.Lock()
        self._app: Optional[web.Application] = None
        self._runner: Optional[web.AppRunner] = None
        self._session: Optional[aiohttp.ClientSession] = None
        self._cleanup_task: Optional[asyncio.Task] = None

        # Compile rules
        self._compiled_rules: List[Tuple[re.Pattern, CacheRule]] = []
        for rule in config.rules:
            try:
                pattern = re.compile(rule.pattern, re.IGNORECASE)
                self._compiled_rules.append((pattern, rule))
            except re.error as e:
                logger.error(f"Invalid cache rule pattern '{rule.pattern}': {e}")

        # Ensure cache directory exists
        Path(config.cache_dir).mkdir(parents=True, exist_ok=True)

        # Load index
        self._load_index()

        logger.info(f"CacheProxy initialized with {len(self._compiled_rules)} rules")

    async def start(self) -> None:
        """Start the cache proxy server."""
        self._running = True

        # Create HTTP session for upstream requests
        self._session = aiohttp.ClientSession()

        # Create web application
        self._app = web.Application()
        self._app.router.add_route("*", "/{path:.*}", self._handle_request)

        # Start server
        self._runner = web.AppRunner(self._app)
        await self._runner.setup()

        site = web.TCPSite(
            self._runner,
            self.config.listen_host,
            self.config.listen_port,
        )
        await site.start()

        # Start cleanup task
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

        logger.info(
            f"Cache proxy started on {self.config.listen_host}:{self.config.listen_port}"
        )

    async def stop(self) -> None:
        """Stop the cache proxy server."""
        self._running = False

        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        if self._runner:
            await self._runner.cleanup()

        if self._session:
            await self._session.close()

        self._save_index()
        logger.info("Cache proxy stopped")

    async def _handle_request(self, request: web.Request) -> web.Response:
        """Handle incoming proxy request."""
        # Reconstruct target URL
        url = str(request.url)

        # Check for cached response
        cache_key = self._get_cache_key(request.method, url)
        cached = self._get_cached(cache_key, url)

        if cached and not self._needs_revalidation(cached, url):
            # Serve from cache
            return await self._serve_cached(cached)

        # Fetch from origin
        try:
            response = await self._fetch_origin(request, url)

            # Cache if appropriate
            if self._should_cache(request.method, response, url):
                await self._cache_response(cache_key, url, response)

            return response

        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")

            # Serve stale cache if available
            if cached:
                logger.info(f"Serving stale cache for {url}")
                return await self._serve_cached(cached)

            return web.Response(
                status=502,
                text=f"Bad Gateway: {e}",
            )

    def _get_cache_key(self, method: str, url: str) -> str:
        """Generate cache key for a request."""
        key_string = f"{method}:{url}"
        return hashlib.sha256(key_string.encode()).hexdigest()

    def _get_cached(self, cache_key: str, url: str) -> Optional[CacheEntry]:
        """Get cached entry if valid."""
        with self._lock:
            entry = self.index.get(cache_key)

            if not entry:
                return None

            # Check if expired
            if time.time() > entry.expires_at:
                return None

            # Check if file exists
            cache_path = self._get_cache_path(cache_key)
            if not cache_path.exists():
                del self.index[cache_key]
                return None

            return entry

    def _needs_revalidation(self, entry: CacheEntry, url: str) -> bool:
        """Check if cached entry needs revalidation."""
        rule = self._get_matching_rule(url)
        if rule and rule.revalidate:
            return True
        return False

    async def _serve_cached(self, entry: CacheEntry) -> web.Response:
        """Serve response from cache."""
        cache_path = self._get_cache_path(entry.cache_key)

        try:
            content = cache_path.read_bytes()

            # Update access stats
            with self._lock:
                entry.last_accessed = time.time()
                entry.access_count += 1

            self.stats.record_hit(len(content))

            headers = entry.headers.copy()
            headers["X-Cache"] = "HIT"
            headers["X-Cache-Age"] = str(int(time.time() - entry.created_at))

            return web.Response(
                status=entry.status_code,
                body=content,
                headers=headers,
            )

        except Exception as e:
            logger.error(f"Error serving cached content: {e}")
            raise

    async def _fetch_origin(self, request: web.Request, url: str) -> web.Response:
        """Fetch response from origin server."""
        # Forward headers
        headers = {
            k: v for k, v in request.headers.items()
            if k.lower() not in ("host", "connection")
        }

        # Make request
        async with self._session.request(
            request.method,
            url,
            headers=headers,
            data=await request.read() if request.body_exists else None,
            allow_redirects=False,
        ) as response:
            content = await response.read()

            self.stats.record_miss(len(content))

            # Build response headers
            resp_headers = dict(response.headers)
            resp_headers["X-Cache"] = "MISS"

            return web.Response(
                status=response.status,
                body=content,
                headers=resp_headers,
            )

    def _should_cache(
        self,
        method: str,
        response: web.Response,
        url: str
    ) -> bool:
        """Determine if response should be cached."""
        # Only cache GET requests
        if method != "GET":
            return False

        # Only cache successful responses
        if response.status not in (200, 206, 301, 302):
            return False

        # Check size limit
        content_length = len(response.body) if response.body else 0
        if content_length > self.config.max_entry_size_mb * 1024 * 1024:
            return False

        # Check if URL matches a caching rule
        rule = self._get_matching_rule(url)
        if not rule or not rule.enabled:
            return False

        # Check rule-specific size limit
        if content_length > rule.max_size_mb * 1024 * 1024:
            return False

        return True

    def _get_matching_rule(self, url: str) -> Optional[CacheRule]:
        """Find matching cache rule for URL."""
        for pattern, rule in self._compiled_rules:
            if pattern.search(url):
                return rule
        return None

    async def _cache_response(
        self,
        cache_key: str,
        url: str,
        response: web.Response,
    ) -> None:
        """Cache a response."""
        try:
            # Get TTL from rule
            rule = self._get_matching_rule(url)
            ttl = rule.ttl_seconds if rule else self.config.default_ttl_seconds

            # Create cache entry
            now = time.time()
            entry = CacheEntry(
                url=url,
                status_code=response.status,
                headers=dict(response.headers),
                content_type=response.headers.get("Content-Type", ""),
                size_bytes=len(response.body) if response.body else 0,
                cache_key=cache_key,
                created_at=now,
                expires_at=now + ttl,
                last_accessed=now,
                etag=response.headers.get("ETag"),
                last_modified=response.headers.get("Last-Modified"),
            )

            # Ensure we have space
            await self._ensure_space(entry.size_bytes)

            # Write to disk
            cache_path = self._get_cache_path(cache_key)
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(response.body if response.body else b"")

            # Update index
            with self._lock:
                self.index[cache_key] = entry

            logger.debug(f"Cached {url} ({entry.size_bytes} bytes, TTL {ttl}s)")

        except Exception as e:
            logger.error(f"Error caching response: {e}")

    def _get_cache_path(self, cache_key: str) -> Path:
        """Get file path for cache entry."""
        # Use first 2 chars as subdirectory for better filesystem performance
        subdir = cache_key[:2]
        return Path(self.config.cache_dir) / subdir / cache_key

    async def _ensure_space(self, needed_bytes: int) -> None:
        """Ensure we have space for new cache entry."""
        current_size = self._get_cache_size()
        max_size = self.config.max_size_mb * 1024 * 1024

        if current_size + needed_bytes <= max_size:
            return

        # Need to evict entries
        target_size = max_size * 0.8  # Free up 20% when evicting

        # Sort by LRU
        entries = sorted(
            self.index.values(),
            key=lambda e: e.last_accessed,
        )

        for entry in entries:
            if current_size <= target_size:
                break

            self._evict(entry)
            current_size -= entry.size_bytes

    def _evict(self, entry: CacheEntry) -> None:
        """Evict a cache entry."""
        try:
            cache_path = self._get_cache_path(entry.cache_key)
            if cache_path.exists():
                cache_path.unlink()

            with self._lock:
                if entry.cache_key in self.index:
                    del self.index[entry.cache_key]

            self.stats.record_eviction()
            logger.debug(f"Evicted {entry.url}")

        except Exception as e:
            logger.error(f"Error evicting cache entry: {e}")

    def _get_cache_size(self) -> int:
        """Get total cache size in bytes."""
        return sum(e.size_bytes for e in self.index.values())

    async def _cleanup_loop(self) -> None:
        """Periodic cleanup of expired entries."""
        while self._running:
            try:
                await asyncio.sleep(300)  # Every 5 minutes

                now = time.time()
                expired = [
                    e for e in self.index.values()
                    if now > e.expires_at
                ]

                for entry in expired:
                    self._evict(entry)

                if expired:
                    logger.info(f"Cleaned up {len(expired)} expired cache entries")

                # Save index periodically
                self._save_index()

                # Publish stats
                await self._publish_stats()

            except Exception as e:
                logger.error(f"Error in cache cleanup: {e}")

    def _load_index(self) -> None:
        """Load cache index from disk."""
        try:
            index_path = Path(self.config.index_file)
            if index_path.exists():
                data = json.loads(index_path.read_text())

                for entry_data in data.get("entries", []):
                    entry = CacheEntry(
                        url=entry_data["url"],
                        status_code=entry_data["status_code"],
                        headers=entry_data["headers"],
                        content_type=entry_data["content_type"],
                        size_bytes=entry_data["size_bytes"],
                        cache_key=entry_data["cache_key"],
                        created_at=entry_data["created_at"],
                        expires_at=entry_data["expires_at"],
                        last_accessed=entry_data["last_accessed"],
                        access_count=entry_data.get("access_count", 0),
                        etag=entry_data.get("etag"),
                        last_modified=entry_data.get("last_modified"),
                    )

                    # Verify file exists
                    if self._get_cache_path(entry.cache_key).exists():
                        self.index[entry.cache_key] = entry

                logger.info(f"Loaded {len(self.index)} cache entries")
        except Exception as e:
            logger.warning(f"Could not load cache index: {e}")

    def _save_index(self) -> None:
        """Save cache index to disk."""
        try:
            index_path = Path(self.config.index_file)
            index_path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                "entries": [],
                "saved_at": time.time(),
                "stats": self.stats.to_dict(),
            }

            for entry in self.index.values():
                data["entries"].append({
                    "url": entry.url,
                    "status_code": entry.status_code,
                    "headers": entry.headers,
                    "content_type": entry.content_type,
                    "size_bytes": entry.size_bytes,
                    "cache_key": entry.cache_key,
                    "created_at": entry.created_at,
                    "expires_at": entry.expires_at,
                    "last_accessed": entry.last_accessed,
                    "access_count": entry.access_count,
                    "etag": entry.etag,
                    "last_modified": entry.last_modified,
                })

            index_path.write_text(json.dumps(data, indent=2))
        except Exception as e:
            logger.error(f"Could not save cache index: {e}")

    async def _publish_stats(self) -> None:
        """Publish cache stats to MQTT."""
        if not self.mqtt:
            return

        try:
            stats = self.stats.to_dict()
            stats["timestamp"] = time.time()
            stats["cache_size_mb"] = round(
                self._get_cache_size() / (1024 * 1024), 2
            )
            stats["entries_count"] = len(self.index)
            stats["max_size_mb"] = self.config.max_size_mb

            self.mqtt.publish(
                "openhelm/network/cache/stats",
                stats,
                retain=True,
            )
        except Exception as e:
            logger.error(f"Error publishing cache stats: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = self.stats.to_dict()
        stats["cache_size_mb"] = round(
            self._get_cache_size() / (1024 * 1024), 2
        )
        stats["entries_count"] = len(self.index)
        stats["max_size_mb"] = self.config.max_size_mb
        return stats

    def clear_cache(self) -> None:
        """Clear all cached entries."""
        for entry in list(self.index.values()):
            self._evict(entry)
        logger.info("Cache cleared")

    def clear_pattern(self, pattern: str) -> int:
        """Clear cache entries matching pattern."""
        try:
            regex = re.compile(pattern, re.IGNORECASE)
            count = 0

            for entry in list(self.index.values()):
                if regex.search(entry.url):
                    self._evict(entry)
                    count += 1

            logger.info(f"Cleared {count} entries matching pattern '{pattern}'")
            return count

        except re.error as e:
            logger.error(f"Invalid pattern '{pattern}': {e}")
            return 0
