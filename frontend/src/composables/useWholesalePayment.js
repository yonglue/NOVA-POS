import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { apiFetch } from "../utils/api";
import {
  balanceUsd,
  paidTotalBs,
  paidTotalUsd,
} from "../utils/pos/calc";
import { formatMoney, toMoney } from "../utils/money";

/** 批发收银台当场收款面板：收款拆分、汇率、币种、键盘快捷键与金额自适应。 */
export function useWholesalePayment({
  getBcvRate,
  resolveLiveRate,
  totalUsd,
  getSubmitting,
  onConfirmPayment,
}) {
  const payVisible = ref(false);
  const payAmountRef = ref(null);
  const payAmountStyle = ref({});
  let payAmountFrame = 0;

  // 与 Detal 收款面板同一口径：金额位数超长时逐级缩小，不能穿出左栏。
  const fitPayAmount = () => {
    if (payAmountFrame) cancelAnimationFrame(payAmountFrame);
    payAmountFrame = requestAnimationFrame(() => {
      const el = payAmountRef.value;
      if (!el) return;
      el.style.fontSize = "";
      const baseSize = Number.parseFloat(window.getComputedStyle(el).fontSize) || 60;
      let size = baseSize;
      const available = el.clientWidth;
      if (available > 0) {
        while (size > 18 && el.scrollWidth > available + 1) {
          size -= 2;
          el.style.fontSize = `${size}px`;
        }
      }
      payAmountStyle.value = { fontSize: `${size}px` };
    });
  };

  const paySplit = ref({ cashUsd: 0, cashBs: 0, pagoMovil: 0, biopago: 0, cardPos: 0 });
  // 审计批次5 W7：收款用可刷新汇率；提交前重新拉取权威值，
  // 避免页面打开期间 BCV 变价导致欠款/找零与收银员所见不一致。
  const livePayRate = ref(Number(getBcvRate()) || 0);
  watch(
    () => getBcvRate(),
    (v) => {
      livePayRate.value = Number(v) || 0;
    },
  );
  const payRate = computed(() => livePayRate.value);
  const payTotal = computed(() => Math.round(Number(totalUsd.value || 0) * 100) / 100);
  const payTotalBs = computed(() => Math.round(payTotal.value * payRate.value * 100) / 100);
  // 与 Detal 共用同一份实收/余额口径（utils/pos/calc），不再各算一套。
  const paidUsd = computed(() => paidTotalUsd(paySplit.value, payRate.value));
  // Bs 原币实收不经过 USD 分舍入反乘，避免 100 Bs 显示成 103,35 Bs。
  const paidBs = computed(() => paidTotalBs(paySplit.value, payRate.value));
  const creditUsd = computed(() => Math.max(0, balanceUsd(payTotal.value, paidUsd.value)));
  const payChangeUsd = computed(() => Math.max(0, balanceUsd(paidUsd.value, payTotal.value)));
  const creditBs = computed(() =>
    creditUsd.value > 0 ? Math.max(0, toMoney(payTotalBs.value - paidBs.value)) : 0,
  );
  const payChangeBs = computed(() =>
    payChangeUsd.value > 0 ? Math.max(0, toMoney(paidBs.value - payTotalBs.value)) : 0,
  );
  const cashCoverUsd = computed(() => {
    const rate = payRate.value;
    const cashBs = Number(paySplit.value.cashBs) || 0;
    return Math.round(
      ((Number(paySplit.value.cashUsd) || 0) + (rate > 0 ? cashBs / rate : 0)) * 100,
    ) / 100;
  });
  const payValid = computed(() => payChangeUsd.value <= cashCoverUsd.value + 0.009);
  // 空格是单渠道开关：有金额先清空，再按一次补足剩余应收（与 Detal 同口径）。
  const fillPayRemaining = (channel) => {
    const current = Number(paySplit.value[channel]) || 0;
    if (current > 0.009) {
      paySplit.value[channel] = 0;
      return;
    }
    if (channel !== "cashUsd" && !(payRate.value > 0)) return;
    const remainingUsd = Math.max(0, Number(creditUsd.value) || 0);
    const value = channel === "cashUsd" ? remainingUsd : remainingUsd * payRate.value;
    paySplit.value[channel] = toMoney(value);
  };

  // 币种切换与参考号：与 Detal 的 PosPaymentPanel 口径一致（只改展示币种，不改记账口径）。
  const payCurrency = ref("BS");
  watch([payTotal, payRate, payCurrency, payVisible], () => nextTick(fitPayAmount));
  onMounted(() => {
    if (payVisible.value) nextTick(fitPayAmount);
  });
  onBeforeUnmount(() => {
    if (payAmountFrame) cancelAnimationFrame(payAmountFrame);
  });

  const payReference = ref("");
  const cardPosRef = ref(null);
  const biopagoRef = ref(null);
  const pagoMovilRef = ref(null);
  const cashBsRef = ref(null);
  const cashUsdRef = ref(null);
  const referenceRef = ref(null);
  const setPayCurrency = (currency) => {
    if (currency !== "USD" && currency !== "BS") return;
    payCurrency.value = currency;
  };
  const togglePayCurrency = () => setPayCurrency(payCurrency.value === "USD" ? "BS" : "USD");
  const focusPayChannel = (channel) => {
    const map = {
      cardPos: cardPosRef,
      biopago: biopagoRef,
      pagoMovil: pagoMovilRef,
      cashBs: cashBsRef,
      cashUsd: cashUsdRef,
    };
    nextTick(() => map[channel]?.value?.focus());
  };
  // 与 Detal 的 money() 一致：Bs 用 "Bs 1.234,56"，USD 用 "$ 1,234.56"。
  const payMoney = (usd, bsValue = null) =>
    payCurrency.value === "USD"
      ? formatMoney(usd)
      : `Bs ${formatMoney(bsValue ?? Number(usd || 0) * payRate.value, { withSymbol: false })}`;
  // 超大字号只放数字，币种由右上角标签标注（Detal 同款）。
  const payAmountText = (usd) =>
    payCurrency.value === "USD"
      ? formatMoney(usd, { withSymbol: false })
      : formatMoney(Number(usd || 0) * payRate.value, { withSymbol: false });
  const payProgress = computed(() => {
    if (!(payTotal.value > 0)) return 0;
    return Math.min(100, Math.round((Math.min(paidUsd.value, payTotal.value) / payTotal.value) * 100));
  });
  const handlePayEnter = () => {
    if (getSubmitting().value || !payValid.value) return;
    onConfirmPayment?.();
  };
  const handlePayKeydown = (event) => {
    // Shift+F2 = Biopago，和 Detal/Facturación 面板保持同一快捷键。
    if (event.key === "F2" && event.shiftKey) {
      event.preventDefault();
      focusPayChannel("biopago");
      return;
    }
    const keyMap = { F1: "cardPos", F2: "pagoMovil", F3: "cashBs", F4: "cashUsd" };
    if (keyMap[event.key]) {
      event.preventDefault();
      focusPayChannel(keyMap[event.key]);
      return;
    }
    if (event.key === "F5") {
      event.preventDefault();
      togglePayCurrency();
      return;
    }
    if (event.key === "F8") {
      event.preventDefault();
      nextTick(() => referenceRef.value?.focus());
    }
  };
  const payError = ref("");
  const focusFirstPayInput = () => {
    const order = ["cardPos", "biopago", "pagoMovil", "cashBs", "cashUsd"];
    focusPayChannel(order.find((channel) => Number(paySplit.value[channel]) > 0) || "cashBs");
  };
  watch(
    [paySplit, payReference],
    () => {
      if (payError.value) payError.value = "";
    },
    { deep: true },
  );
  const openPayment = () => {
    payError.value = "";
    payVisible.value = true;
    nextTick(() => focusPayChannel("cashBs"));
  };
  const resetPayment = () => {
    paySplit.value = { cashUsd: 0, cashBs: 0, pagoMovil: 0, biopago: 0, cardPos: 0 };
    payReference.value = "";
    payError.value = "";
  };

  const refreshBcvRate = async () => {
    try {
      const res = await apiFetch("/api/settings/bcv-rate");
      if (res.ok) {
        const data = await res.json();
        const globalRate = Number(data.rate) || 0;
        const rate =
          typeof resolveLiveRate === "function"
            ? Number(resolveLiveRate(globalRate)) || 0
            : globalRate;
        if (rate > 0 && !data.stale) {
          if (Math.abs(rate - payRate.value) > 0.0001) {
            livePayRate.value = rate;
            return false;
          }
        }
      }
    } catch (_) {
      /* 拉不到保持原值，提交由后端最终校验 */
    }
    return true;
  };

  return {
    payVisible,
    payAmountRef,
    payAmountStyle,
    paySplit,
    payRate,
    payTotal,
    payTotalBs,
    paidUsd,
    paidBs,
    creditUsd,
    payChangeUsd,
    creditBs,
    payChangeBs,
    cashCoverUsd,
    payValid,
    fillPayRemaining,
    payCurrency,
    payReference,
    cardPosRef,
    biopagoRef,
    pagoMovilRef,
    cashBsRef,
    cashUsdRef,
    referenceRef,
    setPayCurrency,
    togglePayCurrency,
    focusPayChannel,
    payMoney,
    payAmountText,
    payProgress,
    handlePayEnter,
    handlePayKeydown,
    payError,
    focusFirstPayInput,
    openPayment,
    resetPayment,
    livePayRate,
    refreshBcvRate,
  };
}
