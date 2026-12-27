"""Redirect cache. Every function fails soft: without Redis the app still works."""
import json
from datetime import datetime

from flask import current_app
from redis import RedisError

from .models import utcnow

TTL = 3600


def _key(code):
    return f"link:{code}"


def get(code):
    if not current_app.config["CACHE_ENABLED"]:
        return None
    try:
        raw = current_app.extensions["redis"].get(_key(code))
    except RedisError:
        return None
    if raw is None:
        return None
    data = json.loads(raw)
    if data["expires"] and datetime.fromisoformat(data["expires"]) <= utcnow():
        return None
    return data


def put(link):
    data = {"id": link.id, "url": link.long_url, "expires": None}
    ttl = TTL
    if link.expires_at:
        data["expires"] = link.expiry_utc().isoformat()
        ttl = min(TTL, max(1, int((link.expiry_utc() - utcnow()).total_seconds())))
    if current_app.config["CACHE_ENABLED"]:
        try:
            current_app.extensions["redis"].setex(_key(link.code), ttl, json.dumps(data))
        except RedisError:
            pass
    return data


def invalidate(code):
    try:
        current_app.extensions["redis"].delete(_key(code))
    except RedisError:
        current_app.logger.warning("Redis unavailable, could not invalidate %s", code)
