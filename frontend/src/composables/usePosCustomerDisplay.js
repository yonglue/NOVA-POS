import { ref, watch } from "vue";
import { lineAmountCents } from "../utils/pos/calc";
import { localize } from "./useI18n";

/**
 * POS 客显（第二块屏）广播：购物车防抖推送、副屏 hello 应答、开窗与结账道谢。
 */
export function usePosCustomerDisplay({
  props,
  getBcvRate,
  isMayor,
  totalUsd,
  effectiveDiscountPercent,
  selectedClientDetails,
  localQuoteClientName,
  showToast,
}) {
  const currentBsRate = () =>
    Number((typeof getBcvRate === "function" ? getBcvRate() : null) ?? props.bcvRate ?? 0);
// ─────────────── 客显（第二块屏）───────────────
// 广播通道跟副屏窗口共享同一浏览器进程；副屏只是同一个 URL 加 ?display=1。
const DISPLAY_CHANNEL = "nova-pos-display";
const displayChannel =
  typeof BroadcastChannel !== "undefined" ? new BroadcastChannel(DISPLAY_CHANNEL) : null;
let displayTimer = null;
// 道谢期间（3.2s）不接受购物车推送，否则清空购物车会立刻把「谢谢」盖掉。
let displayThanksUntil = 0;
// Mayor 的购物车在子组件里，客显内容由它实时上报，父级只负责广播和开窗。
const wholesaleDisplayPayload = ref(null);

function displayPayload() {
  if (isMayor.value && wholesaleDisplayPayload.value) return wholesaleDisplayPayload.value;
  const items = (props.cartItems || []).map((item) => ({
    name: item.name || "",
    quantity: Number(item.quantity || 0),
    lineTotalUsd: lineAmountCents(item, effectiveDiscountPercent.value) / 100,
  }));
  return {
    mode: "cart",
    items,
    totalUsd: totalUsd.value,
    totalBs: Math.round(totalUsd.value * currentBsRate() * 100) / 100,
    bcvRate: currentBsRate(),
    // 散客不占副屏一行：只有真的挑了客户才显示名字
    customerName: (() => {
      const name = selectedClientDetails.value?.name || localQuoteClientName.value || "";
      return ["Cliente general", "Cliente General", "Consumidor final"].includes(name) ? "" : name;
    })(),
  };
}

// 切回 Detal 后不能继续广播 Mayor 的购物车。
// 用 props.mode 而不是 isMayor：这个 watch 在 setup 前段注册，isMayor 此时还没初始化。
watch(
  () => props.mode,
  (mode) => {
    if (mode !== "mayor") {
      wholesaleDisplayPayload.value = null;
      publishCartToDisplay();
    }
  },
);

function pushDisplay(payload) {
  if (!displayChannel) return;
  try {
    displayChannel.postMessage(payload);
  } catch (e) {
    // 副屏关掉了不影响收银
  }
}

/** 购物车变动 → 250ms 防抖后推一次，避免连扫时每件都刷屏 */
function publishCartToDisplay() {
  if (!displayChannel) return;
  if (Date.now() < displayThanksUntil) return;
  if (displayTimer) window.clearTimeout(displayTimer);
  displayTimer = window.setTimeout(() => pushDisplay(displayPayload()), 250);
}

watch(
  () => [
    (props.cartItems || []).length,
    (props.cartItems || []).map((item) => `${item.name}:${item.quantity}:${item.price}`).join("|"),
    totalUsd.value,
    currentBsRate(),
    selectedClientDetails.value?.name || "",
    wholesaleDisplayPayload.value,
  ],
  publishCartToDisplay,
);

// 副屏刚打开会喊一声 hello：主屏把当前这一单直接回过去，不用等下一件商品
if (displayChannel) {
  displayChannel.onmessage = (event) => {
    if (event.data?.type === "display:hello") {
      pushDisplay(Date.now() < displayThanksUntil ? { mode: "thanks" } : displayPayload());
    }
  };
}

function openCustomerDisplay() {
  pushDisplay(displayPayload());

  // 桌面壳（pywebview）：window.open 会被 WebView2 拦，交给桌面桥开第二块屏。
  const bridge = window.pywebview?.api;
  if (bridge?.open_customer_display) {
    Promise.resolve(bridge.open_customer_display()).then((ok) => {
      if (!ok) {
        showToast(localize("No se pudo abrir la pantalla del cliente"), "error");
      }
    });
    return;
  }

  // 浏览器 / Edge 快捷方式：开一个同级窗口，收银员拖到扩展屏。
  const win = window.open(
    `${window.location.origin}${window.location.pathname}?display=1`,
    "nova-customer-display",
    "popup=yes,width=1024,height=768",
  );
  if (!win) {
    showToast(localize("Permite las ventanas emergentes para abrir la pantalla del cliente"), "error");
    return;
  }
  win.focus();
}

/** 结账成功后整屏道谢，3 秒后回到欢迎页 */
function celebrateOnDisplay({ changeUsd = 0, changeBs = 0 } = {}) {
  if (!displayChannel) return;
  displayThanksUntil = Date.now() + 3200;
  pushDisplay({
    mode: "thanks",
    totalUsd: totalUsd.value,
    totalBs: Math.round(totalUsd.value * currentBsRate() * 100) / 100,
    bcvRate: currentBsRate(),
    changeUsd,
    changeBs,
  });
  window.setTimeout(() => {
    displayThanksUntil = 0;
    pushDisplay(displayPayload());
  }, 3200);
}


  return {
    wholesaleDisplayPayload,
    publishCartToDisplay,
    openCustomerDisplay,
    celebrateOnDisplay,
  };
}
