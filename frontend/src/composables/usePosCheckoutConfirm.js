import { ref } from "vue";
import { apiFetch, formatApiError } from "../utils/api";
import { localize, localizeTemplate } from "./useI18n";
import { localeDateTime } from "../utils/date";
import { lineAmountCents } from "../utils/pos/calc";
import { normalizeQty } from "../utils/quantity";
import { formatMoney, toMoney } from "../utils/money";
import {
  checkPagoMovilReference,
  hasLocalPagoMovilReference,
  rememberLocalPagoMovilReference,
  validatePagoMovilReference,
} from "../utils/pagoMovil";
import {
  customChannelLabels,
  selectedCustomReferenceChannel,
} from "../utils/paymentChannels";

/**
 * POS 结账确认流程：价格/低于成本授权校验、落单请求、税控开票、
 * 打印数据组装与成功后的客显道谢。
 */
export function usePosCheckoutConfirm({
  props,
  getBcvRate,
  emit,
  checkoutSuccessToast,
  autoPrintReceipt,
  celebrateOnDisplay,
  checkoutError,
  checkoutModalVisible,
  checkoutSuccessVisible,
  discountAmountUsd,
  discountOverride,
  displayUnitLabel,
  effectiveDiscountPercent,
  fetchCompletedOrders,
  fetchHeldOrders,
  grossGoodsUsd,
  igtfAmountUsd,
  isFiscalCheckout,
  isProcessingCheckout,
  isSubmitting,
  localQuoteClientId,
  localQuoteClientName,
  makeRequestId,
  manualPriceLines,
  paymentReference,
  paymentSplit,
  pendingHeldOrderId,
  pendingRequestId,
  pendingRequestIdSignature,
  quoteClientRif,
  refreshShiftStatus,
  selectedCartIndex,
  selectedClientDetails,
  shiftReportModalVisible,
  showToast,
  systemConfig,
  tExt,
  totalBaseUsd,
  totalPaidUsd,
  totalTaxUsd,
  totalUsd,
  customChannels = ref([]),
}) {
  // 本单有效 Bs 汇率（分类汇率+取整后的 total_bs / total_usd）；未传时回退全局 BCV。
  const currentBsRate = () =>
    Number((typeof getBcvRate === "function" ? getBcvRate() : null) ?? props.bcvRate ?? 0);
const printData = ref(null);
const pagoMovilVerifyVisible = ref(false);
const pagoMovilVerifyError = ref("");
const pendingPagoMovilApproval = ref(null);
const pagoMovilPrechecking = ref(false);
const belowCostModalVisible = ref(false); // 低于成本价授权弹窗
const belowCostApprovalError = ref("");
const priceApprovalVisible = ref(false);
const priceApprovalError = ref("");
const priceApprovalItems = ref([]);
const closeBelowCostModal = () => {
  if (isSubmitting.value) return;
  belowCostModalVisible.value = false;
  belowCostApprovalError.value = "";
};

const handleBelowCostApproval = (approvalPin) => {
  belowCostModalVisible.value = false;
  belowCostApprovalError.value = "";
  confirmAndPrint({
    isApproval: true,
    skipBelowCostCheck: true,
    belowCostPin: approvalPin || null,
  });
};

const closePagoMovilVerify = () => {
  if (isSubmitting.value) return;
  pagoMovilVerifyVisible.value = false;
  pagoMovilVerifyError.value = "";
  pendingPagoMovilApproval.value = null;
  checkoutError.value = "";
};

const confirmPagoMovilVerify = () => {
  if (isSubmitting.value) return;
  pagoMovilVerifyVisible.value = false;
  pagoMovilVerifyError.value = "";
  const pending = pendingPagoMovilApproval.value || {};
  pendingPagoMovilApproval.value = null;
  return confirmAndPrint({ ...pending, pagoMovilVerifyConfirmed: true });
};

const closePriceApproval = () => {
  if (isSubmitting.value) return;
  priceApprovalVisible.value = false;
  priceApprovalError.value = "";
};

const handlePriceApproval = ({ pin, reason }) => {
  priceApprovalVisible.value = false;
  priceApprovalError.value = "";
  confirmAndPrint({
    isApproval: true,
    skipPriceCheck: true,
    pricePin: pin || null,
    priceReason: reason || "",
  });
};

const getFiscalCheckoutError = () => {
  if (!isFiscalCheckout.value) return "";
  // 税控正单必须选建档客户，散客不能开票。
  if (!localQuoteClientId.value) {
    return localize("Seleccione un cliente registrado para emitir la factura fiscal.");
  }
  const rif = (quoteClientRif.value || selectedClientDetails.value?.rif_or_cedula || "").trim();
  if (!rif) {
    return localize("La factura fiscal requiere RIF del cliente.");
  }
  if (!/^[JGVEP]-?\d{8,9}(-\d)?$/i.test(rif)) {
    return localize("RIF inválido para factura fiscal.");
  }
  return "";
};

async function confirmAndPrint(approval = null) {
  if (isSubmitting.value || isProcessingCheckout.value) return;
  checkoutError.value = "";
  const isApproval = Boolean(approval && approval.isApproval === true);
  const skipPriceCheck = isApproval && Boolean(approval.skipPriceCheck);
  const skipBelowCostCheck = isApproval && Boolean(approval.skipBelowCostCheck);
  const pagoMovilVerifyConfirmed = Boolean(
    approval && approval.pagoMovilVerifyConfirmed === true,
  );
  const belowCostPin = isApproval ? (approval.belowCostPin || null) : null;
  const pricePin = isApproval ? (approval.pricePin || null) : null;
  const priceReason = isApproval ? (approval.priceReason || "") : "";

  // 手工改价：整单一次管理员确认。落后端由服务端目录价再次强制校验。
  if (!skipPriceCheck && manualPriceLines.value.length > 0) {
    priceApprovalItems.value = manualPriceLines.value;
    priceApprovalError.value = "";
    priceApprovalVisible.value = true;
    return;
  }

  // 拦截：检查是否有商品售价低于成本价。授权岗位确认一次即可；
  // 非授权岗位必须把店长/管理员密码交给后端验证，不能由前端伪造 bypass。
  if (!skipBelowCostCheck) {
    const factor = 1 - effectiveDiscountPercent.value / 100;
    const belowCostItems = props.cartItems.filter(
      (i) =>
        Number(i.price) * factor <
        (i.cost_price || 0) *
          ((i.unit_code || "base") !== "base" ? i.packaging_qty : 1),
    );
    if (belowCostItems.length > 0) {
      belowCostModalVisible.value = true;
      return; // 中断提交，等待授权弹窗确认
    }
  }

  // 前置校验：空数量 / 0 或空价格会直接触发 Pydantic 422，这里先给出可读提示
  const invalidCartItem = props.cartItems.find((i) => {
    const qty = Number(i.quantity);
    const price = Number(i.price);
    const allowDecimal =
      (i.unit_code || "base") === "base" &&
      Boolean(i.base_unit_allows_decimal);
    return (
      !Number.isFinite(qty) ||
      (!allowDecimal && !Number.isInteger(qty)) ||
      qty <= 0 ||
      !Number.isFinite(price) ||
      price <= 0
    );
  });
  if (props.cartItems.length === 0 || invalidCartItem) {
    showToast(localize("Revise cantidad y precio de los productos."), "error");
    return;
  }

  // 统一成后端 schema 能接受的整数数量/4 位小数价格；
  // base_quantity 不再由前端计算，交给后端按 FMCG 单位表或 packaging_qty 权威换算。
  const normalizedItems = props.cartItems.map((i) => {
    const allowDecimal =
      (i.unit_code || "base") === "base" &&
      Boolean(i.base_unit_allows_decimal);
    const quantity = normalizeQty(i.quantity, {
      allowDecimal,
      min: allowDecimal ? 0.001 : 1,
    });
    return {
      code: i.code,
      name: i.name,
      brand: i.brand || "GENERAL",
      quantity,
      price: Math.round(Number(i.price) * 10000) / 10000,
      unit_code: i.unit_code || "base",
      price_tier: i.price_tier || null,
    };
  });

  const fiscalError = getFiscalCheckoutError();
  if (fiscalError) {
    // 留在付款弹层就地报错；不打开处理中遮罩，也不发请求。
    checkoutError.value = fiscalError;
    return;
  }

  // 自定义支付渠道要求参考号时，参考号必填（提交与离线队列同一口径）。
  const customRefChannel = selectedCustomReferenceChannel(
    customChannels.value,
    paymentSplit.value,
  );
  if (customRefChannel && !String(paymentReference.value || "").trim()) {
    const message = localize("Indique la referencia para el canal seleccionado.");
    checkoutError.value = message;
    showToast(message, "error");
    return;
  }

  // Pago Móvil 专用门禁：必填参考号 → 本机离线防重 → 后端预检 → 人工核验确认。
  // 其他支付方式完全不受影响（参考号仍可选）；核验只记录收银员确认，不接银行接口。
  const pagoMovilAmountBs = Number(paymentSplit.value?.pagoMovil) || 0;
  const usesPagoMovil = pagoMovilAmountBs > 0.005;
  let pagoMovilNormalized = "";
  if (usesPagoMovil) {
    const refCheck = validatePagoMovilReference(paymentReference.value);
    if (!refCheck.valid) {
      const message = localize(refCheck.message);
      checkoutError.value = message;
      showToast(message, "error");
      return;
    }
    pagoMovilNormalized = refCheck.normalized;
    const localHit = hasLocalPagoMovilReference(pagoMovilNormalized);
    if (localHit) {
      const base = localize(
        "Esta referencia ya se registró en este equipo. Revise antes de continuar.",
      );
      const message = localHit.order_no ? `${base} (${localHit.order_no})` : base;
      checkoutError.value = message;
      showToast(message, "error");
      return;
    }
    if (pagoMovilPrechecking.value) return;
    pagoMovilPrechecking.value = true;
    let serverCheck = null;
    try {
      serverCheck = await checkPagoMovilReference(paymentReference.value);
    } finally {
      pagoMovilPrechecking.value = false;
    }
    if (serverCheck?.duplicate) {
      const orderNo = serverCheck.order?.order_no || "";
      const message = localizeTemplate(
        "Referencia de Pago Móvil ya usada en el pedido {order_no}.",
        { order_no: orderNo },
      );
      checkoutError.value = message;
      showToast(message, "error");
      return;
    }
    if (!pagoMovilVerifyConfirmed) {
      pendingPagoMovilApproval.value = approval ? { ...approval } : null;
      pagoMovilVerifyError.value = "";
      pagoMovilVerifyVisible.value = true;
      return;
    }
  }

  // 所有前置校验通过后，才进入“处理中”。遮罩用中性色，
  // 绿色只留给后端成功后的成功对勾。
  isProcessingCheckout.value = true;
  isSubmitting.value = true;

  try {
    const split = paymentSplit.value;
    const activeChannels = Object.entries(split).filter(
      ([, amount]) => Number(amount) > 0,
    );
    const channelMethods = {
      cardPos: "Card_POS",
      biopago: "Biopago",
      pagoMovil: "Pago_Movil",
      cashBs: "Cash_Bs",
      cashUsd: "Cash_USD",
    };
    const dominantMethod =
      activeChannels.length !== 1
        ? "Pago_Mixto"
        : channelMethods[activeChannels[0][0]];

    const payload = {
      client_name: localQuoteClientName.value || "Cliente general",
      client_id: localQuoteClientId.value || null,
      consumidor_final: false,
      payment_method: dominantMethod,
      sale_mode: props.mode,
      sales_channel: isFiscalCheckout.value ? "fiscal" : props.mode,
      document_kind: isFiscalCheckout.value ? "FISCAL_INVOICE" : "INTERNAL_SALE",
      client_rif:
        (quoteClientRif.value || selectedClientDetails.value?.rif_or_cedula || "").trim() || null,
      payment_reference: paymentReference.value,
      pago_movil_verified: usesPagoMovil && pagoMovilVerifyConfirmed,
      payment_splits: { ...split },
      igtf_amount: toMoney(igtfAmountUsd.value),
      items: normalizedItems,
    };

    if (discountOverride.value != null) {
      payload.discount_override_percent = toMoney(discountOverride.value);
    }
    if (belowCostPin) {
      payload.force_override_pin = belowCostPin;
    }
    if (pricePin) {
      payload.price_override_pin = pricePin;
    }
    if (priceReason) {
      payload.price_override_reason = priceReason;
    }
    if (pendingHeldOrderId.value != null) {
      payload.held_order_id = pendingHeldOrderId.value;
    }

    // 购物车/金额/支付方式变化时换新幂等键；同一失败请求重试复用旧键。
    const payloadSignature = JSON.stringify(payload);
    if (!pendingRequestId.value || pendingRequestIdSignature.value !== payloadSignature) {
      pendingRequestId.value = makeRequestId();
      pendingRequestIdSignature.value = payloadSignature;
    }
    payload.request_id = pendingRequestId.value;

    const res = await apiFetch("/api/pos/orders", {
      method: "POST",
      body: JSON.stringify(payload),
      // 税控正单不能离线排队：没有机器回传就不能算已开票。
      ...(isFiscalCheckout.value ? {} : { offline: { queueOnFail: true } }),
    });

    if (res.status === 202) {
      const offlineData = await res.json();
      const offlineMsg = localize("En cola offline, se sincronizará al reconectar");

      // 审计批次5 W11：现金已收的离线单必须有凭证。
      // 用本地购物车快照出一张「待同步」小票，标注 LOCAL 号。
      const offlineSnapshot = props.cartItems.map((item) => {
        const netCents = lineAmountCents(item, effectiveDiscountPercent.value);
        return {
          name: item.name,
          code: item.code,
          quantity: Number(item.quantity) || 1,
          price: Number(item.price) || 0,
          taxRate: item.tax_rate ?? 0.16,
          subtotal: netCents / 100,
        };
      });
      const offlinePrint = {
        order_no: offlineData.order_no || null,
        document_title: "",
        non_fiscal: false,
        is_mock: false,
        is_test: false,
        fiscal_invoice_no: "",
        fiscal_control_no: "",
        fiscal_serial: "",
        date: localeDateTime(new Date()),
        print_time: localeDateTime(new Date()),
        client_name: localQuoteClientName.value || "Cliente general",
        client_rif: quoteClientRif.value || "",
        cashier: props.currentUser?.username || "Admin",
        exchange_rate: currentBsRate(),
        change: 0,
        due_date: "",
        payment_terms: 0,
        client_debt_after: 0,
        paid_amount_usd: Number(totalPaidUsd.value || 0),
        // 离线单也必须带折扣三件套，否则小票看不到折扣行（与在线小票同口径）。
        gross_amount_usd: Number(grossGoodsUsd.value || 0),
        discount_amount_usd: Number(discountAmountUsd.value || 0),
        client_discount_percent: Number(effectiveDiscountPercent.value || 0),
        total_usd: Number(totalUsd.value || 0),
        total_bs: Number(totalUsd.value || 0) * currentBsRate(),
        base_usd: Number(totalBaseUsd.value || 0),
        tax_usd: Number(totalTaxUsd.value || 0),
        igtf_usd: 0,
        payment_method: "OFFLINE",
        payment_splits: { ...paymentSplit.value },
        custom_payment_channels: customChannelLabels(
          customChannels.value,
          paymentSplit.value,
        ),
        items: offlineSnapshot,
        offline_pending: true,
        offline_note: `PENDIENTE DE SINCRONIZAR · ${offlineData.order_no || ""}`,
      };
      autoPrintReceipt(offlinePrint).catch((err) => {
        console.warn("离线小票打印失败:", err);
      });

      if (usesPagoMovil && pagoMovilNormalized) {
        rememberLocalPagoMovilReference(
          pagoMovilNormalized,
          offlineData.order_no || "",
        );
      }

      emit("clear-cart");
      paymentSplit.value = { cardPos: 0, biopago: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 };
      igtfAmountUsd.value = 0;
      paymentReference.value = "";
      localQuoteClientName.value = "Cliente general";
      localQuoteClientId.value = null;
      quoteClientRif.value = "";
      discountOverride.value = null;
      selectedCartIndex.value = 0;
      pendingRequestId.value = null;
      pendingRequestIdSignature.value = null;
      pendingHeldOrderId.value = null;
      priceApprovalVisible.value = false;
      priceApprovalItems.value = [];
      priceApprovalError.value = "";
      checkoutModalVisible.value = false;
      emit("generate-quote");
      checkoutSuccessVisible.value = true;
      setTimeout(() => {
        checkoutSuccessVisible.value = false;
      }, 900);
      showToast(`${offlineMsg} ${offlineData.order_no || ""}`, "success");
      return;
    }

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      const detail = errorData?.detail;
      // 服务端发现手工改价（例如旧报价带入的成交价）：直接打开管理员授权弹窗。
      if (
        res.status === 403 &&
        detail &&
        typeof detail === "object" &&
        detail.code === "PRICE_APPROVAL_REQUIRED"
      ) {
        priceApprovalItems.value =
          Array.isArray(detail.overrides) && detail.overrides.length
            ? detail.overrides
            : manualPriceLines.value;
        priceApprovalError.value =
          detail.message || localize("Cambio de precio requiere autorización.");
        priceApprovalVisible.value = true;
        return;
      }
      // 用 formatApiError 保证 errMsg 一定是字符串：
      // 422 时 errorData.detail 是数组，直接当 errMsg 会导致下面的 .toLowerCase() 崩溃。
      const errMsg = (errorData && errorData.detail)
        ? formatApiError(errorData, res.status)
        : tExt.value.toastCheckoutError;

      if (
        res.status === 409 &&
        detail &&
        typeof detail === "object" &&
        detail.code === "HELD_ORDER_ALREADY_USED"
      ) {
        pendingHeldOrderId.value = null;
        fetchHeldOrders().catch(() => {});
      }

      // 没开班：不能卖。直接把“开箱点钞”弹窗推出来，收银员填完期初再点一次。
      if (res.status === 409 && /abrir la caja/i.test(errMsg)) {
        shiftReportModalVisible.value = true;
        showToast(localize("Abra la caja y cuente el fondo inicial antes de vender"), "warning");
        return;
      }

      // 低于成本价授权失败时保留/重开授权弹窗，避免收银员看不到失败原因。
      if (
        res.status === 403 &&
        /(costo|autoriz|contrase[aá]|gerente|administrador)/i.test(errMsg)
      ) {
        belowCostApprovalError.value = errMsg;
        belowCostModalVisible.value = true;
      }

      throw new Error(errMsg);
    }

    const data = await res.json();

    // 税控正单的开票请求由 Facturación 壳层注入；POS 只负责下单。
    // 开票失败/超时保留订单 PENDING，由 Facturación 队列重试或人工回填。
    let fiscalDoc = null;
    let fiscalIssueFailed = false;
    let fiscalIssueError = "";
    if (isFiscalCheckout.value && typeof props.requestFiscalInvoice === "function") {
      try {
        const invoiceResult = await props.requestFiscalInvoice({
          orderId: data.order_id,
          order: data,
          consumidorFinal: false,
        });
        fiscalDoc = invoiceResult?.document || null;
        if (invoiceResult?.error) {
          fiscalIssueFailed = true;
          fiscalIssueError = invoiceResult.error;
        }
      } catch (err) {
        fiscalIssueFailed = true;
        fiscalIssueError =
          err?.message || localize("No se pudo emitir la factura fiscal. Revise Facturación.");
      }
    } else if (isFiscalCheckout.value) {
      // 正单入口必须由 Facturación 壳层注入开票函数；缺失时宁可报错也不静默留在 PENDING。
      fiscalIssueFailed = true;
      fiscalIssueError = localize("No se pudo emitir la factura fiscal. Revise Facturación.");
    }

    const fiscalRate = Number(fiscalDoc?.bcv_rate || data.bcv_rate || currentBsRate() || 0);
    printData.value = {
      company_name: systemConfig.value?.company_name || "",
      rif: systemConfig.value?.rif || "",
      address: systemConfig.value?.address || "",
      phone: systemConfig.value?.phone || "",
      order_no: fiscalDoc?.fiscal_invoice_no || data.order_no,
      document_kind: fiscalDoc ? "FISCAL_INVOICE" : data.document_kind || "INTERNAL_SALE",
      document_title:
        fiscalDoc
          ? fiscalDoc.status === "TEST_ISSUED"
            ? localize("FACTURA DE PRUEBA")
            : localize("FACTURA")
          : data.document_kind === "FISCAL_INVOICE"
            ? localize("FACTURA")
            : "",
      // 内部单不再打印 "NO VÁLIDO COMO FACTURA" 横幅。
      non_fiscal: false,
      // Mock 税控只用于演练；小票必须明确标注，不能看起来像真发票。
      is_mock: Boolean(fiscalDoc?.mock),
      is_test: fiscalDoc?.status === "TEST_ISSUED",
      fiscal_invoice_no: fiscalDoc?.fiscal_invoice_no || "",
      fiscal_control_no: fiscalDoc?.fiscal_control_no || "",
      fiscal_serial: fiscalDoc?.fiscal_serial || "",
      date: localeDateTime(new Date()),
      print_time: localeDateTime(new Date()),
      client_name: fiscalDoc?.client_name || localQuoteClientName.value || "Cliente general",
      client_rif: fiscalDoc?.client_rif || data.client_rif || quoteClientRif.value || "",
      cashier: props.currentUser?.username || "Admin",
      // 一律使用后端返回的权威汇率/总额/找零，避免前端汇率与服务端缓存汇率不一致
      exchange_rate: Number(
        fiscalDoc?.bcv_rate ??
          (data.total_usd > 0 && data.total_bs > 0
            ? data.total_bs / data.total_usd
            : data.bcv_rate ?? currentBsRate()),
      ),
      change: Number(data.change_usd || 0),
      // 赊账三件套：到期日 / 账期 / 挂账后的累计欠款
      due_date: data.due_date || "",
      payment_terms: Number(data.payment_terms || 0),
      client_debt_after: Number(data.client_debt_after || 0),
      paid_amount_usd: Number(data.paid_amount_usd || 0),

      items: props.cartItems.map((item) => {
        const netCents = lineAmountCents(item, effectiveDiscountPercent.value);
        const qty = Number(item.quantity) || 1;
        return {
          name: item.name,
          code: item.code || "",
          quantity: item.quantity,
          unit_label: displayUnitLabel(item),
          price: netCents / 100 / qty,
          list_price: item.price,
          discount_percent: effectiveDiscountPercent.value,
          tax_rate: item.tax_rate ?? 0.16,
        };
      }),

      gross_amount_usd: Number(data.gross_amount_usd ?? grossGoodsUsd.value),
      discount_amount_usd: Number(data.discount_amount_usd ?? discountAmountUsd.value),
      client_discount_percent: Number(
        data.client_discount_percent ?? effectiveDiscountPercent.value,
      ),
      base_usd: Number(
        fiscalDoc?.base_total_bs != null
          ? Number(fiscalDoc.base_total_bs) / fiscalRate
          : (data.base_amount_usd ?? totalBaseUsd.value),
      ),
      tax_usd: Number(
        fiscalDoc?.tax_total_bs != null
          ? Number(fiscalDoc.tax_total_bs) / fiscalRate
          : (data.tax_amount_usd ?? totalTaxUsd.value),
      ),
      igtf_amount_usd: Number(
        fiscalDoc?.igtf_total_bs != null
          ? Number(fiscalDoc.igtf_total_bs) / fiscalRate
          : (data.igtf_amount_usd ?? igtfAmountUsd.value),
      ),
      total_usd: Number(fiscalDoc?.total_usd_reference ?? data.total_usd ?? totalUsd.value),
      total_bs: Number(
        fiscalDoc?.total_bs ?? data.total_bs ?? totalUsd.value * currentBsRate(),
      ),
      payment: { ...paymentSplit.value },
      custom_payment_channels:
        data.custom_payment_channels ||
        customChannelLabels(customChannels.value, paymentSplit.value),
      reference: paymentReference.value,
      reference_verified: usesPagoMovil && pagoMovilVerifyConfirmed,
      reference_verified_by: usesPagoMovil
        ? props.currentUser?.username || ""
        : "",
      pago_movil_verified: usesPagoMovil && pagoMovilVerifyConfirmed,
      pago_movil_verified_by: usesPagoMovil
        ? props.currentUser?.username || ""
        : "",
    };

    if (!fiscalIssueFailed) {
      checkoutSuccessVisible.value = true;
      setTimeout(() => {
        checkoutSuccessVisible.value = false;
      }, 900);
    }
    refreshShiftStatus();

    const changeUsd = Number(data.change_usd || 0);
    const documentNo = fiscalDoc?.fiscal_invoice_no || data.order_no;
    if (fiscalIssueFailed) {
      showToast(fiscalIssueError, "error");
    } else {
      showToast(
        changeUsd > 0
          ? `${checkoutSuccessToast.value} ${documentNo} · ${localize("Vuelto")}: ${formatMoney(changeUsd)}`
          : `${checkoutSuccessToast.value} ${documentNo}`,
        "success",
      );
    }

    // 客显：先亮「谢谢 + 找零」，再清空购物车（清空会触发一次空购物车推送）
    if (!fiscalIssueFailed) {
      celebrateOnDisplay({
        changeUsd,
        changeBs: Math.round(changeUsd * currentBsRate() * 100) / 100,
      });
    }

    if (usesPagoMovil && pagoMovilNormalized) {
      rememberLocalPagoMovilReference(pagoMovilNormalized, data.order_no || "");
    }

    // ============ 核心：结账成功后的终极清空逻辑 ============
    emit("clear-cart"); // 通知父组件清空购物车（父级替换数组触发响应式更新）
    
    // 重置所有支付和客户状态
    paymentSplit.value = { cardPos: 0, biopago: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 };
    igtfAmountUsd.value = 0;
    paymentReference.value = "";
    localQuoteClientName.value = "Cliente general";
    localQuoteClientId.value = null;
    quoteClientRif.value = "";
    discountOverride.value = null;
    priceApprovalVisible.value = false;
    priceApprovalItems.value = [];
    priceApprovalError.value = "";
    selectedCartIndex.value = 0;
    pendingRequestId.value = null;
    pendingRequestIdSignature.value = null;
    pendingHeldOrderId.value = null;
    checkoutModalVisible.value = false; // 关闭右侧支付面板
    
    emit("generate-quote"); // 刷新系统数据

    // 税控开票：法律凭证由税控机自己打印，本地热敏不再重复出。
    // Presupuestos Detal 默认只出 80mm；A4 由历史手动触发。
    if (!fiscalIssueFailed && !fiscalDoc) {
      autoPrintReceipt(printData.value).catch((err) => {
        console.warn("打印失败（不影响订单完成）:", err);
      });
    }

    const pendingQid = localStorage.getItem("pending_quotation_id");
    if (pendingQid && data.order_id) {
      apiFetch(`/api/quotations/${pendingQid}/mark-converted`, {
        method: "POST",
        body: JSON.stringify({ order_id: data.order_id }),
      })
        .catch(() => {})
        .finally(() => {
          localStorage.removeItem("pending_quotation_id");
        });
    }
    fetchCompletedOrders().catch(() => {});
    fetchHeldOrders().catch(() => {});
  } catch (err) {
    showToast(err.message || tExt.value.toastCheckoutError, "error");
  } finally {
    // 先撤处理中遮罩，避免它盖住后面的绿色成功对勾。
    isProcessingCheckout.value = false;
    setTimeout(() => {
      isSubmitting.value = false;
    }, 300);
  }
}

  return {
    printData,
    pagoMovilVerifyVisible,
    pagoMovilVerifyError,
    closePagoMovilVerify,
    confirmPagoMovilVerify,
    belowCostModalVisible,
    belowCostApprovalError,
    priceApprovalVisible,
    priceApprovalError,
    priceApprovalItems,
    closeBelowCostModal,
    handleBelowCostApproval,
    closePriceApproval,
    handlePriceApproval,
    getFiscalCheckoutError,
    confirmAndPrint,
  };
}
