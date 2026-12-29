"""POS 下单的纯计算：付款拆分归一、IGTF、总额、欠款与销售模式门禁。

这个模块不写库、不开班、不生成单号，只接收已解析的客户与目录价结果，
返回一份 `OrderTotals`。路由负责落库和事务，测试可以直接覆盖边界条件。

口径（与 HANDBOOK / ARCHITECTURE 一致）：
- IGTF 只对外币**现金**计征，税基是扣掉找零后的净现金；
- 税控正单必须全额收清；Detal 不允许挂账；Mayor 挂账必须有账期；
- 分币残差（≤0.009）并进最大现金渠道，不留成永久欠款。
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException

from app.fiscal.constants import DOCUMENT_KIND_FISCAL
from app.i18n import t
from app.models import Client
from app.services import pos_checkout

_IGTF_SETTLE_MAX_STEPS = 32


@dataclass(frozen=True)
class OrderTotals:
    goods_total: Decimal
    igtf_amount: Decimal
    total_usd: Decimal
    total_bs: Decimal
    collected_usd: Decimal
    change_usd: Decimal
    tendered_usd: Decimal
    debt_amount: Decimal
    normalized_splits: Optional[dict]
    payment_status: str
    terms_days: Optional[int]


def compute_order_totals(
    *,
    sale_mode: str,
    client: Optional[Client],
    client_name: str,
    bcv_rate: Decimal,
    goods_total: Decimal,
    payment_method: Optional[str],
    payment_splits,
    document_kind: Optional[str],
    declared_igtf,
    payment_terms_days: Optional[int],
    credit_control_enabled: bool = True,
    bs_goods_total: Optional[Decimal] = None,
    cash_usd_igtf_enabled: bool = True,
) -> OrderTotals:
    is_fiscal = document_kind == DOCUMENT_KIND_FISCAL
    is_legacy_debt_payment = pos_checkout.is_debt_payment(payment_method)

    if is_legacy_debt_payment:
        # 旧版 Fiado 请求即使携带默认支付拆分也必须按零实收处理。
        collected_usd = Decimal("0.00")
        change_usd = Decimal("0.00")
        normalized_splits = {
            "cashUsd": 0,
            "cardPos": 0,
            "biopago": 0,
            "pagoMovil": 0,
            "cashBs": 0,
        }
        expected_igtf = (
            pos_checkout.calculate_igtf(
                goods_total,
                payment_method,
                normalized_splits,
                cash_usd_igtf_enabled=cash_usd_igtf_enabled,
            )
            if is_fiscal
            else Decimal("0.00")
        )
        total_usd = pos_checkout.money(goods_total + expected_igtf)
    elif is_fiscal:
        # IGTF 以服务端归一化后的「净外币现金」（扣掉找零后真正入箱的部分）为税基，
        # 而找零又取决于最终 total_usd，是一个不动点。先把基于客户毛拆分算出的
        # 临时 total 做一次 validate，再用归一化后的拆分重算 IGTF/total，循环到
        # total 与拆分校验自洽（否则旧的 collected/change 会落在新 total 上，
        # 出现 paid_amount > total_usd / 负欠款）。
        expected_igtf = pos_checkout.calculate_igtf(
            goods_total,
            payment_method,
            payment_splits,
            cash_usd_igtf_enabled=cash_usd_igtf_enabled,
        )
        total_usd = pos_checkout.money(goods_total + expected_igtf)
        for _ in range(_IGTF_SETTLE_MAX_STEPS):
            collected_usd, change_usd, normalized_splits = (
                pos_checkout.validate_and_sum_payment_splits(
                    payment_splits, total_usd, bcv_rate
                )
            )
            expected_igtf = pos_checkout.calculate_igtf(
                goods_total,
                payment_method,
                normalized_splits,
                cash_usd_igtf_enabled=cash_usd_igtf_enabled,
            )
            settled_total = pos_checkout.money(goods_total + expected_igtf)
            if settled_total == total_usd:
                break
            total_usd = settled_total
        else:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "IGTF_SETTLEMENT_NOT_CONVERGED",
                    "message": "No se pudo cuadrar el IGTF con el desglose de pago.",
                },
            )
    else:
        expected_igtf = Decimal("0.00")
        total_usd = pos_checkout.money(goods_total)
        # 分类汇率/取整下，货品 Bs 总额（按行取整求和）与 USD 总额的比值
        # 就是本单 Bs 渠道的结算汇率：客户按屏幕显示的 Bs 总额付款即恰好结清。
        settle_rate = bcv_rate
        if bs_goods_total is not None and bs_goods_total > 0 and total_usd > 0:
            settle_rate = bs_goods_total / total_usd
        collected_usd, change_usd, normalized_splits = (
            pos_checkout.validate_and_sum_payment_splits(
                payment_splits, total_usd, settle_rate
            )
        )

    if is_fiscal and normalized_splits is not None:
        declared_method = (payment_method or "").strip().lower().replace("-", "_")
        net_cash_usd = Decimal(str(normalized_splits.get("cashUsd", 0) or 0))
        net_cash_bs = Decimal(str(normalized_splits.get("cashBs", 0) or 0))
        declares_cash = (
            "cash" in declared_method
            or "efectivo" in declared_method
            or "billete" in declared_method
        )
        # 通道一致性门禁只负责拦“声明了现金、拆分里却没有对应现金”，
        # 不负责判断该不该计 IGTF——计税口径归 calculate_igtf（只认 Cash_USD）。
        # 2026-12-05 修正：判据原来只看 "cash" 子串，把 Cash_Bs 也当成外币现金，
        # 玻利瓦尔现金开税控票被误拦成 400。Bs 现金不计 IGTF，也不该被拒。
        declares_usd_cash = any(
            token in declared_method for token in ("usd", "divisa", "dolar", "dólar")
        )
        if declares_cash:
            if declares_usd_cash and net_cash_usd <= 0:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "IGTF_CASH_CHANNEL_MISMATCH",
                        "message": (
                            "Factura fiscal declara pago en efectivo en divisas "
                            "pero el desglose no contiene efectivo en divisas."
                        ),
                    },
                )
            if not declares_usd_cash and net_cash_usd <= 0 and net_cash_bs <= 0:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "IGTF_CASH_CHANNEL_MISMATCH",
                        "message": (
                            "Factura fiscal declara pago en efectivo pero el "
                            "desglose no contiene efectivo."
                        ),
                    },
                )
    igtf_amount = pos_checkout.validate_igtf(declared_igtf, expected_igtf)
    total_usd = pos_checkout.money(goods_total + igtf_amount)
    # 非税控单：Bs 总额采用按分类规则逐行换算后的货品 Bs 合计；
    # 税控财政发票保持全量 BCV 汇率（税务口径），不套用分类规则。
    if not is_fiscal and bs_goods_total is not None and bs_goods_total > 0:
        total_bs = pos_checkout.money(bs_goods_total)
    else:
        total_bs = pos_checkout.money(total_usd * bcv_rate)

    # 下面残差并入现金渠道时，Bs 渠道按本单结算汇率换算。
    residual_bs_rate = bcv_rate
    if not is_fiscal and bs_goods_total is not None and bs_goods_total > 0 and total_usd > 0:
        residual_bs_rate = total_bs / total_usd
    tendered_usd = collected_usd + change_usd
    # 参考号统一改为选填：电子支付不再强制，收银员可按客户提供的凭证填写。
    debt_amount = pos_checkout.money(total_usd - collected_usd)
    # 不动点必须保证实收不超过应收；否则会落成 PAID 但 paid_amount > total_usd。
    if debt_amount < Decimal("0.00"):
        raise HTTPException(
            status_code=400,
            detail=t("PAYMENT_MISMATCH", paid=collected_usd, total=total_usd),
        )

    # 分币舍入残差（≤0.009）不能留成欠款，否则客户档案里冒出 1 分钱永远清不掉。
    # 直接并入最大现金渠道，票据、钱箱、收入三者对得上。
    residual = debt_amount
    if Decimal("0.00") < residual <= Decimal("0.009"):
        debt_amount = Decimal("0.00")
        collected_usd = total_usd
        if normalized_splits:
            bs_part = Decimal(str(normalized_splits.get("cashBs", 0) or 0))
            usd_part = Decimal(str(normalized_splits.get("cashUsd", 0) or 0))
            bs_part_usd = (bs_part / residual_bs_rate) if residual_bs_rate > 0 else Decimal("0.00")
            if bs_part_usd >= usd_part and residual_bs_rate > 0:
                normalized_splits["cashBs"] = float(
                    pos_checkout.money(bs_part + residual * residual_bs_rate)
                )
            else:
                normalized_splits["cashUsd"] = float(
                    pos_checkout.money(usd_part + residual)
                )

    # 6. 销售模式门禁：零售 Detal 与税控正单不允许任何未结清余额；
    #    批发 Mayor 可挂账，账期为 0/空时允许挂账但不生成到期日。
    terms_days = payment_terms_days
    if not credit_control_enabled:
        terms_days = None
    elif terms_days is None and client and client.payment_terms:
        terms_days = int(client.payment_terms)

    # 业务口径：税控正单必须全额收清。挂账部分留在内部单/待开票队列，
    # 客户还清后再补开；否则钱没到账票已开，IVA 等于店里先垫。
    # 注意：税票已强制 sale_mode=detal，所以这条必须排在 Detal 未结清之前，
    # 否则只会返回通用的 POS_DETAL_PAYMENT_REQUIRED，丢掉税票专属错误码。
    if is_fiscal and debt_amount > Decimal("0.009"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "FISCAL_CREDIT_NOT_ALLOWED",
                "message": (
                    "Modo fiscal: la factura exige cobro total. "
                    "Para venta a crédito use un recibo interno y facture "
                    "cuando el saldo esté cobrado."
                ),
            },
        )
    # 零售 Detal 不允许任何未结清余额；批发 Mayor 才能挂账。
    if sale_mode == "detal" and debt_amount > Decimal("0.009"):
        raise HTTPException(
            status_code=400,
            detail=t("POS_DETAL_PAYMENT_REQUIRED"),
        )
    if sale_mode == "mayor" and debt_amount > Decimal("0.009"):
        if client is None:
            raise HTTPException(
                status_code=400,
                detail=t("POS_DEBT_CLIENT_MISSING", client_name=client_name),
            )
        # 6.1 总开关开启时按客户档案校验信用额度（0 表示不限额）；关闭时放宽不校验。
        if credit_control_enabled:
            credit_limit = float(getattr(client, "credit_limit", 0) or 0)
            if credit_limit > 0:
                current_debt = float(getattr(client, "debt", 0) or 0)
                if current_debt + float(debt_amount) > credit_limit + 0.009:
                    raise HTTPException(
                        status_code=400,
                        detail=t(
                            "POS_CREDIT_LIMIT_EXCEEDED",
                            debt=current_debt,
                            total_usd=float(debt_amount),
                            credit_limit=credit_limit,
                        ),
                    )

    if debt_amount > 0 and client is None:
        raise HTTPException(
            status_code=400,
            detail=t("POS_DEBT_CLIENT_MISSING", client_name=client_name),
        )

    if collected_usd == 0:
        payment_status = "UNPAID"
    elif debt_amount > 0:
        payment_status = "PARTIAL"
    else:
        payment_status = "PAID"

    return OrderTotals(
        goods_total=goods_total,
        igtf_amount=igtf_amount,
        total_usd=total_usd,
        total_bs=total_bs,
        collected_usd=collected_usd,
        change_usd=change_usd,
        tendered_usd=tendered_usd,
        debt_amount=debt_amount,
        normalized_splits=normalized_splits,
        payment_status=payment_status,
        terms_days=int(terms_days) if (terms_days and int(terms_days) > 0) else None,
    )
