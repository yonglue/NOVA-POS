import { ref } from "vue";
import { localize } from "./useI18n";
import { toMoney } from "../utils/money";

/**
 * POS 扫码枪捕获、全局快捷键与弹窗拦截逻辑。
 */
export function usePosKeyboard({
  a4PreviewVisible,
  anyOverlayOpen,
  belowCostModalVisible,
  canHoldOrders,
  cancelRecallOrder,
  cancelReorderHistory,
  cartTableRef,
  checkoutModalVisible,
  checkoutSuccessVisible,
  clientModalVisible,
  closeBelowCostModal,
  closeCheckoutPanel,
  closePriceApproval,
  closeRefundApproval,
  completedOrders,
  dailyFlowModalVisible,
  exitConfirmVisible,
  fetchCompletedOrders,
  findPartByScan,
  focusPaymentChannel,
  focusSearch,
  goodsTotalUsd,
  handleCheckout,
  handleHistoryClick,
  helpModalVisible,
  historyModalVisible,
  holdCurrentOrder,
  igtfAmountUsd,
  igtfRate,
  isFiscalCheckout,
  isFullyPaid,
  isHoldingOrder,
  isMayor,
  isProcessingCheckout,
  isRetailSale,
  isSubmitting,
  lastModalCloseAt,
  modalOpenAtEsc,
  newClientModalVisible,
  onA4PreviewVisible,
  openCashDrawer,
  openCheckoutPanel,
  openClientSearchModal,
  openRecallModal,
  openShiftReportModal,
  overdueModalVisible,
  paymentPanelRef,
  paymentSplit,
  priceApprovalVisible,
  props,
  quotationHistoryModalVisible,
  rateReady,
  recallConfirmVisible,
  recallModalVisible,
  refundApprovalVisible,
  reorderConfirmVisible,
  reprintOrderTicket,
  requestSwitchSaleMode,
  resetClientDiscount,
  selectAndAddToCart,
  selectedCartIndex,
  shiftReportModalVisible,
  showScanError,
  showToast,
  totalUsd,
  wholesaleVisible,
}) {
const scanBuffer = ref("");
let scanLastKeyAt = 0;
let scanBufferTimer = null;

const resetScanBuffer = () => {
  scanBuffer.value = "";
  scanLastKeyAt = 0;
  if (scanBufferTimer) {
    clearTimeout(scanBufferTimer);
    scanBufferTimer = null;
  }
};

const hasBlockingPosModal = () =>
  Boolean(
    checkoutModalVisible.value ||
      historyModalVisible.value ||
      quotationHistoryModalVisible.value ||
      overdueModalVisible.value ||
      a4PreviewVisible.value ||
      reorderConfirmVisible.value ||
      dailyFlowModalVisible.value ||
      shiftReportModalVisible.value ||
      helpModalVisible.value ||
      clientModalVisible.value ||
      newClientModalVisible.value ||
      recallModalVisible.value ||
      recallConfirmVisible.value ||
      refundApprovalVisible.value ||
      belowCostModalVisible.value ||
      priceApprovalVisible.value ||
      exitConfirmVisible.value ||
      checkoutSuccessVisible.value ||
      isProcessingCheckout.value,
  );

/**
 * Keyboard-wedge scanner capture when focus is NOT in a text field.
 * The empty cart row remains the primary scan target; this listener only
 * rescues scans fired while focus sits on a button/blank area, so a cashier
 * never has to click back into the code column.
 */
const handleScannerKeydown = (e) => {
  if (isMayor.value || e.defaultPrevented || e.isComposing) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (hasBlockingPosModal()) {
    resetScanBuffer();
    return;
  }
  const target = e.target;
  const tag = String(target?.tagName || "").toUpperCase();
  if (
    tag === "INPUT" ||
    tag === "TEXTAREA" ||
    tag === "SELECT" ||
    target?.isContentEditable
  ) {
    resetScanBuffer();
    return;
  }

  if (e.key.length === 1) {
    if (!/^[0-9A-Za-z._-]$/.test(e.key)) return;
    const now = Date.now();
    if (now - scanLastKeyAt > 200) scanBuffer.value = "";
    scanLastKeyAt = now;
    scanBuffer.value = `${scanBuffer.value}${e.key}`.slice(0, 64);
    e.preventDefault();
    e.stopPropagation();
    if (scanBufferTimer) clearTimeout(scanBufferTimer);
    scanBufferTimer = setTimeout(resetScanBuffer, 350);
    return;
  }

  if (e.key !== "Enter" || !scanBuffer.value) return;
  const code = scanBuffer.value;
  resetScanBuffer();
  // Short buffers are ordinary keyboard activity, not a scanner code.
  if (code.length < 4) return;

  e.preventDefault();
  e.stopPropagation();
  const part = findPartByScan(code);
  if (!part) {
    const message = `${localize("Código no encontrado")}: ${code}`;
    showScanError(code, message);
    showToast(message, "error");
    return;
  }
  selectAndAddToCart(part, { scanCode: code });
};

const handleGlobalKeydown = (e) => {
  // 绿色对勾遮罩期间，任意键只负责关掉遮罩，不再往下触发任何动作。
  if (checkoutSuccessVisible.value) {
    e.preventDefault();
    e.stopPropagation();
    checkoutSuccessVisible.value = false;
    return;
  }

  // 长按功能键会触发系统的自动重复事件：F8 在第一次按下时就已经把购物车清空，
  // 后面的重复事件会误判成「空车取单」直接弹出挂单池，看起来就像挂单没成功。
  // 功能键的重复事件一律丢弃，只认第一次按下。
  if (e.repeat && /^F\d{1,2}$/.test(e.key)) {
    e.preventDefault();
    return;
  }

  // Ctrl+M：Detal / Mayor 双向切换，两个模式都要生效，所以放在 isMayor 早退之前。
  if (e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey && (e.key === "m" || e.key === "M")) {
    e.preventDefault();
    // 税控开票只有一个口径，不开 Detal / Mayor 切换
    if (isFiscalCheckout.value) return;
    requestSwitchSaleMode(isMayor.value ? "detal" : "mayor");
    return;
  }

  // Alt+C：Cierre de caja。放在 Mayor 早退之前，Detal / Mayor 共用同一个入口。
  if (
    e.altKey &&
    !e.ctrlKey &&
    !e.metaKey &&
    !e.shiftKey &&
    (e.key === "c" || e.key === "C") &&
    props.canViewCashClose &&
    !isMayor.value &&
    !hasBlockingPosModal()
  ) {
    e.preventDefault();
    openShiftReportModal();
    return;
  }

  // Mayor 由 WholesaleOrderView 自己接管键盘，避免 Detal 的 F2/F3/F9 误触。
  if (isMayor.value) return;

  const isInput = ["INPUT", "TEXTAREA", "SELECT"].includes(
    document.activeElement.tagName,
  );

  // 新增：处理收银台各类弹窗的 ESC 关闭逻辑
  if (e.key === "Escape") {
    // 有弹窗/遮罩层时，ESC 只归最上层弹窗（Reka 的 DismissableLayer）处理。
    // 这里若再跑一遍关闭链，就会把「小票预览」下面的 Historial 一起关掉。
    if (modalOpenAtEsc || anyOverlayOpen()) return;
    let handled = false;
    if (a4PreviewVisible.value) {
      onA4PreviewVisible(false);
      handled = true;
    } else if (dailyFlowModalVisible.value) {
      dailyFlowModalVisible.value = false;
      handled = true;
    } else if (overdueModalVisible.value) {
      overdueModalVisible.value = false;
      handled = true;
    } else if (reorderConfirmVisible.value) {
      cancelReorderHistory();
      handled = true;
    } else if (shiftReportModalVisible.value) {
      shiftReportModalVisible.value = false;
      handled = true;
    } else if (historyModalVisible.value) {
      historyModalVisible.value = false;
      handled = true;
    } // Historial
    else if (quotationHistoryModalVisible.value) {
      quotationHistoryModalVisible.value = false;
      handled = true;
    } else if (recallModalVisible.value) {
      recallModalVisible.value = false;
      handled = true;
    } else if (recallConfirmVisible.value) {
      cancelRecallOrder();
      handled = true;
    } else if (refundApprovalVisible.value) {
      closeRefundApproval();
      handled = true;
    } else if (exitConfirmVisible.value) {
      exitConfirmVisible.value = false;
      handled = true;
    } else if (belowCostModalVisible.value) {
      closeBelowCostModal();
      handled = true;
    } else if (priceApprovalVisible.value) {
      closePriceApproval();
      handled = true;
    } else if (helpModalVisible.value) {
      helpModalVisible.value = false;
      handled = true;
    } // Atajos
    else if (clientModalVisible.value) {
      clientModalVisible.value = false;
      handled = true;
    } else if (newClientModalVisible.value) {
      newClientModalVisible.value = false;
      handled = true;
    } else if (checkoutModalVisible.value) {
      closeCheckoutPanel();
      handled = true;
    } else if (
      !anyOverlayOpen() &&
      !modalOpenAtEsc &&
      !wholesaleVisible.value &&
      Date.now() - lastModalCloseAt > 300
    ) {
      // 没有弹窗时：ESC 询问是否退出收银台（商品搜索框有内容时让位于下拉/清空逻辑）
      const active = document.activeElement;
      const editingCartSearch =
        active &&
        active.tagName === "INPUT" &&
        active.value.trim() &&
        String(active.placeholder || "").toUpperCase().includes("BUSCAR");
      if (!editingCartSearch) {
        exitConfirmVisible.value = true;
        handled = true;
      }
    }

    if (handled) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
  }

  // 收款面板打开时按键作用域隔离：F1~F8 只服务面板，外层快捷键一律让位。
  if (checkoutModalVisible.value) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      e.stopPropagation();
      if (
        props.cartItems.length > 0 &&
        !isSubmitting.value &&
        !isProcessingCheckout.value
      ) {
        handleCheckout();
      }
      return;
    }
    // Shift+F2：直接跳到 Biopago。F1~F8 已被单键占用，Biopago 用组合键。
    if (
      e.shiftKey &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.altKey &&
      e.key === "F2"
    ) {
      e.preventDefault();
      e.stopPropagation();
      focusPaymentChannel("biopago");
      return;
    }
    if (!e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
      const channelMap = {
        F1: "cardPos",
        F2: "pagoMovil",
        F3: "cashBs",
        F4: "cashUsd",
      };
      if (channelMap[e.key]) {
        e.preventDefault();
        e.stopPropagation();
        focusPaymentChannel(channelMap[e.key]);
        return;
      }
      if (e.key === "F5") {
        e.preventDefault();
        e.stopPropagation();
        paymentPanelRef.value?.toggleCurrency();
        return;
      }
      if (e.key === "F6") {
        e.preventDefault();
        e.stopPropagation();
        paymentPanelRef.value?.focusDiscount();
        return;
      }
      if (e.key === "F7") {
        e.preventDefault();
        e.stopPropagation();
        resetClientDiscount();
        return;
      }
      if (e.key === "F8") {
        e.preventDefault();
        e.stopPropagation();
        focusPaymentChannel("reference");
        return;
      }
    }
  }

  // F5 是浏览器刷新键，收银台里必须拦住，避免误按丢失当前销售。
  if (e.key === "F5") {
    e.preventDefault();
    return;
  }

  // 弹窗打开时只响应 ESC，弹窗内的其它按键由弹窗自己处理，
  // 避免在收款/选客户/历史等弹窗里误触后台快捷键。
  if ((hasBlockingPosModal() || anyOverlayOpen()) && e.key !== "Escape") {
    return;
  }
  // 在输入框里只放行 ESC 和 F 功能键，其余按普通字符输入（含 "/"），避免打字被快捷键吞掉。
  if (
    isInput &&
    e.key !== "Escape" &&
    !/^F\d{1,2}$/.test(e.key)
  ) {
    return;
  }

  if (e.key === "F1") {
    e.preventDefault();
    helpModalVisible.value = true;
    return;
  }

  if (e.key === "F2") {
    e.preventDefault();
    focusSearch();
    return;
  }

  if (e.key === "F3") {
    e.preventDefault();
    openClientSearchModal();
    return;
  }

  // F4：改价。Detal 价格只读，不进入改价焦点；Mayor/批发保留审批链路。
  if (e.key === "F4") {
    if (isRetailSale.value) return;
    e.preventDefault();
    if (!props.cartItems.length) return;
    const index = Math.min(
      Math.max(selectedCartIndex.value, 0),
      props.cartItems.length - 1,
    );
    cartTableRef.value?.focusPrice?.(index);
    return;
  }

  if (e.key === "F6") {
    e.preventDefault();
    // 与顶栏按钮走同一入口：税控页开票队列，POS 开销售历史
    if (!props.canViewSalesHistory) return;
    handleHistoryClick();
    return;
  }

  // F7 在 Detal 已下线：逾期应收只在 Mayor（WholesaleOrderView）里保留，
  // 这里不再响应，避免按了没入口的键。

  // F8：挂单 / 取单双向键。车里有货就挂起，空车就打开挂单池。
  if (e.key === "F8") {
    e.preventDefault();
    if (props.cartItems.length > 0) {
      if (!canHoldOrders.value) return;
      holdCurrentOrder();
    } else if (!isHoldingOrder.value) {
      openRecallModal();
    }
    return;
  }

  if (e.key === "F9") {
    e.preventDefault();
    openCheckoutPanel();
    return;
  }

  // F10：重打最后一张票。历史没加载过时先拉一次再打。
  if (e.key === "F10") {
    e.preventDefault();
    if (!props.canViewSalesHistory) return;
    const reprintLast = (list) => {
      const last = list?.[0];
      if (!last) {
        showToast(localize("No hay tickets para reimprimir"), "error");
        return;
      }
      reprintOrderTicket(last);
    };
    if (completedOrders.value.length) reprintLast(completedOrders.value);
    else fetchCompletedOrders().then(() => reprintLast(completedOrders.value));
    return;
  }

  // F11：开钱箱。走打印代理的 ESC/POS 脉冲，不打印任何内容。
  if (e.key === "F11") {
    e.preventDefault();
    openCashDrawer();
    return;
  }

  // F12：现金快结。只处理「刚好收齐」：全额现金美元，不出找零，直接出票。
  if (e.key === "F12") {
    e.preventDefault();
    // 税控开票不走一键快结，避免误出一张税控发票
    if (isFiscalCheckout.value) return;
    if (!props.cartItems.length || isSubmitting.value || isProcessingCheckout.value) {
      return;
    }
    if (!rateReady.value) {
      showToast(
        localize("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar."),
        "error",
      );
      return;
    }
    const goods = Number(goodsTotalUsd.value) || 0;
    if (goods <= 0) return;
    // 先按系统口径算 IGTF（美元现金部分计征），实收 = 货款 + IGTF，
    // 保证 totalUsd 与实收分毫不差，不产生找零。
    const igtfPct = props.fiscalCheckout ? Number(igtfRate.value) || 0 : 0;
    const igtf = toMoney(goods * igtfPct);
    igtfAmountUsd.value = igtf;
    const cashUsd = toMoney(goods + igtf);
    paymentSplit.value.cardPos = 0;
    paymentSplit.value.biopago = 0;
    paymentSplit.value.pagoMovil = 0;
    paymentSplit.value.cashBs = 0;
    paymentSplit.value.cashUsd = cashUsd;
    handleCheckout();
    return;
  }

  if (e.ctrlKey && e.key === "Enter") {
    e.preventDefault();
    if (
      props.cartItems.length > 0 &&
      isFullyPaid.value &&
      !isSubmitting.value &&
      !isProcessingCheckout.value
    ) {
      handleCheckout();
    }
    return;
  }

  if (e.key === "Delete") {
    if (e.altKey) {
      e.preventDefault();
      if (props.cartItems.length > 0) {
        cartTableRef.value?.clearRows();
      }
    } else if (!isInput && props.cartItems.length > 0) {
      e.preventDefault();
      const index = Math.min(
        Math.max(selectedCartIndex.value, 0),
        props.cartItems.length - 1,
      );
      cartTableRef.value?.removeRow(index);
      selectedCartIndex.value = Math.max(0, Math.min(index, props.cartItems.length - 1));
    }
    return;
  }

  if (!isInput && (e.key === "+" || e.key === "-") && props.cartItems.length > 0) {
    e.preventDefault();
    const index = Math.min(
      Math.max(selectedCartIndex.value, 0),
      props.cartItems.length - 1,
    );
    cartTableRef.value?.adjustQty(index, e.key === "+" ? 1 : -1);
    return;
  }
};

  return {
    scanBuffer,
    resetScanBuffer,
    hasBlockingPosModal,
    handleScannerKeydown,
    handleGlobalKeydown,
  };
}
