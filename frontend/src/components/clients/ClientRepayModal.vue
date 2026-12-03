<!-- src/components/clients/ClientRepayModal.vue -->
<!-- 客户收款：欠款按美元记账，收 Bs 时由经手人确认这一笔实际用的汇率。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cobro de Deuda')"
    size="xl"
    body-class="p-4 sm:p-5"
    @close="$emit('close')"
  >
    <div class="space-y-4">
      <!-- 欠款：主视觉，右侧为本次折合美元 -->
      <div
        class="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 rounded-xl border border-line bg-surface-raised px-5 py-4"
      >
        <div class="min-w-0">
          <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">
            {{ $tv('Deuda') }}
          </div>
          <div class="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <span class="font-mono text-4xl font-extrabold leading-none tabular-nums text-danger">
              {{ formatMoney(client?.debt) }}
            </span>
            <span class="text-xs font-medium tabular-nums text-muted">
              (≈ {{ formatBsAmount((client?.debt || 0) * Number(form.bcv_rate || 0)) }})
            </span>
          </div>
        </div>
        <div class="text-right">
          <div class="text-[11px] font-semibold uppercase tracking-wide text-accent">
            {{ $tv('Equivalente USD') }}
          </div>
          <div class="mt-1 font-mono text-2xl font-bold leading-none tabular-nums text-accent">
            {{ formatMoney(preview.usd) }}
          </div>
        </div>
      </div>

      <!-- 收款方式切换 -->
      <div class="flex items-center justify-between gap-3">
        <span
          v-if="targetOrder"
          class="truncate rounded-md bg-accent-soft px-2 py-0.5 text-[11px] font-bold text-accent"
        >
          {{ targetOrder.order_no }} · {{ $tv('saldo') }} {{ formatMoney(targetOrder.unpaid_usd) }}
        </span>
        <span v-else class="text-xs font-semibold text-secondary">
          {{ form.mode === 'mixed' ? $tv('Pago mixto') : $tv('Cobro') }}
        </span>
        <AppButton
          variant="ghost"
          size="sm"
          data-testid="btn-toggle-mixed"
          @click="toggleMixed"
        >
          {{ form.mode === 'mixed' ? $tv('Pago único') : $tv('Pago mixto') }}
        </AppButton>
      </div>

      <!-- 单笔：金额 + 币种 + 汇率 -->
      <div v-if="form.mode === 'single'" class="grid gap-3 sm:grid-cols-2">
        <div class="min-w-0">
          <div class="mb-1.5 flex h-8 items-center justify-between gap-2">
            <span class="text-xs font-semibold text-secondary">{{ $tv('Monto a Cobrar') }}</span>
            <AppSegmented
              :model-value="form.currency"
              :items="currencyItems"
              @update:model-value="setCurrency"
            />
          </div>
          <BaseInput
            v-model.number="form.amount_paid"
            type="number"
            step="0.01"
            min="0"
            data-testid="input-repay-amount"
            class="font-mono !text-lg font-bold tabular-nums"
            :hint="`≈ ${formatMoney(preview.usd)}`"
          />
        </div>

        <div class="min-w-0">
          <div class="mb-1.5 flex h-8 items-center">
            <span class="text-xs font-semibold text-secondary">{{ $tv('Tasa aplicada (Bs / USD)') }}</span>
          </div>
          <BaseInput
            v-model.number="form.bcv_rate"
            type="number"
            step="0.01"
            min="0"
            data-testid="input-repay-rate"
            class="font-mono !text-lg font-bold tabular-nums"
            :hint="`${$tv('BCV hoy')} ${formatRate(bcvRate)}`"
            @change="onRateChange"
          />
        </div>
      </div>

      <!-- 混合支付：POS 同口径的收款行，每行方法 + 金额，币种由方法决定 -->
      <div v-else class="space-y-2">
        <div class="grid grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_2rem] items-center gap-2">
          <span class="text-[11px] font-semibold text-muted">{{ $tv('Método de Pago') }}</span>
          <span class="text-[11px] font-semibold text-muted">{{ $tv('Monto') }}</span>
          <span></span>
        </div>
        <div
          v-for="(row, index) in form.rows"
          :key="row.key"
          class="grid grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_2rem] items-center gap-2"
        >
          <BaseSelect v-model="row.method" :options="mixedMethods" />
          <div class="flex min-w-0 items-center gap-2">
            <BaseInput
              v-model.number="row.amount"
              type="number"
              step="0.01"
              min="0"
              :data-testid="`input-repay-split-${index}`"
              class="flex-1 font-mono !text-base font-bold tabular-nums"
            />
            <span class="w-20 shrink-0 whitespace-nowrap text-right font-mono text-[11px] font-semibold tabular-nums text-muted">
              {{ splitHint(row) }}
            </span>
          </div>
          <button
            type="button"
            class="flex h-10 w-8 items-center justify-center rounded-md text-muted transition-colors hover:bg-danger-soft hover:text-danger disabled:cursor-not-allowed disabled:opacity-30"
            :disabled="form.rows.length === 1"
            :title="$tv('Quitar')"
            @click="removeRow(index)"
          >
            <X :size="15" />
          </button>
        </div>
        <button
          type="button"
          class="w-full rounded-lg border border-dashed border-line py-2 text-xs font-bold text-muted transition-colors hover:border-accent hover:text-accent"
          data-testid="btn-add-split"
          @click="addRow"
        >
          + {{ $tv('Agregar forma de pago') }}
        </button>

        <div class="max-w-xs">
          <div class="mb-1.5 text-xs font-semibold text-secondary">
            {{ $tv('Tasa aplicada (Bs / USD)') }}
          </div>
          <BaseInput
            v-model.number="form.bcv_rate"
            type="number"
            step="0.01"
            min="0"
            data-testid="input-repay-rate"
            class="font-mono !text-lg font-bold tabular-nums"
            :hint="`${$tv('BCV hoy')} ${formatRate(bcvRate)}`"
          />
        </div>
      </div>

      <!-- 冲抵预览：这笔钱落到哪几张单上，默认 FIFO，可逐行手改 -->
      <div class="overflow-hidden rounded-lg border border-line">
        <div class="flex items-center justify-between gap-2 border-b border-line bg-surface-raised px-3 py-2">
          <span class="text-[11px] font-semibold uppercase tracking-wide text-muted">
            {{ $tv('Aplicación a facturas') }}
          </span>
          <div class="flex items-center gap-2">
            <span class="font-mono text-[11px] font-semibold tabular-nums text-muted">
              {{ formatMoney(allocTotal) }} / {{ formatMoney(receivableUsd) }}
            </span>
            <button
              v-if="allocRows.length"
              type="button"
              class="rounded-md border border-line px-2 py-0.5 text-[10px] font-bold text-muted transition-colors hover:border-accent hover:text-accent"
              @click="autoAllocate"
            >FIFO</button>
          </div>
        </div>
        <div v-if="openOrdersLoading && !allocRows.length" class="px-3 py-3 text-xs text-muted">
          {{ $tv('Cargando') }}…
        </div>
        <div v-else-if="!allocRows.length" class="px-3 py-3 text-xs text-muted">
          {{ $tv('Sin facturas pendientes: el cobro se aplica al saldo del cliente.') }}
        </div>
        <ul v-else class="max-h-52 divide-y divide-line overflow-y-auto">
          <li
            v-for="(row, index) in allocRows"
            :key="row.order_id"
            class="grid grid-cols-[minmax(0,1fr)_7rem] items-center gap-2 px-3 py-1.5"
          >
            <div class="min-w-0">
              <p class="truncate font-mono text-xs font-semibold text-primary">{{ row.order_no }}</p>
              <p class="truncate text-[10px] tabular-nums text-muted">
                {{ $tv('Saldo') }} {{ formatMoney(row.unpaid_usd) }}
                <span v-if="row.due_date"> · {{ row.due_date }}</span>
              </p>
            </div>
            <BaseInput
              v-model.number="row.amount"
              type="number"
              step="0.01"
              min="0"
              :max="row.unpaid_usd"
              :data-testid="`input-alloc-${index}`"
              class="font-mono !text-sm font-bold tabular-nums"
              @change="clampRow(row)"
            />
          </li>
        </ul>
      </div>

      <!-- 多收当场退现：这笔钱不进欠款，从钱箱原样退给客户 -->
      <div
        v-if="allocRows.length && changeUsd > 0.005"
        class="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-accent/40 bg-accent-soft px-3 py-2"
      >
        <div class="min-w-0">
          <p class="text-[11px] font-bold text-accent">{{ $tv('Vuelto') }}</p>
          <p class="font-mono text-sm font-bold tabular-nums text-accent">
            {{ formatMoney(changeUsd) }}
            <span v-if="changeMethod === 'CASH_BS'" class="text-[11px] font-medium">
              ≈ {{ formatBsAmount(changeUsd * rateOf(form.bcv_rate)) }}
            </span>
          </p>
        </div>
        <AppSegmented
          :model-value="changeMethod"
          :items="changeItems"
          class="shrink-0"
          @update:model-value="changeMethod = $event"
        />
      </div>

      <!-- 汇率快捷值：开票价 / BCV / paralelo，点一下即用 -->
      <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
        <div class="grid gap-2 sm:grid-cols-3">
          <button
            v-for="option in rateOptions"
            :key="option.key"
            type="button"
            class="flex flex-col items-start rounded-md border px-3 py-2 text-left transition-colors"
            :class="rateChipClass(option)"
            :disabled="option.disabled"
            :title="option.hint"
            :data-testid="`chip-rate-${option.key}`"
            @click="applyRate(option.value)"
          >
            <span class="text-[10px] font-semibold uppercase tracking-wide">
              {{ option.label }}
            </span>
            <span class="font-mono text-base font-bold leading-tight tabular-nums">
              {{ option.value > 0 ? formatRate(option.value) : $tv('Sin tasa') }}
            </span>
            <span v-if="option.meta" class="mt-0.5 text-[10px] font-medium opacity-80">
              {{ option.meta }}
            </span>
          </button>
        </div>
      </div>

      <!-- 收付信息 -->
      <div class="grid gap-3" :class="form.mode === 'single' ? 'sm:grid-cols-3' : 'sm:grid-cols-2'">
        <BaseSelect
          v-if="form.mode === 'single'"
          v-model="form.payment_method"
          :label="$tv('Método de Pago')"
          :options="paymentMethods"
        />
        <BaseInput
          v-model="form.reference_no"
          :label="$tv('Nro. Referencia')"
          :placeholder="$tv('Opcional')"
        />
        <BaseInput v-model="form.notes" :label="$tv('Notas')" :placeholder="$tv('Opcional')" />
      </div>

      <!-- 收款后余额 -->
      <div class="flex items-center justify-between rounded-lg border border-line bg-surface-raised px-4 py-3">
        <span class="text-[11px] font-semibold uppercase tracking-wide text-muted">
          {{ $tv('Saldo después del cobro') }}
        </span>
        <span
          class="font-mono text-lg font-bold tabular-nums"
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
import { X } from "lucide-vue-next";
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
  // paralelo（黑市价）：管理员/店长每日手填，收银员只读。is_today=false 时置灰。
  paraleloRate: { type: [Number, String], default: 0 },
  paraleloMeta: { type: Object, default: () => ({}) },
  // 从某张欠单发起收款时带进来：默认用该单开票汇率，并定向核销。
  targetOrder: { type: Object, default: null },
  // 该客户的未付单据：用来做冲抵预览，收银员能看到这笔钱具体冲哪几张单。
  openOrders: { type: Array, default: () => [] },
  openOrdersLoading: Boolean,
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

