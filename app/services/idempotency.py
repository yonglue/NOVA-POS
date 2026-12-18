"""写操作幂等辅助。

请求键统一落 `operation_requests`。同一请求键只允许一份 payload：
- 相同 payload 重试 -> 回放首次结果；
- 不同 payload -> 409 `IDEMPOTENCY_CONFLICT`，避免把旧结果套到新请求上；
- 并发先查后插竞态 -> `IntegrityError` 回滚后重新回放。
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Optional

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import OperationRequest

_IDEMPOTENCY_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_KEY_MAX_LENGTH = 96


def operation_key(operation: str, request_id: Optional[str]) -> Optional[str]:
    """把外部请求号收敛成内部幂等键；空/非法请求号返回 None。"""
    raw = (request_id or "").strip()
    if not raw:
        return None
    if not _IDEMPOTENCY_RE.fullmatch(raw):
        raise HTTPException(status_code=400, detail="INVALID_REQUEST_ID")
    key = f"{operation}:{raw}"
    if len(key) <= _KEY_MAX_LENGTH:
        return key
    # operation 最长 48、request_id 最长 64，直接拼接会超过 key 的 96 上限。
    # 保留可读前缀，尾部用完整输入的摘要，保证同输入稳定、不同输入不碰撞。
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    prefix = operation[: _KEY_MAX_LENGTH - len(digest) - 1]
    return f"{prefix}:{digest}"


def payload_fingerprint(payload: BaseModel | dict[str, Any]) -> str:
    """稳定 payload 指纹；不包含 request_id 本身。"""
    if isinstance(payload, BaseModel):
        data = payload.model_dump(exclude={"request_id"}, mode="json")
    else:
        data = {k: v for k, v in payload.items() if k != "request_id"}
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def replay_or_conflict(
    session: Session,
    key: Optional[str],
    operation: str,
    payload: BaseModel | dict[str, Any],
) -> Optional[dict[str, Any]]:
    """已有同键记录时回放；payload 不一致直接 409。"""
    if not key:
        return None
    record = session.get(OperationRequest, key)
    if record is None:
        return None
    if record.operation != operation or record.payload_hash != payload_fingerprint(payload):
        raise HTTPException(
            status_code=409,
            detail={"code": "IDEMPOTENCY_CONFLICT", "message": "请求号已被使用，且请求内容不同"},
        )
    result = json.loads(record.result_json)
    if isinstance(result, dict):
        result = {**result, "idempotent": True}
    return result


def _remember(
    session: Session,
    key: str,
    operation: str,
    payload: BaseModel | dict[str, Any],
    result: dict[str, Any],
) -> None:
    session.add(
        OperationRequest(
            key=key,
            operation=operation,
            payload_hash=payload_fingerprint(payload),
            result_json=json.dumps(result, ensure_ascii=False, default=str),
        )
    )


def _is_operation_request_key_conflict(exc: IntegrityError) -> bool:
    """只有 operation_requests 主键（同 key）冲突才是幂等并发竞态。

    调用方在同一个 commit 里还会写入业务数据；若它们的其它 UNIQUE/FK/CHECK
    约束失败，必须原样把 IntegrityError 抛出，不能伪装成可重试的幂等冲突。
    """
    orig = getattr(exc, "orig", None) or exc
    diag = getattr(orig, "diag", None)
    if getattr(diag, "constraint_name", None) == "operation_requests_pkey":
        return True
    message = str(orig).lower()
    # SQLite 的报错没有 constraint_name，形如 UNIQUE constraint failed:
    # operation_requests.key；PostgreSQL 报错文本也含约束名。
    return "operation_requests_pkey" in message or "operation_requests.key" in message


def commit_idempotent(
    session: Session,
    key: Optional[str],
    operation: str,
    payload: BaseModel | dict[str, Any],
    result: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """写幂等记录并提交。

    返回 `(结果, 是否回放)`。没有请求键时等价于普通 commit。
    """
    if not key:
        session.commit()
        return result, False
    _remember(session, key, operation, payload, result)
    try:
        session.commit()
        return result, False
    except IntegrityError as exc:
        is_key_conflict = _is_operation_request_key_conflict(exc)
        session.rollback()
        if not is_key_conflict:
            # 业务约束冲突：原样重抛，让调用方按自身语义处理。
            raise
        replayed = replay_or_conflict(session, key, operation, payload)
        if replayed is not None:
            return replayed, True
        raise HTTPException(
            status_code=409,
            detail={"code": "IDEMPOTENCY_CONFLICT", "message": "请求号并发冲突，请重试"},
        )
