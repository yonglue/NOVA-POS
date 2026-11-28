<template>
  <div class="w-full min-w-0 space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <AppSegmented
        :model-value="activeTab"
        :items="cashTabs"
        size="md"
        :aria-label="$tv('Cierre de caja tabs')"
        @update:model-value="(value) => (activeTab = value)"
      />
      <p v-if="current" class="text-xs text-muted">
        {{ $tv("Tasa BCV") }}:
        <span class="font-mono font-bold text-primary">{{ formatNumber(current.cash?.bcv_rate || 0, 2) }}</span>
      </p>
    </div>

    <div v-if="activeTab === 'close'" class="space-y-6">
      <div v-if="loading" class="rounded-xl border border-line bg-surface p-10 text-center text-sm text-muted">
        {{ $tv("Cargando caja del día...") }}
      </div>

      <div
        v-else-if="current"
        class="grid grid-cols-1 gap-6 items-start xl:grid-cols-[minmax(0,1.08fr)_minmax(0,0.92fr)]"
      >
        <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
          <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
            <div>
              <p
                class="text-[11px] font-bold uppercase tracking-wide"
                :class="isClosed ? 'text-success' : 'text-accent'"
              >
                {{ isClosed ? $tv("Caja cerrada") : $tv("Caja del día") }}
                <span class="text-muted">#{{ current.shift.id }}</span>
              </p>
              <h2 class="mt-1 text-xl font-black text-primary">
                {{ isClosed ? $tv("Cierre guardado") : $tv("Cuente el efectivo al final del día") }}
              </h2>
              <p class="mt-1 text-xs text-muted">
                {{ $tv("Apertura") }}: {{ current.shift.opened_at || "-" }}
                <span v-if="isClosed"> · {{ $tv("Cierre") }}: {{ current.shift.closed_at || "-" }}</span>
              </p>
            </div>
            <span
              class="rounded-full px-3 py-1 text-[10px] font-black uppercase tracking-wide"
              :class="isClosed ? 'bg-success/10 text-success' : 'bg-accent/10 text-accent'"
            >
              {{ isClosed ? $tv("Cerrada") : $tv("Abierta") }}
            </span>
          </div>

          <div
            v-if="current.stale && !isClosed"
            class="mt-4 rounded-lg border border-warning/40 bg-warning/10 px-4 py-3 text-xs text-warning"
          >
            {{ $tv("Esta caja viene de un día anterior sin cerrar. Ciérrela antes de continuar con el nuevo día.") }}
          </div>

          <div class="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Efectivo esperado USD") }}</p>
              <p class="mt-1 font-mono text-2xl font-black text-primary">{{ formatMoney(cash.expected_usd) }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Efectivo esperado Bs") }}</p>
              <p class="mt-1 font-mono text-2xl font-black text-primary">Bs {{ formatNumber(cash.expected_bs, 2) }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Diferencia USD") }}</p>
              <p class="mt-1 font-mono text-2xl font-black" :class="diffClass">
                {{ diff === null ? "—" : signedMoney(diff) }}
              </p>
            </div>
          </div>

          <div class="mt-5 rounded-lg border border-line p-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p class="text-xs font-bold uppercase text-muted">{{ $tv("Fondo inicial") }}</p>
                <p class="mt-1 font-mono text-sm text-secondary">
                  {{ formatMoney(current.shift.opening_float_usd) }} + Bs {{ formatNumber(current.shift.opening_float_bs, 2) }}
                </p>
              </div>
              <p class="max-w-md text-[11px] leading-relaxed text-muted">
                {{ $tv("Se arrastra automáticamente el efectivo que quedó en la última caja cerrada. Si no hay historial, inicia en 0.") }}
              </p>
            </div>
          </div>

          <div v-if="!isClosed" class="mt-5 space-y-4">
            <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <BaseLabel>{{ $tv("Efectivo real USD") }}</BaseLabel>
                <BaseInput
                  v-model.number="actualUsd"
                  type="number"
                  step="0.01"
                  min="0"
                  placeholder="0.00"
                  class="!h-12 text-right font-mono text-lg"
                  data-testid="daily-cash-actual-usd"
                />
              </div>
              <div>
                <BaseLabel>{{ $tv("Efectivo real Bs") }}</BaseLabel>
                <BaseInput
                  v-model.number="actualBs"
                  type="number"
                  step="0.01"
                  min="0"
                  placeholder="0.00"
                  class="!h-12 text-right font-mono text-lg"
                  data-testid="daily-cash-actual-bs"
                />
              </div>
            </div>

            <div>
              <BaseLabel>{{ $tv("Nota / motivo de diferencia") }}</BaseLabel>
              <BaseInput
                v-model="differenceReason"
                :placeholder="$tv('Obligatorio si hay faltante o sobrante')"
                :class="needsReason ? 'border-danger' : ''"
                data-testid="daily-cash-difference-reason"
              />
            </div>

            <div>
              <BaseLabel>{{ $tv("Observaciones") }}</BaseLabel>
              <BaseInput
                v-model="note"
                :placeholder="$tv('Opcional: novedades del día, cambio de turno, etc.')"
                data-testid="daily-cash-notes"
              />
            </div>

            <AppButton
              variant="primary"
              size="lg"
              block
              write-action
              :loading="closing"
              :disabled="!canClose"
              data-testid="daily-cash-close-btn"
              @click="closeCash"
            >
              {{ closing ? $tv("Guardando...") : $tv("Cerrar caja y guardar") }}
            </AppButton>
            <p class="text-[11px] text-muted text-center">
              {{ $tv("Solo se compara el efectivo USD/Bs. Tarjetas, transferencias y crédito se controlan fuera de la caja.") }}
            </p>
          </div>

          <div v-else class="mt-5 space-y-4">
            <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div class="rounded-lg border border-line bg-surface-raised p-4">
                <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Efectivo real USD") }}</p>
                <p class="mt-1 font-mono text-xl font-black text-primary">{{ formatMoney(cash.actual_usd) }}</p>
              </div>
              <div class="rounded-lg border border-line bg-surface-raised p-4">
                <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Efectivo real Bs") }}</p>
                <p class="mt-1 font-mono text-xl font-black text-primary">Bs {{ formatNumber(cash.actual_bs, 2) }}</p>
              </div>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised p-4 space-y-2">
              <p class="text-xs font-bold uppercase text-muted">{{ $tv("Notas del cierre") }}</p>
              <p class="text-sm text-primary">{{ current.shift.difference_reason || $tv("Sin diferencia") }}</p>
              <p v-if="current.shift.notes" class="text-xs text-muted">{{ current.shift.notes }}</p>
            </div>
            <AppButton variant="secondary" size="lg" block :icon="FileText" @click="openPdf(current.shift.id)">
              {{ $tv("Ver PDF del cierre") }}
            </AppButton>
            <p class="text-[11px] text-muted text-center">
              {{ $tv("La caja queda bloqueada. El próximo día se abre sola al entrar al POS o a Cierre de caja.") }}
            </p>
          </div>
        </section>

        <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
          <div class="border-b border-line pb-4">
            <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Resumen del día") }}</p>
            <h3 class="mt-1 text-lg font-black text-primary">{{ $tv("Ventas, cobros y cartera") }}</h3>
          </div>

          <div class="mt-4 space-y-3">
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Ventas retail") }}</span>
              <span class="font-mono font-bold text-primary">{{ formatMoney(day.retail_sales_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Ventas mayor") }}</span>
              <span class="font-mono font-bold text-primary">{{ formatMoney(day.wholesale_sales_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Ventas a crédito del día") }}</span>
              <span class="font-mono font-bold text-warning">{{ formatMoney(day.wholesale_credit_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Cobros de crédito") }}</span>
              <span class="font-mono font-bold text-success">{{ formatMoney(day.collections_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Cuentas por cobrar") }}</span>
              <span class="font-mono font-bold text-primary">{{ formatMoney(day.receivables_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Gastos") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(day.expenses_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="text-secondary">{{ $tv("Devoluciones") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(day.refunds_usd) }}</span>
            </div>
            <div class="flex items-center justify-between gap-3 border-t border-line pt-3 mt-1">
              <span class="font-bold text-primary">{{ $tv("Ventas totales") }}</span>
              <span class="font-mono text-lg font-black text-primary">{{ formatMoney(day.total_sales_usd) }}</span>
            </div>
          </div>

          <div class="mt-5 rounded-lg border border-line bg-surface-raised p-4">
            <p class="text-xs font-bold text-primary">{{ $tv("Ventas a crédito no entran a la caja") }}</p>
            <p class="mt-1 text-[11px] leading-relaxed text-muted">
              {{ $tv("La venta mayor fiada aumenta la cartera, no el efectivo. Solo entra a la caja cuando el cliente paga y elige efectivo.") }}
            </p>
          </div>
        </section>
      </div>

      <div v-else class="rounded-xl border border-dashed border-line bg-surface p-10 text-center text-sm text-muted">
        {{ $tv("No se pudo cargar la caja del día.") }}
      </div>
    </div>

    <div v-if="activeTab === 'history'" class="rounded-xl border border-line bg-surface p-6 shadow-sm">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 class="text-lg font-black text-primary">{{ $tv("Historial de cierres") }}</h3>
          <p class="mt-1 text-xs text-muted">{{ $tv("Cada fila es un día cerrado; el PDF queda archivado.") }}</p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <BaseDateRange v-model:start-date="historyStartDate" v-model:end-date="historyEndDate" />
          <AppButton variant="secondary" size="md" :icon="Search" @click="fetchHistory">
            {{ $tv("Filtrar") }}
          </AppButton>
        </div>
      </div>

      <div class="mt-5 overflow-x-auto">
        <BaseTable
          :columns="historyColumns"
          :data="historyRecords"
          embedded
          min-width="min-w-[840px]"
          :empty-text="$tv('No hay cierres registrados')"
          :empty-icon="ClipboardList"
        >
          <template #cell-closed_at="{ row }">
            <span class="font-mono text-xs text-secondary">{{ row.closed_at || "-" }}</span>
          </template>
          <template #cell-operator="{ row }">
            <span class="font-bold text-primary">{{ row.operator || row.closed_by || "-" }}</span>
          </template>
          <template #cell-expected="{ row }">
            <span class="font-mono text-secondary">{{ formatMoney(row.system_cash_usd) }}</span>
          </template>
          <template #cell-actual="{ row }">
            <span class="font-mono font-bold text-primary">{{ formatMoney(row.actual_cash_usd) }}</span>
          </template>
          <template #cell-diff="{ row }">
            <span class="font-mono font-bold" :class="historyDiff(row) < -0.01 ? 'text-danger' : 'text-success'">
              {{ historyDiff(row) > 0 ? "+" : "" }}{{ formatMoney(historyDiff(row)) }}
            </span>
          </template>
          <template #cell-notes="{ row }">
            <span class="block max-w-[20rem] truncate text-xs text-muted" :title="row.notes">
              {{ row.difference_reason || row.notes || "-" }}
            </span>
          </template>
          <template #cell-actions="{ row }">
            <AppButton
              variant="secondary"
              size="xs"
              icon-only
              :icon="FileText"
              :tooltip="$tv('Ver PDF del cierre')"
              @click="openPdf(row.id)"
            />
          </template>
        </BaseTable>
      </div>
    </div>

    <PdfPreviewModal
      v-model:visible="pdfVisible"
      :src="pdfUrl"
      :title="pdfTitle"
      :filename="pdfName"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseLabel from "./ui/BaseLabel.vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import { ClipboardList, FileText, Search } from "lucide-vue-next";
import { formatMoney, formatNumber } from "../utils/money";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { localize } from "../composables/useI18n";

const { showToast } = useNotifications();

const activeTab = ref("close");
const current = ref(null);
const loading = ref(false);
const closing = ref(false);
const actualUsd = ref(null);
const actualBs = ref(null);
const differenceReason = ref("");
const note = ref("");

const cash = computed(() => current.value?.cash || {});
const day = computed(() => current.value?.day || {});
const isClosed = computed(() => Boolean(current.value?.closed));
const diff = computed(() => {
  if (isClosed.value) return Number(cash.value.difference_usd ?? 0);
  if (actualUsd.value === null || actualUsd.value === "" || actualBs.value === null || actualBs.value === "") return null;
  const rate = Number(cash.value.bcv_rate || 0) || 1;
  return round2(
    (Number(actualUsd.value) || 0) - Number(cash.value.expected_usd || 0)
      + ((Number(actualBs.value) || 0) - Number(cash.value.expected_bs || 0)) / rate,
  );
});
const diffClass = computed(() =>
  diff.value === null ? "text-muted" : Math.abs(diff.value) < 0.01 ? "text-success" : "text-danger",
);
const needsReason = computed(() => diff.value !== null && Math.abs(diff.value) > 0.01 && !differenceReason.value.trim());
const canClose = computed(
  () => current.value && !isClosed.value && diff.value !== null && !needsReason.value && !closing.value,
);

const cashTabs = computed(() => [
  { value: "close", label: localize("Caja del día") },
  { value: "history", label: localize("Historial") },
]);

const historyColumns = computed(() => [
  { key: "closed_at", label: localize("Fecha / Hora"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Operador"), headerClass: "px-3", cellClass: "px-3" },
  { key: "expected", label: localize("Esperado USD"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: localize("Real USD"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "notes", label: localize("Notas"), headerClass: "px-3", cellClass: "px-3" },
  { stickyRight: true, key: "actions", label: "", align: "center", headerClass: "px-3 w-16", cellClass: "px-3" },
]);

const historyRecords = ref([]);
const historyStartDate = ref("");
const historyEndDate = ref("");
const pdfVisible = ref(false);
const pdfUrl = ref("");
const pdfTitle = ref("");
const pdfName = ref("");

const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;
const signedMoney = (value) => `${Number(value) > 0 ? "+" : ""}${formatMoney(value)}`;

function resetCount() {
  actualUsd.value = null;
  actualBs.value = null;
  differenceReason.value = "";
  note.value = "";
}

async function fetchCurrent() {
  loading.value = true;
  try {
    const res = await apiFetch("/api/pos/cash-close");
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    resetCount();
    if (current.value?.closed) {
      actualUsd.value = Number(current.value.cash?.actual_usd || 0);
      actualBs.value = Number(current.value.cash?.actual_bs || 0);
      differenceReason.value = current.value.shift?.difference_reason || "";
    }
  } catch (e) {
    current.value = null;
    showToast(e.message || "No se pudo cargar la caja del día", "error");
  } finally {
    loading.value = false;
  }
}

async function closeCash() {
  if (!canClose.value) return;
  closing.value = true;
  try {
    const res = await apiFetch("/api/pos/cash-close/close", {
      method: "POST",
      body: JSON.stringify({
        actual_cash_usd: Number(actualUsd.value) || 0,
        actual_cash_bs: Number(actualBs.value) || 0,
        difference_reason: Math.abs(diff.value) > 0.01 ? differenceReason.value.trim() : "",
        notes: note.value.trim(),
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    showToast(localize("Cierre de caja guardado"), "success");
    await fetchHistory();
    if (current.value?.shift?.id) openPdf(current.value.shift.id);
  } catch (e) {
    showToast(e.message || "No se pudo cerrar la caja", "error");
  } finally {
    closing.value = false;
  }
}

async function fetchHistory() {
  try {
    const params = new URLSearchParams({ status: "CLOSED" });
    if (historyStartDate.value) params.set("start_date", historyStartDate.value);
    if (historyEndDate.value) params.set("end_date", historyEndDate.value);
    const res = await apiFetch(`/api/pos/shift-records?${params.toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    historyRecords.value = await res.json();
  } catch (e) {
    historyRecords.value = [];
    showToast(e.message || "No se pudo cargar el historial", "error");
  }
}

function historyDiff(record) {
  const rate = Number(record.bcv_rate_snapshot || 0) || 1;
  return round2(
    Number(record.actual_cash_usd || 0) - Number(record.system_cash_usd || 0)
      + (Number(record.actual_cash_bs || 0) - Number(record.system_cash_bs || 0)) / rate,
  );
}

async function openPdf(recordId) {
  try {
    const res = await apiFetch(`/api/pos/shift-records/${recordId}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    if (!(res.headers.get("content-type") || "").includes("pdf")) {
      throw new Error("El cierre no se generó (respuesta no PDF).");
    }
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `cierre_caja_${recordId}.pdf`;
    pdfTitle.value = `${localize("Cierre de caja")} Z-${recordId}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el PDF", "error");
  }
}

onMounted(() => {
  fetchCurrent();
  fetchHistory();
});
</script>