const CHANNELS = [
  { value: "CASH_USD", label: "Efectivo USD", currency: "USD" },
  { value: "CASH_BS", label: "Efectivo Bs.", currency: "BS" },
  { value: "PAGO_MOVIL", label: "Pago Móvil", currency: "BS" },
  { value: "CARD_POS", label: "Punto de Venta", currency: "BS" },
  {
    value: "TRANSFER_BS",
    label: "Transferencia Bs.",
    singleLabel: "Transferencia",
    currency: "BS",
  },
  { value: "ZELLE", label: "Zelle", currency: "USD" },
];

const normalizeChannel = (method) => {
  const value = String(method || "").trim().toUpperCase();
  return value === "BANK_TRANSFER" ? "TRANSFER_BS" : value;
};

const paymentMethods = computed(() =>
  CHANNELS.map((channel) => ({
    value: normalizeChannel(channel.value),
    label: localize(channel.singleLabel || channel.label),
  })),
);
const mixedMethods = computed(() =>
  CHANNELS.map((channel) => ({
    value: normalizeChannel(channel.value),
    label: localize(channel.label),
  })),
);
const isBsMethod = (method) =>
  CHANNELS.some(
    (channel) =>
      channel.value === normalizeChannel(method) && channel.currency === "BS",
  );

