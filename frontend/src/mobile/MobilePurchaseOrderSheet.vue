<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Detalle de orden de compra')"
    body-class="space-y-3 p-4"
    @close="emit('close')"
  >
    <div v-if="loading" class="space-y-3">
      <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="grid grid-cols-2 gap-2">
        <div v-for="i in 4" :key="i" class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
      <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
    </div>

    <div v-else-if="loadError" class="rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ loadError }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="refetch()">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <template v-else-if="order">
      <div class="rounded-xl border border-line bg-surface p-3">
        <div class="flex items-start justify-between gap-2">
          <p class="min-w-0 truncate font-mono text-sm font-black text-primary">{{ order.po_no || "—" }}</p>
          <MobileBadge tone="neutral">{{ statusLabel }}</MobileBadge>
        </div>
        <p class="mt-1 truncate text-[11px] text-muted">
          {{ order.supplier_name || "—" }}<span v-if="order.created_at"> · {{ order.created_at }}</span>
        </p>
      </div>

      <div v-if="showFinances" class="grid grid-cols-2 gap-2">
        <div class="rounded-xl border border-line bg-surface px-3 py-2.5">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Total (USD)") }}</p>
          <p class="mt-1 font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(order.total_amount_usd) }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface px-3 py-2.5">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Recibido (USD)") }}</p>
          <p class="mt-1 font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(order.received_amount_usd) }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface px-3 py-2.5">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Pagado (USD)") }}</p>
          <p class="mt-1 font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(order.paid_amount_usd) }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface px-3 py-2.5">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Por Pagar (USD)") }}</p>
          <p class="mt-1 font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(payableAmount) }}</p>
        </div>
      </div>

      <MobileEmpty v-if="rows.length === 0" :text="$tv('Sin líneas en esta orden')" />
      <div v-else class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div
          v-for="row in rows"
          :key="row.__row"
          class="border-b border-line/60 px-3 py-2.5 last:border-0"
        >
          <div class="flex items-start justify-between gap-2.5">
            <div class="min-w-0 flex-1">
              <p class="truncate font-mono text-[11px] font-bold text-accent">{{ row.code || "—" }}</p>
              <p class="mt-0.5 truncate text-xs font-bold text-primary">{{ row.name || "—" }}</p>
              <p class="mt-0.5 text-[10px] text-muted">
                {{ $tv("Cantidad") }}: {{ row.quantity }} · {{ $tv("Recibido") }}: {{ row.received }}
              </p>
            </div>
            <div v-if="showFinances" class="shrink-0 text-right">
              <p class="font-mono text-xs font-black tabular-nums text-primary">{{ formatMoney(row.subtotal) }}</p>
              <p class="mt-0.5 font-mono text-[10px] text-muted">{{ formatMoney(row.unit_price) }} / {{ $tv("Unidad") }}</p>
            </div>
          </div>
        </div>
      </div>
    </template>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { localize, useI18n } from "../composables/useI18n";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  orderId: { type: [Number, String], default: null },
});
const emit = defineEmits(["close"]);

const { currentLang } = useI18n();
const loading = ref(false);
const errorText = ref("");
const order = ref(null);
let loadSeq = 0;

const STATUS_KEYS = {
  PENDING: "Pendiente",
  PARTIALLY_RECEIVED: "Recibida parcial",
  RECEIVED: "Recibida",
  CANCELLED: "Cancelada",
};
const statusLabel = computed(() => {
  void currentLang.value;
  return localize(STATUS_KEYS[order.value?.status] || order.value?.status || "—");
});

function parseItems(raw) {
  try {
    const value = JSON.parse(raw || "[]");
    return Array.isArray(value) ? value : [];
  } catch (_) {
    return [];
  }
}

const rows = computed(() => {
  const items = parseItems(order.value?.items_json);
  const received = parseItems(order.value?.received_items_json);
  const receivedMap = new Map();
  for (const item of received) {
    const key = item.code || item.name;
    if (key) receivedMap.set(key, (receivedMap.get(key) || 0) + Number(item.quantity || 0));
  }
  return items.map((item, index) => {
    const quantity = Number(item.quantity || 0);
    const unitPrice = Number(item.unit_price || 0);
    const key = item.code || item.name;
    return {
      __row: `${index}-${key || "item"}`,
      code: item.code || "—",
      name: item.name || "—",
      quantity,
      received: receivedMap.get(key) || 0,
      unit_price: unitPrice,
      subtotal: quantity * unitPrice,
    };
  });
});

const showFinances = computed(
  () => order.value?.total_amount_usd !== undefined && order.value?.total_amount_usd !== null,
);
const payableAmount = computed(() => {
  const value = order.value?.payable_amount_usd;
  if (value !== undefined && value !== null) return value;
  const received = Number(order.value?.received_amount_usd || 0);
  if (received > 0) return received;
  return order.value?.status === "RECEIVED" ? Number(order.value?.total_amount_usd || 0) : 0;
});
const loadError = computed(() => errorText.value);

async function loadOrder() {
  const seq = ++loadSeq;
  if (!props.orderId) {
    order.value = null;
    return;
  }
  loading.value = true;
  errorText.value = "";
  order.value = null;
  try {
    const res = await apiFetch(`/api/purchase-orders/${props.orderId}`, { silent: true });
    if (seq !== loadSeq) return;
    if (!res.ok) {
      errorText.value = await readApiError(res);
      return;
    }
    const data = await res.json().catch(() => null);
    if (seq !== loadSeq) return;
    order.value = data;
  } catch (error) {
    if (seq !== loadSeq) return;
    errorText.value = localize("No se pudo cargar la orden");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}

const refetch = () => loadOrder();

watch(
  () => [props.open, props.orderId],
  ([open]) => {
    if (open) loadOrder();
    else {
      loadSeq += 1;
      loading.value = false;
    }
  },
  { immediate: true },
);
</script>
