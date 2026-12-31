<!-- 收银员本人班次历史：按当前登录账号隔离，可看逐笔流水并补打日结 -->
<template>
  <section class="space-y-3">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-wrap items-end gap-2">
        <BaseDateRange
          :start-date="startDate"
          :end-date="endDate"
          :include-all="false"
          :clearable="false"
          test-id="pos-shift-history-date"
          @update:startDate="startDate = $event || ''"
          @update:endDate="endDate = $event || ''"
          @change="loadHistory"
        />
        <AppButton variant="secondary" size="sm" @click="setToday">{{ $tv("Hoy") }}</AppButton>
      </div>
      <p class="text-[11px] text-muted">{{ $tv("Solo se muestran sus propios turnos") }}</p>
    </div>

    <div v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
      {{ errorText }}
    </div>

    <div class="overflow-hidden rounded-lg border border-line">
      <BaseTable
        embedded
        :columns="columns"
        :data="rows"
        row-key="id"
        min-width="min-w-[1000px]"
        :empty-text="$tv('No hay turnos en este período')"
        :is-row-active="isRowActive"
        @row-click="openFlow"
      >
        <template #cell-operator="{ row }">
          <span class="text-sm font-semibold text-primary">{{ row.operator || row.opened_by || "—" }}</span>
        </template>
        <template #cell-status="{ row }">
          <StatusBadge v-if="row.close_reason === 'TRASPASO'" type="warning">
            {{ $tv("Cierre parcial (traspaso)") }}
          </StatusBadge>
          <StatusBadge v-else :type="row.opening_float_pending ? 'warning' : row.status === 'OPEN' ? 'success' : 'gray'">
            {{ row.opening_float_pending ? $tv("Fondo pendiente") : row.status === "OPEN" ? $tv("Abierto") : row.status === "CLOSING" ? $tv("Cerrando…") : $tv("Cerrado") }}
          </StatusBadge>
        </template>
        <template #cell-opened_at="{ row }">
          <span class="font-mono text-xs tabular-nums text-secondary">{{ shortDate(row.opened_at) }}</span>
        </template>
        <template #cell-closed_at="{ row }">
          <span class="font-mono text-xs tabular-nums text-secondary">{{ row.status === "OPEN" ? "—" : shortDate(row.closed_at) }}</span>
        </template>
        <template #cell-total_revenue_usd="{ row }">
          <span class="font-mono tabular-nums font-semibold">{{ formatMoney(row.total_revenue_usd) }}</span>
        </template>
        <template #cell-difference_usd="{ row }">
          <span
            v-if="row.difference_usd !== null && row.difference_usd !== undefined"
            class="font-mono tabular-nums font-semibold"
            :class="Number(row.difference_usd) < 0 ? 'text-danger' : Number(row.difference_usd) > 0 ? 'text-success' : 'text-muted'"
          >
            {{ formatMoney(row.difference_usd) }}
          </span>
          <span v-else class="text-muted">—</span>
        </template>
        <template #cell-flow="{ row }">
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[12px] font-bold text-accent transition hover:bg-accent/10"
            @click.stop="openFlow(row)"
          >
            {{ isRowActive(row) ? $tv("Ocultar flujo") : $tv("Ver flujo") }}
            <ChevronDown :size="13" :class="isRowActive(row) ? 'rotate-180' : ''" />
          </button>
        </template>
      </BaseTable>
    </div>

    <div v-if="selectedId" class="rounded-xl border border-line bg-surface p-4">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <p class="text-[15px] font-black text-primary">{{ $tv("Turno") }} #{{ selectedId }}</p>
          <StatusBadge v-if="selectedRow?.close_reason === 'TRASPASO'" type="warning">
            {{ $tv("Cierre parcial (traspaso)") }}
          </StatusBadge>
          <StatusBadge v-else :type="selectedRow?.opening_float_pending ? 'warning' : selectedRow?.status === 'OPEN' ? 'success' : 'gray'">
            {{ selectedRow?.opening_float_pending ? $tv("Fondo pendiente") : selectedRow?.status === "OPEN" ? $tv("Abierto") : selectedRow?.status === "CLOSING" ? $tv("Cerrando…") : $tv("Cerrado") }}
          </StatusBadge>
          <span class="text-[11px] text-muted">
            {{ selectedCashier }} · {{ shortDate(selectedRow?.opened_at) }}
            <template v-if="selectedRow?.status !== 'OPEN'"> → {{ shortDate(selectedRow?.closed_at) }}</template>
          </span>
        </div>

        <div class="flex items-center gap-2">
          <span class="mr-1 text-[11px] text-muted">
            {{ $tv("Tasa BCV") }} <b class="font-mono text-primary">{{ flow ? formatNumber(flow.rate, 4) : "—" }}</b>
          </span>
          <AppButton variant="secondary" size="sm" :icon="Printer" :loading="printing" @click="printFlow(selectedId)">
            {{ $tv("Imprimir flujo") }}
          </AppButton>
          <AppButton
            variant="ghost"
            size="sm"
            icon-only
            :icon="X"
            :tooltip="$tv('Ocultar flujo')"
            @click="selectedId = null; flow = null"
          />
        </div>
      </div>

      <div v-if="flowLoading" class="py-8 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>
      <div v-else-if="flowError" class="mt-3 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
        {{ flowError }}
      </div>
      <template v-else-if="flow">
        <div
          v-if="flow.shift?.close_reason === 'TRASPASO'"
          data-testid="shift-partial-banner"
          class="mt-3 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs font-semibold text-secondary"
        >
          {{ $tv("Cierre parcial por traspaso de equipo: este turno no tiene arqueo; el conteo final se realiza en el turno que recibe la caja.") }}
        </div>
        <div
          v-if="flow.shift?.handover_from"
          data-testid="shift-handover-banner"
          class="mt-3 rounded-lg border border-accent/30 bg-accent/10 px-3 py-2 text-xs font-semibold text-secondary"
        >
          {{ $tv("Este turno continúa desde la caja") }}
          <b>{{ flow.shift.handover_from.terminal_id }}</b>
          (#{{ flow.shift.handover_from.id }}, {{ shortDate(flow.shift.handover_from.closed_at || flow.shift.handover_from.opened_at) }}).
        </div>
        <dl class="mt-3 grid grid-cols-3 gap-x-4 gap-y-2.5 border-y border-line py-3 md:grid-cols-6">
          <div v-for="item in totalCards" :key="item.key" class="min-w-0">
            <dt class="truncate text-[10px] font-semibold text-muted">{{ item.label }}</dt>
            <dd class="mt-0.5 font-mono text-[13px] font-bold tabular-nums text-primary">{{ item.value }}</dd>
          </div>
        </dl>

        <div class="mt-3">
          <div class="mb-2 flex items-center justify-between">
            <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Movimientos") }}</p>
            <p class="text-[11px] text-muted">{{ flowRows.length }} {{ $tv("registros") }}</p>
          </div>
          <div class="overflow-hidden rounded-lg border border-line bg-surface">
            <BaseTable
              embedded
              :columns="flowColumns"
              :data="flowRows"
              row-key="__row"
              min-width="min-w-[820px]"
              :empty-text="$tv('No hay movimientos en este turno')"
            >
              <template #cell-type_label="{ row }">
                <span class="inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold" :class="typeTone(row.type)">
                  {{ row.type_label }}
                </span>
              </template>
              <template #cell-detail="{ row }">
                <div class="min-w-0">
                  <p class="truncate text-xs font-semibold text-primary">{{ row.detail_main }}</p>
                  <p v-if="row.detail_extra" class="truncate text-[11px] text-muted">{{ row.detail_extra }}</p>
                </div>
              </template>
              <template #cell-usd="{ row }">
                <span class="font-mono tabular-nums font-semibold" :class="Number(row.usd) < 0 ? 'text-danger' : ''">
                  {{ formatMoney(row.usd) }}
                </span>
              </template>
              <template #cell-bs="{ row }">
                <span class="font-mono tabular-nums font-semibold" :class="Number(row.bs) < 0 ? 'text-danger' : ''">
                  {{ formatBsAmount(row.bs) }}
                </span>
              </template>
            </BaseTable>
          </div>
        </div>
      </template>
    </div>

  </section>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import { ChevronDown, Printer, X } from "lucide-vue-next";
import BaseTable from "../ui/BaseTable.vue";
import BaseDateRange from "../ui/BaseDateRange.vue";
import StatusBadge from "../ui/StatusBadge.vue";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatBsAmount, formatMoney, formatNumber } from "../../utils/money";
import { isDesktopShell, presentPdf } from "../../utils/print/pdf";
import { localize, useI18n } from "../../composables/useI18n";
import { usePrintAgent } from "../../composables/usePrintAgent";