let rowSeq = 0;
const newRow = (method, amount = 0) => ({
  key: `row-${rowSeq++}`,
  method,
  amount,
});

const form = ref({
  mode: "single",
  amount_paid: 0,
  currency: "BS",
  payment_method: "CASH_BS",
  reference_no: "",
  notes: "",
  bcv_rate: 0,
  rows: [],
});

const rateOf = (value) => Number(value) || 0;

const rateOptions = computed(() => {
  const options = [];
  const orderRate = rateOf(props.targetOrder?.bcv_rate);
  if (orderRate > 0) {
    options.push({
      key: "order",
      label: localize("Tasa de la venta"),
      value: orderRate,
      hint: localize("Tasa con la que se abrió esta factura."),
      meta: props.targetOrder?.order_no || "",
      disabled: false,
    });
  }
  options.push({
    key: "bcv",
    label: localize("BCV hoy"),
    value: rateOf(props.bcvRate),
    hint: localize("Tasa oficial del día."),
    meta: props.bcvRateMeta?.stale ? localize("Desactualizada") : "",
    disabled: false,
  });
  const paralelo = rateOf(props.paraleloRate);
  const paraleloToday = props.paraleloMeta?.is_today === true;
  options.push({
    key: "paralelo",
    label: localize("Paralelo hoy"),
    value: paralelo,
    hint: paraleloToday
      ? localize("Precio paralelo registrado hoy.")
      : localize("Sin precio paralelo de hoy."),
    meta: paraleloToday
      ? [props.paraleloMeta?.operator, props.paraleloMeta?.date].filter(Boolean).join(" · ")
      : localize("Sin tasa"),
    disabled: !paraleloToday || paralelo <= 0,
  });
  return options;
});

