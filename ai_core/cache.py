"""Short-lived, non-personalized explanations. Never cache grades or user data."""
import hashlib
import json
from django.conf import settings
from redis import Redis, RedisError

client = Redis.from_url(settings.REDIS_URL, decode_responses=True,
                        socket_connect_timeout=0.5, socket_timeout=0.5)


def cached_text(context, generate):
    """Include prompt version, model, level and exact content in context."""
    encoded = json.dumps(context, sort_keys=True, ensure_ascii=False).encode()
    key = "quest:explanation:v1:" + hashlib.sha256(encoded).hexdigest()
    try:
        value = client.get(key)
        if value and value.strip() and len(value) <= 4000:
            return value
    except RedisError:
        pass
    value = generate()
    if not isinstance(value, str) or not value.strip() or len(value) > 4000:
        raise ValueError("Expected a short explanation")
    try:
        client.setex(key, 900, value)
    except RedisError:
        pass
    return value