const { printPdfBlob } = usePrintAgent();

const props = defineProps({
  active: { type: Boolean, default: false },
  visible: { type: Boolean, default: false },
});
const { currentLang } = useI18n();

const startDate = ref(daysAgo(29));
const endDate = ref(todayIso());
const loading = ref(false);
const errorText = ref("");
const rowsRaw = ref([]);
const selectedId = ref(null);
const selectedRow = ref(null);
const flow = ref(null);
const flowLoading = ref(false);
const flowError = ref("");
const printing = ref(false);
const detailRef = ref(null);

function todayIso() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
}
function daysAgo(days) {
  const base = new Date(`${todayIso()}T12:00:00`);
  base.setDate(base.getDate() - days);
  return base.toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
}
function setToday() {
  startDate.value = todayIso();
  endDate.value = todayIso();
  loadHistory();
}
function shortDate(value) {
  if (!value) return "—";
  const [datePart, timePart = ""] = String(value).split(" ");
  const parts = datePart.split("-");
  if (parts.length !== 3) return value;
  return `${parts[2]}/${parts[1]}/${parts[0].slice(2)} ${timePart.slice(0, 5)}`.trim();
}

const rows = computed(() =>
  rowsRaw.value.map((row) => ({
    ...row,
    flow: "",
  })),
);
const columns = computed(() => {
  void currentLang.value;
  return [
    { key: "id", label: localize("Turno"), kind: "code" },
    { key: "operator", label: localize("Cajero"), kind: "text" },
    { key: "status", label: localize("Estado"), kind: "text" },
    { key: "opened_at", label: localize("Apertura"), kind: "text" },
    { key: "closed_at", label: localize("Cierre"), kind: "text" },
    { key: "total_revenue_usd", label: localize("Ventas (USD)"), kind: "money", align: "right" },
    { key: "difference_usd", label: localize("Diferencia"), kind: "money", align: "right" },
    { key: "flow", label: "", kind: "text", align: "right" },
  ];
});