const rateChipClass = (option) => {
  if (option.disabled) {
    return "border-line bg-surface text-muted opacity-60 cursor-not-allowed";
  }
  const active = Math.abs(rateOf(form.value.bcv_rate) - rateOf(option.value)) < 0.00005;
  return active
    ? "border-accent bg-accent-soft text-accent"
    : "border-line bg-surface text-primary hover:border-accent/50";
};

const applyRate = (value) => {
  const rate = rateOf(value);
  if (rate <= 0) return;
  form.value.bcv_rate = rate;
  // 单笔模式按新汇率重算应付 Bs；混合模式每行金额是实收，只换折算率。
  if (form.value.mode === "single") onRateChange();
};

const preview = computed(() => {
  const rate = rateOf(form.value.bcv_rate);
  let usd = 0;
  if (form.value.mode === "mixed") {
    usd = form.value.rows.reduce((sum, row) => {
      const amount = Number(row.amount) || 0;
      if (amount <= 0) return sum;
      return sum + (isBsMethod(row.method) ? (rate > 0 ? amount / rate : 0) : amount);
    }, 0);
    usd = Math.round(usd * 100) / 100;
  } else {
    const amount = Number(form.value.amount_paid) || 0;
    const isUsd = form.value.currency === "USD";
    usd = isUsd ? amount : rate > 0 ? amount / rate : 0;
  }
  const debt = Number(props.client?.debt) || 0;
  // 余额只减真正冲掉的部分：多收退回去的钱不进账。
  // 有单据时看分配表；没单据（期初欠款）才是收到多少冲多少。
  const applied = allocRows.value.length
    ? allocRows.value.reduce((sum, row) => sum + (Number(row.amount) || 0), 0)
    : Math.min(usd, debt);
  return {
    usd,
    remaining: Math.max(0, Math.round((debt - applied) * 100) / 100),
  };
});

