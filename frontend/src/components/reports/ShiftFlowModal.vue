<!-- 收银班次逐笔流水：后台报表钻取用 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Flujo de caja del turno')"
    size="3xl"
    body-class="p-0"
    @close="$emit('close')"
  >
    <div class="flex max-h-[78vh] flex-col">
      <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line/60 px-5 py-4">
        <div>
          <p class="text-sm font-bold text-primary">
            {{ $tv("Turno") }} #{{ shiftId }}
            <span v-if="shift" class="ml-2 text-xs font-semibold text-muted">
              {{ shift.status }} · {{ shift.operator || shift.opened_by || "—" }}
            </span>
          </p>
          <p v-if="shift" class="mt-1 text-[11px] text-muted">
            {{ shift.opened_at || "—" }} → {{ shift.closed_at || "—" }}
          </p>
        </div>
        <div class="flex items-center gap-2">
          <AppButton
            variant="secondary"
            size="sm"
            :icon="Printer"
            :loading="printing"
            @click="printFlow"
          >
            {{ $tv("Imprimir flujo") }}
          </AppButton>
          <AppButton variant="ghost" size="sm" @click="$emit('close')">
            {{ $tv("Cerrar ventana") }}
          </AppButton>
        </div>
      </div>

      <div v-if="errorText" class="mx-5 mt-4 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
        {{ errorText }}
      </div>

      <div v-if="loading" class="px-5 py-10 text-center text-sm text-muted">
        {{ $tv("Cargando...") }}
      </div>

      <template v-else-if="flow">
        <div class="grid grid-cols-2 gap-2 px-5 py-4 md:grid-cols-4 xl:grid-cols-7">
          <div v-for="item in totalCards" :key="item.key" class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ item.label }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-primary">{{ item.value }}</p>
          </div>
        </div>

        <div class="min-h-0 flex-1 overflow-auto px-5 pb-4">
          <BaseTable
            embedded
            :columns="columns"
            :data="rows"
            row-key="__row"
            min-width="min-w-[860px]"
            :empty-text="$tv('No hay movimientos en este turno')"
          >
            <template #cell-usd="{ row }">
              <span class="font-mono tabular-nums" :class="Number(row.usd) < 0 ? 'text-danger' : ''">
                {{ formatMoney(row.usd) }}
              </span>
            </template>
            <template #cell-bs="{ row }">
              <span class="font-mono tabular-nums" :class="Number(row.bs) < 0 ? 'text-danger' : ''">
                {{ formatBsAmount(row.bs) }}
              </span>
            </template>
          </BaseTable>
        </div>

        <div class="border-t border-line/60 px-5 py-3 text-[11px] text-muted">
          {{ $tv("Tasa BCV") }}: <span class="font-mono font-bold text-primary">{{ formatNumber(flow.rate) }}</span>
        </div>
      </template>
    </div>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Printer } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatBsAmount, formatMoney, formatNumber } from "../../utils/money";
import { localize, useI18n } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  shiftId: { type: [Number, String], default: null },
});
const emit = defineEmits(["close"]);
const { currentLang } = useI18n();

const loading = ref(false);
const printing = ref(false);
const errorText = ref("");
const data = ref(null);

const shift = computed(() => data.value?.shift || null);
const flow = computed(() => data.value?.flow || null);
const rows = computed(() =>
  (flow.value?.rows || []).map((row, index) => ({
    ...row,
    __row: `${row.sort}-${index}`,
    type_label: typeLabel(row.type),
  })),
);
const columns = computed(() => {
  void currentLang.value;
  return [
    { key: "time", label: localize("Hora"), kind: "text" },
    { key: "type_label", label: localize("Tipo"), kind: "text" },
    { key: "reference", label: localize("Referencia"), kind: "code" },
    { key: "detail", label: localize("Detalle del movimiento"), kind: "text" },
    { key: "usd", label: "USD", kind: "money", align: "right" },
    { key: "bs", label: "Bs", kind: "money", align: "right" },
  ];
});
const totalCards = computed(() => {
  const totals = flow.value?.totals || {};
  return [
    { key: "sales", label: localize("Ventas"), value: formatMoney(totals.sales_usd) },
    { key: "payments", label: localize("Cobros"), value: formatMoney(totals.payments_usd) },
    { key: "expenses", label: localize("Gastos"), value: formatMoney(totals.expenses_usd) },
    { key: "refunds", label: localize("Devoluciones"), value: formatMoney(totals.refunds_usd) },
    { key: "cash_in", label: localize("Entradas de efectivo"), value: formatMoney(totals.cash_in_usd) },
    { key: "cash_out", label: localize("Salidas de efectivo"), value: formatMoney(totals.cash_out_usd) },
    { key: "rate", label: localize("Tasa BCV"), value: formatNumber(flow.value?.rate) },
  ];
});

const TYPE_KEYS = {
  APERTURA: "Apertura de caja",
  VENTA: "Venta",
  DEVOLUCION: "Devolución",
  COBRO: "Cobro",
  GASTO: "Gasto",
  ENTRADA: "Entrada de efectivo",
  SALIDA: "Salida de efectivo",
};
function typeLabel(type) {
  return localize(TYPE_KEYS[type] || type);
}

async function loadFlow() {
  if (!props.shiftId) return;
  loading.value = true;
  errorText.value = "";
  data.value = null;
  try {
    const res = await apiFetch(`/api/pos/shifts/${props.shiftId}/flow`);
    if (!res.ok) throw new Error(await readApiError(res));
    data.value = await res.json();
  } catch (e) {
    errorText.value = e.message || "No se pudo cargar el flujo";
  } finally {
    loading.value = false;
  }
}

async function printFlow() {
  if (!props.shiftId || printing.value) return;
  printing.value = true;
  errorText.value = "";
  const win = window.open("", "_blank");
  try {
    const res = await apiFetch(`/api/pos/shifts/${props.shiftId}/flow.pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const url = URL.createObjectURL(await res.blob());
    if (win) win.location.href = url;
    else {
      const link = document.createElement("a");
      link.href = url;
      link.download = `flujo_z_${props.shiftId}.pdf`;
      link.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    if (win) win.close();
    errorText.value = e.message;
  } finally {
    printing.value = false;
  }
}

watch(
  () => [props.visible, props.shiftId],
  ([visible]) => {
    if (visible) loadFlow();
  },
  { immediate: true },
);
</script>
