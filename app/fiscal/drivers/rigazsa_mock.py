"""无硬件开发用的 RIGAZSA DLL 假实现。

只模拟打开端口、状态、关闭三个调用；开票相关函数故意不提供，
避免开发时误以为已经接上税控。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RigazsaMockDll:
    status: str = "OK,MOCK"
    open_result: str = "OK"
    close_result: str = "OK"
    calls: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)

    def _record(self, name: str, *args: str) -> str:
        self.calls.append((name, args))

    def PFabrepuerto(self, port: bytes) -> bytes:
        self._record("PFabrepuerto", port.decode("cp1252", errors="replace"))
        return self.open_result.encode("cp1252")

    def PFestatus(self) -> bytes:
        self._record("PFestatus")
        return self.status.encode("cp1252")

    def PFcierrapuerto(self) -> bytes:
        self._record("PFcierrapuerto")
        return self.close_result.encode("cp1252")
