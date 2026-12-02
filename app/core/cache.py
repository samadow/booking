"""
Простой кэш.
Если указан REDIS_URL и Redis доступен — используем Redis.
Иначе — обычный словарь в памяти (удобно для разработки и тестов).
"""
import json
import time

from app.core.config import settings

try:
    import redis
except ImportError:  # redis не установлен
    redis = None


class Cache:
    def __init__(self, url: str):
        self.client = None
        self._memory: dict[str, tuple[object, float]] = {}

        if url and redis:
            try:
                self.client = redis.Redis.from_url(url, decode_responses=True)
                self.client.ping()
                print("[cache] Подключено к Redis")
            except Exception:
                self.client = None
                print("[cache] Redis недоступен — используется память")

    def get(self, key: str):
        if self.client:
            raw = self.client.get(key)
            return json.loads(raw) if raw else None

        item = self._memory.get(key)
        if item is None:
            return None
        value, expire_at = item
        if expire_at < time.time():
            self._memory.pop(key, None)
            return None
        return value

    def set(self, key: str, value, ttl: int) -> None:
        data = json.dumps(value, default=str)
        if self.client:
            self.client.setex(key, ttl, data)
        else:
            self._memory[key] = (json.loads(data), time.time() + ttl)

    def delete(self, key: str) -> None:
        if self.client:
            self.client.delete(key)
        else:
            self._memory.pop(key, None)

    def clear(self) -> None:
        if self.client:
            self.client.flushdb()
        self._memory.clear()


cache = Cache(settings.REDIS_URL)


# ---------- Чёрный список токенов (logout) ----------

def blacklist_token(jti: str, exp_timestamp: int) -> None:
    """Запоминаем jti токена до момента его истечения."""
    ttl = int(exp_timestamp - time.time())
    if ttl > 0:
        cache.set(f"blacklist:{jti}", True, ttl)


def is_token_blacklisted(jti: str) -> bool:
    return cache.get(f"blacklist:{jti}") is not None
