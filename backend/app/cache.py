import json
import logging

from config import Config

log = logging.getLogger(__name__)
_client = None


def get_redis():
    """Return a live Redis client, or None if Redis is down."""
    global _client
    if _client is not None:
        try:
            _client.ping()
            return _client
        except Exception:
            _client = None
    try:
        import redis

        client = redis.Redis.from_url(
            Config.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )
        client.ping()
        _client = client
        return _client
    except Exception as exc:
        log.warning("Redis unavailable: %s", exc)
        _client = None
        return None


def cache_get(key):
    client = get_redis()
    if not client:
        return None
    try:
        raw = client.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception as exc:
        log.warning("Cache get failed for %s: %s", key, exc)
        return None


def cache_set(key, value, ttl=None):
    client = get_redis()
    if not client:
        return False
    try:
        client.setex(key, int(ttl or Config.CACHE_TTL_SECONDS), json.dumps(value))
        return True
    except Exception as exc:
        log.warning("Cache set failed for %s: %s", key, exc)
        return False


def invalidate_app_cache():
    """Drop catalog keys after writes. Does not store tokens or passwords."""
    client = get_redis()
    if not client:
        return
    try:
        keys = list(client.scan_iter(match="emp:*", count=100))
        if keys:
            client.delete(*keys)
    except Exception as exc:
        log.warning("Cache invalidation failed: %s", exc)


def redis_status():
    client = get_redis()
    return "ok" if client else "unavailable"
