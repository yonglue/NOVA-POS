"""并发测试通用工具。

fixture（concurrent_engine / concurrent_client）在 tests/conftest.py 里定义，
因为 pytest 只从 conftest.py 与测试文件本身收集 fixture。
"""

import threading
from typing import Any, Callable


def run_concurrently(target: Callable[[], Any], n: int, timeout: float = 30.0) -> list:
    """启动 n 个线程同一刻起跑执行 target()，收集返回值或异常。

    每个线程先走 Barrier 同步起跑点，尽量贴近真实并发。
    返回 list，长度 n；元素是 (status, payload) 或 None（超时未返回）。
    """
    results: list = [None] * n
    barrier = threading.Barrier(n)

    def _worker(i: int):
        try:
            barrier.wait(timeout=timeout)
        except threading.BrokenBarrierError:
            results[i] = ("BARRIER_TIMEOUT", None)
            return
        try:
            results[i] = target()
        except Exception as exc:  # noqa: BLE001
            results[i] = ("EXC", f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(n)]
    for t in threads: t.start()
    for t in threads: t.join(timeout=timeout)
    return results
