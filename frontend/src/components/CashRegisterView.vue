<template>
  <div class="w-full min-w-0 space-y-5">
    <DeviceSetupGate v-if="!isSimpleMode" @claimed="handleDeviceClaimed" />

    <AppSegmented
      :model-value="activeTab"
      :items="cashTabs"
      size="md"
      :aria-label="$tv('Cierre de caja tabs')"
      @update:model-value="(value) => (activeTab = value)"
    />

    <!-- ==================== 关班 ==================== -->
    <div v-if="activeTab === 'close'" class="space-y-4">
      <div v-if="loading" class="rounded-xl border border-line bg-surface p-10 text-center text-sm text-muted">
        {{ $tv("Cargando caja del día...") }}
      </div>

      <div v-else-if="!current" class="rounded-xl border border-dashed border-line bg-surface p-10 text-center text-sm text-muted">
        {{ $tv("No se pudo cargar la caja del día.") }}
      </div>

      <div v-else-if="!current.shift" class="space-y-4">
        <div
          v-if="current.other_terminal"
          class="rounded-xl border border-danger/30 bg-danger/10 px-4 py-3 md:px-5"
          data-testid="other-terminal-banner"
        >
          <p class="text-[14px] font-black text-primary">{{ $tv("Caja abierta en otro terminal") }}</p>
          <p class="mt-0.5 text-xs font-semibold text-secondary">
            {{ $tv("Hay una caja abierta") }} #{{ current.other_terminal.shift_id }}
            {{ $tv("en el terminal") }} <b>{{ current.other_terminal.terminal_id }}</b>
            ({{ current.other_terminal.opened_at }}).
            {{ $tv("Este terminal no tiene caja abierta.") }}
          </p>
          <button
            type="button"
            class="mt-2 h-9 rounded-lg border border-accent/40 bg-surface px-3 text-[13px] font-black text-accent transition hover:bg-accent/10 disabled:opacity-50"
            :disabled="reclaiming"
            data-testid="reclaim-terminal"
            @click="reclaimTerminal"
          >
            {{ reclaiming ? $tv("Reclamando...") : $tv("Reclamar esta caja para este terminal") }}
          </button>
          <template v-if="canManageDay">
            <button
              v-if="!takeoverOpen"
              type="button"
              class="mt-2 h-9 rounded-lg border border-warning/40 bg-surface px-3 text-[13px] font-black text-warning transition hover:bg-warning/10 disabled:opacity-50"
              data-testid="takeover-open"
              @click="startTakeover"
            >
              {{ $tv("Tomar esta caja (equipo averiado)") }}
            </button>
            <div v-else class="mt-2 max-w-[420px] space-y-2 rounded-lg border border-line bg-surface p-3" data-testid="takeover-form">
              <p class="text-xs font-semibold text-secondary">
                {{ $tv("Se hará un cierre parcial de la caja en") }} <b>{{ current.other_terminal.terminal_id }}</b>
                {{ $tv("y se abrirá un nuevo turno en este terminal para el mismo cajero.") }}
              </p>
              <div class="grid grid-cols-2 gap-2">
                <label class="block">
                  <span class="mb-1 block text-[11px] font-bold text-muted">{{ $tv("Fondo inicial USD") }}</span>
                  <input v-model="takeoverUsd" data-testid="takeover-usd" type="text" inputmode="decimal" class="h-9 w-full rounded-lg border border-line bg-surface-raised px-2 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent" placeholder="0,00" />
                </label>
                <label class="block">
                  <span class="mb-1 block text-[11px] font-bold text-muted">{{ $tv("Fondo inicial Bs") }}</span>
                  <input v-model="takeoverBs" data-testid="takeover-bs" type="text" inputmode="decimal" class="h-9 w-full rounded-lg border border-line bg-surface-raised px-2 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent" placeholder="0,00" />
                </label>
              </div>
              <label class="flex items-center gap-2 text-xs font-semibold text-primary">
                <input v-model="takeoverEmpty" data-testid="takeover-empty" type="checkbox" class="accent-accent" />
                {{ $tv("La caja está vacía") }}
              </label>
              <p v-if="takeoverError" class="text-xs font-bold text-danger" data-testid="takeover-error">{{ takeoverError }}</p>
              <div class="flex gap-2">
                <button type="button" class="h-9 rounded-lg border border-line bg-surface px-3 text-xs font-bold text-secondary" :disabled="takeoverBusy" @click="takeoverOpen = false">{{ $tv("Cancelar") }}</button>
                <button type="button" data-testid="takeover-confirm" class="h-9 rounded-lg bg-accent px-3 text-xs font-black text-white disabled:opacity-50" :disabled="takeoverBusy" @click="submitTakeover">{{ $tv("Tomar caja") }}</button>
              </div>
            </div>
          </template>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning/10 px-4 py-3 md:px-5">
          <div class="min-w-0">
            <p class="text-[14px] font-black text-primary">{{ $tv("Caja cerrada") }}</p>
            <p class="mt-0.5 text-xs font-semibold text-secondary">
              {{ $tv("Puede consultar el movimiento del día. Para vender o cobrar en efectivo hay que contar el fondo y abrir la caja.") }}
            </p>
          </div>
          <button
            type="button"
            data-testid="daily-open-toggle"
            class="h-10 shrink-0 rounded-lg border border-accent/40 bg-surface px-4 text-[13px] font-black text-accent transition hover:bg-accent/10"
            @click="openFormVisible = !openFormVisible"
          >
            {{ openFormVisible ? $tv("Ocultar") : $tv("Abrir caja") }}
          </button>
        </div>

        <div
          v-if="openFormVisible"
          class="mx-auto w-full max-w-[460px] space-y-4 rounded-xl border border-line bg-surface p-6 shadow-sm"
        >
          <div>
            <h3 class="text-xl font-black text-primary">{{ $tv("Abrir caja") }}</h3>
            <p class="mt-1.5 text-sm font-semibold text-secondary">
              {{ $tv("Cuente el fondo inicial (efectivo real en el cajón) y ábrala.") }}
            </p>
          </div>

          <label class="block">
            <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Fondo inicial USD") }}</span>
            <input
              v-model="openingFloatUsd"
              type="text"
              inputmode="decimal"
              autocomplete="off"
              data-testid="daily-open-usd"
              class="h-12 w-full rounded-lg border border-line-strong bg-surface-raised px-3 text-right font-mono text-base font-bold tabular-nums text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
              :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
            />
          </label>

          <label class="block">
            <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Fondo inicial Bs") }}</span>
            <input
              v-model="openingFloatBs"
              type="text"
              inputmode="decimal"
              autocomplete="off"
              data-testid="daily-open-bs"
              class="h-12 w-full rounded-lg border border-line-strong bg-surface-raised px-3 text-right font-mono text-base font-bold tabular-nums text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
              :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
            />
          </label>

          <p v-if="openError" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{{ openError }}</p>

          <button
            type="button"
            data-testid="daily-open-submit"
            class="h-12 w-full rounded-lg bg-accent text-base font-black text-white transition hover:opacity-90 disabled:opacity-50"
            :disabled="opening"
            @click="submitOpen"
          >
            {{ opening ? $tv("Abriendo...") : $tv("Abrir caja") }}
          </button>
        </div>

        <section class="min-w-0 rounded-xl border border-line bg-surface shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3 md:px-5">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Movimiento del día") }}</p>
              <p class="mt-1 text-sm font-black text-primary">{{ $tv("Sin caja abierta · solo lectura") }}</p>
            </div>
            <span class="text-[11px] font-bold text-muted">{{ $tv("Tasa BCV") }} {{ formatNumber(rate, 4) }}</span>
          </div>

          <div class="grid grid-cols-2 gap-x-5 gap-y-3 border-b border-line px-4 py-3 md:grid-cols-4 md:px-5">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Ventas netas") }}</p>
              <p class="mt-0.5 font-mono tabular-nums text-[15px] font-black text-primary">{{ formatMoney(day.net_sales_usd ?? day.total_sales_usd) }}</p>
            </div>
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Cobrado") }}</p>
              <p class="mt-0.5 font-mono tabular-nums text-[15px] font-black text-primary">{{ formatMoney(day.collections_usd) }}</p>
            </div>
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Gastos") }}</p>
              <p class="mt-0.5 font-mono tabular-nums text-[15px] font-black text-primary">{{ formatMoney(day.expenses_usd) }}</p>
            </div>
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Por cobrar") }}</p>
              <p class="mt-0.5 font-mono tabular-nums text-[15px] font-black text-primary">{{ formatMoney(day.receivables_usd) }}</p>
            </div>
          </div>

          <div class="px-4 py-3 md:px-5">
            <h2 class="mb-3 text-[15px] font-black text-primary">{{ $tv("Cobrado por canal") }}</h2>
            <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
              <div
                v-for="channel in previewChannels"
                :key="channel.key"
                class="rounded-xl border border-line bg-surface-muted px-3 py-2.5"
              >
                <p class="truncate text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv(channel.label) }}</p>
                <p class="mt-1 font-mono text-[15px] font-black text-primary">
                  {{ formatNumber(channel.actual) }}
                  <span class="ml-1 text-[10px] font-bold text-muted">{{ channel.currency }}</span>
                </p>
              </div>
            </div>
          </div>
        </section>
      </div>

      <ShiftClosePanel
        v-else
        :current="current"
        :can-close-cash="props.canCloseCash"
        :can-edit-movements="canManageDay"
        movement-mode="proxy"
        :busy="closing"
        :fiscal-mode-enabled="props.fiscalModeEnabled"
        @close="handlePanelClose"
        @print="openSummaryPdf(current.shift.id)"
        @movements-changed="fetchCurrent"
      />
    </div>

    <!-- ==================== 日结 ==================== -->
    <div v-if="activeTab === 'day'" class="space-y-4">
      <section class="rounded-xl border border-line bg-surface p-4 shadow-sm md:p-5">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="text-[15px] font-black text-primary">{{ $tv("Cierre del día") }}</h2>
            <p class="mt-1 text-xs font-semibold text-secondary">
              {{ $tv("Una sola ACTA con todos los turnos del día. Requiere que no quede ninguna caja abierta.") }}
            </p>
          </div>
          <span class="font-mono text-xs font-bold text-muted">{{ dayDate }}</span>
        </div>

        <div v-if="dayError" class="mt-3 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">
          {{ dayError }}
        </div>

        <div class="mt-4 grid grid-cols-2 gap-2 md:grid-cols-4">
          <div class="rounded-lg border px-3 py-2.5" :class="dayData?.open_shift_count ? 'border-warning/40 bg-warning/10' : 'border-line bg-surface-muted'">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Turnos abiertos") }}</p>
            <p class="mt-0.5 font-mono text-lg font-black" :class="dayData?.open_shift_count ? 'text-warning' : 'text-success'">
              {{ dayData ? dayData.open_shift_count : "—" }}
            </p>
          </div>
          <div class="rounded-lg border border-line bg-surface-muted px-3 py-2.5">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Cierres") }}</p>
            <p class="mt-0.5 font-mono text-lg font-black text-primary">{{ dayData ? dayData.closed_shift_count : "—" }}</p>
          </div>
          <div class="rounded-lg border border-line bg-surface-muted px-3 py-2.5">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Ventas") }}</p>
            <p class="mt-0.5 font-mono text-lg font-black text-primary">
              {{ dayData?.closed_shift_count ? formatMoney(dayData.total_revenue_usd) : "—" }}
            </p>
          </div>
          <div class="rounded-lg border border-line bg-surface-muted px-3 py-2.5">
            <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Diferencia") }}</p>
            <p class="mt-0.5 font-mono text-lg font-black" :class="dayDiffTone">{{ signedMoney(dayData?.difference_usd) }}</p>
          </div>
        </div>

        <div class="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p class="text-xs font-semibold" :class="dayData?.open_shift_count ? 'text-warning' : 'text-muted'">
            {{ dayData?.open_shift_count ? dayData.reason : $tv("Todo cerrado: la ACTA puede generarse.") }}
          </p>
          <AppButton
            variant="primary"
            write-action
            :icon="FileText"
            :loading="generatingDay"
            :disabled="!dayData || Boolean(dayData.open_shift_count) || !dayData.closed_shift_count"
            data-testid="day-close-generate"
            @click="generateDayClose"
          >
            {{ generatingDay ? $tv("Generando...") : $tv("Generar ACTA del día") }}
          </AppButton>
        </div>
      </section>

      <section class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div class="border-b border-line px-4 py-3 md:px-5">
          <h3 class="text-sm font-black text-primary">{{ $tv("Turnos del día") }}</h3>
        </div>
        <BaseTable
          :columns="dayColumns"
          :data="dayData?.shifts || []"
          embedded
          row-key="id"
          min-width="min-w-[820px]"
          :empty-text="$tv('No hay turnos registrados en esta fecha')"
          :empty-icon="ClipboardList"
        >
          <template #cell-status="{ row }">
            <span
              class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-black uppercase tracking-wide"
              :class="row.status === 'OPEN' ? 'border-warning/40 bg-warning/10 text-warning' : row.status === 'CLOSING' ? 'border-accent/40 bg-accent/10 text-accent' : 'border-success/40 bg-success/10 text-success'"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
              {{ row.status === "OPEN" ? $tv("En curso") : row.status === "CLOSING" ? $tv("Cerrando…") : $tv("Cerrado") }}
            </span>
          </template>
          <template #cell-system="{ row }">
            <span class="font-mono tabular-nums text-secondary">{{ row.system_total_usd === null ? "—" : formatMoney(row.system_total_usd) }}</span>
          </template>
          <template #cell-actual="{ row }">
            <span class="font-mono tabular-nums font-bold text-primary">{{ row.actual_total_usd === null ? "—" : formatMoney(row.actual_total_usd) }}</span>
          </template>
          <template #cell-diff="{ row }">
            <span
              v-if="row.difference_usd !== null"
              class="font-mono font-bold"
              :class="Math.abs(row.difference_usd) < 0.01 ? 'text-success' : row.difference_usd < 0 ? 'text-danger' : 'text-warning'"
            >
              {{ signedMoney(row.difference_usd) }}
            </span>
            <span v-else class="text-muted">—</span>
          </template>
        </BaseTable>
      </section>
    </div>

    <!-- ==================== 钱箱流水 ==================== -->
    <CashLedgerPanel v-if="activeTab === 'ledger'" />

    <BaseModal
      :visible="authOpen"
      :title="$tv('Autorización de cierre')"
      size="md"
      panel-class="max-h-[92vh]"
      @close="cancelAuth"
    >
      <div data-testid="cash-auth-modal" class="space-y-4">
        <p class="text-sm font-semibold text-secondary">
          {{ $tv("Ingrese la contraseña de administrador o escanee el código del empleado.") }}
        </p>
        <label class="block">
          <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Contraseña de administrador") }}</span>
          <input
            v-model="authPassword"
            data-autofocus
            data-testid="cash-auth-password"
            type="password"
            autocomplete="off"
            class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 text-base font-semibold outline-none focus:border-accent"
            @keydown.enter.prevent="submitAuth"
          />
        </label>
        <div class="flex items-center gap-3 text-[11px] font-black uppercase tracking-wide text-muted">
          <span class="h-px flex-1 bg-line"></span>{{ $tv("o") }}<span class="h-px flex-1 bg-line"></span>
        </div>
        <label class="block">
          <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Código / barra del empleado") }}</span>
          <input
            v-model="authBarcode"
            data-testid="cash-auth-barcode"
            autocomplete="off"
            class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 font-mono text-base font-bold outline-none focus:border-accent"
            @keydown.enter.prevent="submitAuth"
          />
        </label>
        <p v-if="authError" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{{ authError }}</p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="lg" :disabled="closing" @click="cancelAuth">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="lg" data-testid="cash-auth-submit" :loading="closing" @click="submitAuth">{{ $tv("Autorizar y cerrar") }}</AppButton>
      </template>
    </BaseModal>

    <PdfPreviewModal
      v-model:visible="pdfVisible"
      :src="pdfUrl"
      :title="pdfTitle"
      :filename="pdfName"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseModal from "./ui/BaseModal.vue";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import ShiftClosePanel from "./pos/ShiftClosePanel.vue";
