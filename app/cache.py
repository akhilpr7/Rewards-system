
import json
import logging
import os
import time

logger = logging.getLogger(__name__)

try:
    import redis
    _REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    _redis: redis.Redis | None = None
except ImportError:
    redis = None  # type: ignore
    _redis = None

# ── In-memory fallback store ───────────────────────────────────────────────
_mem: dict[str, tuple] = {}  # key → (value, expire_timestamp)


# ── Lifecycle ──────────────────────────────────────────────────────────────

def init() -> str:

    #Connect to Redis. Returns 'redis' or 'memory' so the startup log can report which backend is active.

    global _redis
    if redis is None:
        logger.warning("redis-py not installed — using in-memory cache")
        return "memory"

    try:
        client = redis.from_url(_REDIS_URL, decode_responses=True, socket_timeout=2)
        client.ping()
        _redis = client
        logger.info("Redis connected: %s", _REDIS_URL)
        return "redis"
    except Exception as e:
        logger.warning("Redis unavailable (%s) — falling back to in-memory cache", e)
        _redis = None
        return "memory"


def backend() -> str:
    return "redis" if _redis else "memory"


# ── Public API ─────────────────────────────────────────────────────────────

def get(key: str):

    if _redis:
        raw = _redis.get(key)
        return json.loads(raw) if raw is not None else None

    entry = _mem.get(key)
    if entry and time.monotonic() < entry[1]:
        return entry[0]
    return None


def set(key: str, value, ttl: int = 3600) -> None:

    if _redis:
        _redis.setex(key, ttl, json.dumps(value, default=str))
        return

    _mem[key] = (value, time.monotonic() + ttl)


def incr_float(key: str, amount: float, ttl: int = 86400) -> float:

    #Atomically increment a float counter Used for daily CAC tracking.

    if _redis:
        new_val = float(_redis.incrbyfloat(key, amount))
        _redis.expire(key, ttl)
        return new_val

    entry = _mem.get(key)
    current = entry[0] if (entry and time.monotonic() < entry[1]) else 0.0
    new_val = current + amount
    _mem[key] = (new_val, time.monotonic() + ttl)
    return new_val