/* ==================== 冲抵预览 ==================== */
const receivableUsd = computed(
  () => Math.round((Number(preview.value.usd) || 0) * 100) / 100,
);
const allocRows = ref([]);
const changeMethod = ref("CASH_USD");
const changeItems = [
  { value: "CASH_USD", label: "Efectivo $" },
  { value: "CASH_BS", label: "Efectivo Bs." },
];

const allocTotal = computed(
  () => Math.round(allocRows.value.reduce((sum, row) => sum + (Number(row.amount) || 0), 0) * 100) / 100,
);
const changeUsd = computed(
  () => Math.max(0, Math.round((receivableUsd.value - allocTotal.value) * 100) / 100),
);

/** 按 FIFO 重排：先冲最早到期的单，冲不下的就是找零。 */
const autoAllocate = () => {
  let left = receivableUsd.value;
  for (const row of allocRows.value) {
    const take = left > 0 ? Math.min(left, row.unpaid_usd) : 0;
    row.amount = Math.round(take * 100) / 100;
    left = Math.round((left - row.amount) * 100) / 100;
  }
};

/** 手改一行：不能超该单余额，也不能把总额顶过收到的钱。 */
const clampRow = (row) => {
  let amount = Math.round((Number(row.amount) || 0) * 100) / 100;
  amount = Math.max(0, Math.min(amount, row.unpaid_usd));
  const others = allocRows.value.reduce(
    (sum, item) => sum + (item === row ? 0 : Number(item.amount) || 0),
    0,
  );
  const maxThis = Math.max(0, Math.round((receivableUsd.value - others) * 100) / 100);
  row.amount = Math.min(amount, maxThis);
};

const loadAllocRows = () => {
  const orders = Array.isArray(props.openOrders) ? props.openOrders : [];
  const targetId = props.targetOrder?.id;
  // 从某张单发起收款时，这张单排最前，和按单收款的语义一致。
  const ordered = [...orders].sort((a, b) => {
    if (a.id === targetId) return -1;
    if (b.id === targetId) return 1;
    return 0;
  });
  allocRows.value = ordered.map((order) => ({
    order_id: order.id,
    order_no: order.order_no,
    due_date: (order.due_date || order.date || "").slice(0, 10),
    unpaid_usd: Math.round((Number(order.unpaid_usd) || 0) * 100) / 100,
    amount: 0,
  }));
  autoAllocate();
};

// 未付单据是异步拉回来的：到了就重建，不能停在空表。
watch(
  () => props.openOrders,
  () => {
    if (props.visible) loadAllocRows();
  },
);

// 收到多少变了就重排；手改过的会被覆盖，这是刻意的——
// 金额一改，之前的分配比例已经没有意义了。
watch(receivableUsd, () => {
  if (props.visible) autoAllocate();
});

const splitHint = (row) => {
  const amount = Number(row.amount) || 0;
  const rate = rateOf(form.value.bcv_rate);
  if (amount <= 0) return "";
  // 只给 Bs 行标折合美元：收银员要判断这一行抵掉多少欠款。
  // 美元行再加一个 Bs 折算只会把行尾挤爆，没有决策价值。
  if (!isBsMethod(row.method)) return "";
  return rate > 0 ? `≈ ${formatMoney(amount / rate)}` : localize("Indique la tasa");
};

const toggleMixed = () => {
  const rate = rateOf(form.value.bcv_rate);
  let baseUsd = preview.value.usd;
  if (form.value.mode === "single") {
    const amount = Number(form.value.amount_paid) || 0;
    baseUsd = form.value.currency === "USD" ? amount : rate > 0 ? amount / rate : 0;
  }
  if (form.value.mode === "single") {
    // 切到混合：起一行 Bs 现金，金额带当前这笔的等值 Bs。
    form.value.rows = [newRow("CASH_BS", rate > 0 ? Math.round(baseUsd * rate * 100) / 100 : 0)];
    form.value.mode = "mixed";
  } else {
    // 切回单笔：把混合合计折成美元，省得重填。
    form.value.mode = "single";
    form.value.currency = "USD";
    form.value.amount_paid = Math.round(baseUsd * 100) / 100;
    form.value.payment_method = "CASH_USD";
  }
};