const isRowActive = (row) => String(row?.id ?? "") === String(selectedId.value ?? "");
const selectedCashier = computed(
  () => selectedRow.value?.operator || selectedRow.value?.opened_by || selectedRow.value?.closed_by || "—",
);
const totalCards = computed(() => {
  const totals = flow.value?.totals || {};
  return [
    { key: "sales", label: localize("Ventas"), value: formatMoney(totals.sales_usd) },
    { key: "payments", label: localize("Cobros"), value: formatMoney(totals.payments_usd) },
    { key: "expenses", label: localize("Gastos"), value: formatMoney(totals.expenses_usd) },
    { key: "refunds", label: localize("Devoluciones"), value: formatMoney(totals.refunds_usd) },
    { key: "cash_in", label: localize("Entradas de efectivo"), value: formatMoney(totals.cash_in_usd) },
    { key: "cash_out", label: localize("Salidas de efectivo"), value: formatMoney(totals.cash_out_usd) },
  ];
});
const flowRows = computed(() =>
  (flow.value?.rows || []).map((row, index) => {
    const parts = detailParts(row.detail);
    return {
      ...row,
      __row: `${row.sort}-${index}`,
      type_label: typeLabel(row.type),
      detail_main: parts.main,
      detail_extra: parts.extra,
    };
  }),
);
const flowColumns = computed(() => {
  void currentLang.value;
  return [
    { key: "time", label: localize("Hora"), kind: "text" },
    { key: "type_label", label: localize("Tipo"), kind: "text" },
    { key: "reference", label: localize("Referencia"), kind: "code" },
    { key: "detail", label: localize("Concepto"), kind: "text" },
    { key: "usd", label: "USD", kind: "money", align: "right" },
    { key: "bs", label: "Bs", kind: "money", align: "right" },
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
function typeTone(type) {
  return {
    VENTA: "bg-success/10 text-success",
    DEVOLUCION: "bg-danger/10 text-danger",
    COBRO: "bg-accent/10 text-accent",
    GASTO: "bg-warning/10 text-warning",
    ENTRADA: "bg-accent/10 text-accent",
    SALIDA: "bg-danger/10 text-danger",
    APERTURA: "bg-surface-raised text-muted",
  }[type] || "bg-surface-raised text-muted";
}
function detailParts(value) {
  const normalized = String(value || "")
    .replace(/Consumidor final|Cliente General/gi, "Cliente general")
    .trim();
  const [main, ...rest] = normalized.split(" · ");
  return {
    main: main || "—",
    extra: rest.join(" · "),
  };
}

async function loadHistory() {
  loading.value = true;
  errorText.value = "";
  try {
    const params = new URLSearchParams();
    if (startDate.value) params.set("start_date", startDate.value);
    if (endDate.value) params.set("end_date", endDate.value);
    const res = await apiFetch(`/api/pos/shifts/mine?${params.toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    rowsRaw.value = await res.json();
    if (selectedId.value && !rowsRaw.value.some((row) => String(row.id) === String(selectedId.value))) {
      selectedId.value = null;
      flow.value = null;
    }
  } catch (e) {
    errorText.value = e.message || localize("No se pudo cargar el historial");
  } finally {
    loading.value = false;
  }
}

async function openFlow(row) {
  if (!row?.id) return;
  if (isRowActive(row)) {
    selectedId.value = null;
    flow.value = null;
    return;
  }
  selectedId.value = row.id;
  selectedRow.value = row;
  flowLoading.value = true;
  flowError.value = "";
  flow.value = null;
  try {
    const res = await apiFetch(`/api/pos/shifts/${row.id}/flow`);
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    flow.value = payload.flow;
  } catch (e) {
    flowError.value = e.message || localize("No se pudo cargar el flujo");
  } finally {
    flowLoading.value = false;
    await nextTick();
    detailRef.value?.scrollIntoView({ block: "start", behavior: "smooth" });
  }
}

async function printFlow(shiftId) {
  if (!shiftId || printing.value) return;
  printing.value = true;
  flowError.value = "";
  // 桌面壳不能 window.open；浏览器里先同步开空白页保住用户手势
  const win = isDesktopShell() ? null : window.open("", "_blank");
  try {
    const res = await apiFetch(`/api/pos/shifts/${shiftId}/flow.pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const filename = `flujo_z_${shiftId}.pdf`;
    // 和订单 A4 同一条路：每次都先让本地代理尝试连接并静默出纸；
    // 桌面壳失败只报错，不再回退去弹系统打印框。
    try {
      await printPdfBlob(blob, filename);
      return;
    } catch (agentErr) {
      if (isDesktopShell()) throw agentErr;
      console.warn("Impresión A4 por agente falló, se abre vista previa:", agentErr);
    }
    const url = URL.createObjectURL(blob);
    presentPdf(url, { filename, win });
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    if (win) win.close();
    flowError.value = e.message;
  } finally {
    printing.value = false;
  }
}

watch(
  () => [props.active, props.visible],
  ([active, visible]) => {
    if (active && visible) loadHistory();
  },
  { immediate: true },
);
</script>
