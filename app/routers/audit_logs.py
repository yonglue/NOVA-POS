"""审计日志查询（服务端筛选 + 服务端分页）。"""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlmodel import Session, select

from app.database import get_session
from app.models import AuditLog
from app.deps import Actor, require_super_admin
from app.services.audit import apply_audit_log_filters

router = APIRouter(tags=["审计"])


@router.get("/api/audit-logs")
def get_audit_logs(
    skip: int = Query(0, ge=0, description="跳过条数"),
    limit: int = Query(100, ge=1, le=500, description="每页数量"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD（含当天）"),
    q: Optional[str] = Query(None, description="按用户/动作/详情关键字搜索"),
    role: Optional[str] = Query(None, description="角色精确筛选"),
    action: Optional[str] = Query(None, description="动作代码精确筛选"),
    actor: Actor = Depends(require_super_admin),
    session: Session = Depends(get_session),
):
    filters = {
        "start_date": start_date,
        "end_date": end_date,
        "q": q,
        "role": role,
        "action": action,
    }

    count_query = apply_audit_log_filters(
        select(func.count()).select_from(AuditLog), **filters
    )
    total = int(session.exec(count_query).one() or 0)

    query = apply_audit_log_filters(select(AuditLog), **filters)
    logs = session.exec(
        query.order_by(AuditLog.id.desc()).offset(skip).limit(limit)
    ).all()

    return {
        "total": total,
        "data": logs,
        "skip": skip,
        "limit": limit,
    }
