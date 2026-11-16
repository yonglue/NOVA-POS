"""敏感接口的防爆破限流（滑动窗口 + 锁定）。

设计取舍
--------
* **零依赖默认**：默认后端是进程内内存（threading + time.monotonic），不引入 redis。
* **可插拔后端**：状态存储抽成 RateLimitStore 协议。
  - 单 worker：默认 memory，行为与旧版完全一致。
  - 多 worker / 多副本：设 TK_RATELIMIT_BACKEND=redis，状态放到共享 Redis，
    否则每个 worker 各算各的，限流强度被放大 N 倍。
* 内存后端用 time.monotonic()，不受系统改时间影响；
  Redis 后端用 Redis 服务器时间（TIME 命令），避免多机时钟漂移。
"""

from __future__ import annotations

import threading
import time
from typing import Protocol

from app.config import (
    LOGIN_LOCKOUT_SECONDS,
    LOGIN_MAX_ATTEMPTS,
    LOGIN_WINDOW_SECONDS,
    RATELIMIT_BACKEND,
    RATELIMIT_KEY_PREFIX,
    REDIS_URL,
)

_DEFAULT_MAX_KEYS = 20_000


class RateLimitStore(Protocol):
    max_attempts: int
    window_seconds: int
    lockout_seconds: int
    def retry_after(self, key: str) -> int: ...
    def record_failure(self, key: str) -> int: ...
    def reset(self, key: str) -> None: ...
    def clear(self) -> None: ...
    def stats(self) -> dict: ...
    def close(self) -> None: ...


