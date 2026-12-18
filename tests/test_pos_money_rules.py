"""POS 收款口径单测：找零币种顺序、付款方式推导。"""

from decimal import Decimal

from app.services import pos_checkout


def test_change_deducts_billboards_first():
    """找零先从 Bs 现金扣，保住美元现金。

    客户给 $10 + 36,500 Bs（rate 3650）买 $10 的单，要退 $10。
    应该退 Bs，账上 cashUsd 保持 10、cashBs 归零。
    """
    net, uncovered = pos_checkout._normalize_splits_after_change(
        {"cashUsd": 10, "cashBs": 36500, "cardPos": 0, "pagoMovil": 0},
        Decimal("10.00"),
        Decimal("3650"),
    )
    assert uncovered == Decimal("0.00")
    assert net["cashUsd"] == 10.0
    assert net["cashBs"] == 0.0


def test_change_falls_back_to_usd_when_no_bs():
    """没有 Bs 可找时，仍然从美元现金里扣，不能留下未覆盖找零。"""
    net, uncovered = pos_checkout._normalize_splits_after_change(
        {"cashUsd": 20, "cashBs": 0, "cardPos": 0, "pagoMovil": 0},
        Decimal("10.00"),
        Decimal("3650"),
    )
    assert uncovered == Decimal("0.00")
    assert net["cashUsd"] == 10.0


def test_bs_change_keeps_exact_bolivar_amount():
    """Bs 现金超收按原币找零：20000 - 17146.94 = 2853.06，不因 USD 分舍入多出 3.20 Bs。"""
    rate = Decimal("939.5581")
    collected, change, net = pos_checkout.validate_and_sum_payment_splits(
        {"cashUsd": 0, "cashBs": 20000, "cardPos": 0, "biopago": 0, "pagoMovil": 0},
        Decimal("18.25"),
        rate,
    )
    assert collected == Decimal("18.25")
    assert (change * rate).quantize(Decimal("0.01")) == Decimal("2853.06")
    assert net["cashBs"] == 17146.94
    assert net["cashUsd"] == 0.0


def test_exact_bs_payment_has_no_ghost_change():
    rate = Decimal("939.5581")
    collected, change, net = pos_checkout.validate_and_sum_payment_splits(
        {"cashUsd": 0, "cashBs": 17146.94, "cardPos": 0, "biopago": 0, "pagoMovil": 0},
        Decimal("18.25"),
        rate,
    )
    assert collected == Decimal("18.25")
    assert change == Decimal("0.00")
    assert net["cashBs"] == 17146.94


def test_derive_payment_method_from_splits():
    """付款方式按实际净拆分推导，不信客户端标签。"""
    rate = Decimal("3650")
    assert (
        pos_checkout.derive_payment_method(
            {"cashUsd": 10, "cashBs": 0, "cardPos": 0, "pagoMovil": 0}, rate, "Pago_Mixto"
        )
        == "Cash_USD"
    )
    assert (
        pos_checkout.derive_payment_method(
            {"cashUsd": 0, "cashBs": 36500, "cardPos": 0, "pagoMovil": 0}, rate, "Pago_Mixto"
        )
        == "Cash_BS"
    )
    assert (
        pos_checkout.derive_payment_method(
            {"cashUsd": 0, "cashBs": 0, "cardPos": 5, "pagoMovil": 5}, rate, "Cash_USD"
        )
        == "Pago_Mixto"
    )
    # 没有任何渠道有钱时保留调用方给的原值（如全赊销的 Fiado）
    assert (
        pos_checkout.derive_payment_method(
            {"cashUsd": 0, "cashBs": 0, "cardPos": 0, "pagoMovil": 0}, rate, "Fiado"
        )
        == "Fiado"
    )
