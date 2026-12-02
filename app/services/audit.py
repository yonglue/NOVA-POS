"""操作审计日志。"""

from sqlmodel import Session

from app.models import AuditLog


def log_action(session: Session, username: str, role: str, action: str, details: str) -> None:
    """把一条审计日志加入当前业务事务。

    不再自行 commit：调用方必须在业务写入之后、提交之前调用，让审计与业务
    同生共死。`flush()` 会提前暴露约束/磁盘错误，避免提交时才发现审计写不进去。
    """
    session.add(AuditLog(username=username, role=role, action=action, details=details))
    session.flush()
