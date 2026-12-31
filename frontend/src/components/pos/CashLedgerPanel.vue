<template>
  <div class="space-y-4" data-testid="cash-ledger-panel">
    <section class="rounded-xl border border-line bg-surface p-4 shadow-sm md:p-5">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <h3 class="erp-card-title">{{ $tv("Gaveta") }}</h3>
          <p class="mt-1 text-xs text-muted">{{ $tv("Entradas, salidas y cierres de todas las cajas") }}</p>
        </div>
      </div>

      <div class="mt-4 flex flex-wrap items-center gap-2">
        <div class="w-[220px] shrink-0">
          <BaseSearchInput
            v-model="queryFilter"
            :placeholder="$tv('Buscar cajero o nota')"
          />
        </div>

        <BaseDateRange v-model:start-date="startDate" v-model:end-date="endDate" />

        <select v-model="terminalFilter" class="h-10 min-w-[150px] rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
          <option value="">{{ $tv("Todos") }} · {{ $tv("Estación") }}</option>
          <option v-for="item in facets.terminals" :key="item.value" :value="item.value">{{ item.label }}</option>
        </select>

        <select v-model="operatorFilter" class="h-10 min-w-[140px] rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
          <option value="">{{ $tv("Todos") }} · {{ $tv("Cajero") }}</option>
          <option v-for="item in facets.operators" :key="item.value" :value="item.value">{{ item.label }}</option>
        </select>

        <select v-model="typeFilter" class="h-10 min-w-[120px] rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
          <option value="">{{ $tv("Todos") }} · {{ $tv("Tipo") }}</option>
          <option value="CASH_IN">{{ $tv("Entrada") }}</option>
          <option value="CASH_OUT">{{ $tv("Salida") }}</option>
        </select>

        <select v-model="categoryFilter" class="h-10 min-w-[150px] rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
          <option value="">{{ $tv("Todos") }} · {{ $tv("Motivo") }}</option>
          <option v-for="item in CASH_MOVEMENT_CATEGORIES" :key="item.value" :value="item.value">
            {{ $tv(item.label) }}
          </option>
        </select>

        <select v-model="currencyFilter" class="h-10 min-w-[130px] rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
          <option value="">{{ $tv("Todos") }} · {{ $tv("Moneda (USD/Bs)") }}</option>
          <option value="USD">USD</option>
          <option value="BS">Bs</option>
        </select>

        <select v-model="statusFilter" class="h-10 min-w-[130px] rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent">
          <option value="">{{ $tv("Todos") }} · {{ $tv("Estado") }}</option>
          <option value="OPEN">{{ $tv("En curso") }}</option>
          <option value="CLOSED">{{ $tv("Cerrados") }}</option>
        </select>

        <label class="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary">
          <input v-model="onlyDifference" type="checkbox" class="h-4 w-4 rounded border-line-strong text-accent focus:ring-0" />
          {{ $tv("Solo con diferencia") }}
        </label>

        <AppButton variant="secondary" size="md" :icon="Search" :loading="loading" data-testid="cash-ledger-filter" @click="fetchLedger">
          {{ $tv("Filtrar") }}
        </AppButton>
        <AppButton variant="secondary" size="md" :icon="Download" :loading="exporting" :tooltip="$tv('Exportar vista actual a CSV')" data-testid="cash-ledger-export" @click="exportCsv">
          CSV
        </AppButton>
        <AppButton variant="ghost" size="md" :disabled="loading || exporting" @click="resetFilters">
          {{ $tv("Limpiar") }}
        </AppButton>
      </div>

      <p v-if="error" class="mt-3 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger" data-testid="cash-ledger-error">
        {{ error }}
      </p>

      <div v-if="loading && !ledger" class="mt-4 rounded-lg border border-dashed border-line bg-surface-raised px-4 py-10 text-center text-sm text-muted">
        {{ $tv("Cargando...") }}
      </div>

      <template v-else-if="ledger">
        <div class="mt-4 grid grid-cols-2 gap-2 lg:grid-cols-4">
          <div class="rounded-lg border border-line bg-surface-raised px-3 py-2.5" data-testid="cash-ledger-entries">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Entradas de efectivo") }}</p>
            <p class="mt-1 font-mono text-base font-black tabular-nums text-success">{{ formatMoney(summary.entries_usd) }}</p>
            <p class="font-mono text-xs font-bold tabular-nums text-secondary">{{ formatBsAmount(summary.entries_bs) }}</p>
          </div>
          <div class="rounded-lg border border-line bg-surface-raised px-3 py-2.5" data-testid="cash-ledger-exits">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Salidas de efectivo") }}</p>
            <p class="mt-1 font-mono text-base font-black tabular-nums text-danger">{{ formatMoney(summary.exits_usd) }}</p>
            <p class="font-mono text-xs font-bold tabular-nums text-secondary">{{ formatBsAmount(summary.exits_bs) }}</p>
          </div>
          <div class="rounded-lg border border-line bg-surface-raised px-3 py-2.5" data-testid="cash-ledger-net">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Neto de caja") }}</p>
            <p class="mt-1 font-mono text-base font-black tabular-nums" :class="summary.net_usd < 0 ? 'text-danger' : 'text-primary'">{{ formatMoney(summary.net_usd) }}</p>
            <p class="font-mono text-xs font-bold tabular-nums" :class="summary.net_bs < 0 ? 'text-danger' : 'text-secondary'">{{ formatBsAmount(summary.net_bs) }}</p>
          </div>
          <div
            class="rounded-lg border px-3 py-2.5"
            :class="summary.attention_count > 0 ? 'border-warning/40 bg-warning/10' : 'border-line bg-surface-raised'"
            data-testid="cash-ledger-attention-card"
          >
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Requieren atención") }}</p>
            <p class="mt-1 font-mono text-base font-black tabular-nums" :class="summary.attention_count > 0 ? 'text-warning' : 'text-success'">{{ summary.attention_count }}</p>
            <p class="text-xs font-semibold text-secondary">{{ summary.open_count }} {{ $tv("cajas en curso") }}</p>
          </div>
        </div>

        <button
          v-if="summary.attention_count > 0"
          type="button"
          class="mt-3 flex w-full items-center justify-between gap-3 rounded-lg border border-warning/40 bg-warning/10 px-3 py-2.5 text-left transition hover:bg-warning/15"
          data-testid="cash-ledger-attention-banner"
          @click="showAttentionShifts"
        >
          <span class="flex items-center gap-2 text-sm font-black text-warning">
            <AlertTriangle :size="16" class="shrink-0" />
            {{ summary.attention_count }} {{ $tv("cierres con diferencia") }}
          </span>
          <span class="shrink-0 text-xs font-black text-warning underline">{{ $tv("Ver cajas") }}</span>
        </button>

        <div class="mt-4">
          <AppSegmented v-model="activeView" :items="viewTabs" size="md" />
        </div>

        <!-- Movimientos -->
        <div v-if="activeView === 'movements'" class="mt-3" data-testid="cash-ledger-movements">
          <BaseTable
            :columns="movementColumns"
            :data="movements"
            embedded
            row-key="id"
            min-width="min-w-[960px]"
            max-height="60vh"
            :empty-text="$tv('No hay movimientos')"
            :empty-icon="ClipboardList"
          >
            <template #cell-at="{ row }">
              <span class="block whitespace-nowrap font-mono text-xs text-secondary">{{ row.at }}</span>
              <span class="block text-[10px] text-muted">#{{ row.shift_id }}</span>
            </template>
            <template #cell-operator="{ row }">
              <span class="block text-xs font-bold text-primary">{{ row.operator || "—" }}</span>
              <span
                v-if="row.created_by && row.created_by !== row.operator"
                class="block text-[10px] text-muted"
              >{{ $tv("Registrado por") }}: {{ row.created_by }}</span>
            </template>
            <template #cell-terminal="{ row }">
              <span class="text-xs font-semibold text-secondary">{{ row.terminal_label || "—" }}</span>
            </template>
            <template #cell-type="{ row }">
              <span
                class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-black uppercase tracking-wide"
                :class="row.movement_type === 'CASH_IN' ? 'border-success/40 bg-success/10 text-success' : 'border-danger/40 bg-danger/10 text-danger'"
              >
                <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
                {{ row.movement_type === "CASH_IN" ? $tv("Entrada") : $tv("Salida") }}
              </span>
            </template>
            <template #cell-category="{ row }">
              <span class="text-xs font-semibold text-primary">{{ row.category ? $tv(cashMovementCategoryKey(row.category)) : "—" }}</span>
            </template>
            <template #cell-reference="{ row }">
              <template v-if="row.reference || row.notes">
                <span class="block max-w-[220px] truncate text-xs font-semibold text-secondary" :title="row.reference">{{ row.reference || row.notes }}</span>
                <span v-if="row.reference && row.notes" class="block max-w-[220px] truncate text-[10px] text-muted" :title="row.notes">{{ row.notes }}</span>
              </template>
              <span v-else class="text-muted">—</span>
            </template>
            <template #cell-amount="{ row }">
              <span
                class="whitespace-nowrap font-mono text-xs font-black tabular-nums"
                :class="row.movement_type === 'CASH_IN' ? 'text-success' : 'text-danger'"
              >
                {{ amountText(row) }}
              </span>
            </template>
          </BaseTable>
        </div>

        <!-- Cajas del turno -->
        <div v-else class="mt-3" data-testid="cash-ledger-shifts">
          <div class="mb-3 grid grid-cols-2 gap-2 md:grid-cols-4">
            <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
              <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Cierres") }}</p>
              <p class="font-mono text-base font-black text-primary">{{ shiftSummary.closed_count }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
              <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Esperado USD") }}</p>
              <p class="font-mono text-base font-black tabular-nums text-primary">{{ formatMoney(shiftSummary.expected_usd) }}</p>
              <p class="font-mono text-[11px] font-bold tabular-nums text-secondary">{{ formatBsAmount(shiftSummary.expected_bs) }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
              <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Real USD") }}</p>
              <p class="font-mono text-base font-black tabular-nums text-primary">{{ formatMoney(shiftSummary.actual_usd) }}</p>
              <p class="font-mono text-[11px] font-bold tabular-nums text-secondary">{{ formatBsAmount(shiftSummary.actual_bs) }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
              <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Diferencia") }}</p>
              <p
                class="font-mono text-base font-black tabular-nums"
                :class="shiftSummary.difference_usd < -0.01 ? 'text-danger' : Math.abs(shiftSummary.difference_usd) < 0.01 ? 'text-success' : 'text-warning'"
              >
                {{ signedMoney(shiftSummary.difference_usd) }}
              </p>
            </div>
          </div>

          <BaseTable
            :columns="shiftColumns"
            :data="shifts"
            embedded
            row-key="id"
            min-width="min-w-[1220px]"
            max-height="60vh"
            :empty-text="$tv('No hay cajas en este período')"
            :empty-icon="ClipboardList"
          >
            <template #cell-opened_at="{ row }">
              <span class="block whitespace-nowrap font-mono text-xs text-primary">{{ row.opened_at || "—" }}</span>
              <span class="block text-[10px] text-muted">#{{ row.id }} · {{ $tv("Cierre") }}: {{ row.closed_at || "—" }}</span>
            </template>
            <template #cell-operator="{ row }">
              <span class="block text-xs font-bold text-primary">{{ row.operator || "—" }}</span>
              <span
                v-if="row.closed_by && row.closed_by !== row.operator"
                class="block text-[10px] text-muted">{{ $tv("Cierre") }}: {{ row.closed_by }}</span>
            </template>
            <template #cell-terminal="{ row }">
              <span class="text-xs font-semibold text-secondary">{{ row.terminal_label || "—" }}</span>
            </template>
            <template #cell-status="{ row }">
              <span
                class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-black uppercase tracking-wide"
                :class="row.status === 'OPEN' ? 'border-warning/40 bg-warning/10 text-warning' : row.status === 'CLOSING' ? 'border-accent/40 bg-accent/10 text-accent' : 'border-success/40 bg-success/10 text-success'"
              >
                <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
                {{ row.status === "OPEN" ? $tv("En curso") : row.status === "CLOSING" ? $tv("Cerrando…") : $tv("Cerrado") }}
              </span>
            </template>
            <template #cell-expected="{ row }">
              <span class="block font-mono text-xs font-bold tabular-nums text-primary">{{ formatMoney(row.expected_usd) }}</span>
              <span class="block font-mono text-[10px] font-semibold tabular-nums text-muted">{{ formatBsAmount(row.expected_bs) }}</span>
            </template>
            <template #cell-actual="{ row }">
              <template v-if="row.actual_usd !== null">
                <span class="block font-mono text-xs font-bold tabular-nums text-primary">{{ formatMoney(row.actual_usd) }}</span>
                <span class="block font-mono text-[10px] font-semibold tabular-nums text-muted">{{ formatBsAmount(row.actual_bs) }}</span>
              </template>
              <span v-else class="text-muted">—</span>
            </template>
            <template #cell-difference="{ row }">
              <span
                v-if="row.difference_usd !== null"
                class="font-mono text-xs font-black tabular-nums"
                :class="Math.abs(row.difference_usd) < 0.01 ? 'text-success' : row.difference_usd < 0 ? 'text-danger' : 'text-warning'"
              >
                {{ signedMoney(row.difference_usd) }}
              </span>
              <span v-else class="text-muted">—</span>
            </template>
            <template #cell-reason="{ row }">
              <span
                v-if="row.difference_reason || row.notes"
                class="block max-w-[200px] truncate text-xs font-semibold text-secondary"
                :title="row.difference_reason || row.notes"
              >{{ row.difference_reason || row.notes }}</span>
              <span v-else class="text-muted">—</span>
            </template>
            <template #cell-actions="{ row }">
              <div v-if="row.status !== 'OPEN'" class="flex items-center gap-1">
                <AppButton
                  variant="secondary"
                  size="xs"
                  icon-only
                  data-testid="shift-audit-btn"
                  :icon="ShieldCheck"
                  :tooltip="$tv('Auditoría del turno')"
                  @click="openAudit(row.id)"
                />
                <AppButton
                  v-if="row.status === 'CLOSED'"
                  variant="secondary"
                  size="xs"
                  icon-only
                  :icon="FileText"
                  :tooltip="$tv('Ver PDF del cierre')"
                  @click="openPdf(row.id)"
                />
              </div>
              <span v-else class="text-[11px] font-bold text-muted">{{ $tv("Pendiente") }}</span>
            </template>
          </BaseTable>
        </div>
      </template>
    </section>

    <ShiftAuditModal v-model:visible="auditVisible" :shift-id="auditShiftId" />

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
import {
  AlertTriangle,
  ClipboardList,
  Download,
  FileText,
  Search,
  ShieldCheck,
} from "lucide-vue-next";
import BaseDateRange from "../ui/BaseDateRange.vue";
import BaseSearchInput from "../ui/BaseSearchInput.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import PdfPreviewModal from "../ui/PdfPreviewModal.vue";
import ShiftAuditModal from "./ShiftAuditModal.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { localize } from "../../composables/useI18n";
import { useNotifications } from "../../composables/useNotifications";
import { formatMoney, formatBsAmount } from "../../utils/money";
import { CASH_MOVEMENT_CATEGORIES, cashMovementCategoryKey } from "../../utils/cashMovements";
import { signedMoney } from "../../composables/useShiftCount";

const { showToast } = useNotifications();

const VE_TZ = "America/Caracas";
const todayVE = () => new Date().toLocaleDateString("en-CA", { timeZone: VE_TZ });

const queryFilter = ref("");
const startDate = ref(todayVE());
const endDate = ref(todayVE());
const terminalFilter = ref("");
const operatorFilter = ref("");
const typeFilter = ref("");
const categoryFilter = ref("");
const currencyFilter = ref("");
const statusFilter = ref("");
const onlyDifference = ref(false);
const activeView = ref("movements");
const loading = ref(false);
const exporting = ref(false);
const error = ref("");
const ledger = ref(null);
const pdfVisible = ref(false);
const pdfUrl = ref("");
const pdfTitle = ref("");
const pdfName = ref("");
const auditVisible = ref(false);
const auditShiftId = ref(null);

const summary = computed(() => ledger.value?.summary || {
  entries_usd: 0,
  entries_bs: 0,
  exits_usd: 0,
  exits_bs: 0,
  net_usd: 0,
  net_bs: 0,
  attention_count: 0,
  open_count: 0,
  movement_count: 0,
  shift_count: 0,
});
const shiftSummary = computed(() => ledger.value?.shift_summary || {
  closed_count: 0,
  expected_usd: 0,
  expected_bs: 0,
  actual_usd: 0,
  actual_bs: 0,
  difference_usd: 0,
});
const facets = computed(() => ledger.value?.facets || { terminals: [], operators: [] });
const movements = computed(() => ledger.value?.movements || []);
const shifts = computed(() => ledger.value?.shifts || []);

const viewTabs = computed(() => [
  { value: "movements", label: localize("Movimientos"), count: summary.value.movement_count },
  { value: "shifts", label: localize("Cajas del turno"), count: summary.value.shift_count },
]);

const movementColumns = computed(() => [
  { key: "at", label: localize("Fecha / Hora"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Cajero"), headerClass: "px-3", cellClass: "px-3" },
  { key: "terminal", label: localize("Estación"), headerClass: "px-3", cellClass: "px-3" },
  { key: "type", label: localize("Tipo"), headerClass: "px-3", cellClass: "px-3" },
  { key: "category", label: localize("Motivo"), headerClass: "px-3", cellClass: "px-3" },
  { key: "reference", label: localize("Referencia"), headerClass: "px-3", cellClass: "px-3" },
  { key: "amount", label: localize("Monto"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const shiftColumns = computed(() => [
  { key: "opened_at", label: localize("Apertura"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Cajero"), headerClass: "px-3", cellClass: "px-3" },
  { key: "terminal", label: localize("Estación"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "expected", label: localize("Esperado"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: localize("Contado"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "difference", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "reason", label: localize("Motivo"), headerClass: "px-3", cellClass: "px-3" },
  { stickyRight: true, key: "actions", label: "", align: "center", headerClass: "px-3 w-24", cellClass: "px-3" },
]);

function amountText(row) {
  const base = row.currency === "USD" ? formatMoney(row.amount) : formatBsAmount(row.amount);
  return row.movement_type === "CASH_OUT" ? `−${base}` : `+${base}`;
}

function validateFilters() {
  if (startDate.value && endDate.value && startDate.value > endDate.value) {
    error.value = localize("La fecha inicial no puede ser mayor que la final");
    return false;
  }
  return true;
}

function buildParams(includeView = false) {
  const params = new URLSearchParams();
  if (startDate.value) params.set("start_date", startDate.value);
  if (endDate.value) params.set("end_date", endDate.value);
  if (terminalFilter.value) params.set("terminal_id", terminalFilter.value);
  if (operatorFilter.value) params.set("operator", operatorFilter.value);
  if (typeFilter.value) params.set("movement_type", typeFilter.value);
  if (categoryFilter.value) params.set("category", categoryFilter.value);
  if (currencyFilter.value) params.set("currency", currencyFilter.value);
  if (statusFilter.value) params.set("status", statusFilter.value);
  if (onlyDifference.value) params.set("only_difference", "true");
  if (queryFilter.value.trim()) params.set("q", queryFilter.value.trim());
  if (includeView) params.set("view", activeView.value);
  return params;
}

async function fetchLedger() {
  if (loading.value) return;
  error.value = "";
  if (!validateFilters()) return;
  loading.value = true;
  try {
    const res = await apiFetch(`/api/pos/cash-ledger?${buildParams().toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    ledger.value = await res.json();
  } catch (e) {
    error.value = e.message || localize("No se pudo cargar la gaveta");
  } finally {
    loading.value = false;
  }
}

async function exportCsv() {
  if (exporting.value) return;
  error.value = "";
  if (!validateFilters()) return;
  exporting.value = true;
  try {
    const res = await apiFetch(`/api/pos/cash-ledger/export?${buildParams(true).toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `gaveta_${activeView.value}_${todayVE()}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
  } catch (e) {
    showToast(e.message || localize("No se pudo exportar la gaveta"), "error");
  } finally {
    exporting.value = false;
  }
}

function resetFilters() {
  queryFilter.value = "";
  startDate.value = todayVE();
  endDate.value = todayVE();
  terminalFilter.value = "";
  operatorFilter.value = "";
  typeFilter.value = "";
  categoryFilter.value = "";
  currencyFilter.value = "";
  statusFilter.value = "";
  onlyDifference.value = false;
  fetchLedger();
}

function showAttentionShifts() {
  onlyDifference.value = true;
  activeView.value = "shifts";
  fetchLedger();
}

function openAudit(recordId) {
  auditShiftId.value = recordId;
  auditVisible.value = true;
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

onMounted(fetchLedger);
</script>
