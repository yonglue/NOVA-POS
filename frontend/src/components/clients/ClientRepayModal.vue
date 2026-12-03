<!-- src/components/clients/ClientRepayModal.vue -->
<!-- 客户收款：欠款按美元记账，收 Bs 时由经手人填这一笔实际用的汇率。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cobro de Deuda')"
    size="2xl"
    body-class="p-4 sm:p-5"
    panel-class="max-h-[96vh] min-h-[min(84vh,600px)]"
    @close="$emit('close')"
  >
    <div class="space-y-4">
      <!-- 欠款 / 折合美元：欠款做成主视觉 -->
      <div
        class="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 rounded-xl border border-line bg-surface-raised px-5 py-4"
      >
        <div class="min-w-0">
          <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">
            {{ $tv('Deuda') }}
          </div>
          <div class="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <span class="font-mono text-4xl font-extrabold leading-none text-danger">
              {{ formatMoney(client?.debt) }}
            </span>
            <span class="text-xs font-medium text-muted">
              (≈ {{ formatBsAmount((client?.debt || 0) * Number(bcvRate || 0)) }})
            </span>
          </div>
        </div>
        <div class="text-right">
          <div class="text-[11px] font-semibold uppercase tracking-wide text-accent">
            {{ $tv('Equivalente USD') }}
          </div>
          <div class="mt-1 font-mono text-2xl font-bold leading-none text-accent">
            {{ formatMoney(preview.usd) }}
          </div>
        </div>
      </div>

      <!-- 左：金额与汇率；右：收款信息 -->
      <div class="grid gap-x-8 gap-y-5 lg:grid-cols-2">
        <div class="space-y-5">
          <div>
            <div class="mb-1 flex h-9 items-center gap-3">
              <label class="text-xs font-semibold text-muted">{{ $tv('Monto a Cobrar') }}</label>
              <div class="shrink-0 rounded-lg bg-surface-muted p-0.5">
                <AppSegmented
                  :model-value="form.currency"
                  :items="currencyItems"
                  @update:model-value="setCurrency"
                />
              </div>
            </div>
            <input
              data-testid="input-repay-amount"
              v-model.number="form.amount_paid"
              type="number"
              step="0.01"
              min="0"
              class="w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-lg font-bold font-mono text-primary outline-none transition-colors focus:border-accent focus:ring-0"
            />
          </div>

          <div v-if="form.currency === 'BS'">
            <div class="mb-1 flex h-9 items-center justify-between gap-2">
              <label class="text-xs font-semibold text-muted">{{ $tv('Tasa aplicada (Bs / USD)') }}</label>
              <span class="shrink-0 text-[11px] text-muted">
                {{ $tv('BCV hoy') }}
                <span class="font-mono">{{ formatRate(bcvRate) }}</span>
              </span>
            </div>
            <input
              data-testid="input-repay-rate"
              v-model.number="form.bcv_rate"
              type="number"
              step="0.01"
              min="0"
              class="w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-lg font-bold font-mono text-primary outline-none transition-colors focus:border-accent focus:ring-0"
              @change="onRateChange"
            />
          </div>

        </div>

        <div class="space-y-4">
          <BaseSelect v-model="form.payment_method" :label="$tv('Método de Pago')" :options="paymentMethods" />
          <BaseInput v-model="form.reference_no" :label="$tv('Nro. Referencia')" :placeholder="$tv('Opcional')" />
          <BaseInput v-model="form.notes" :label="$tv('Notas')" :placeholder="$tv('Opcional')" />
        </div>
      </div>

      <!-- 收款后余额：整行，与顶部欠款呼应 -->
      <div
        class="flex items-center justify-between rounded-xl border border-line bg-surface-raised px-5 py-3.5"
      >
        <span class="text-[11px] font-semibold uppercase tracking-wide text-muted">
          {{ $tv('Saldo después del cobro') }}
        </span>
        <span
          class="font-mono text-xl font-bold"
          :class="preview.remaining > 0.009 ? 'text-primary' : 'text-success'"
        >{{ formatMoney(preview.remaining) }}</span>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="secondary" size="md" @click="$emit('close')">{{ t.common.cancel }}</AppButton>
        <AppButton
          variant="primary"
          size="md"
          data-testid="btn-repay-submit"
          write-action
          :loading="submitting"
          @click="submit"
        >{{ $tv('Confirmar Cobro') }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useI18n, localize } from "../../composables/useI18n";
