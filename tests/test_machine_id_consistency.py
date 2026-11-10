"""Python 与 PowerShell 的非法机器码值表一致性测试。

扫描报告 P0-7：PS1 的 $INVALID 缺 'system serial number'，导致虚机/白牌主板
两侧参与 hash 的采集源不同，签发 machine_id ≠ 运行期指纹，永久激活失败。
本测试静态解析两侧定义，防止未来再次漂移。
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_FILE = ROOT / "app" / "license" / "fingerprint.py"
PS1_FILE = ROOT / "scripts" / "get_machine_id.ps1"


def _parse_py_invalid() -> set[str]:
    tree = ast.parse(PY_FILE.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "INVALID_VALUES":
                    assert isinstance(node.value, ast.Set), "INVALID_VALUES 不是 set literal"
                    return {el.value.strip().lower() for el in node.value.elts}
    raise AssertionError("未找到 INVALID_VALUES 定义")


def _parse_ps1_invalid() -> set[str]:
    text = PS1_FILE.read_text(encoding="utf-8")
    m = re.search(r"\$INVALID\s*=\s*@\(([^)]*)\)", text, re.S)
    assert m, "未找到 PS1 $INVALID 定义"
    values = re.findall(r"'([^']*)'", m.group(1))
    return {v.strip().lower() for v in values}


def test_invalid_values_match_between_python_and_ps1():
    py = _parse_py_invalid()
    ps = _parse_ps1_invalid()
    assert not (py - ps), f"PS1 缺少这些非法值: {sorted(py - ps)}"
    assert not (ps - py), f"PS1 多出这些非法值: {sorted(ps - py)}"
