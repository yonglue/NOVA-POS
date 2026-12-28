import { computed } from "vue";

/** 收银台按钮、成功提示与历史打印相关文案/模式。 */
export function usePosCheckoutLabels({ localize, tExt, isFiscalCheckout, isFiscalMode, isMayor }) {
  const checkoutButtonLabel = computed(() => localize("Facturar"));
  const checkoutSuccessLabel = computed(() =>
    isFiscalCheckout.value
      ? localize("Factura fiscal emitida")
      : isFiscalMode.value
        ? localize("Venta registrada")
        : tExt.value.checkoutSuccessTitle,
  );
  const checkoutSuccessToast = computed(() =>
    isFiscalCheckout.value
      ? localize("Factura fiscal N°")
      : isFiscalMode.value
        ? localize("Venta registrada N°")
        : tExt.value.toastCheckoutSuccess,
  );
  const historyLabel = computed(() => localize("Facturas"));
  const footerCheckoutLabel = computed(() => localize("Facturar"));
  const footerPriceLabel = computed(() =>
    isFiscalCheckout.value ? localize("Precio fiscal") : localize("Precio al detal"),
  );
  const wholesaleVisible = computed(() => isMayor.value);
  const historyPrintMode = computed(() =>
    wholesaleVisible.value ? "wholesale" : "detal",
  );

  return {
    checkoutButtonLabel,
    checkoutSuccessLabel,
    checkoutSuccessToast,
    historyLabel,
    footerCheckoutLabel,
    footerPriceLabel,
    wholesaleVisible,
    historyPrintMode,
  };
}
