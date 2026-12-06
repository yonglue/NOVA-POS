"""操作审计日志。"""

import json
from typing import Any, Mapping, Optional

from sqlmodel import Session

from app.models import AuditLog


def _dump(payload: Optional[Mapping[str, Any]]) -> Optional[str]:
    if not payload:
        return None
    return json.dumps(payload, ensure_ascii=False, default=str)


def diff_fields(before: Mapping[str, Any], after: Mapping[str, Any]) -> tuple[dict, dict]:
    """只保留真正变化的字段，供 log_action 记录。"""
    changed_before: dict[str, Any] = {}
    changed_after: dict[str, Any] = {}
    for key, new_value in after.items():
        old_value = before.get(key)
        if old_value != new_value:
            changed_before[key] = old_value
            changed_after[key] = new_value
    return changed_before, changed_after


def log_action(
    session: Session,
    username: str,
    role: str,
    action: str,
    details: str,
    before: Optional[Mapping[str, Any]] = None,
    after: Optional[Mapping[str, Any]] = None,
) -> None:
    """把一条审计日志加入当前业务事务。

    不再自行 commit：调用方必须在业务写入之后、提交之前调用，让审计与业务
    同生共死。`flush()` 会提前暴露约束/磁盘错误，避免提交时才发现审计写不进去。

    before/after 只传「被改动的字段」：编辑类接口用 diff_fields() 算好再传，
    列表类/动作类日志保持为空。
    """
    session.add(
        AuditLog(
            username=username,
            role=role,
            action=action,
            details=details,
            before_json=_dump(before),
            after_json=_dump(after),
        )
    )
    session.flush()