const addRow = () => {
  form.value.rows.push(newRow("CASH_USD", 0));
};

const removeRow = (index) => {
  if (form.value.rows.length === 1) return;
  form.value.rows.splice(index, 1);
};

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
  if (method === "CASH_USD" || method === "CASH_BS") {
    form.value.payment_method = currency === "BS" ? "CASH_BS" : "CASH_USD";
  }
};

/** 手改汇率后，单笔 Bs 金额按新汇率重算；USD 金额不动。 */
const onRateChange = () => {
  if (form.value.mode !== "single" || form.value.currency !== "BS") return;
  const rate = Number(form.value.bcv_rate) || 0;
  if (rate <= 0) return;
  const debt = Number(props.client?.debt) || 0;
  const orderUnpaid = Number(props.targetOrder?.unpaid_usd) || 0;
  const baseUsd = orderUnpaid > 0 ? orderUnpaid : debt;
  form.value.amount_paid = Math.round(baseUsd * rate * 100) / 100;
};

/** 打开时定默认值：按单来就带该单开票价，否则今天 BCV。 */
watch(
  () => props.visible,
  (open) => {
    if (!open) return;
    const bcv = rateOf(props.bcvRate);
    const orderRate = rateOf(props.targetOrder?.bcv_rate);
    const rate = orderRate > 0 ? orderRate : bcv;
    const debt = Number(props.client?.debt) || 0;
    const orderUnpaid = Number(props.targetOrder?.unpaid_usd) || 0;
    const baseUsd = orderUnpaid > 0 ? orderUnpaid : debt;
    const useBs = rate > 0 && (orderRate > 0 || props.bcvRateMeta?.stale !== true);
    form.value = {
      mode: "single",
      amount_paid: useBs ? Math.round(baseUsd * rate * 100) / 100 : baseUsd,
      currency: useBs ? "BS" : "USD",
      payment_method: useBs ? "CASH_BS" : "CASH_USD",
      reference_no: "",
      notes: "",
      bcv_rate: rate,
      rows: [newRow("CASH_BS", useBs ? Math.round(baseUsd * rate * 100) / 100 : 0)],
    };
    changeMethod.value = "CASH_USD";
    loadAllocRows();
  },
  { immediate: true },
);

const submit = () => {
  const rate = Number(form.value.bcv_rate) || 0;
  const payload = {
    client_id: props.client?.id || null,
    client_name: props.client?.name,
    reference_no: form.value.reference_no,
    notes: form.value.notes,
    bcv_rate: rate || null,
  };
  if (props.targetOrder?.id) payload.target_order_id = props.targetOrder.id;

  // 有未付单据就明确告诉后端「这笔钱冲哪几张」，剩下的才是找零。
  if (allocRows.value.length) {
    payload.allocations = allocRows.value
      .filter((row) => Number(row.amount) > 0)
      .map((row) => ({ order_id: row.order_id, amount_usd: Number(row.amount) }));
    if (changeUsd.value > 0.005) payload.change_method = changeMethod.value;
  }

  if (form.value.mode === "mixed") {
    const splits = form.value.rows
      .filter((row) => Number(row.amount) > 0)
      .map((row) => ({
        method: normalizeChannel(row.method),
        amount: Number(row.amount),
        currency: isBsMethod(row.method) ? "BS" : "USD",
      }));
    if (!splits.length) {
      showToast(localize("Ingrese un monto válido"));
      return;
    }
    if (splits.some((split) => split.currency === "BS") && !(rate > 0)) {
      showToast(localize("Indique la tasa aplicada para cobrar en bolívares."));
      return;
    }
    payload.splits = splits;
    payload.payment_method = "Pago_Mixto";
    payload.currency = "USD";
  } else {
    if (form.value.amount_paid <= 0) {
      showToast(localize("Ingrese un monto válido"));
      return;
    }
    if (form.value.currency === "BS" && !(rate > 0)) {
      showToast(localize("Indique la tasa aplicada para cobrar en bolívares."));
      return;
    }
    payload.amount_paid = form.value.amount_paid;
    payload.currency = form.value.currency;
    payload.payment_method = normalizeChannel(form.value.payment_method);
  }

  emit("submit", payload);
};
</script>