import { formatMoney, formatBsAmount } from "../../utils/money";
import { useNotifications } from "../../composables/useNotifications";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";

const props = defineProps({
  visible: Boolean,
  client: Object,
  bcvRate: { type: [Number, String], default: 0 },
  bcvRateMeta: Object,
  submitting: Boolean,
});
const emit = defineEmits(["close", "submit"]);

const { t } = useI18n();
const { showToast } = useNotifications();

/** 汇率保留原始精度，避免 934.2954 被显示成 934.30 让人误判。 */
const formatRate = (value) => {
  const n = Number(value) || 0;
  return n ? n.toFixed(4) : "0.0000";
};

const currencyItems = [
  { value: "USD", label: "USD ($)" },
  { value: "BS", label: "Bs." },
];

const paymentMethods = computed(() => [
  { value: "Cash_USD", label: localize("Efectivo USD") },
  { value: "Cash_BS", label: localize("Efectivo Bs.") },
  { value: "Pago_Movil", label: localize("Pago Móvil") },
  { value: "Card_POS", label: localize("Punto de Venta") },
  { value: "Bank_Transfer", label: localize("Transferencia") },
  { value: "Zelle", label: "Zelle" },
]);

const form = ref({
  amount_paid: 0,
  currency: "BS",
  payment_method: "Cash_BS",
  reference_no: "",
  notes: "",
  bcv_rate: 0,
});

watch(
  () => props.visible,
  (open) => {
    if (!open) return;
    const rate = Number(props.bcvRate) || 0;
    const debt = Number(props.client?.debt) || 0;
    const useBs = rate > 0 && props.bcvRateMeta?.stale !== true;
    form.value = {
      amount_paid: useBs ? Math.round(debt * rate * 100) / 100 : debt,
      currency: useBs ? "BS" : "USD",
      payment_method: useBs ? "Cash_BS" : "Cash_USD",
      reference_no: "",
      notes: "",
      bcv_rate: rate,
    };
  },
  { immediate: true },
);

const preview = computed(() => {
  const amount = Number(form.value.amount_paid) || 0;
  const isUsd = form.value.currency === "USD";
  const rate = Number(form.value.bcv_rate) || 0;
  const usd = isUsd ? amount : rate > 0 ? amount / rate : 0;
  const debt = Number(props.client?.debt) || 0;
  return { usd, remaining: Math.max(0, Math.round((debt - usd) * 100) / 100) };
});

const setCurrency = (currency) => {
  if (!currency || form.value.currency === currency) return;
  const rate = Number(form.value.bcv_rate) || Number(props.bcvRate) || 0;
  const amount = Number(form.value.amount_paid) || 0;
  if (rate > 0) {
    form.value.amount_paid =
      currency === "BS"
        ? Math.round(amount * rate * 100) / 100
        : Math.round((amount / rate) * 100) / 100;
  }
  form.value.currency = currency;
  const method = form.value.payment_method;
  if (method === "Cash_USD" || method === "Cash_BS") {
    form.value.payment_method = currency === "BS" ? "Cash_BS" : "Cash_USD";
  }
};

/** 手改汇率后，按新汇率重算「还清全部欠款需付多少 Bs」。 */
const onRateChange = () => {
  if (form.value.currency !== "BS") return;
  const rate = Number(form.value.bcv_rate) || 0;
  const debt = Number(props.client?.debt) || 0;
  if (rate > 0) form.value.amount_paid = Math.round(debt * rate * 100) / 100;
};

const submit = () => {
  if (form.value.amount_paid <= 0) {
    showToast(localize("Ingrese un monto válido"));
    return;
  }
  if (form.value.currency === "BS" && !(Number(form.value.bcv_rate) > 0)) {
    showToast(localize("Indique la tasa aplicada para cobrar en bolívares."));
    return;
  }
  emit("submit", {
    client_id: props.client?.id || null,
    client_name: props.client?.name,
    amount_paid: form.value.amount_paid,
    currency: form.value.currency,
    payment_method: form.value.payment_method,
    reference_no: form.value.reference_no,
    notes: form.value.notes,
    bcv_rate: Number(form.value.bcv_rate) || null,
  });
};
</script>
