<!-- src/components/pos/PosPaymentPanel.vue -->
<script setup>
import { computed, ref, onMounted, onBeforeUnmount, nextTick, watch } from "vue";
import {
  Banknote,
  CreditCard,
  Fingerprint,
  Smartphone,
  Wallet,
  X,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import PosMoneyInput from "./PosMoneyInput.vue";
import { formatBsAmount, formatMoney, formatNumber, formatPlainNumber, toMoney } from "../../utils/money";
import { cashUsdToSettle, paidTotalBs } from "../../utils/pos/calc";
import { validatePagoMovilReference } from "../../utils/pagoMovil";
import {
  customSplitKey,
  selectedCustomReferenceChannel,
} from "../../utils/paymentChannels";

const props = defineProps({
  cartItems: { type: Array, required: true },
  bcvRate: { type: Number, default: 0 },
  rateReady: { type: Boolean, default: true },
  paymentSplit: { type: Object, required: true },
  primaryCurrency: { type: String, default: "BS" },
  totalBaseUsd: { type: Number, required: true },
  totalTaxUsd: { type: Number, required: true },
  igtfAmountUsd: { type: Number, default: 0 },
  maxIgtfUsd: { type: Number, default: 0 },
  totalUsd: { type: Number, required: true },
  totalPaidUsd: { type: Number, required: true },
  balanceRemaining: { type: Number, required: true },
  discountPercent: { type: Number, default: 0 },
  clientDiscountPercent: { type: Number, default: 0 },
  discountAmountUsd: { type: Number, default: 0 },
  canEditDiscount: { type: Boolean, default: false },
  isSubmitting: { type: Boolean, default: false },
  isProcessingCheckout: { type: Boolean, default: false },
  t: { type: Object, required: true },
  paymentReference: { type: String, default: "" },
  checkoutLabel: { type: String, default: "" },
  fiscalCheckout: { type: Boolean, default: false },
  clientRif: { type: String, default: "" },
  checkoutError: { type: String, default: "" },
  customChannels: { type: Array, default: () => [] },
});
const emit = defineEmits([
  "update:primaryCurrency",
  "checkout",
  "update:reference",
  "update:discountPercent",
  "reset-discount",
  "focus-channel",
  "close",
  "update:paymentSplit",
]);

const totalCents = computed(() => Math.round((Number(props.totalUsd) || 0) * 100));
const paidCents = computed(() =>
  Math.round((Number(props.totalPaidUsd) || 0) * 100),
);
const owedUsd = computed(() => Math.max(0, totalCents.value - paidCents.value) / 100);
const changeUsd = computed(() => Math.max(0, paidCents.value - totalCents.value) / 100);
const cashCoverUsd = computed(() => {
  const rate = Number(props.bcvRate) || 0;
  const cashUsd = Number(props.paymentSplit.cashUsd) || 0;
  const cashBsUsd = rate > 0 ? (Number(props.paymentSplit.cashBs) || 0) / rate : 0;
  return cashUsd + cashBsUsd;
});
const overpayCovered = computed(() => changeUsd.value <= cashCoverUsd.value + 0.009);
const isFullyPaid = computed(() => totalCents.value > 0 && owedUsd.value <= 0.009);
// Bs 侧直接按原币展示，不能先折 USD 四舍五入到分再乘回汇率，
// 否则输入 100 Bs 会显示成 103,35 Bs，现金找零也会多出几玻利瓦尔。
const totalBs = computed(
  () => toMoney(Number(props.totalUsd || 0) * (Number(props.bcvRate) || 0)),
);
const paidBs = computed(() => paidTotalBs(props.paymentSplit, props.bcvRate));
const owedBs = computed(() =>
  isFullyPaid.value ? 0 : Math.max(0, toMoney(totalBs.value - paidBs.value)),
);
const changeBs = computed(() =>
  changeUsd.value > 0 ? Math.max(0, toMoney(paidBs.value - totalBs.value)) : 0,
);
const effectiveRateReady = computed(
  () => props.rateReady && Number(props.bcvRate) > 0,
);
const discountIsOverride = computed(
  () => Math.abs(Number(props.discountPercent) - Number(props.clientDiscountPercent)) > 0.001,
);
const paymentProgress = computed(() => {
  if (!totalCents.value) return 0;
  return Math.min(100, Math.round((paidCents.value / totalCents.value) * 100));
});
const pagoMovilActive = computed(
  () => Math.round((Number(props.paymentSplit?.pagoMovil) || 0) * 100) > 0,
);
const pagoMovilReferenceError = computed(() => {
  if (!pagoMovilActive.value) return "";
  const check = validatePagoMovilReference(props.paymentReference);
  return check.valid ? "" : check.code;
});
const activeCustomChannels = computed(() =>
  (props.customChannels || []).filter((channel) => channel?.is_active !== false),
);
const customReferenceMissing = computed(
  () =>
    Boolean(
      selectedCustomReferenceChannel(activeCustomChannels.value, props.paymentSplit),
    ) && !String(props.paymentReference || "").trim(),
);
const canCheckout = computed(
  () =>
    props.cartItems.length > 0 &&
    totalCents.value > 0 &&
    isFullyPaid.value &&
    overpayCovered.value &&
    effectiveRateReady.value &&
    !pagoMovilReferenceError.value &&
    !customReferenceMissing.value &&
    !props.isSubmitting &&
    !props.isProcessingCheckout,
);

// 金额位数会随币种/汇率变化，超长时逐级缩小字号，避免穿出左栏。
const totalAmountText = computed(() =>
  formatMoney(
    props.primaryCurrency === "USD" ? props.totalUsd : props.totalUsd * (Number(props.bcvRate) || 0),
    { withSymbol: false },
  ),
);
const totalAmountRef = ref(null);
const totalAmountStyle = ref({});
let totalAmountFrame = 0;
let totalAmountObserver = null;

const fitTotalAmount = () => {
  if (totalAmountFrame) cancelAnimationFrame(totalAmountFrame);
  totalAmountFrame = requestAnimationFrame(() => {
    const el = totalAmountRef.value;
    if (!el) return;
    el.style.fontSize = "";
    const baseSize = Number.parseFloat(window.getComputedStyle(el).fontSize) || 48;
    let size = baseSize;
    const available = el.clientWidth;
    if (available > 0) {
      while (size > 18 && el.scrollWidth > available + 1) {
        size -= 2;
        el.style.fontSize = `${size}px`;
      }
    }
    totalAmountStyle.value = { fontSize: `${size}px` };
  });
};

watch([totalAmountText, () => props.totalUsd, () => props.bcvRate], () =>
  nextTick(fitTotalAmount),
);

const cardPosInputRef = ref(null);
const biopagoInputRef = ref(null);
const pagoMovilInputRef = ref(null);
const cashBsInputRef = ref(null);
const cashUsdInputRef = ref(null);
const referenceInputRef = ref(null);
const discountInputRef = ref(null);
const cardEdited = ref(false);

onMounted(() => {
  nextTick(() => {
    // 默认已把全款填在 Punto de venta，光标应与已填金额对齐并全选，
    // 直接输入即可替换；按 F3 或点击其他渠道即可切到现金 Bs。
    if (Number(props.paymentSplit.cardPos) > 0) {
      cardPosInputRef.value?.focus?.({ select: true });
    } else {
      (props.primaryCurrency === "BS" ? cashBsInputRef : cashUsdInputRef).value?.focus();
    }
    fitTotalAmount();
    if (totalAmountRef.value && typeof ResizeObserver !== "undefined") {
      totalAmountObserver = new ResizeObserver(() => fitTotalAmount());
      totalAmountObserver.observe(totalAmountRef.value);
    }
  });
});

onBeforeUnmount(() => {
  if (totalAmountFrame) cancelAnimationFrame(totalAmountFrame);
  totalAmountObserver?.disconnect();
  totalAmountObserver = null;
});


const focusChannel = (channel) => {
  const map = {
    cardPos: cardPosInputRef.value,
    biopago: biopagoInputRef.value,
    pagoMovil: pagoMovilInputRef.value,
    cashBs: cashBsInputRef.value,
    cashUsd: cashUsdInputRef.value,
  };
  map[channel]?.focus();
};

const setCurrency = (currency) => {
  if (props.primaryCurrency === currency) return;
  emit("update:primaryCurrency", currency);
};

// F5：在 USD / Bs 两种显示币种之间来回拨
const toggleCurrency = () => {
  setCurrency(props.primaryCurrency === "USD" ? "BS" : "USD");
};

// F6：跳到本单折扣输入框
const focusDiscount = () => {
  const el = discountInputRef.value;
  if (!el) return;
  el.focus();
  if (typeof el.select === "function") el.select();
};

defineExpose({
  cardPosInputRef,
  biopagoInputRef,
  pagoMovilInputRef,
  cashBsInputRef,
  cashUsdInputRef,
  referenceInputRef,
  discountInputRef,
  toggleCurrency,
  focusDiscount,
});

const handleCheckout = () => {
  if (canCheckout.value) emit("checkout");
};

const fillRemaining = (channel, isBs) => {
  // 空格是单渠道开关：有金额先清空，再按一次补足剩余应收。
  const current = Number(props.paymentSplit?.[channel]) || 0;
  let amount = current > 0.009 ? 0 : owedUsd.value;
  if (amount > 0 && channel === "cashUsd") {
    // 现金 USD 的应补金额 = 货款剩余 + 这笔现金产生的 IGTF。
    // 不能直接用 owedUsd：此时 cashUsd=0，owedUsd 还没含 IGTF。
    const rate = Number(props.bcvRate) || 0;
    let otherPaidUsd = 0;
    for (const key in props.paymentSplit) {
      if (key === channel) continue;
      if (key === "cardPos" && cardIsPlaceholder.value) continue;
      const value = Number(props.paymentSplit[key]) || 0;
      otherPaidUsd += key === "cashUsd" || key === "zelle" || key === "usdt"
        ? value
        : rate > 0
          ? value / rate
          : 0;
    }
    const goodsTotal = Math.max(0, Number(props.totalBaseUsd) + Number(props.totalTaxUsd));
    const goodsNeeded = Math.max(0, goodsTotal - otherPaidUsd);
    const igtfRate = goodsTotal > 0 ? Number(props.maxIgtfUsd) / goodsTotal : 0;
    amount = props.fiscalCheckout
      ? cashUsdToSettle(goodsTotal, otherPaidUsd, igtfRate)
      : goodsNeeded;
  }
  if (isBs && amount > 0) {
    if (!Number(props.bcvRate)) return;
    amount = amount * props.bcvRate;
  }
  const value = toMoney(Math.max(0, amount));
  if (channel === "cardPos") {
    updateCardAmount(value);
  } else {
    updatePaymentAmount(channel, value);
  }
};

const onlyDefaultCardSplit = computed(() => {
  const card = Number(props.paymentSplit.cardPos) || 0;
  return (
    card > 0 &&
    Object.entries(props.paymentSplit).every(
      ([key, amount]) =>
        key === "cardPos" || Math.round((Number(amount) || 0) * 100) === 0,
    )
  );
});

const updatePaymentAmount = (channel, value) => {
  // The card field starts prefilled with the whole total as a legacy default.
  // Any manual cash / Pago Móvil entry means the operator chose another channel,
  // so drop that placeholder instead of charging both.
  const next = { ...props.paymentSplit };
  if (cardIsPlaceholder.value && channel !== "cardPos") {
    next.cardPos = 0;
  }
  next[channel] = value;
  emit("update:paymentSplit", next);
};

const cardIsPlaceholder = computed(
  () => onlyDefaultCardSplit.value && !cardEdited.value,
);

const updateCardAmount = (value) => {
  cardEdited.value = true;
  emit("update:paymentSplit", { ...props.paymentSplit, cardPos: value });
};

const handlePaymentEnter = () => {
  if (canCheckout.value) handleCheckout();
};

const money = (usd, opts = {}, bsValue = null) =>
  props.primaryCurrency === "USD"
    ? formatMoney(usd, opts)
    : `Bs ${formatMoney(
        bsValue ?? Number(usd) * (Number(props.bcvRate) || 0),
        { withSymbol: false },
      )}`;

const totalBaseBs = computed(() => Number(props.totalBaseUsd || 0) * (Number(props.bcvRate) || 0));
const totalTaxBs = computed(() => Number(props.totalTaxUsd || 0) * (Number(props.bcvRate) || 0));
const igtfBs = computed(() => Number(props.igtfAmountUsd || 0) * (Number(props.bcvRate) || 0));
</script>

<template>
  <div class="flex max-h-[88vh] w-full flex-col overflow-hidden bg-surface">
    <!-- 顶部标题 + 币种切换 + 关闭 -->
    <div class="flex shrink-0 items-center justify-between gap-3 border-b border-line/70 px-6 py-4">
      <div class="flex min-w-0 items-center gap-2">
        <span class="text-[11px] font-black uppercase tracking-[0.16em] text-muted">
          {{ $tv("Facturar") }}
        </span>
        <span
          v-if="!effectiveRateReady"
          class="rounded-md bg-danger/10 px-1.5 py-0.5 text-[9px] font-black uppercase tracking-wider text-danger"
        >
          {{ $tv("Tasa BCV") }}
        </span>
      </div>
      <div class="flex shrink-0 items-center gap-2">
        <span class="pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F5</span>
        <div class="grid w-[168px] grid-cols-2 gap-0.5 rounded-lg border border-line bg-surface-raised p-0.5">
          <button
            type="button"
            class="flex h-10 items-center justify-center rounded-md px-1 text-[13px] font-black transition-colors"
            :class="primaryCurrency === 'USD' ? 'bg-accent text-white shadow-sm' : 'text-muted hover:text-primary'"
            :title="$tv('Ver montos en dólares') + ' (F5)'"
            @click="setCurrency('USD')"
          >
            $ USD
          </button>
          <button
            type="button"
            class="flex h-10 items-center justify-center rounded-md px-1 text-[13px] font-black transition-colors"
            :class="primaryCurrency === 'BS' ? 'bg-accent text-white shadow-sm' : 'text-muted hover:text-primary'"
            :title="$tv('Ver montos en bolívares') + ' (F5)'"
            @click="setCurrency('BS')"
          >
            Bs
          </button>
        </div>
        <button
          type="button"
          class="flex h-10 w-10 items-center justify-center rounded-lg border border-line text-muted transition-colors hover:border-danger/40 hover:bg-danger/5 hover:text-danger"
          :title="$tv('Cerrar')"
          @click="$emit('close')"
        >
          <X :size="17" />
        </button>
      </div>
    </div>

    <div class="grid min-h-0 flex-1 grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] max-[900px]:grid-cols-1">
      <!-- 左栏：总额、折扣、IGTF、进度、Falta/Vuelto -->
      <section class="flex min-h-0 flex-col overflow-y-auto border-r border-line/60 px-6 max-[900px]:border-r-0 max-[900px]:border-b" :class="fiscalCheckout ? 'gap-2.5 py-3' : 'gap-4 py-5'">
        <div
          v-if="!effectiveRateReady"
          class="rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[11px] font-bold leading-snug text-danger"
        >
          {{ $tv("La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar.") }}
        </div>

        <div
          v-if="Number(discountPercent) > 0 || canEditDiscount"
          class="flex items-center justify-between gap-3 rounded-lg border border-line bg-surface-raised px-4 py-2"
        >
          <span class="flex items-center text-xs font-black uppercase tracking-[0.12em] text-muted">
            {{ $tv("Descuento") }}<span class="ml-2 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F6</span>
          </span>
          <div class="flex shrink-0 items-center gap-1.5">
            <template v-if="canEditDiscount">
              <input
                ref="discountInputRef"
                data-testid="pos-discount-input"
                type="number"
                min="0"
                max="100"
                step="0.01"
                :value="formatPlainNumber(Number(discountPercent), 2)"
                class="h-9 w-[72px] rounded-md border border-line bg-surface px-2 text-right font-mono text-base font-bold text-primary outline-none focus:border-accent"
                :title="$tv('Descuento temporal para esta venta') + ' (F6)'"
                @change="$emit('update:discountPercent', $event.target.value)"
                @keydown.enter.prevent
              />
              <span class="text-sm font-bold text-muted">%</span>
              <button
                v-if="discountIsOverride"
                type="button"
                class="h-9 rounded-md border border-line px-2 text-[11px] font-bold text-muted hover:text-primary"
                :title="$tv('Restaurar 0%') + ' (F7)'"
                @click="$emit('reset-discount')"
              >
                {{ $tv("Restaurar") }}<span class="ml-1 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F7</span>
              </button>
            </template>
            <span v-else class="font-mono text-base font-black text-primary">
              {{ formatNumber(Number(discountPercent), 2) }}%
            </span>
          </div>
        </div>

        <div class="min-w-0">
          <div class="mb-1 flex items-end justify-between gap-2">
            <span class="text-xs font-black uppercase tracking-[0.16em] text-muted">
              {{ $tv("Total a cobrar") }}
            </span>
            <span class="text-[10px] font-black uppercase tracking-[0.18em] text-muted">
              {{ primaryCurrency === "USD" ? "USD" : "Bs" }}
            </span>
          </div>
          <div
            ref="totalAmountRef"
            :style="totalAmountStyle"
            class="flex max-w-full items-center overflow-hidden whitespace-nowrap text-6xl font-black leading-none tracking-tighter text-primary sm:text-7xl xl:text-8xl"
            :class="fiscalCheckout ? 'min-h-[72px]' : 'min-h-[92px]'"
          >
            {{ totalAmountText }}
          </div>
          <div class="mt-2 max-w-full truncate whitespace-nowrap font-mono text-xs font-bold text-muted">
            {{ primaryCurrency === "USD"
              ? `Bs ${formatMoney(totalUsd * (Number(bcvRate) || 0), { withSymbol: false })}`
              : `$ ${formatMoney(totalUsd, { withSymbol: false })}` }}
          </div>
        </div>

        <div
          v-if="fiscalCheckout"
          data-testid="pos-fiscal-summary"
          class="rounded-xl border border-success/25 bg-success/5 px-4 py-3 text-[13px] font-bold"
        >
          <div class="flex items-center justify-between gap-3">
            <span class="text-[13px] font-black uppercase tracking-wide text-muted">{{ $tv("RIF") }}</span>
            <span class="truncate font-mono text-[17px] font-black text-primary">{{ clientRif || $tv("Cliente general") }}</span>
          </div>
          <div class="mt-2 grid grid-cols-3 gap-x-3 border-t border-success/15 pt-2">
            <div class="min-w-0">
              <div class="truncate text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv("Base imponible") }}</div>
              <div class="truncate font-mono text-[17px] font-black text-primary">{{ formatBsAmount(totalBaseBs, { withSymbol: false }) }}</div>
            </div>
            <div class="min-w-0">
              <div class="truncate text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv("IVA") }}</div>
              <div class="truncate font-mono text-[17px] font-black text-primary">{{ formatBsAmount(totalTaxBs, { withSymbol: false }) }}</div>
            </div>
            <div class="min-w-0">
              <div class="truncate text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv("IGTF") }}</div>
              <div class="truncate font-mono text-[17px] font-black text-primary">{{ formatBsAmount(igtfBs, { withSymbol: false }) }}</div>
            </div>
          </div>
          <div class="mt-2 flex items-center justify-between gap-3 border-t border-success/15 pt-2">
            <span class="text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("IGTF (USD)") }}</span>
            <div class="flex items-baseline justify-end gap-1">
              <span class="text-[11px] font-bold text-muted">$</span>
              <span
                class="font-mono text-xl font-black text-primary"
                data-testid="pos-igtf-input"
              >{{ formatMoney(igtfAmountUsd, { withSymbol: false }) }}</span>
            </div>
          </div>
        </div>

        <div class="h-2 overflow-hidden rounded-full bg-surface-muted">
          <div
            class="h-full rounded-full transition-all duration-300"
            :class="isFullyPaid ? 'bg-success' : 'bg-accent'"
            :style="{ width: `${paymentProgress}%` }"
          ></div>
        </div>
        <div class="flex items-center justify-between gap-3 text-xs">
          <span class="font-bold uppercase tracking-wider text-muted">{{ $tv("Recibido") }}</span>
          <span class="whitespace-nowrap font-mono font-black" :class="isFullyPaid ? 'text-success' : 'text-primary'">
            {{ money(totalPaidUsd, {}, paidBs) }}
          </span>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div class="rounded-lg border border-line bg-surface-raised px-4 py-3">
            <div class="text-[10px] font-black uppercase tracking-[0.14em] text-muted">
              {{ $tv("Falta") }}
            </div>
            <div class="mt-1 font-mono text-xl font-black" :class="owedUsd > 0 ? 'text-danger' : 'text-success'">
              {{ money(owedUsd, {}, owedBs) }}
            </div>
          </div>
          <div class="rounded-lg border border-line bg-surface-raised px-4 py-3">
            <div class="text-[10px] font-black uppercase tracking-[0.14em] text-muted">
              {{ $tv("Vuelto") }}
            </div>
            <div class="mt-1 font-mono text-xl font-black" :class="changeUsd > 0 ? 'text-success' : 'text-muted'">
              {{ money(changeUsd, {}, changeBs) }}
            </div>
          </div>
        </div>
        <div
          v-if="changeUsd > 0 && !overpayCovered"
          class="rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[10px] font-bold leading-snug text-danger"
        >
          {{ $tv("El vuelto solo puede salir de efectivo (USD o Bs).") }}
        </div>
      </section>

      <!-- 右栏：付款渠道、参考号 -->
      <section class="flex min-h-0 flex-col overflow-y-auto px-6 py-4">
        <div class="mb-2 flex items-center justify-between px-1">
          <h3 class="text-xs font-black uppercase tracking-[0.16em] text-muted">
            {{ $tv("Formas de pago") }}
          </h3>
        </div>

        <div class="flex flex-col">
          <!-- Card POS -->
          <div
            class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
            @click="$emit('focus-channel', 'cardPos')"
          >
            <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><CreditCard :size="17" /></span>
                <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ t.pos.payCardPos }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F1</span>
              </div>
              <div class="flex items-baseline justify-end gap-1">
                <span class="text-xs font-bold text-muted">Bs</span>
                <PosMoneyInput class="flex-1" ref="cardPosInputRef" data-channel="cardPos" :model-value="paymentSplit.cardPos" @update:model-value="updateCardAmount($event)" :step="10" @space="fillRemaining('cardPos', true)" @up="focusChannel('cashUsd')" @down="focusChannel('biopago')" @enter="handlePaymentEnter" />
              </div>
            </div>
          </div>

          <!-- Biopago -->
          <div
            class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
            @click="$emit('focus-channel', 'biopago')"
          >
            <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Fingerprint :size="17" /></span>
                <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ $tv("Biopago") }}</span>
                <span class="ml-1.5 flex shrink-0 items-center gap-0.5">
                  <kbd class="pos-keycap inline-flex h-[18px] items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted shadow-sm">Shift</kbd>
                  <kbd class="pos-keycap inline-flex h-[18px] items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted shadow-sm">F2</kbd>
                </span>
              </div>
              <div class="flex items-baseline justify-end gap-1">
                <span class="text-xs font-bold text-muted">Bs</span>
                <PosMoneyInput class="flex-1" ref="biopagoInputRef" data-channel="biopago" :model-value="paymentSplit.biopago" @update:model-value="updatePaymentAmount('biopago', $event)" :step="10" @space="fillRemaining('biopago', true)" @up="focusChannel('cardPos')" @down="focusChannel('pagoMovil')" @enter="handlePaymentEnter" />
              </div>
            </div>
          </div>

          <!-- Pago Móvil -->
          <div
            class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
            @click="$emit('focus-channel', 'pagoMovil')"
          >
            <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Smartphone :size="17" /></span>
                <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ t.pos.payPagoMovil }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F2</span>
              </div>
              <div class="flex items-baseline justify-end gap-1">
                <span class="text-xs font-bold text-muted">Bs</span>
                <PosMoneyInput class="flex-1" ref="pagoMovilInputRef" data-channel="pagoMovil" :model-value="paymentSplit.pagoMovil" @update:model-value="updatePaymentAmount('pagoMovil', $event)" :step="10" @space="fillRemaining('pagoMovil', true)" @up="focusChannel('biopago')" @down="focusChannel('cashBs')" @enter="handlePaymentEnter" />
              </div>
            </div>
          </div>

          <!-- Efectivo Bs -->
          <div
            class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
            @click="$emit('focus-channel', 'cashBs')"
          >
            <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Wallet :size="17" /></span>
                <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ t.pos.payCashBs }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F3</span>
              </div>
              <div class="flex items-baseline justify-end gap-1">
                <span class="text-xs font-bold text-muted">Bs</span>
                <PosMoneyInput class="flex-1" ref="cashBsInputRef" data-channel="cashBs" :model-value="paymentSplit.cashBs" @update:model-value="updatePaymentAmount('cashBs', $event)" :step="10" @space="fillRemaining('cashBs', true)" @up="focusChannel('pagoMovil')" @down="focusChannel('cashUsd')" @enter="handlePaymentEnter" />
              </div>
            </div>
          </div>

          <!-- Efectivo USD -->
          <div
            class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-3.5 transition-all hover:bg-success/5 focus-within:bg-accent/[0.06]"
            @click="$emit('focus-channel', 'cashUsd')"
          >
            <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-success/10 text-success"><Banknote :size="17" /></span>
                <span class="truncate text-[15px] font-bold text-success">{{ t.pos.payCashUsd }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F4</span>
              </div>
              <div class="flex items-baseline justify-end gap-1">
                <span class="text-xs font-bold text-success">$</span>
                <PosMoneyInput class="flex-1" ref="cashUsdInputRef" data-testid="pay-cash-usd" data-channel="cashUsd" :model-value="paymentSplit.cashUsd" @update:model-value="updatePaymentAmount('cashUsd', $event)" :step="0.5" @space="fillRemaining('cashUsd', false)" @up="focusChannel('cashBs')" @down="focusChannel('cardPos')" @enter="handlePaymentEnter" />
              </div>
            </div>
          </div>

          <!-- 自定义支付渠道（Cashea 等，按 Bs 录入） -->
          <div
            v-for="channel in activeCustomChannels"
            :key="channel.id"
            class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-3.5 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
            :data-testid="`pay-custom-channel-${channel.id}`"
          >
            <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
              <div class="flex min-w-0 items-center gap-2">
                <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-warning/10 text-warning"><Wallet :size="17" /></span>
                <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ channel.name }}</span>
                <span v-if="channel.requires_reference" class="ml-1 text-danger font-black" aria-hidden="true">*</span>
              </div>
              <div class="flex items-baseline justify-end gap-1">
                <span class="text-xs font-bold text-muted">Bs</span>
                <PosMoneyInput
                  class="flex-1"
                  :data-channel="customSplitKey(channel)"
                  :data-testid="`pay-custom-input-${channel.id}`"
                  :model-value="paymentSplit[customSplitKey(channel)] || 0"
                  @update:model-value="updatePaymentAmount(customSplitKey(channel), $event)"
                  :step="10"
                  @space="fillRemaining(customSplitKey(channel), true)"
                  @enter="handlePaymentEnter"
                />
              </div>
            </div>
          </div>

          <!-- 参考号 -->
          <div class="mt-2 -mx-3 flex flex-col px-3 py-3">
            <div class="flex items-center justify-between">
              <span class="flex w-1/3 shrink-0 items-center text-sm font-bold text-muted">{{ t.pos.refLabel }}:<span v-if="pagoMovilActive" class="ml-0.5 text-danger" aria-hidden="true">*</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F8</span></span>
              <input
                ref="referenceInputRef"
                data-testid="pay-reference"
                :value="paymentReference"
                @input="$emit('update:reference', $event.target.value)"
                type="text"
                :placeholder="t.pos.refPlaceholder"
                class="w-2/3 border-b bg-transparent pb-1.5 text-right text-base font-bold text-primary outline-none transition-colors placeholder:text-muted"
                :class="pagoMovilReferenceError ? 'border-danger focus:border-danger' : 'border-line focus:border-accent'"
              />
            </div>
            <p
              v-if="pagoMovilReferenceError === 'required'"
              data-testid="pago-movil-ref-error"
              class="mt-1.5 text-right text-[11px] font-bold text-danger"
            >
              {{ $tv("Indique el número de referencia de Pago Móvil.") }}
            </p>
            <p
              v-else-if="pagoMovilReferenceError === 'format'"
              data-testid="pago-movil-ref-error"
              class="mt-1.5 text-right text-[11px] font-bold text-danger"
            >
              {{ $tv("La referencia de Pago Móvil debe tener entre 4 y 24 caracteres alfanuméricos.") }}
            </p>
            <p
              v-else-if="customReferenceMissing"
              data-testid="custom-channel-ref-error"
              class="mt-1.5 text-right text-[11px] font-bold text-danger"
            >
              {{ $tv("Indique la referencia para el canal seleccionado.") }}
            </p>
          </div>

        </div>
      </section>
    </div>

    <div
      v-if="checkoutError"
      data-testid="pos-checkout-error"
      role="alert"
      aria-live="polite"
      class="shrink-0 whitespace-pre-line border-t border-danger/30 bg-danger/10 px-6 py-2.5 text-xs font-bold leading-snug text-danger"
    >
      {{ checkoutError }}
    </div>

    <!-- 底部确认：金额详情占主位，按钮收窄 -->
    <div class="flex shrink-0 items-center justify-between gap-4 border-t border-line bg-surface-raised px-6 py-3">
      <div class="min-w-0">
        <div class="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 text-sm font-bold">
          <span class="text-muted">
            {{ $tv("Recibido") }}
            <span class="font-mono text-primary">{{ formatBsAmount(paidBs) }}</span>
            <span v-if="totalPaidUsd > 0" class="font-mono text-[11px] text-muted">
              · USD {{ formatMoney(totalPaidUsd, { withSymbol: false }) }}
            </span>
          </span>
          <span v-if="balanceRemaining > 0" class="text-warning">
            {{ $tv("Falta") }}
            <span class="font-mono">{{ formatBsAmount(owedBs) }}</span>
          </span>
          <span v-else-if="balanceRemaining < 0" class="text-success">
            {{ $tv("Vuelto") }}
            <span class="font-mono">{{ formatBsAmount(changeBs) }}</span>
          </span>
        </div>
      </div>
      <div class="flex shrink-0 items-center gap-2">
        <AppButton
          data-testid="pos-checkout-cancel"
          variant="danger"
          size="xl"
          class="shrink-0 !h-auto min-h-[52px] px-5"
          :disabled="isProcessingCheckout"
          @click="$emit('close')"
        >
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          data-testid="pos-checkout-btn"
          variant="success"
          size="xl"
          write-action
          class="shrink-0 min-w-[240px] !h-auto min-h-[52px]"
          :loading="isProcessingCheckout"
          :disabled="!canCheckout"
          @click="handleCheckout"
        >
          {{ isProcessingCheckout ? $tv("Procesando...") : $tv(checkoutLabel || "Facturar") }}
        </AppButton>
      </div>
    </div>
  </div>
</template>
