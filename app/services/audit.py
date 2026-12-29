"""操作审计日志。"""

import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Union

from sqlalchemy import or_
from sqlmodel import Session

from app.models import AuditLog


@dataclass(frozen=True)
class AuditDetail:
    """结构化审计详情：template 是西语源模板（{name} 占位），params 是渲染参数。

    写入时同时把 template/params 存库，并在 details 里渲染一份西语文本
    （搜索、CSV 导出与旧接口兜底）；前端按当前语言用词库渲染 template。
    """

    template: str
    params: dict = field(default_factory=dict)

    def render_es(self) -> str:
        if not self.params:
            return self.template
        try:
            return self.template.format(**self.params)
        except (KeyError, IndexError, ValueError):
            return self.template


def audit_detail(template: str, **params: Any) -> AuditDetail:
    """构造结构化审计详情；金额等参数先用 format_money_ve() 转成委内瑞拉格式文本。"""
    return AuditDetail(template=template, params=params)


def request_client_ip(request: Any) -> Optional[str]:
    """从 FastAPI Request 取客户端 IP；部署在反代后才看 X-Forwarded-For。"""
    if request is None:
        return None
    from app.config import TRUST_PROXY

    if TRUST_PROXY:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            first = forwarded.split(",")[0].strip()
            if first:
                return first
    client = getattr(request, "client", None)
    return client.host if client else "unknown"


def apply_audit_log_filters(
    query,
    *,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    q: Optional[str] = None,
    role: Optional[str] = None,
    action: Optional[str] = None,
):
    """按审计页同一套条件过滤查询，列表分页和导出共用。"""
    if start_date:
        query = query.where(AuditLog.created_at >= start_date)
    if end_date:
        query = query.where(AuditLog.created_at <= f"{end_date} 23:59:59")
    if role:
        query = query.where(AuditLog.role == role)
    if action:
        query = query.where(AuditLog.action == action)
    term = (q or "").strip()
    if term:
        pattern = f"%{term}%"
        query = query.where(
            or_(
                AuditLog.username.ilike(pattern),
                AuditLog.action.ilike(pattern),
                AuditLog.details.ilike(pattern),
            )
        )
    return query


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
    details: Union[str, AuditDetail],
    before: Optional[Mapping[str, Any]] = None,
    after: Optional[Mapping[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> None:
    """把一条审计日志加入当前业务事务。

    不再自行 commit：调用方必须在业务写入之后、提交之前调用，让审计与业务
    同生共死。`flush()` 会提前暴露约束/磁盘错误，避免提交时才发现审计写不进去。

    before/after 只传「被改动的字段」：编辑类接口用 diff_fields() 算好再传，
    列表类/动作类日志保持为空。
    """
    if isinstance(details, AuditDetail):
        details_text = details.render_es()
        detail_template = details.template
        detail_params_json = _dump(details.params)
    else:
        details_text = str(details or "")
        detail_template = None
        detail_params_json = None

    entry = AuditLog(
        username=username,
        role=role,
        action=action,
        details=details_text,
        detail_template=detail_template,
        detail_params_json=detail_params_json,
        before_json=_dump(before),
        after_json=_dump(after),
        ip_address=(str(ip_address).strip()[:64] or None) if ip_address else None,
    )

    # 镜像端业务库是只读且会被整库替换，审计必须写独立 auth 库。
    from app.config import IS_MIRROR

    if IS_MIRROR:
        from app.auth_database import auth_engine

        with Session(auth_engine) as auth_session:
            auth_session.add(entry)
            auth_session.commit()
        return

    session.add(entry)
    session.flush()
