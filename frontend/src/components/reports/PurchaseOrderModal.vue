<!-- 采购报表钻取：单张采购订单明细 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Detalle de orden de compra')"
    size="3xl"
    body-class="p-0"
    @close="$emit('close')"
  >
    <div class="flex max-h-[78vh] flex-col">
      <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line/60 px-5 py-4">
        <div>
          <p class="text-sm font-bold text-primary">
            {{ order?.po_no || "—" }}
            <span class="ml-2 text-xs font-semibold text-muted">{{ statusLabel }}</span>
          </p>
          <p class="mt-1 text-[11px] text-muted">
            {{ order?.supplier_name || "—" }}
            <span v-if="order?.created_at"> · {{ order.created_at }}</span>
          </p>
        </div>
        <div class="flex items-center gap-2">
          <AppButton variant="secondary" size="sm" :icon="Printer" :loading="printing" @click="printOrder">
            {{ $tv("Imprimir orden") }}
          </AppButton>
          <AppButton variant="ghost" size="sm" @click="$emit('close')">{{ $tv("Cerrar ventana") }}</AppButton>
        </div>
      </div>

      <div v-if="errorText" class="mx-5 mt-4 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
        {{ errorText }}
      </div>
      <div v-if="loading" class="px-5 py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>

      <template v-else-if="order">
        <div v-if="showFinances" class="grid grid-cols-2 gap-2 px-5 py-4 md:grid-cols-4">
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Total (USD)") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-primary">{{ formatMoney(order.total_amount_usd) }}</p>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Recibido (USD)") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-primary">{{ formatMoney(order.received_amount_usd) }}</p>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Pagado (USD)") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-primary">{{ formatMoney(order.paid_amount_usd) }}</p>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Por Pagar (USD)") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-primary">{{ formatMoney(payableAmount) }}</p>
          </div>
        </div>

        <div class="min-h-0 flex-1 overflow-auto px-5 pb-4">
          <BaseTable
            embedded
            :columns="columns"
            :data="rows"
            row-key="__row"
            min-width="min-w-[760px]"
            :empty-text="$tv('Sin líneas en esta orden')"
          >
            <template #cell-subtotal="{ row }">
              <span v-if="showFinances" class="font-mono tabular-nums">{{ formatMoney(row.subtotal) }}</span>
              <span v-else>—</span>
            </template>
          </BaseTable>
        </div>
      </template>
    </div>
  </BaseModal>
</template>

<script setup>
import { pdfPaperQuery } from "../../utils/print/pdfPaper";
import { computed, ref, watch } from "vue";
import { Printer } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { isDesktopShell, presentPdf } from "../../utils/print/pdf";
import { localize, useI18n } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  orderId: { type: [Number, String], default: null },
});
const emit = defineEmits(["close"]);
const { currentLang } = useI18n();

const loading = ref(false);
const printing = ref(false);
const errorText = ref("");
const order = ref(null);

const STATUS_KEYS = {
  PENDING: "Pendiente",
  PARTIALLY_RECEIVED: "Recibida parcial",
  RECEIVED: "Recibida",
  CANCELLED: "Cancelada",
};
const statusLabel = computed(() => localize(STATUS_KEYS[order.value?.status] || order.value?.status || "—"));

const columns = computed(() => {
  void currentLang.value;
  return [
    { key: "code", label: localize("Código"), kind: "code" },
    { key: "name", label: localize("Producto"), kind: "text" },
    { key: "quantity", label: localize("Cantidad"), kind: "int", align: "right" },
    { key: "received", label: localize("Recibido"), kind: "int", align: "right" },
    ...(showFinances.value
      ? [
          { key: "unit_price", label: localize("Precio Unit. (USD)"), kind: "money", align: "right" },
          { key: "subtotal", label: localize("Subtotal (USD)"), kind: "money", align: "right" },
        ]
      : []),
  ];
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

async function loadOrder() {
  if (!props.orderId) return;
  loading.value = true;
  errorText.value = "";
  order.value = null;
  try {
    const res = await apiFetch(`/api/purchase-orders/${props.orderId}`);
    if (!res.ok) throw new Error(await readApiError(res));
    order.value = await res.json();
  } catch (e) {
    errorText.value = e.message || "No se pudo cargar la orden";
  } finally {
    loading.value = false;
  }
}

async function printOrder() {
  if (!props.orderId || printing.value) return;
  printing.value = true;
  errorText.value = "";
  // 桌面壳不能 window.open；浏览器里先同步开空白页保住用户手势
  const win = isDesktopShell() ? null : window.open("", "_blank");
  try {
    const copy = showFinances.value ? "full" : "receipt";
    const res = await apiFetch(`/api/purchase-orders/${props.orderId}/pdf?copy=${copy}${pdfPaperQuery()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const url = URL.createObjectURL(await res.blob());
    presentPdf(url, { filename: `PO_${props.orderId}.pdf`, win });
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    if (win) win.close();
    errorText.value = e.message;
  } finally {
    printing.value = false;
  }
}

watch(
  () => [props.visible, props.orderId],
  ([visible]) => {
    if (visible) loadOrder();
  },
  { immediate: true },
);
</script>