class MemoryStore:
    """进程内滑动窗口。行为与原 SlidingWindowLimiter 完全一致。"""

    def __init__(self, max_attempts, window_seconds, lockout_seconds,
                 max_keys: int = _DEFAULT_MAX_KEYS) -> None:
        self.max_attempts = max(1, max_attempts)
        self.window_seconds = max(1, window_seconds)
        self.lockout_seconds = max(1, lockout_seconds)
        self.max_keys = max_keys
        self._lock = threading.Lock()
        self._buckets: dict[str, dict] = {}

    def retry_after(self, key: str) -> int:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if not bucket:
                return 0
            if bucket["locked_until"] > now:
                return int(bucket["locked_until"] - now) + 1
            return 0

    def record_failure(self, key: str) -> int:
        now = time.monotonic()
        with self._lock:
            self._evict_if_needed(now)
            bucket = self._buckets.setdefault(key, {"failures": [], "locked_until": 0.0})
            bucket["failures"] = [ts for ts in bucket["failures"]
                                  if now - ts < self.window_seconds]
            bucket["failures"].append(now)
            if len(bucket["failures"]) >= self.max_attempts:
                bucket["locked_until"] = now + self.lockout_seconds
                bucket["failures"] = []
                return 0
            return self.max_attempts - len(bucket["failures"])

    def reset(self, key: str) -> None:
        with self._lock:
            self._buckets.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()

    def stats(self) -> dict:
        with self._lock:
            now = time.monotonic()
            return {"keys": len(self._buckets),
                    "locked": sum(1 for b in self._buckets.values() if b["locked_until"] > now)}

    def close(self) -> None:
        pass

    def _evict_if_needed(self, now: float) -> None:
        if len(self._buckets) <= self.max_keys:
            return
        stale = [k for k, b in self._buckets.items()
                 if b["locked_until"] < now
                 and (not b["failures"] or now - max(b["failures"]) > self.window_seconds)]
        for k in stale:
            self._buckets.pop(k, None)
        if len(self._buckets) > self.max_keys:
            for k in list(self._buckets)[: self.max_keys // 2]:
                self._buckets.pop(k, None)


_RECORD_LUA = """
local fails_key = KEYS[1]
local lock_key  = KEYS[2]
local window    = tonumber(ARGV[1])
local lockout   = tonumber(ARGV[2])
local maxa      = tonumber(ARGV[3])

local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000

redis.call('ZREMRANGEBYSCORE', fails_key, '-inf', now - window)
local member = tostring(now) .. ':' .. tostring(math.random(1, 2147483647))
redis.call('ZADD', fails_key, now, member)
local count = redis.call('ZCARD', fails_key)

if count >= maxa then
    redis.call('SET', lock_key, '1', 'PX', math.floor(lockout * 1000))
    redis.call('DEL', fails_key)
    return 0
end

redis.call('PEXPIRE', fails_key, math.floor(window * 1000) + 1000)
return maxa - count
"""


class RedisStore:
    """跨进程 / 跨副本的限流状态存储。需要 pip install redis。"""

    def __init__(self, max_attempts, window_seconds, lockout_seconds,
                 url: str, prefix: str = RATELIMIT_KEY_PREFIX) -> None:
        try:
            import redis
        except ImportError as exc:
            raise RuntimeError(
                "TK_RATELIMIT_BACKEND=redis 但未安装 redis 包，"
                "请 pip install redis 或改回 memory") from exc
        self.max_attempts = max(1, max_attempts)
        self.window_seconds = max(1, window_seconds)
        self.lockout_seconds = max(1, lockout_seconds)
        self._prefix = prefix
        self._client = redis.Redis.from_url(url, decode_responses=True)
        try:
            self._client.ping()
        except Exception as exc:
            raise RuntimeError(
                f"TK_RATELIMIT_BACKEND=redis 但无法连接 {url}：{exc}。"
                "拒绝静默降级到内存（多 worker 下那等于没有限流）") from exc
        self._record_script = self._client.register_script(_RECORD_LUA)

    def _fail_key(self, key): return f"{self._prefix}fail:{key}"
    def _lock_key(self, key): return f"{self._prefix}lock:{key}"

    def retry_after(self, key: str) -> int:
        pttl = self._client.pttl(self._lock_key(key))
        return pttl // 1000 + 1 if pttl and pttl > 0 else 0

    def record_failure(self, key: str) -> int:
        return int(self._record_script(
            keys=[self._fail_key(key), self._lock_key(key)],
            args=[self.window_seconds, self.lockout_seconds, self.max_attempts]))

    def reset(self, key: str) -> None:
        self._client.delete(self._fail_key(key), self._lock_key(key))

    def clear(self) -> None:
        for pat in (f"{self._prefix}fail:*", f"{self._prefix}lock:*"):
            for raw in self._client.scan_iter(match=pat, count=500):
                self._client.delete(raw)

    def stats(self) -> dict:
        def n(p):
            return sum(1 for _ in self._client.scan_iter(match=p, count=500))
        return {"keys": n(f"{self._prefix}fail:*") + n(f"{self._prefix}lock:*"),
                "locked": n(f"{self._prefix}lock:*")}

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass


class SlidingWindowLimiter:
    """对外 API 不变，内部委托给 RateLimitStore。兼容旧构造关键字参数。"""

    def __init__(self, store: RateLimitStore | None = None, *,
                 max_attempts: int | None = None,
                 window_seconds: int | None = None,
                 lockout_seconds: int | None = None) -> None:
        if store is None:
            store = MemoryStore(
                max_attempts=max_attempts or 1,
                window_seconds=window_seconds or 1,
                lockout_seconds=lockout_seconds or 1)
        self._store = store

    @property
    def max_attempts(self) -> int: return self._store.max_attempts
    @property
    def window_seconds(self) -> int: return self._store.window_seconds
    @property
    def lockout_seconds(self) -> int: return self._store.lockout_seconds

    def retry_after(self, key): return self._store.retry_after(key)
    def record_failure(self, key): return self._store.record_failure(key)
    def reset(self, key): self._store.reset(key)
    def clear(self): self._store.clear()
    def stats(self): return self._store.stats()
    def close(self): self._store.close()


def _from_config() -> SlidingWindowLimiter:
    if RATELIMIT_BACKEND == "redis":
        store: RateLimitStore = RedisStore(
            max_attempts=LOGIN_MAX_ATTEMPTS,
            window_seconds=LOGIN_WINDOW_SECONDS,
            lockout_seconds=LOGIN_LOCKOUT_SECONDS,
            url=REDIS_URL, prefix=RATELIMIT_KEY_PREFIX)
    elif RATELIMIT_BACKEND == "memory":
        store = MemoryStore(
            max_attempts=LOGIN_MAX_ATTEMPTS,
            window_seconds=LOGIN_WINDOW_SECONDS,
            lockout_seconds=LOGIN_LOCKOUT_SECONDS)
    else:
        raise RuntimeError(
            f"未知 TK_RATELIMIT_BACKEND={RATELIMIT_BACKEND!r}，只支持 memory / redis")
    return SlidingWindowLimiter(store)


login_limiter = _from_config()
reset_pin_limiter = _from_config()
