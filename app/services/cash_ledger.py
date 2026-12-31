"""Gaveta 全局钱箱流水：按班次范围汇总现金动作与钱箱对账。

只读服务：复用班次快照和钱箱汇总口径，不改变任何班次数据。
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, or_, select

from app.deps import Actor, scope_matches_store
from app.models import CashMovement, CashRegisterSession, _VENEZUELA_TZ
from app.services import shifts
from app.services.receivables import business_today


def _parse_date(value: Optional[str], field: str) -> Optional[date]:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Formato de fecha inválido: {field}") from None


def _local_at(value: Optional[datetime]) -> str:
    """CashMovement.created_at 存 UTC 无时区时间，展示成委内瑞拉当地时间。"""
    if not value:
        return ""
    utc_dt = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return utc_dt.astimezone(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _shift_row(session: Session, shift: CashRegisterSession) -> dict:
    status = (shift.status or "").upper()
    closed = status == "CLOSED"
    rate = float(shift.bcv_rate_snapshot or 0)
    if closed:
        summary = shifts.closed_snapshot_summary(shift) or {}
        channels = summary.get("expected_cash_drawer") if isinstance(summary, dict) else None
        if isinstance(channels, dict):
            expected_usd = float(channels.get("cashUsd", 0) or 0)
            expected_bs = float(channels.get("cashBs", 0) or 0)
        else:
            # 旧数据没有快照时退回关班时落库的应收字段。
            expected_usd = float(shift.system_cash_usd or 0)
            expected_bs = float(shift.system_cash_bs or 0)
        if rate <= 0:
            rate = float(summary.get("bcv_rate", 0) or 0) or 1.0
        actual_usd = float(shift.actual_cash_usd or 0)
        actual_bs = float(shift.actual_cash_bs or 0)
        difference_usd = round(
            (actual_usd - expected_usd) + (actual_bs - expected_bs) / (rate or 1.0), 2
        )
    else:
        summary = shifts.build_shift_summary(session, shift)
        channels = summary.get("expected_cash_drawer") or {}
        expected_usd = round(float(channels.get("cashUsd", 0) or 0), 2)
        expected_bs = round(float(channels.get("cashBs", 0) or 0), 2)
        if rate <= 0:
            rate = float(summary.get("bcv_rate", 0) or 0) or 1.0
        actual_usd = None
        actual_bs = None
        difference_usd = None

    return {
        "id": shift.id,
        "operator": shift.operator or shift.opened_by or "",
        "opened_by": shift.opened_by or "",
        "closed_by": shift.closed_by or "",
        "terminal_id": shift.terminal_id or "",
        "terminal_label": shift.terminal_label or shift.terminal_id or "",
        "opened_at": shift.opened_at,
        "closed_at": shift.closed_at,
        "status": status,
        "bcv_rate": round(rate, 4),
        "expected_usd": round(expected_usd, 2),
        "expected_bs": round(expected_bs, 2),
        "actual_usd": None if actual_usd is None else round(actual_usd, 2),
        "actual_bs": None if actual_bs is None else round(actual_bs, 2),
        "difference_usd": difference_usd,
        "difference_reason": shift.difference_reason or "",
        "notes": shift.notes or "",
        "opening_float_usd": round(float(shift.opening_float_usd or 0), 2),
        "opening_float_bs": round(float(shift.opening_float_bs or 0), 2),
    }


def build_cash_ledger(
    session: Session,
    actor: Actor,
    *,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    terminal_id: Optional[str] = None,
    operator: Optional[str] = None,
    movement_type: Optional[str] = None,
    category: Optional[str] = None,
    currency: Optional[str] = None,
    status: Optional[str] = None,
    only_difference: bool = False,
    q: Optional[str] = None,
) -> dict:
    """返回过滤后的钱箱流水、钱箱对账表、汇总卡片与筛选项。"""
    start = _parse_date(start_date, "start_date")
    end = _parse_date(end_date, "end_date")
    today = business_today()
    if start is None and end is None:
        start = end = today
    elif start is None:
        start = end
    elif end is None:
        end = today
    if start > end:
        raise HTTPException(status_code=400, detail="La fecha inicial no puede ser mayor que la final")

    start_s = f"{start.isoformat()} 00:00:00"
    end_s = f"{(end + timedelta(days=1)).isoformat()} 00:00:00"
    query = select(CashRegisterSession).where(
        CashRegisterSession.opened_at >= start_s,
        CashRegisterSession.opened_at < end_s,
    )
    if not scope_matches_store(actor):
        query = query.where(
            or_(
                CashRegisterSession.opened_by == actor.username,
                CashRegisterSession.closed_by == actor.username,
                CashRegisterSession.operator == actor.username,
            )
        )
    candidates = session.exec(query.order_by(CashRegisterSession.id.desc())).all()

    terminals = {}
    operators = set()
    for shift in candidates:
        if shift.terminal_id:
            terminals.setdefault(
                shift.terminal_id, shift.terminal_label or shift.terminal_id
            )
        owner = shift.operator or shift.opened_by
        if owner:
            operators.add(owner)
    facets = {
        "terminals": [
            {"value": value, "label": label}
            for value, label in sorted(terminals.items(), key=lambda item: item[1])
        ],
        "operators": [
            {"value": value, "label": value}
            for value in sorted(operators, key=lambda item: item.casefold())
        ],
    }

    terminal_filter = (terminal_id or "").strip()
    operator_filter = (operator or "").strip()
    status_filter = (status or "").strip().upper()
    query_filter = (q or "").strip().casefold()
    filtered_shifts: list[CashRegisterSession] = []
    shift_rows: list[dict] = []
    for shift in candidates:
        owner = shift.operator or shift.opened_by or ""
        if terminal_filter and (shift.terminal_id or "") != terminal_filter:
            continue
        if operator_filter and owner != operator_filter:
            continue
        if status_filter and (shift.status or "").upper() != status_filter:
            continue
        if query_filter:
            haystack = " ".join(
                [
                    shift.operator or "",
                    shift.opened_by or "",
                    shift.closed_by or "",
                    shift.notes or "",
                    shift.difference_reason or "",
                    shift.terminal_label or "",
                    shift.terminal_id or "",
                ]
            ).casefold()
            if query_filter not in haystack:
                continue
        row = _shift_row(session, shift)
        if only_difference and not (
            row["status"] == "CLOSED"
            and row["difference_usd"] is not None
            and abs(float(row["difference_usd"])) > 0.01
        ):
            continue
        filtered_shifts.append(shift)
        shift_rows.append(row)

    attention_count = sum(
        1
        for row in shift_rows
        if row["status"] == "CLOSED"
        and row["difference_usd"] is not None
        and abs(float(row["difference_usd"])) > 0.01
    )
    open_count = sum(1 for row in shift_rows if row["status"] == "OPEN")

    movement_type_filter = (movement_type or "").strip().upper()
    if movement_type_filter and movement_type_filter not in ("CASH_IN", "CASH_OUT"):
        raise HTTPException(status_code=400, detail="Tipo de movimiento inválido")
    category_filter = (category or "").strip().upper()
    if category_filter and category_filter not in shifts.MOVEMENT_CATEGORIES:
        raise HTTPException(status_code=400, detail="Categoría de movimiento inválida")
    currency_filter = (currency or "").strip().upper()
    if currency_filter in ("VES",):
        currency_filter = "BS"
    if currency_filter and currency_filter not in ("USD", "BS"):
        raise HTTPException(status_code=400, detail="Moneda inválida")

    shift_by_id = {shift.id: shift for shift in filtered_shifts}
    movement_rows: list[dict] = []
    if shift_by_id:
        mquery = select(CashMovement).where(CashMovement.shift_id.in_(list(shift_by_id)))
        if movement_type_filter:
            mquery = mquery.where(CashMovement.movement_type == movement_type_filter)
        movements = session.exec(mquery.order_by(CashMovement.created_at.desc(), CashMovement.id.desc())).all()
        for movement in movements:
            row_category = (movement.category or "").strip().upper()
            row_currency = (movement.currency or "USD").strip().upper()
            if category_filter and row_category != category_filter:
                continue
            if currency_filter and row_currency != currency_filter:
                continue
            shift = shift_by_id[movement.shift_id]
            movement_rows.append(
                {
                    "id": movement.id,
                    "shift_id": movement.shift_id,
                    "shift_status": (shift.status or "").upper(),
                    "at": _local_at(movement.created_at),
                    "operator": shift.operator or shift.opened_by or "",
                    "terminal_id": movement.terminal_id or shift.terminal_id or "",
                    "terminal_label": shift.terminal_label or movement.terminal_id or shift.terminal_id or "",
                    "movement_type": (movement.movement_type or "CASH_IN").upper(),
                    "category": row_category,
                    "amount": round(float(movement.amount or 0), 2),
                    "currency": row_currency,
                    "exchange_rate": float(movement.exchange_rate or 0),
                    "reference": movement.reference or "",
                    "notes": movement.notes or "",
                    "created_by": movement.created_by or "",
                }
            )

    entries_usd = round(
        sum(m["amount"] for m in movement_rows if m["movement_type"] == "CASH_IN" and m["currency"] == "USD"), 2
    )
    entries_bs = round(
        sum(m["amount"] for m in movement_rows if m["movement_type"] == "CASH_IN" and m["currency"] == "BS"), 2
    )
    exits_usd = round(
        sum(m["amount"] for m in movement_rows if m["movement_type"] == "CASH_OUT" and m["currency"] == "USD"), 2
    )
    exits_bs = round(
        sum(m["amount"] for m in movement_rows if m["movement_type"] == "CASH_OUT" and m["currency"] == "BS"), 2
    )

    closed_rows = [row for row in shift_rows if row["status"] == "CLOSED"]
    shift_summary = {
        "closed_count": len(closed_rows),
        "expected_usd": round(sum(float(row["expected_usd"] or 0) for row in closed_rows), 2),
        "expected_bs": round(sum(float(row["expected_bs"] or 0) for row in closed_rows), 2),
        "actual_usd": round(sum(float(row["actual_usd"] or 0) for row in closed_rows), 2),
        "actual_bs": round(sum(float(row["actual_bs"] or 0) for row in closed_rows), 2),
        "difference_usd": round(
            sum(float(row["difference_usd"] or 0) for row in closed_rows), 2
        ),
    }

    return {
        "range": {"start_date": start.isoformat(), "end_date": end.isoformat()},
        "summary": {
            "entries_usd": entries_usd,
            "entries_bs": entries_bs,
            "exits_usd": exits_usd,
            "exits_bs": exits_bs,
            "net_usd": round(entries_usd - exits_usd, 2),
            "net_bs": round(entries_bs - exits_bs, 2),
            "attention_count": attention_count,
            "open_count": open_count,
            "movement_count": len(movement_rows),
            "shift_count": len(shift_rows),
        },
        "shift_summary": shift_summary,
        "movements": movement_rows,
        "shifts": shift_rows,
        "facets": facets,
    }


def _sanitize_csv_cell(value):
    """防止 Excel 公式注入：对以 = / + / - / @ 或前导制表符/回车开头的文本加单引号。"""
    if value is None:
        return ""
    if not isinstance(value, str):
        return value
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r")):
        return f"'{value}"
    return value


def export_cash_ledger_csv(ledger: dict, view: str = "shifts") -> str:
    """把看板当前筛选结果导出成 Excel 友好的 CSV（分号分隔 + BOM）。"""
    target = (view or "shifts").strip().lower()
    if target not in ("shifts", "movements"):
        raise HTTPException(status_code=400, detail="Vista de exportación inválida")
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer, delimiter=";")
    if target == "movements":
        writer.writerow(
            [
                "ID",
                "Caja",
                "Fecha / Hora",
                "Operador",
                "Terminal",
                "Tipo",
                "Motivo",
                "Moneda",
                "Monto",
                "Referencia",
                "Notas",
                "Registrado por",
            ]
        )
        for row in ledger.get("movements", []):
            writer.writerow(
                [
                    row["id"],
                    row["shift_id"],
                    row["at"],
                    _sanitize_csv_cell(row["operator"]),
                    _sanitize_csv_cell(row["terminal_label"]),
                    row["movement_type"],
                    row["category"],
                    row["currency"],
                    f"{float(row['amount'] or 0):.2f}",
                    _sanitize_csv_cell(row["reference"]),
                    _sanitize_csv_cell(row["notes"]),
                    _sanitize_csv_cell(row["created_by"]),
                ]
            )
    else:
        writer.writerow(
            [
                "ID",
                "Estado",
                "Operador",
                "Terminal",
                "Abierto",
                "Cerrado",
                "Esperado USD",
                "Esperado Bs",
                "Real USD",
                "Real Bs",
                "Diferencia USD",
                "Motivo / Notas",
            ]
        )
        for row in ledger.get("shifts", []):
            writer.writerow(
                [
                    row["id"],
                    row["status"],
                    _sanitize_csv_cell(row["operator"]),
                    _sanitize_csv_cell(row["terminal_label"]),
                    row["opened_at"] or "",
                    row["closed_at"] or "",
                    f"{float(row['expected_usd'] or 0):.2f}",
                    f"{float(row['expected_bs'] or 0):.2f}",
                    "" if row["actual_usd"] is None else f"{float(row['actual_usd']):.2f}",
                    "" if row["actual_bs"] is None else f"{float(row['actual_bs']):.2f}",
                    "" if row["difference_usd"] is None else f"{float(row['difference_usd']):.2f}",
                    _sanitize_csv_cell(row["difference_reason"] or row["notes"] or ""),
                ]
            )
    return buffer.getvalue()

