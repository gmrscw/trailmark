"""Sliding window rate limiter: one sorted set of request times per client."""
import time
import uuid
from functools import wraps

from flask import current_app, make_response, render_template, request, session
from redis import RedisError

# Runs atomically inside Redis, so two requests cannot both take the last slot.
SCRIPT = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, ARGV[1] - ARGV[2])
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('EXPIRE', KEYS[1], ARGV[2])
return 1
"""


def allowed(key, limit, window):
    try:
        return bool(current_app.extensions["redis"].eval(
            SCRIPT, 1, key, time.time(), window, limit, uuid.uuid4().hex))
    except RedisError:
        return True  # fail open: a Redis outage should not lock everyone out


def rate_limit(name):
    """Limit POST requests per logged in user, or per IP when anonymous."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if request.method == "POST":
                limit, window = current_app.config["RATE_LIMITS"][name]
                who = session.get("user_id") or request.remote_addr
                if not allowed(f"rl:{name}:{who}", limit, window):
                    response = make_response(render_template("429.html"), 429)
                    response.headers["Retry-After"] = str(window)
                    return response
            return view(*args, **kwargs)
        return wrapped
    return decorator
