<!-- src/components/pos/PosPaymentPanel.vue -->
<script setup>
import { computed, ref, onMounted, nextTick } from "vue";
import {
  CreditCard,
  Banknote,
  Zap,
  RefreshCw,
  DollarSign,
  Printer,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import PosMoneyInput from "./PosMoneyInput.vue";
import { formatMoney } from "../../utils/money";
import {
  fmtPrimary,
  fmtBsChannel,
  fmtUsdChannel,
} from "../../utils/pos/format";

const props = defineProps({
  cartItems: { type: Array, required: true },
  bcvRate: { type: Number, default: 1 },
  paymentSplit: { type: Object, required: true },
  primaryCurrency: { type: String, default: "USD" },
  totalBaseUsd: { type: Number, required: true },
  totalTaxUsd: { type: Number, required: true },
  totalUsd: { type: Number, required: true },
  totalPaidUsd: { type: Number, required: true },
  balanceRemaining: { type: Number, required: true },
  isSubmitting: { type: Boolean, default: false },
  isProcessingCheckout: { type: Boolean, default: false },
  isGeneratingQuote: { type: Boolean, default: false },
  isOverCreditLimit: { type: Boolean, default: false },
  client: { type: Object, default: null },
  t: { type: Object, required: true },
  paymentReference: { type: String, default: "" },
});
const emit = defineEmits([
  "update:primaryCurrency",
  "checkout",
  "generate-quote",
  "update:reference",
  "focus-channel",
]);

const totalCents = computed(() => Math.round((Number(props.totalUsd) || 0) * 100));
const paidCents = computed(() =>
  Math.round((Number(props.totalPaidUsd) || 0) * 100),
);
const amountOwedUsd = computed(
  () => Math.max(0, totalCents.value - paidCents.value) / 100,
);
// ⚠️ 现场临时保留：超额支付 / 非法金额的业务拦截暂不参与按钮禁用，
// 最终校验仍由 PosView.handleCheckout / confirmAndPrint 在提交时执行。
const hasOverpayment = computed(() => paidCents.value > totalCents.value);

// ── 赊账（批发场景）：应收 / 实收 / 本次挂账 一目了然 ─────────────
const hasClient = computed(() => Boolean(props.client));
const owedUsd = computed(() => amountOwedUsd.value);
const isCreditSale = computed(() => owedUsd.value > 0.009);
const clientDebt = computed(() => Number(props.client?.debt) || 0);
const creditLimit = computed(() => Number(props.client?.credit_limit) || 0);
const creditAvailable = computed(() =>
  Math.max(0, Math.round((creditLimit.value - clientDebt.value - owedUsd.value) * 100) / 100),
);
const overCredit = computed(
  () => isCreditSale.value && hasClient.value && clientDebt.value + owedUsd.value > creditLimit.value + 0.009,
);

// 到期日预览：今天（VE）+ 客户账期
const _veToday = () => {
  const parts = new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
  return parts; // YYYY-MM-DD
};
const dueDatePreview = computed(() => {
  const terms = Number(props.client?.payment_terms) || 0;
  if (!isCreditSale.value || terms <= 0) return "";
  const base = new Date(`${_veToday()}T12:00:00`);
  base.setDate(base.getDate() + terms);
  return base.toLocaleDateString("en-CA");
});
const hasInvalidPaymentAmounts = computed(() =>
  Object.values(props.paymentSplit).some((amount) => {
    const value = Number(amount);
    return !Number.isFinite(value) || value < 0;
  }),
);
// 🚨 临时放行：只保留最基本校验（购物车非空、总价 > 0、非提交中），
// 移除超限、欠款未清、超额支付等严苛拦截，确保“确认收款”按钮可点击。
const canCheckout = computed(
  () =>
    props.cartItems.length > 0 &&
    totalCents.value > 0 &&
    !props.isSubmitting &&
    !props.isProcessingCheckout &&
    // 挂账必须有真实客户，否则欠款无处落账
    (!isCreditSale.value || hasClient.value),
);

// 一键全额挂账：清空所有渠道金额（赊销走"实收 0 → 全部计入欠款"）
const creditAll = () => {
  for (const key of Object.keys(props.paymentSplit)) props.paymentSplit[key] = 0;
};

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

const toggleCurrency = () => {
  emit(
    "update:primaryCurrency",
    props.primaryCurrency === "USD" ? "BS" : "USD",
  );
};

const handleCheckout = () => {
  if (canCheckout.value) emit("checkout");
};

// 🌟 一键凑整：自动按当前汇率填入剩余欠款
const fillRemaining = (channel, isBs) => {
  let amount = amountOwedUsd.value;
  if (isBs) {
    amount = amount * props.bcvRate;
  }
  // 保留两位小数
  props.paymentSplit[channel] = Number(Math.max(0, amount).toFixed(2));
};
</script>

<template>
  <div class="flex flex-col w-full h-full bg-surface overflow-hidden">
    <!-- 顶部总额（保留超大字号，去除汇率） -->
    <div class="pt-6 pb-4 px-4 flex flex-col items-center justify-center shrink-0">
      <span class="text-muted font-bold uppercase tracking-widest text-[11px] mb-2">{{ $tv("Total a Pagar") }}</span>
      <div class="flex items-baseline justify-center gap-1 text-primary">
        <span class="text-4xl font-bold text-muted/70">$</span>
        <span class="text-7xl font-black tracking-tighter leading-none">
          {{ formatMoney(totalUsd, { withSymbol: false }) }}
        </span>
      </div>
    </div>

    <!-- 应收 / 实收 / 本次挂账：赊销时一眼看清差额去哪了 -->
    <div class="px-4 pb-3 grid grid-cols-3 gap-2 shrink-0">
      <div class="rounded-lg bg-surface-raised border border-line/70 px-3 py-2">
        <div class="text-[10px] font-bold text-muted uppercase">{{ $tv("A cobrar") }}</div>
        <div class="font-mono font-black text-primary text-sm">{{ formatMoney(totalUsd) }}</div>
      </div>
      <div class="rounded-lg bg-surface-raised border border-line/70 px-3 py-2">
        <div class="text-[10px] font-bold text-muted uppercase">{{ $tv("Recibido") }}</div>
        <div class="font-mono font-black text-success text-sm">{{ formatMoney(totalPaidUsd) }}</div>
      </div>
      <div
        :class="isCreditSale ? 'rounded-lg bg-warning/10 border border-warning/40 px-3 py-2' : 'rounded-lg bg-surface-raised border border-line/70 px-3 py-2'"
      >
        <div class="text-[10px] font-bold uppercase" :class="isCreditSale ? 'text-warning' : 'text-muted'">{{ $tv("A crédito") }}</div>
        <div class="font-mono font-black text-sm" :class="isCreditSale ? 'text-warning' : 'text-muted'">{{ formatMoney(owedUsd) }}</div>
      </div>
    </div>

    <!-- 客户额度 / 到期日：挂账前必须让收银员看到 -->
    <div v-if="isCreditSale" class="px-4 pb-3 shrink-0 space-y-1">
      <div v-if="!hasClient" class="text-[11px] font-bold text-danger bg-danger/10 border border-danger/30 rounded-lg px-3 py-2">
        {{ $tv("Seleccione un cliente para fiar (Ctrl+F)") }}
      </div>
      <div v-else class="flex items-center justify-between gap-2 text-[11px] font-bold bg-warning/10 border border-warning/30 rounded-lg px-3 py-2">
        <span class="text-warning">
          {{ $tv("Cupo") }}: {{ formatMoney(clientDebt) }} / {{ formatMoney(creditLimit) }}
        </span>
        <span :class="overCredit ? 'text-danger' : 'text-warning'">
          {{ overCredit ? $tv("Cupo insuficiente") : $tv("Disponible") + ": " + formatMoney(creditAvailable) }}
        </span>
      </div>
      <div v-if="dueDatePreview" class="text-[11px] font-bold text-secondary px-1">
        {{ $tv("Vence") }}: <span class="font-mono">{{ dueDatePreview }}</span>
        <span v-if="client?.payment_terms" class="text-muted"> ({{ client.payment_terms }} {{ $tv("días") }})</span>
      </div>
    </div>

    <div class="h-px w-full bg-line/60"></div>

    <!-- 支付输入列表区 -->
    <div class="p-5 flex-1 overflow-y-auto">
      <div class="flex items-center justify-between mb-3 px-1">
        <h3 class="font-bold text-xs text-muted uppercase tracking-widest">{{ $tv('Métodos de Pago') }}</h3>
        <div class="flex items-center gap-1">
          <AppButton v-if="totalPaidUsd > 0" variant="link" size="xs" class="text-warning" @click="creditAll">
            {{ $tv("Todo a crédito") }}
          </AppButton>
          <AppButton variant="link" size="xs" @click="toggleCurrency">
            {{ $tv("Moneda") }}: {{ primaryCurrency === "USD" ? "USD ($)" : "Bs." }}
          </AppButton>
        </div>
      </div>

      <div class="flex flex-col">
        <!-- F4 -->
        <div @click="$emit('focus-channel', 'cardPos')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-surface-raised px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-primary group-hover:text-accent transition-colors">{{ t.pos.payCardPos }}</span>
            <span class="text-[10px] font-mono text-muted mt-0.5">[F4]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-muted font-bold text-sm">{{ $tv('Bs.') }}</span>
              <PosMoneyInput ref="cardPosInputRef" data-channel="cardPos" :model-value="paymentSplit.cardPos" @update:model-value="paymentSplit.cardPos = $event" :step="10" @space="fillRemaining('cardPos', true)" @up="focusChannel('cashUsd')" @down="focusChannel('pagoMovil')" />
            </div>
            <div class="text-[10px] text-muted font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.cardPos / bcvRate) : ("Bs. " + formatMoney(paymentSplit.cardPos, { withSymbol: false })) }}
            </div>
          </div>
        </div>

        <!-- F5 -->
        <div @click="$emit('focus-channel', 'pagoMovil')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-surface-raised px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-primary group-hover:text-accent transition-colors">{{ t.pos.payPagoMovil }}</span>
            <span class="text-[10px] font-mono text-muted mt-0.5">[F5]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-muted font-bold text-sm">{{ $tv('Bs.') }}</span>
              <PosMoneyInput ref="pagoMovilInputRef" data-channel="pagoMovil" :model-value="paymentSplit.pagoMovil" @update:model-value="paymentSplit.pagoMovil = $event" :step="10" @space="fillRemaining('pagoMovil', true)" @up="focusChannel('cardPos')" @down="focusChannel('cashBs')" />
            </div>
            <div class="text-[10px] text-muted font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.pagoMovil / bcvRate) : ("Bs. " + formatMoney(paymentSplit.pagoMovil, { withSymbol: false })) }}
            </div>
          </div>
        </div>

        <!-- F6 -->
        <div @click="$emit('focus-channel', 'cashBs')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-surface-raised px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-primary group-hover:text-accent transition-colors">{{ t.pos.payCashBs }}</span>
            <span class="text-[10px] font-mono text-muted mt-0.5">[F6]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-muted font-bold text-sm">{{ $tv('Bs.') }}</span>
              <PosMoneyInput ref="cashBsInputRef" data-channel="cashBs" :model-value="paymentSplit.cashBs" @update:model-value="paymentSplit.cashBs = $event" :step="10" @space="fillRemaining('cashBs', true)" @up="focusChannel('pagoMovil')" @down="focusChannel('cashUsd')" />
            </div>
            <div class="text-[10px] text-muted font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.cashBs / bcvRate) : ("Bs. " + formatMoney(paymentSplit.cashBs, { withSymbol: false })) }}
            </div>
          </div>
        </div>

        <!-- F7 -->
        <div @click="$emit('focus-channel', 'cashUsd')" class="flex items-center justify-between py-3 border-b border-line/40 hover:bg-success/5 px-3 -mx-3 transition-all cursor-pointer group relative focus-within:border-l-4 focus-within:border-l-success focus-within:pl-4">
          <div class="flex flex-col w-1/2">
            <span class="text-sm font-bold text-success group-hover:text-success transition-colors">{{ t.pos.payCashUsd }}</span>
            <span class="text-[10px] font-mono text-success mt-0.5">[F7]</span>
          </div>
          <div class="flex flex-col w-1/2 justify-end items-end">
            <div class="flex items-center gap-2">
              <span class="text-success font-bold text-sm">$</span>
              <PosMoneyInput ref="cashUsdInputRef" data-channel="cashUsd" :model-value="paymentSplit.cashUsd" @update:model-value="paymentSplit.cashUsd = $event" :step="0.5" @space="fillRemaining('cashUsd', false)" @up="focusChannel('cashBs')" @down="focusChannel('cardPos')" />
            </div>
            <div class="text-[10px] text-success font-mono mt-0.5">
              ≈ {{ primaryCurrency === "USD" ? formatMoney(paymentSplit.cashUsd) : ("Bs. " + formatMoney(paymentSplit.cashUsd * bcvRate, { withSymbol: false })) }}
            </div>
          </div>
        </div>

        <!-- 回执号码 -->
        <div class="flex items-center justify-between py-4 mt-2 px-3 -mx-3 transition-all focus-within:border-l-4 focus-within:border-l-accent focus-within:pl-4">
          <span class="text-xs font-bold text-muted shrink-0 w-1/3">{{ t.pos.refLabel }}:</span>
          <input ref="referenceInputRef" :value="paymentReference" @input="$emit('update:reference', $event.target.value)" type="text" :placeholder="t.pos.refPlaceholder" class="w-2/3 bg-transparent text-sm text-right font-bold text-primary outline-none placeholder-muted border-b border-line focus:border-accent pb-1 transition-colors" />
        </div>
      </div>
    </div>

    <!-- 底部确认区 (只留找零，去掉重复Total) -->
    <div class="bg-surface-raised px-6 py-5 border-t border-line shrink-0">
      <div class="flex justify-end items-end mb-4">
        <div class="text-right" :class="amountOwedUsd > 0 ? 'text-danger' : 'text-success'">
          <span class="text-[11px] font-bold">{{ amountOwedUsd > 0 ? $tv("Saldo") : $tv("Vuelto") }}</span><br>
          <span class="font-mono text-3xl font-black leading-none">
            {{ primaryCurrency === "USD" ? formatMoney(Math.abs(balanceRemaining)) : ("Bs. " + formatMoney(Math.abs(balanceRemaining) * bcvRate, { withSymbol: false })) }}
          </span>
        </div>
      </div>

      <div class="flex items-center gap-2">
        <AppButton
          data-testid="pos-checkout-btn"
          variant="success"
          size="lg"
          write-action
          class="flex-1"
          :loading="isProcessingCheckout"
          :disabled="!canCheckout"
          @click="handleCheckout"
        >
          {{ isProcessingCheckout ? "Procesando..." : isCreditSale ? $tv("Confirmar y Fiar") : $tv("Confirmar Cobro") }}
        </AppButton>
        <AppButton
          variant="secondary"
          size="lg"
          class="w-[132px] shrink-0"
          :icon="Printer"
          :loading="isGeneratingQuote"
          :disabled="cartItems.length === 0"
          @click="$emit('generate-quote')"
        >
          {{ $tv("Imprimir") }}
        </AppButton>
      </div>
    </div>
  </div>
</template>
