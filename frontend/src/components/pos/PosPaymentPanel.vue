<!-- src/components/pos/PosPaymentPanel.vue -->
<script setup>
import { computed, ref, onMounted, nextTick } from "vue";
import {
  Banknote,
  CreditCard,
  Smartphone,
  Wallet,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import PosMoneyInput from "./PosMoneyInput.vue";
import { formatMoney, formatNumber, toMoney } from "../../utils/money";

const props = defineProps({
  cartItems: { type: Array, required: true },
  bcvRate: { type: Number, default: 1 },
  paymentSplit: { type: Object, required: true },
  primaryCurrency: { type: String, default: "USD" },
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
  showInvoiceRequest: { type: Boolean, default: false },
  invoiceRequested: { type: Boolean, default: false },
  checkoutLabel: { type: String, default: "" },
  fiscalCheckout: { type: Boolean, default: false },
  clientRif: { type: String, default: "" },
});
const emit = defineEmits([
  "update:primaryCurrency",
  "update:igtfAmountUsd",
  "checkout",
  "update:reference",
  "update:discountPercent",
  "update:invoiceRequested",
  "reset-discount",
  "focus-channel",
  "close",
]);

const totalCents = computed(() => Math.round((Number(props.totalUsd) || 0) * 100));
const paidCents = computed(() =>
  Math.round((Number(props.totalPaidUsd) || 0) * 100),
);
const owedUsd = computed(() => Math.max(0, totalCents.value - paidCents.value) / 100);
const isFullyPaid = computed(() => totalCents.value > 0 && owedUsd.value <= 0.009);
const discountIsOverride = computed(
  () => Math.abs(Number(props.discountPercent) - Number(props.clientDiscountPercent)) > 0.001,
);
const paymentProgress = computed(() => {
  if (!totalCents.value) return 0;
  return Math.min(100, Math.round((paidCents.value / totalCents.value) * 100));
});
const canCheckout = computed(
  () =>
    props.cartItems.length > 0 &&
    totalCents.value > 0 &&
    isFullyPaid.value &&
    !props.isSubmitting &&
    !props.isProcessingCheckout,
);

const cardPosInputRef = ref(null);
const pagoMovilInputRef = ref(null);
const cashBsInputRef = ref(null);
const cashUsdInputRef = ref(null);
const referenceInputRef = ref(null);

onMounted(() => {
  nextTick(() => {
    cardPosInputRef.value?.focus();
  });
});

defineExpose({
  cardPosInputRef,
  pagoMovilInputRef,
  cashBsInputRef,
  cashUsdInputRef,
  referenceInputRef,
});

const focusChannel = (channel) => {
  const map = {
    cardPos: cardPosInputRef.value,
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

const handleCheckout = () => {
  if (canCheckout.value) emit("checkout");
};

const fillRemaining = (channel, isBs) => {
  let amount = owedUsd.value;
  if (isBs) amount = amount * props.bcvRate;
  props.paymentSplit[channel] = toMoney(Math.max(0, amount));
};

const money = (usd, opts = {}) =>
  props.primaryCurrency === "USD"
    ? formatMoney(usd, opts)
    : `Bs ${formatMoney(Number(usd) * (props.bcvRate || 1), { withSymbol: false })}`;

const totalBaseBs = computed(() => Number(props.totalBaseUsd || 0) * (props.bcvRate || 1));
const totalTaxBs = computed(() => Number(props.totalTaxUsd || 0) * (props.bcvRate || 1));
const igtfBs = computed(() => Number(props.igtfAmountUsd || 0) * (props.bcvRate || 1));
</script>

<template>
  <div class="flex h-full w-full flex-col overflow-hidden bg-surface">
    <!-- 顶部总额 + 显示币种 -->
    <div class="shrink-0 border-b border-line/70 px-4 pb-3 pt-3">
      <div class="mb-2 flex items-center justify-between gap-3">
        <div class="inline-flex h-7 shrink-0 items-center rounded-md px-1.5 text-[10px] font-black uppercase tracking-wider text-muted">
          {{ $tv("Cobrar") }}
        </div>
        <div class="grid w-[132px] shrink-0 grid-cols-2 gap-0.5 rounded-lg border border-line bg-surface-raised p-0.5">
          <button
            type="button"
            class="flex h-8 items-center justify-center rounded-md px-1 text-[11px] font-black transition-colors"
            :class="primaryCurrency === 'USD' ? 'bg-accent text-white shadow-sm' : 'text-muted hover:text-primary'"
            :title="$tv('Ver montos en dólares')"
            @click="setCurrency('USD')"
          >
            $ USD
          </button>
          <button
            type="button"
            class="flex h-8 items-center justify-center rounded-md px-1 text-[11px] font-black transition-colors"
            :class="primaryCurrency === 'BS' ? 'bg-accent text-white shadow-sm' : 'text-muted hover:text-primary'"
            :title="$tv('Ver montos en bolívares')"
            @click="setCurrency('BS')"
          >
            Bs
          </button>
        </div>
      </div>

      <div
        v-if="Number(discountPercent) > 0 || canEditDiscount"
        class="mb-2 flex items-center justify-between gap-2 rounded-lg border border-line bg-surface-raised px-3 py-1.5"
      >
        <div class="min-w-0">
          <div class="text-[10px] font-black uppercase tracking-[0.12em] text-muted">
            {{ $tv("Descuento cliente") }}
          </div>
          <div v-if="Number(discountAmountUsd) > 0" class="font-mono text-[11px] font-bold text-accent">
            - $ {{ formatMoney(discountAmountUsd, { withSymbol: false }) }}
          </div>
          <div v-else class="text-[10px] font-semibold text-muted">
            {{ $tv("Sin descuento") }}
          </div>
        </div>
        <div class="flex shrink-0 items-center gap-1.5">
          <template v-if="canEditDiscount">
            <input
              type="number"
              min="0"
              max="100"
              step="0.01"
              :value="formatNumber(Number(discountPercent), 2)"
              class="h-8 w-[64px] rounded-md border border-line bg-surface px-2 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent"
              :title="$tv('Descuento temporal para esta venta')"
              @change="$emit('update:discountPercent', $event.target.value)"
              @keydown.enter.prevent
            />
            <span class="text-xs font-bold text-muted">%</span>
            <button
              v-if="discountIsOverride"
              type="button"
              class="h-8 rounded-md border border-line px-2 text-[10px] font-bold text-muted hover:text-primary"
              :title="$tv('Volver al descuento del cliente')"
              @click="$emit('reset-discount')"
            >
              {{ $tv("Restaurar") }}
            </button>
          </template>
          <span v-else class="font-mono text-sm font-black text-primary">
            {{ formatNumber(Number(discountPercent), 2) }}%
          </span>
        </div>
      </div>

      <div class="min-w-0">
        <div class="mb-1 text-[10px] font-black uppercase tracking-[0.16em] text-muted">
          {{ $tv("Total a cobrar") }}
        </div>
        <div class="text-[10px] font-black uppercase tracking-[0.18em] text-muted">
          {{ primaryCurrency === "USD" ? "USD" : "Bs" }}
        </div>
        <div
          class="whitespace-nowrap font-black leading-none tracking-tighter text-primary"
          :class="primaryCurrency === 'BS' ? 'text-3xl' : 'text-5xl'"
        >
          {{ formatMoney(primaryCurrency === "USD" ? totalUsd : totalUsd * (bcvRate || 1), { withSymbol: false }) }}
        </div>
        <div class="mt-1 whitespace-nowrap font-mono text-[11px] font-bold text-muted">
          {{ primaryCurrency === "USD"
            ? `Bs ${formatMoney(totalUsd * (bcvRate || 1), { withSymbol: false })}`
            : `$ ${formatMoney(totalUsd, { withSymbol: false })}` }}
        </div>
      </div>

      <div
        v-if="fiscalCheckout"
        class="mt-3 space-y-1 rounded-lg border border-success/25 bg-success/5 px-3 py-2 font-mono text-[10px] font-bold"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-muted">{{ $tv("RIF") }}</span>
          <span class="truncate text-primary">{{ clientRif || $tv("Consumidor final") }}</span>
        </div>
        <div class="flex items-center justify-between gap-2">
          <span class="text-muted">{{ $tv("Base imponible") }}</span>
          <span class="text-primary">Bs {{ formatMoney(totalBaseBs, { withSymbol: false }) }}</span>
        </div>
        <div class="flex items-center justify-between gap-2">
          <span class="text-muted">{{ $tv("IVA") }}</span>
          <span class="text-primary">Bs {{ formatMoney(totalTaxBs, { withSymbol: false }) }}</span>
        </div>
        <div class="flex items-center justify-between gap-2">
          <span class="text-muted">{{ $tv("IGTF") }}</span>
          <span class="text-primary">Bs {{ formatMoney(igtfBs, { withSymbol: false }) }}</span>
        </div>
      </div>

      <div class="mt-3 grid grid-cols-[minmax(0,1fr)_104px] items-center gap-2 rounded-lg border border-line bg-surface-raised px-3 py-2">
        <div class="min-w-0">
          <div class="text-[10px] font-black uppercase tracking-[0.14em] text-muted">
            {{ $tv("IGTF (USD)") }}
          </div>
          <div class="mt-0.5 font-mono text-[10px] font-bold text-muted">
            {{ $tv("Máx. 3%") }}: $ {{ formatMoney(maxIgtfUsd, { withSymbol: false }) }}
          </div>
        </div>
        <div class="flex items-baseline justify-end gap-1">
          <span class="text-[11px] font-bold text-muted">$</span>
          <PosMoneyInput
            :model-value="igtfAmountUsd"
            :step="0.5"
            data-testid="pos-igtf-input"
            @update:model-value="$emit('update:igtfAmountUsd', $event)"
          />
        </div>
      </div>

      <div class="mt-3 h-1.5 overflow-hidden rounded-full bg-surface-muted">
        <div
          class="h-full rounded-full transition-all duration-300"
          :class="isFullyPaid ? 'bg-success' : 'bg-accent'"
          :style="{ width: `${paymentProgress}%` }"
        ></div>
      </div>
      <div class="mt-2 flex items-center justify-between gap-3 text-[11px]">
        <span class="font-bold uppercase tracking-wider text-muted">{{ $tv("Recibido") }}</span>
        <span class="whitespace-nowrap font-mono font-black" :class="isFullyPaid ? 'text-success' : 'text-primary'">
          {{ money(totalPaidUsd) }}
        </span>
      </div>
    </div>

    <!-- 支付方式 -->
    <div class="flex-1 overflow-y-auto p-4">
      <div class="mb-3 flex items-center justify-between px-1">
        <h3 class="text-[11px] font-black uppercase tracking-[0.16em] text-muted">
          {{ $tv("Formas de pago") }}
        </h3>
        <span class="font-mono text-[10px] font-bold text-muted">Alt + 1…4</span>
      </div>

      <div class="flex flex-col">
        <!-- Card POS -->
        <div
          class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-2.5 transition-all hover:bg-surface-raised"
          @click="$emit('focus-channel', 'cardPos')"
        >
          <div class="grid grid-cols-[minmax(0,1fr)_96px] items-center gap-2">
            <div class="flex min-w-0 items-center gap-2">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><CreditCard :size="15" /></span>
              <span class="truncate text-[12px] font-bold text-primary group-hover:text-accent">{{ t.pos.payCardPos }}</span>
            </div>
            <div class="flex items-baseline justify-end gap-1">
              <span class="text-[11px] font-bold text-muted">Bs</span>
              <PosMoneyInput class="flex-1" ref="cardPosInputRef" data-channel="cardPos" :model-value="paymentSplit.cardPos" @update:model-value="paymentSplit.cardPos = $event" :step="10" @space="fillRemaining('cardPos', true)" @up="focusChannel('cashUsd')" @down="focusChannel('pagoMovil')" />
            </div>
          </div>
          <div class="pl-9 font-mono text-[10px] text-muted">
            ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.cardPos / (bcvRate || 1)) : `Bs ${formatMoney(paymentSplit.cardPos, { withSymbol: false })}` }}
          </div>
        </div>

        <!-- Pago Móvil -->
        <div
          class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-2.5 transition-all hover:bg-surface-raised"
          @click="$emit('focus-channel', 'pagoMovil')"
        >
          <div class="grid grid-cols-[minmax(0,1fr)_96px] items-center gap-2">
            <div class="flex min-w-0 items-center gap-2">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Smartphone :size="15" /></span>
              <span class="truncate text-[12px] font-bold text-primary group-hover:text-accent">{{ t.pos.payPagoMovil }}</span>
            </div>
            <div class="flex items-baseline justify-end gap-1">
              <span class="text-[11px] font-bold text-muted">Bs</span>
              <PosMoneyInput class="flex-1" ref="pagoMovilInputRef" data-channel="pagoMovil" :model-value="paymentSplit.pagoMovil" @update:model-value="paymentSplit.pagoMovil = $event" :step="10" @space="fillRemaining('pagoMovil', true)" @up="focusChannel('cardPos')" @down="focusChannel('cashBs')" />
            </div>
          </div>
          <div class="pl-9 font-mono text-[10px] text-muted">
            ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.pagoMovil / (bcvRate || 1)) : `Bs ${formatMoney(paymentSplit.pagoMovil, { withSymbol: false })}` }}
          </div>
        </div>

        <!-- Efectivo Bs -->
        <div
          class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-2.5 transition-all hover:bg-surface-raised"
          @click="$emit('focus-channel', 'cashBs')"
        >
          <div class="grid grid-cols-[minmax(0,1fr)_96px] items-center gap-2">
            <div class="flex min-w-0 items-center gap-2">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Wallet :size="15" /></span>
              <span class="truncate text-[12px] font-bold text-primary group-hover:text-accent">{{ t.pos.payCashBs }}</span>
            </div>
            <div class="flex items-baseline justify-end gap-1">
              <span class="text-[11px] font-bold text-muted">Bs</span>
              <PosMoneyInput class="flex-1" ref="cashBsInputRef" data-channel="cashBs" :model-value="paymentSplit.cashBs" @update:model-value="paymentSplit.cashBs = $event" :step="10" @space="fillRemaining('cashBs', true)" @up="focusChannel('pagoMovil')" @down="focusChannel('cashUsd')" />
            </div>
          </div>
          <div class="pl-9 font-mono text-[10px] text-muted">
            ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.cashBs / (bcvRate || 1)) : `Bs ${formatMoney(paymentSplit.cashBs, { withSymbol: false })}` }}
          </div>
        </div>

        <!-- Efectivo USD -->
        <div
          class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-2.5 transition-all hover:bg-success/5"
          @click="$emit('focus-channel', 'cashUsd')"
        >
          <div class="grid grid-cols-[minmax(0,1fr)_96px] items-center gap-2">
            <div class="flex min-w-0 items-center gap-2">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-success/10 text-success"><Banknote :size="15" /></span>
              <span class="truncate text-[12px] font-bold text-success">{{ t.pos.payCashUsd }}</span>
            </div>
            <div class="flex items-baseline justify-end gap-1">
              <span class="text-[11px] font-bold text-success">$</span>
              <PosMoneyInput class="flex-1" ref="cashUsdInputRef" data-testid="pay-cash-usd" data-channel="cashUsd" :model-value="paymentSplit.cashUsd" @update:model-value="paymentSplit.cashUsd = $event" :step="0.5" @space="fillRemaining('cashUsd', false)" @up="focusChannel('cashBs')" @down="focusChannel('cardPos')" />
            </div>
          </div>
          <div class="pl-9 font-mono text-[10px] text-success">
            ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.cashUsd) : `Bs ${formatMoney(paymentSplit.cashUsd * (bcvRate || 1), { withSymbol: false })}` }}
          </div>
        </div>

        <!-- 参考号 -->
        <div class="mt-2 -mx-3 flex items-center justify-between px-3 py-3 transition-all">
          <span class="w-1/3 shrink-0 text-xs font-bold text-muted">{{ t.pos.refLabel }}:</span>
          <input
            ref="referenceInputRef"
            :value="paymentReference"
            @input="$emit('update:reference', $event.target.value)"
            type="text"
            :placeholder="t.pos.refPlaceholder"
            class="w-2/3 border-b border-line bg-transparent pb-1 text-right text-sm font-bold text-primary outline-none transition-colors placeholder:text-muted focus:border-accent"
          />
        </div>

        <div
          v-if="showInvoiceRequest"
          class="mt-1 -mx-3 flex items-center justify-between gap-3 rounded-lg border border-accent/20 bg-accent/5 px-3 py-2.5"
        >
          <div class="min-w-0">
            <p class="text-[12px] font-black text-primary">{{ $tv("Solicitar factura fiscal") }}</p>
            <p class="mt-0.5 text-[10px] text-muted">
              {{ $tv("Se emitirá después desde Facturación; el recibo interno no vale como factura.") }}
            </p>
          </div>
          <label class="relative inline-flex shrink-0 cursor-pointer items-center">
            <input
              type="checkbox"
              class="peer sr-only"
              :checked="invoiceRequested"
              @change="$emit('update:invoiceRequested', $event.target.checked)"
            />
            <span class="h-5 w-9 rounded-full bg-line transition-colors peer-checked:bg-accent"></span>
            <span class="absolute left-0.5 h-4 w-4 rounded-full bg-surface shadow transition-transform peer-checked:translate-x-4"></span>
          </label>
        </div>
      </div>
    </div>

    <!-- 底部确认 -->
    <div class="shrink-0 border-t border-line bg-surface-raised px-4 py-4">
      <AppButton
        data-testid="pos-checkout-btn"
        variant="success"
        size="lg"
        write-action
        block
        :loading="isProcessingCheckout"
        :disabled="!canCheckout"
        @click="handleCheckout"
      >
        {{ isProcessingCheckout ? $tv("Procesando...") : $tv(checkoutLabel || "Cobrar y facturar") }}
      </AppButton>
    </div>
  </div>
</template>