import CashLedgerPanel from "./pos/CashLedgerPanel.vue";
import DeviceSetupGate from "./pos/DeviceSetupGate.vue";
import {
  ClipboardList,
  FileText,
} from "lucide-vue-next";
import { formatMoney, formatNumber, parseMoneyInput } from "../utils/money";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { localize, getLanguage } from "../composables/useI18n";
import { SHIFT_CHANNELS as CHANNEL_DEFS, signedMoney } from "../composables/useShiftCount";
import { usePermissions } from "../composables/usePermissions";
import { useDeviceIdentity } from "../composables/useDeviceIdentity";
import { useCashControlMode } from "../composables/useCashControlMode";

const { showToast } = useNotifications();

const props = defineProps({
  canCloseCash: { type: Boolean, default: true },
  // 税控模式下这个关账页只反映 Facturación 的流水，其它渠道不并列展示。
  fiscalModeEnabled: { type: Boolean, default: false },
});

const { hasAnyPermission } = usePermissions();
// 本机尚未绑定 Caja 时，/api/pos/* 会返回 DEVICE_NOT_BOUND；弹窗已由 DeviceSetupGate 负责，
// 再弹红色 toast 只会重复同一条信息。
const { deviceBound } = useDeviceIdentity();
const { isSimpleMode, loadCashControlMode } = useCashControlMode();
const canViewShiftReports = hasAnyPermission(["shift:report", "shift:manage"]);
const canManageDay = hasAnyPermission(["shift:manage"]);
const openFormVisible = ref(!canViewShiftReports);

