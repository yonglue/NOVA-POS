import { computed, nextTick, ref, watch } from "vue";
import {
  balanceUsd as calcBalance,
  cashUsdToSettle,
  paidTotalUsd as calcPaidTotal,
  settledIgtfUsd,
} from "../utils/pos/calc.js";
import { toMoney } from "../utils/money.js";

export function usePosPayment({
  bcvRate,
  cartItems,
  fiscalCheckout,
  systemConfig,
  igtfEnabled,
  goodsTotalUsd,
  paymentSplit,
  primaryCurrency,
  checkoutModalVisible,
  paymentPanelRef,
  cardPosInputRef,
  biopagoInputRef,
  pagoMovilInputRef,
  cashBsInputRef,
  cashUsdInputRef,
  referenceInputRef,
  closeCheckoutPanel,
  isSubmitting,
  handleCheckout,
}) {
  const igtfAmountUsd = ref(0);
  const igtfRate = computed(() => {
    // 支付方式级配置：CASH_USD.igtf_enabled=false 时不再自动计征 IGTF。
    if (igtfEnabled && igtfEnabled.value === false) return 0;
    const rate = Number(systemConfig.value?.igtf_rate);
    // 审计批次5 W10：设置拉取失败时不得猜 0.03 ——
    // 与服务端配置不一致会让税控正单被 400 拒收且毫无提示。
    return Number.isFinite(rate) && rate >= 0 && rate <= 0.2 ? rate : null;
  });
  const maxIgtfUsd = computed(() => {
    // 全部货款都以现金 USD 支付时的 IGTF 上限，供收款面板空格补全使用。
    if (!fiscalCheckout.value || igtfRate.value == null) return 0;
    return toMoney(goodsTotalUsd.value * Number(igtfRate.value));
  });

  const autoIgtfUsd = computed(() => {
    // IGTF 只在税控财政发票（Facturación）计征；内部销售/送货单为 0。
    if (!fiscalCheckout.value) return 0;
    if (igtfRate.value == null) return 0;
    // 必须与服务端同一个“扣找零后净现金 USD”的不动点：混合渠道+找零时
    // 用现金毛额算 IGTF 会让提交的 igtf_amount 与服务端期望不等（400）。
    return settledIgtfUsd(
      goodsTotalUsd.value,
      paymentSplit.value,
      bcvRate.value,
      igtfRate.value,
    );
  });
  watch(
    [goodsTotalUsd, () => paymentSplit.value?.cashUsd, igtfRate, () => fiscalCheckout.value],
    () => {
      igtfAmountUsd.value = autoIgtfUsd.value;
    },
    { immediate: true },
  );
  const totalUsd = computed(() => {
    const totalCents =
      Math.round(goodsTotalUsd.value * 100) +
      Math.round(igtfAmountUsd.value * 100);
    return totalCents / 100;
  });
  const totalPaidUsd = computed(() =>
    calcPaidTotal(paymentSplit.value, bcvRate.value),
  );
  const rateReady = computed(
    () => Number(bcvRate.value) > 0 && bcvRate.valueMeta?.stale !== true,
  );
  const balanceRemaining = computed(() =>
    calcBalance(totalUsd.value, totalPaidUsd.value),
  );
  const amountOwedUsd = computed(
    () =>
      Math.max(
        0,
        Math.round(totalUsd.value * 100) - Math.round(totalPaidUsd.value * 100),
      ) / 100,
  );
  const hasInvalidPaymentAmounts = computed(() =>
    Object.values(paymentSplit.value).some((amount) => {
      const value = Number(amount);
      return !Number.isFinite(value) || value < 0;
    }),
  );
  const isFullyPaid = computed(
    () => totalUsd.value > 0 && amountOwedUsd.value === 0,
  );

  const focusPaymentChannel = (channel) => {
    // F1~F4 在支付面板未打开时先打开面板，再聚焦对应渠道
    if (!checkoutModalVisible.value) {
      checkoutModalVisible.value = true;
      nextTick(() => focusPaymentChannel(channel));
      return;
    }
    if (!paymentPanelRef.value) return;
    const refMap = {
      cardPos: 'cardPosInputRef',
      biopago: 'biopagoInputRef',
      pagoMovil: 'pagoMovilInputRef',
      cashBs: 'cashBsInputRef',
      cashUsd: 'cashUsdInputRef',
      reference: 'referenceInputRef',
    };
    const target = paymentPanelRef.value[refMap[channel]];
    if (target) {
      if (typeof target.focus === 'function') {
        target.focus();
      } else if (target.$el && typeof target.$el.focus === 'function') {
        target.$el.focus();
      }
    }
  };

  const onlyCardSplitHasValue = computed(
    () =>
      Math.round((Number(paymentSplit.value.cardPos) || 0) * 100) !== 0 &&
      ["biopago", "pagoMovil", "cashBs", "cashUsd"].every(
        (key) => Math.round((Number(paymentSplit.value[key]) || 0) * 100) === 0,
      ),
  );

  // 打开收款面板时刷卡框会预填“含 IGTF 的应收总额”，这只是占位。
  // 空格补其他渠道时必须忽略它，否则会把占位当成已收款，补出 0。
  const cardPosIsDefaultPlaceholder = computed(() => {
    const rate = Number(bcvRate.value) || 0;
    const total = Number(totalUsd.value) || 0;
    return (
      rate > 0 &&
      total > 0 &&
      onlyCardSplitHasValue.value &&
      Math.abs((Number(paymentSplit.value.cardPos) || 0) - total * rate) <= 0.02
    );
  });

  const handlePaymentKeydown = (e, channelKey) => {
    const orderSequence = [
      "cardPos",
      "biopago",
      "pagoMovil",
      "cashBs",
      "cashUsd",
      "reference",
    ];
    const currentIndex = orderSequence.indexOf(channelKey);

    if (e.ctrlKey && e.key === "Enter") {
      e.preventDefault();
      e.stopPropagation();
      if (cartItems.value.length > 0 && !isSubmitting.value) {
        handleCheckout();
      }
      return;
    }

    if (e.key === "ArrowUp") {
      e.preventDefault();
      if (currentIndex > 0) {
        const prevKey = orderSequence[currentIndex - 1];
        focusPaymentChannel(prevKey);
      }
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (currentIndex !== -1 && currentIndex < orderSequence.length - 1) {
        const nextKey = orderSequence[currentIndex + 1];
        focusPaymentChannel(nextKey);
      }
      return;
    }

    if (channelKey === "reference") return;

    if (e.key === " " || e.key === "=") {
      e.preventDefault();
      const rate = Number(bcvRate.value) || 0;
      if (rate <= 0) return;
      // 空格补其他渠道时先丢掉“默认刷卡占位”，否则会同时记两笔。
      if (channelKey !== "cardPos" && cardPosIsDefaultPlaceholder.value) {
        paymentSplit.value.cardPos = 0;
      }
      let otherPaidInUsd = 0;
      for (const k in paymentSplit.value) {
        if (k !== channelKey) {
          const val = Number(paymentSplit.value[k]) || 0;
          if (k === "cashUsd" || k === "zelle" || k === "usdt") {
            otherPaidInUsd += val;
          } else {
            otherPaidInUsd += val / rate;
          }
        }
      }

      if (channelKey === "cashUsd") {
        // 空格补全必须把现金 USD 的 IGTF 一起补进来；否则第一下只补货款，
        // total 因 IGTF 上涨后仍差 3%，收银员会以为补全失效。
        const cashAmount =
          fiscalCheckout.value && igtfRate.value != null
            ? cashUsdToSettle(goodsTotalUsd.value, otherPaidInUsd, igtfRate.value)
            : Math.max(0, goodsTotalUsd.value - otherPaidInUsd);
        paymentSplit.value.cashUsd = toMoney(cashAmount);
      } else {
        // 非现金渠道不产生 IGTF，补的是含已计 IGTF 的剩余总额。
        const neededUsd = Math.max(0, totalUsd.value - otherPaidInUsd);
        paymentSplit.value[channelKey] = toMoney(neededUsd * rate);
      }
      return;
    }

    if (e.key === "Enter") {
      e.preventDefault();
      if (isFullyPaid.value && !isSubmitting.value) {
        handleCheckout();
        return;
      }
      if (currentIndex !== -1 && currentIndex < orderSequence.length - 1) {
        const nextKey = orderSequence[currentIndex + 1];
        focusPaymentChannel(nextKey);
      }
    }
  };

  const handlePaymentPanelKeydown = (e) => {
    if (e.key !== "Enter") return;
    const channel = e.target?.dataset?.channel;
    if (channel) {
      handlePaymentKeydown(e, channel);
      return;
    }
    // 回单号输入框直接 Enter = 快速结账
    if (
      e.target?.tagName === "INPUT" &&
      isFullyPaid.value &&
      !isSubmitting.value
    ) {
      e.preventDefault();
      handleCheckout();
    }
  };


  const blankPaymentSplit = () => ({
    cardPos: 0,
    biopago: 0,
    pagoMovil: 0,
    cashBs: 0,
    cashUsd: 0,
  });

  const allPaymentSplitsZero = computed(() =>
    ["cardPos", "biopago", "pagoMovil", "cashBs", "cashUsd"].every(
      (key) => Math.round((Number(paymentSplit.value[key]) || 0) * 100) === 0,
    ),
  );

  /** 默认刷卡金额 = 含 IGTF 的应收总额（不是商品小计） */
  const applyDefaultCardSplit = () => {
    const rate = Number(bcvRate.value) || 0;
    const total = Number(totalUsd.value) || 0;
    if (rate > 0 && total > 0) {
      paymentSplit.value = {
        ...blankPaymentSplit(),
        cardPos: toMoney(total * rate),
      };
    } else {
      paymentSplit.value = blankPaymentSplit();
    }
  };

  watch(
    totalUsd,
    (newVal, oldVal) => {
      const rate = Number(bcvRate.value) || 0;
      const oldTotal = Number(oldVal) || 0;
      const newTotal = Number(newVal) || 0;
      if (checkoutModalVisible.value) {
        // 面板已打开：只有“刷卡金额仍等于旧应收”的初始状态才跟随 IGTF/折扣更新；
        // 收银员一旦手工改过刷卡金额或拆了渠道，就不覆盖。
        const cardPos = Number(paymentSplit.value.cardPos) || 0;
        const untouchedDefault =
          onlyCardSplitHasValue.value &&
          Math.abs(cardPos - oldTotal * rate) <= 0.02;
        if (untouchedDefault && rate > 0 && newTotal > 0) {
          paymentSplit.value.cardPos = toMoney(newTotal * rate);
        }
        return;
      }
      applyDefaultCardSplit();
    },
    { immediate: true },
  );

  // 汇率在后台自动更新时，未动过的“默认刷卡”也跟着换，避免用旧价开单。
  watch(
    () => bcvRate.value,
    (newRate, oldRate) => {
      if (checkoutModalVisible.value) return;
      const rate = Number(newRate) || 0;
      const previousRate = Number(oldRate) || 0;
      const total = Number(totalUsd.value) || 0;
      const cardPos = Number(paymentSplit.value.cardPos) || 0;
      if (
        onlyCardSplitHasValue.value &&
        total > 0 &&
        rate > 0 &&
        previousRate > 0 &&
        Math.abs(cardPos - total * previousRate) <= 0.02
      ) {
        paymentSplit.value.cardPos = toMoney(total * rate);
      }
    },
  );

  return {
    igtfAmountUsd,
    igtfRate,
    maxIgtfUsd,
    autoIgtfUsd,
    totalUsd,
    totalPaidUsd,
    rateReady,
    balanceRemaining,
    amountOwedUsd,
    hasInvalidPaymentAmounts,
    isFullyPaid,
    handlePaymentPanelKeydown,
    handlePaymentKeydown,
    focusPaymentChannel,
    blankPaymentSplit,
    allPaymentSplitsZero,
    onlyCardSplitHasValue,
    cardPosIsDefaultPlaceholder,
    applyDefaultCardSplit,
  };
}
