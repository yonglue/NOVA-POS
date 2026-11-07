"""限流后端回归用例。内存版全覆盖；Redis 版按 TK_TEST_REDIS_URL 存在与否 skip。"""

import os
import pytest
from app.services import ratelimit as rl


def make_limiter(**overrides):
    params = dict(max_attempts=3, window_seconds=60, lockout_seconds=60)
    params.update(overrides)
    return rl.SlidingWindowLimiter(rl.MemoryStore(**params))


def test_initial_attempt_allowed():
    assert make_limiter().retry_after("k") == 0


def test_record_failure_counts_down():
    lim = make_limiter(max_attempts=3)
    assert lim.record_failure("k") == 2
    assert lim.record_failure("k") == 1
    assert lim.record_failure("k") == 0


def test_lockout_triggers_after_max():
    lim = make_limiter(max_attempts=2, lockout_seconds=30)
    lim.record_failure("k"); lim.record_failure("k")
    assert 29 <= lim.retry_after("k") <= 31


def test_locked_key_returns_zero_failures():
    lim = make_limiter(max_attempts=1, lockout_seconds=60)
    assert lim.record_failure("k") == 0
    assert lim.record_failure("k") == 0


def test_reset_clears_state():
    lim = make_limiter(max_attempts=2)
    lim.record_failure("k")
    lim.reset("k")
    assert lim.retry_after("k") == 0
    assert lim.record_failure("k") == 1


def test_lockout_expires(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: clock[0])
    lim = make_limiter(max_attempts=1, lockout_seconds=5)
    lim.record_failure("k")
    assert lim.retry_after("k") > 0
    clock[0] += 6
    assert lim.retry_after("k") == 0


def test_window_expiry_drops_old_failures(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: clock[0])
    lim = make_limiter(max_attempts=2, window_seconds=10)
    lim.record_failure("k")
    clock[0] += 11
    assert lim.record_failure("k") == 1


def test_clear_all():
    lim = make_limiter()
    lim.record_failure("a"); lim.record_failure("b")
    assert lim.stats()["keys"] == 2
    lim.clear()
    assert lim.stats()["keys"] == 0


def test_unknown_backend_raises(monkeypatch):
    monkeypatch.setattr(rl, "RATELIMIT_BACKEND", "memcached")
    with pytest.raises(RuntimeError, match="未知 TK_RATELIMIT_BACKEND"):
        rl._from_config()


def test_legacy_constructor_still_works():
    lim = rl.SlidingWindowLimiter(max_attempts=2, window_seconds=30, lockout_seconds=30)
    assert lim.max_attempts == 2
    assert lim.record_failure("k") == 1


@pytest.mark.skipif(not os.getenv("TK_TEST_REDIS_URL"),
                    reason="需真实 Redis：设 TK_TEST_REDIS_URL=redis://localhost:6379/15")
def test_redis_store_roundtrip():
    lim = rl.SlidingWindowLimiter(rl.RedisStore(
        max_attempts=2, window_seconds=60, lockout_seconds=30,
        url=os.environ["TK_TEST_REDIS_URL"], prefix="tos:rl:test:"))
    lim.clear()
    try:
        assert lim.record_failure("k") == 1
        assert lim.record_failure("k") == 0
        assert lim.retry_after("k") > 0
        lim.reset("k")
        assert lim.retry_after("k") == 0
    finally:
        lim.clear(); lim.close()