const activeTab = ref("close");
const current = ref(null);
const loading = ref(false);
const openingFloatUsd = ref("");
const openingFloatBs = ref("");
const opening = ref(false);
const openError = ref("");
const closing = ref(false);
const authOpen = ref(false);
const authPassword = ref("");
const authBarcode = ref("");
const authError = ref("");
const pendingClose = ref(null);

const day = computed(() => current.value?.day || {});
const cash = computed(() => current.value?.cash || {});
const channels = computed(() => current.value?.channels || {});
const rate = computed(() => Number(cash.value.bcv_rate || 0) || 1);

const previewChannels = computed(() =>
  CHANNEL_DEFS.map((def) => ({
    key: def.key,
    label: def.label,
    actual: Number(channels.value?.[def.key]?.actual || 0),
    currency: def.currency,
  })).filter((channel) => channel.actual > 0),
);

const cashTabs = computed(() => [
  { value: "close", label: localize("Caja del día") },
  ...(canViewShiftReports ? [{ value: "ledger", label: localize("Gaveta") }] : []),
  ...(canManageDay ? [{ value: "day", label: localize("Cierre del día") }] : []),
]);

// ---------- 日结 ----------
const todayVE = () =>
  new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
const dayDate = ref(todayVE());
const dayData = ref(null);
const dayError = ref("");
const generatingDay = ref(false);
const dayDiffTone = computed(() => {
  const value = Number(dayData.value?.difference_usd || 0);
  if (Math.abs(value) < 0.01) return "text-success";
  return value < 0 ? "text-danger" : "text-warning";
});
const dayColumns = computed(() => [
  { key: "operator", label: localize("Cajero"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "opened_at", label: localize("Apertura"), headerClass: "px-3", cellClass: "px-3" },
  { key: "system", label: localize("Esperado USD"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: localize("Real USD"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

async function fetchDayClose() {
  dayError.value = "";
  try {
    const res = await apiFetch(`/api/pos/day-close?date=${dayDate.value}`);
    if (!res.ok) throw new Error(await readApiError(res));
    dayData.value = await res.json();
  } catch (e) {
    dayData.value = null;
    dayError.value = e.message || localize("No se pudo cargar el resumen del día");
  }
}

async function generateDayClose() {
  if (generatingDay.value) return;
  generatingDay.value = true;
  dayError.value = "";
  try {
    const res = await apiFetch(`/api/pos/day-close?date=${dayDate.value}`, { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Cierre del día generado"), "success");
    await fetchDayClose();
    await openDayClosePdf();
  } catch (e) {
    dayError.value = e.message || localize("No se pudo generar el cierre del día");
  } finally {
    generatingDay.value = false;
  }
}

async function openDayClosePdf() {
  const res = await apiFetch(`/api/pos/day-close/pdf?date=${dayDate.value}`);
  if (!res.ok) throw new Error(await readApiError(res));
  const blob = await res.blob();
  if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
  pdfUrl.value = URL.createObjectURL(blob);
  pdfName.value = `cierre_diario_${dayDate.value}.pdf`;
  pdfTitle.value = `${localize("Cierre del día")} ${dayDate.value}`;
  pdfVisible.value = true;
}

// ---------- 关班 ----------
function handlePanelClose(payload) {
  pendingClose.value = payload;
  if (!props.canCloseCash) {
    authOpen.value = true;
    authError.value = "";
    authPassword.value = "";
    authBarcode.value = "";
    return;
  }
  performClose(payload);
}

function cancelAuth() {
  if (closing.value) return;
  authOpen.value = false;
  authError.value = "";
  authPassword.value = "";
  authBarcode.value = "";
  pendingClose.value = null;
}

async function submitAuth() {
  const password = authPassword.value.trim();
  const barcode = authBarcode.value.trim();
  if (!password && !barcode) {
    authError.value = localize("Ingrese contraseña o código de empleado");
    return;
  }
  await performClose(pendingClose.value, {
    auth_mode: barcode ? "barcode" : "password",
    authorization: barcode || password,
  });
}

async function performClose(payload, auth = null) {
  if (!payload) return;
  closing.value = true;
  try {
    const res = await apiFetch("/api/pos/cash-close/close", {
      method: "POST",
      body: JSON.stringify({ ...payload, ...(auth || {}) }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    authOpen.value = false;
    authError.value = "";
    pendingClose.value = null;
    showToast(localize("Cierre de caja guardado"), "success");
    if (activeTab.value === "day") await fetchDayClose();
  } catch (e) {
    if (auth) authError.value = e.message;
    else showToast(e.message || "No se pudo cerrar la caja", "error");
  } finally {
    closing.value = false;
  }
}

async function submitOpen() {
  openError.value = "";
  const usd = parseMoneyInput(openingFloatUsd.value) || 0;
  const bs = parseMoneyInput(openingFloatBs.value) || 0;
  if (usd < 0 || bs < 0) {
    openError.value = localize("El fondo inicial no puede ser negativo");
    return;
  }
  opening.value = true;
  try {
    const res = await apiFetch("/api/pos/shifts/open", {
      method: "POST",
      body: JSON.stringify({ opening_float_usd: usd, opening_float_bs: bs }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json().catch(() => ({}));
    openingFloatUsd.value = "";
    openingFloatBs.value = "";
    if (data?.already_open) {
      const id = data?.shift?.id;
      showToast(localize(`La caja ya estaba abierta${id ? ` (#${id})` : ""}`), "success");
    } else {
      showToast(localize("Caja abierta"), "success");
    }
    await fetchCurrent();
  } catch (e) {
    openError.value = e.message;
  } finally {
    opening.value = false;
  }
}

const reclaiming = ref(false);
const takeoverOpen = ref(false);
const takeoverUsd = ref("");
const takeoverBs = ref("");
const takeoverEmpty = ref(false);
const takeoverBusy = ref(false);
const takeoverError = ref("");

function startTakeover() {
  takeoverOpen.value = true;
  takeoverUsd.value = "";
  takeoverBs.value = "";
  takeoverEmpty.value = false;
  takeoverError.value = "";
}

async function submitTakeover() {
  if (takeoverBusy.value) return;
  const sourceId = current.value?.other_terminal?.shift_id;
  if (!sourceId) return;
  const usd = parseMoneyInput(takeoverUsd.value) || 0;
  const bs = parseMoneyInput(takeoverBs.value) || 0;
  if (!takeoverEmpty.value && usd <= 0 && bs <= 0) {
    takeoverError.value = localize("Indique el fondo contado en este terminal o marque caja vacía.");
    return;
  }
  takeoverBusy.value = true;
  takeoverError.value = "";
  try {
    const res = await apiFetch(`/api/pos/shifts/${sourceId}/takeover`, {
      method: "POST",
      body: JSON.stringify({
        opening_float_usd: takeoverEmpty.value ? 0 : usd,
        opening_float_bs: takeoverEmpty.value ? 0 : bs,
        opening_empty: takeoverEmpty.value,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    takeoverOpen.value = false;
    showToast(localize("Caja tomada en este terminal"), "success");
    await fetchCurrent();
  } catch (e) {
    takeoverError.value = e.message || localize("No se pudo tomar la caja");
  } finally {
    takeoverBusy.value = false;
  }
}

async function reclaimTerminal() {
  if (reclaiming.value) return;
  reclaiming.value = true;
  try {
    const res = await apiFetch("/api/pos/shifts/current/reclaim", { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast("Caja reclamada para este terminal");
    await fetchCurrent();
  } catch (e) {
    showToast(e.message || "No se pudo reclamar la caja", "error");
  } finally {
    reclaiming.value = false;
  }
}

function handleDeviceClaimed() {
  // 设备刚领到 caja：之前的 /api/pos/* 都被 DEVICE_NOT_BOUND 拦住了，补拉一次。
  fetchCurrent();
  if (activeTab.value === "day") fetchDayClose();
}

async function fetchCurrent() {
  loading.value = true;
  try {
    const res = await apiFetch("/api/pos/cash-close");
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
  } catch (e) {
    current.value = null;
    if (deviceBound.value) showToast(e.message || "No se pudo cargar la caja del día", "error");
  } finally {
    loading.value = false;
  }
}

// ---------- 汇总 PDF ----------
const pdfVisible = ref(false);
const pdfUrl = ref("");
const pdfTitle = ref("");
const pdfName = ref("");

async function openSummaryPdf(recordId) {
  try {
    const res = await apiFetch(`/api/pos/cash-close/summary.pdf?shift_id=${recordId}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `resumen_caja_${recordId}.pdf`;
    pdfTitle.value = `${localize("Resumen de caja")} R-${recordId}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el resumen", "error");
  }
}

watch(activeTab, (tab) => {
  if (tab === "day") fetchDayClose();
});

onMounted(() => {
  loadCashControlMode();
  fetchCurrent();
});
</script>

<style scoped>
.cash-input::-webkit-outer-spin-button,
.cash-input::-webkit-inner-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
.cash-input {
  -moz-appearance: textfield;
}
</style>
