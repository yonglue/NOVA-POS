import { nextTick } from "vue";

/**
 * 收银台结账面板编排：打开前刷新权威汇率与默认刷卡分摊，
 * 关闭时恢复焦点；提交前校验找零来源与欠款，再交给确认/落单流程。
 */
export function usePosCheckoutFlow({
  props,
  getBcvRate,
  localize,
  showToast,
  fetchBcvRate,
  rateReady,
  allPaymentSplitsZero,
  applyDefaultCardSplit,
  checkoutModalVisible,
  checkoutError,
  lastFocusBeforeCheckout,
  isProcessingCheckout,
  isSubmitting,
  hasInvalidPaymentAmounts,
  igtfRate,
  isFiscalCheckout,
  paymentSplit,
  totalPaidUsd,
  totalUsd,
  amountOwedUsd,
  confirmAndPrint,
}) {
  const openCheckoutPanel = async () => {
    if (props.cartItems.length === 0) {
      showToast(localize("El carrito está vacío. Agregue productos para cobrar."), "error");
      return;
    }
    // 打开收款前先拉一次权威汇率：机器常整天不关，props 里的 rate 可能是昨天的。
    try {
      await fetchBcvRate();
      await nextTick();
    } catch (e) {
      // 拉取失败不阻断，沿用现有快照，下面 rateReady 会拦住不可用汇率。
    }
    if (!rateReady.value) {
      showToast(
        localize("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar."),
        "error",
      );
      return;
    }
    lastFocusBeforeCheckout.value =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (allPaymentSplitsZero.value) applyDefaultCardSplit();
    checkoutError.value = "";
    checkoutModalVisible.value = true;
  };

  const closeCheckoutPanel = () => {
    if (isProcessingCheckout.value || isSubmitting.value) return;
    checkoutModalVisible.value = false;
    checkoutError.value = "";
    const target = lastFocusBeforeCheckout.value;
    lastFocusBeforeCheckout.value = null;
    if (target && typeof target.focus === "function") {
      requestAnimationFrame(() => target.focus());
    }
  };

  const handleCheckout = async () => {
    // 超收现在合法（现金找零），但卡/移动支付不能覆盖找零
    if (props.cartItems.length === 0 || hasInvalidPaymentAmounts.value) {
      return;
    }
    if (isFiscalCheckout.value && igtfRate.value == null) {
      showToast(
        localize("Tasa IGTF no disponible. Reintente en un momento."),
        "error",
      );
      return;
    }
    if (!rateReady.value) {
      showToast(
        localize("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar."),
        "error",
      );
      return;
    }
    const rate = Number(
      (typeof getBcvRate === "function" ? getBcvRate() : null) ?? props.bcvRate,
    ) || 0;
    const changeUsd = Math.max(0, Math.round((totalPaidUsd.value - totalUsd.value) * 100) / 100);
    const cashCoverUsd =
      (Number(paymentSplit.value.cashUsd) || 0) +
      (rate > 0 ? (Number(paymentSplit.value.cashBs) || 0) / rate : 0);
    if (changeUsd > cashCoverUsd + 0.009) {
      showToast(
        localize("El vuelto solo puede salir de efectivo (USD o Bs)."),
        "error",
      );
      return;
    }
    if (amountOwedUsd.value > 0.009) {
      showToast(
        localize("Para facturar, complete el pago. Las ventas a crédito se registran en Mayor."),
        "error",
      );
      return;
    }
    if (
      totalUsd.value > 0 &&
      !isSubmitting.value &&
      !isProcessingCheckout.value
    ) {
      // 真正的提交遮罩由 confirmAndPrint 在全部前置校验通过后再打开，
      // 避免“客户/RIF 不合法也先闪一层处理中”的误导。
      try {
        await confirmAndPrint();
      } catch (error) {
        console.error("Checkout error:", error);
      }
    }
  };

  return { openCheckoutPanel, closeCheckoutPanel, handleCheckout };
}
