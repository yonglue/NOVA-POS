"""关账两阶段：占坑、失败退回、卡死回收，以及结账不复用正在关的钱箱。"""

from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlmodel import Session

from app.models import CashRegisterSession, _VENEZUELA_TZ
from app.services import shifts


def _open_shift(session: Session, operator: str = "cajero_tp") -> CashRegisterSession:
    shift, _created = shifts.open_shift(session, operator, opening_float_usd=10)
    session.commit()
    session.refresh(shift)
    return shift


def _stamp(minutes_ago: int = 0) -> str:
    moment = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) - timedelta(minutes=minutes_ago)
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def test_second_close_while_closing_is_rejected(session: Session):
    shift = _open_shift(session)
    shift.status = "CLOSING"
    shift.closed_at = _stamp()
    session.add(shift)
    session.commit()
    session.expire_all()

    with pytest.raises(HTTPException) as err:
        shifts.close_shift(
            session,
            session.get(CashRegisterSession, shift.id),
            actor_name="cajero_tp",
            actuals={"cashUsd": 10.0},
        )
    assert err.value.status_code == 409
    assert "cerrando" in err.value.detail.lower()


def test_failed_close_releases_the_claim(session: Session, monkeypatch):
    shift = _open_shift(session)

    def boom(*_args, **_kwargs):
        raise RuntimeError("fallo al sumar")

    monkeypatch.setattr(shifts, "build_shift_summary", boom)

    with pytest.raises(RuntimeError):
        shifts.close_shift(
            session,
            shift,
            actor_name="cajero_tp",
            actuals={"cashUsd": 10.0},
        )

    session.expire_all()
    after = session.get(CashRegisterSession, shift.id)
    # 关账失败不能把班次卡在 CLOSING，收银员还要能继续用这个钱箱
    assert after.status == "OPEN"
    assert after.closed_at is None


def test_stale_closing_is_released_on_next_open(session: Session):
    shift = _open_shift(session)
    shift.status = "CLOSING"
    shift.closed_at = _stamp(minutes_ago=5)
    session.add(shift)
    session.commit()

    again = shifts.ensure_daily_shift(session, "cajero_tp")
    session.refresh(again)
    assert again.id == shift.id
    assert again.status == "OPEN"
    assert again.closed_at is None


def test_sale_does_not_reuse_shift_that_is_closing(session: Session):
    shift = _open_shift(session)
    shift.status = "CLOSING"
    shift.closed_at = _stamp()
    session.add(shift)
    session.commit()

    # 不再兜底自动开新班次：钱箱正在关就直接拒绝，收银员重新点钞开班后重试。
    with pytest.raises(HTTPException) as exc:
        shifts.current_shift_for_sale(session, "cajero_tp")
    assert exc.value.status_code == 409
