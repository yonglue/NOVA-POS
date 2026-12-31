<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cierre de caja')"
    size="standard"
    body-class="p-0 overflow-hidden"
    :panel-class="authOpen ? '!w-[560px] !max-w-[95vw] !h-auto !max-h-[90vh]' : '!h-[94vh] !w-[95vw] !max-w-[1180px] !max-h-[94vh]'"
    @close="authOpen ? cancelAuth() : closeModal()"
  >
    <div v-if="authOpen" class="px-5 py-6">
      <div class="mx-auto w-full max-w-[460px] space-y-4">
        <div>
          <h3 class="text-xl font-black text-primary">{{ $tv("Autorización de cierre") }}</h3>
          <p class="mt-1.5 text-sm font-semibold text-secondary">
            {{ $tv("Ingrese la contraseña de administrador para cerrar esta caja.") }}
          </p>
        </div>

        <div v-if="current" class="rounded-lg border border-line bg-surface-raised px-4 py-3">
          <p class="text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv("Caja a cerrar") }}</p>
          <p class="mt-1 text-sm font-bold text-primary">
            #{{ current.shift.id }} · {{ cashierName }}
          </p>
        </div>

        <label class="block">
          <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Contraseña de administrador") }}</span>
          <input
            ref="authPasswordRef"
            v-model="authPassword"
            type="password"
            autocomplete="off"
            data-testid="shift-auth-password"
            class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 text-base font-semibold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
            @keydown.enter.prevent="submitAuth"
          />
        </label>

        <p v-if="authError" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{{ authError }}</p>
      </div>
    </div>

    <div v-else class="flex h-full min-h-0 flex-col">
      <div class="min-h-0 flex-1 overflow-y-auto px-4 py-4">
        <div class="space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <AppSegmented v-model="tab" :items="tabs" size="md" />
            <div v-if="canManageShifts && tab === 'current' && openShifts.length" class="flex min-w-0 items-center gap-2">
              <select
                v-model.number="selectedShiftId"
                data-testid="shift-selector"
                :aria-label="$tv('Cajero / Caja')"
                class="h-9 min-w-0 max-w-[380px] rounded-lg border border-line bg-surface px-2.5 text-[13px] font-bold text-primary outline-none focus:border-accent"
                @change="changeShift"
              >
                <option
                  v-for="shift in shiftOptions"
                  :key="shift.id"
                  :value="shift.id"
                  :disabled="shift.closed"
                >
                  {{ shift.label }}
                </option>
              </select>
            </div>
          </div>

          <div v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
            {{ errorText }}
          </div>

          <div v-if="tab === 'history'">
            <PosShiftHistory :active="tab === 'history'" :visible="visible" />
          </div>

          <div v-else-if="tab === 'fiscal' && fiscalMode">
            <FiscalInvoiceView reports-only @toast="(payload) => emit('toast', payload)" />
          </div>

          <div v-else-if="loading" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>

          <div v-else-if="current && !current.shift" class="mx-auto w-full max-w-[460px] space-y-4 py-4">
            <div
              v-if="current.other_terminal"
              class="w-full rounded-xl border border-danger/30 bg-danger/10 px-4 py-3"
              data-testid="pos-other-terminal-banner"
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
                class="mt-2 h-9 w-full rounded-lg border border-accent/40 bg-surface px-3 text-[13px] font-black text-accent transition hover:bg-accent/10 disabled:opacity-50"
                :disabled="reclaiming"
                data-testid="pos-reclaim-terminal"
                @click="reclaimTerminal"
              >
                {{ reclaiming ? $tv("Reclamando...") : $tv("Reclamar esta caja para este terminal") }}
              </button>
              <template v-if="canManageShifts">
                <button
                  v-if="!takeoverOpen"
                  type="button"
                  class="mt-2 h-9 w-full rounded-lg border border-warning/40 bg-surface px-3 text-[13px] font-black text-warning transition hover:bg-warning/10 disabled:opacity-50"
                  data-testid="pos-takeover-open"
                  @click="startTakeover"
                >
                  {{ $tv("Tomar esta caja (equipo averiado)") }}
                </button>
                <div v-else class="mt-2 space-y-2 rounded-lg border border-line bg-surface p-3" data-testid="pos-takeover-form">
                  <p class="text-xs font-semibold text-secondary">
                    {{ $tv("Se hará un cierre parcial de la caja en") }} <b>{{ current.other_terminal.terminal_id }}</b>
                    {{ $tv("y se abrirá un nuevo turno en este terminal para el mismo cajero.") }}
                  </p>
                  <div class="grid grid-cols-2 gap-2">
                    <label class="block">
                      <span class="mb-1 block text-[11px] font-bold text-muted">{{ $tv("Fondo inicial USD") }}</span>
                      <input v-model="takeoverUsd" data-testid="pos-takeover-usd" type="text" inputmode="decimal" class="h-9 w-full rounded-lg border border-line bg-surface-raised px-2 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent" placeholder="0,00" />
                    </label>
                    <label class="block">
                      <span class="mb-1 block text-[11px] font-bold text-muted">{{ $tv("Fondo inicial Bs") }}</span>
                      <input v-model="takeoverBs" data-testid="pos-takeover-bs" type="text" inputmode="decimal" class="h-9 w-full rounded-lg border border-line bg-surface-raised px-2 text-right font-mono text-sm font-bold text-primary outline-none focus:border-accent" placeholder="0,00" />
                    </label>
                  </div>
                  <label class="flex items-center gap-2 text-xs font-semibold text-primary">
                    <input v-model="takeoverEmpty" data-testid="pos-takeover-empty" type="checkbox" class="accent-accent" />
                    {{ $tv("La caja está vacía") }}
                  </label>
                  <p v-if="takeoverError" class="text-xs font-bold text-danger" data-testid="pos-takeover-error">{{ takeoverError }}</p>
                  <div class="flex gap-2">
                    <AppButton variant="secondary" size="sm" :disabled="takeoverBusy" @click="cancelTakeover">{{ $tv("Cancelar") }}</AppButton>
                    <AppButton variant="primary" size="sm" :loading="takeoverBusy" data-testid="pos-takeover-confirm" @click="submitTakeover">{{ $tv("Tomar caja") }}</AppButton>
                  </div>
                </div>
              </template>
              <p v-else class="mt-2 text-[11px] font-semibold text-muted">
                {{ $tv("Si esta caja corresponde a un equipo averiado, pida a un administrador que la tome o la cierre.") }}
              </p>
            </div>

            <div>
              <h3 class="text-xl font-black text-primary">{{ $tv("Abrir caja") }}</h3>
              <p class="mt-1.5 text-sm font-semibold text-secondary">
                {{ $tv("Cuente el fondo inicial del cajón y regístrelo. Sin caja abierta no se puede vender ni cobrar.") }}
              </p>
            </div>

            <label class="block">
              <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Fondo inicial USD") }}</span>
              <input
                v-model="openingFloatUsd"
                type="text"
                inputmode="decimal"
                autocomplete="off"
                data-testid="shift-open-usd"
                class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 text-right font-mono text-base font-bold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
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
                data-testid="shift-open-bs"
                class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 text-right font-mono text-base font-bold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
                :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
              />
            </label>

            <p v-if="openError" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{{ openError }}</p>

            <button
              type="button"
              data-testid="shift-open-submit"
              class="h-12 w-full rounded-lg bg-accent text-base font-black text-white transition hover:opacity-90 disabled:opacity-50"
              :disabled="opening"
              @click="submitOpen"
            >
              {{ opening ? $tv("Abriendo...") : $tv("Abrir caja") }}
            </button>
          </div>

          <template v-else-if="current">
            <ShiftClosePanel
              ref="panelRef"
              class="!rounded-none !border-0"
              :current="current"
              :can-close-cash="canCloseCash"
              :can-edit-movements="true"
              :movement-mode="canManageShifts ? 'proxy' : 'current'"
              :busy="busy"
              :fiscal-mode-enabled="fiscalMode"
              :show-footer="false"
              @close="handlePanelClose"
              @print="printSummary(current.shift.id)"
              @movements-changed="handleMovementsChanged"
            />
          </template>

          <div v-else class="rounded-xl border border-dashed border-line p-8 text-center text-sm text-muted">
            {{ $tv("No se pudo cargar la caja del día.") }}
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <div v-if="authOpen" class="flex w-full items-center justify-end gap-3">
        <AppButton variant="secondary" size="lg" :disabled="busy" @click="cancelAuth">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="lg" data-testid="shift-auth-submit" :loading="busy" @click="submitAuth">{{ $tv("Autorizar y cerrar") }}</AppButton>
      </div>
      <div v-else-if="tab === 'current'" class="flex w-full items-center justify-between gap-3">
        <p class="min-w-0 truncate text-sm font-bold" :class="panelAction.tone">{{ panelAction.text }}</p>
        <div class="flex shrink-0 items-center gap-2">
          <AppButton
            v-if="current?.shift && tab === 'current'"
            variant="secondary"
            size="lg"
            :icon="FileText"
            :loading="printing"
            @click="printSummary(current.shift.id)"
          >{{ $tv("Imprimir resumen") }}</AppButton>
          <AppButton
            v-if="current?.shift && !isClosed && tab === 'current'"
            variant="primary"
            size="lg"
            write-action
            :disabled="!panelCanClose"
            :loading="busy"
            data-testid="pos-close-cash-btn"
            @click="submitPanel"
          >{{ canCloseCash ? $tv("Cerrar caja y guardar") : $tv("Cerrar con autorización") }}</AppButton>
          <AppButton
            v-if="current?.shift && isClosed && tab === 'current'"
            variant="secondary"
            size="lg"
            :icon="FileText"
            @click="printPdf(current.shift.id)"
          >{{ $tv("Ver PDF del cierre") }}</AppButton>
          <AppButton
            v-if="canManageShifts && current?.shift && !isClosed && tab === 'current'"
            variant="danger-soft"
            size="lg"
            :loading="busy"
            data-testid="pos-force-close-btn"
            @click="forceCloseShift"
          >{{ $tv("Cierre forzado") }}</AppButton>
        </div>
      </div>
      <div v-else class="flex w-full items-center justify-end">
        <AppButton variant="secondary" size="lg" @click="closeModal">{{ $tv("Cerrar") }}</AppButton>
      </div>
    </template>

  </BaseModal>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import ShiftClosePanel from "./ShiftClosePanel.vue";
import PosShiftHistory from "./PosShiftHistory.vue";
import FiscalInvoiceView from "../FiscalInvoiceView.vue";
import { FileText } from "lucide-vue-next";
import { apiFetch, readApiError } from "../../utils/api";
import { parseMoneyInput } from "../../utils/money";
import { isDesktopShell, presentPdf } from "../../utils/print/pdf";
import { usePrintAgent } from "../../composables/usePrintAgent";
import { getLanguage, localize } from "../../composables/useI18n";

const { printPdfBlob } = usePrintAgent();

/** 每次都先让代理尝试自动重连并静默出纸；桌面壳失败只报错，不弹系统打印框。 */
async function sendA4(blob, filename) {
  try {
    await printPdfBlob(blob, filename);
    return true;
  } catch (agentErr) {
    if (isDesktopShell()) throw agentErr;
    console.warn("Impresión A4 por agente falló, se abre vista previa:", agentErr);
  }
  return false;
}

const props = defineProps({
  visible: { type: Boolean, default: false },
  canCloseCash: { type: Boolean, default: true },
  canManageShifts: { type: Boolean, default: false },
  fiscalMode: { type: Boolean, default: false },
});
const emit = defineEmits(["update:visible", "toast", "shift-changed"]);

const tab = ref("current");
const current = ref(null);
const openShifts = ref([]);
const selectedShiftId = ref(null);
const loading = ref(false);
const busy = ref(false);
const printing = ref(false);
const errorText = ref("");
const openingFloatUsd = ref("");
const openingFloatBs = ref("");
const opening = ref(false);
const openError = ref("");
const reclaiming = ref(false);
const takeoverOpen = ref(false);
const takeoverUsd = ref("");
const takeoverBs = ref("");
const takeoverEmpty = ref(false);
const takeoverBusy = ref(false);
const takeoverError = ref("");
const authOpen = ref(false);
const authPassword = ref("");
const authError = ref("");
const authPasswordRef = ref(null);
const pendingClose = ref(null);
const panelRef = ref(null);
const panelCanClose = computed(() => Boolean(panelRef.value?.canSubmit));
const panelAction = computed(() => panelRef.value?.actionState || { text: "", tone: "" });
const shiftOptions = computed(() => {
  const options = openShifts.value.map((shift) => ({
    id: shift.id,
    closed: false,
    label: `#${shift.id} · ${shift.operator} · ${formatDateTime(shift.opened_at)}`,
  }));
  const shift = current.value?.shift;
  if (shift?.id && !options.some((option) => option.id === shift.id)) {
    const suffix = current.value?.closed ? ` · ${localize("Cerrada")}` : "";
    options.unshift({
      id: shift.id,
      closed: Boolean(current.value?.closed),
      label: `#${shift.id} · ${shift.operator || shift.opened_by || ""} · ${formatDateTime(shift.opened_at)}${suffix}`,
    });
  }
  return options;
});

const tabs = computed(() => [
  { value: "current", label: localize("Caja del día") },
  { value: "history", label: localize("Historial") },
  ...(props.fiscalMode ? [{ value: "fiscal", label: localize("Fiscal") }] : []),
]);
const isClosed = computed(() => Boolean(current.value?.closed));
const cashierName = computed(
  () =>
    current.value?.shift?.operator ||
    current.value?.shift?.opened_by ||
    current.value?.shift?.closed_by ||
    "—",
);

function formatDateTime(value) {
  if (!value) return "-";
  const [date, time] = String(value).split(" ");
  return time ? `${date} · ${time.slice(0, 5)}` : date;
}

async function loadOpenShifts() {
  if (!props.canManageShifts) return;
  try {
    const res = await apiFetch("/api/pos/shifts/open");
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    openShifts.value = data.shifts || [];
  } catch {
    openShifts.value = [];
  }
}

async function fetchCurrent() {
  loading.value = true;
  errorText.value = "";
  try {
    const params = new URLSearchParams();
    if (props.canManageShifts && selectedShiftId.value) {
      params.set("shift_id", String(selectedShiftId.value));
    }
    const query = params.toString();
    const res = await apiFetch(`/api/pos/cash-close${query ? `?${query}` : ""}`);
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
  } catch (e) {
    current.value = null;
    errorText.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function changeShift() {
  await fetchCurrent();
}

async function handleMovementsChanged() {
  await fetchCurrent();
  emit("shift-changed");
}

async function forceCloseShift() {
  const shiftId = current.value?.shift?.id;
  if (!shiftId || busy.value) return;
  const reason = window.prompt(
    localize("Motivo del cierre forzado (equipo averiado):"),
    "",
  );
  if (reason === null) return;
  busy.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch(`/api/pos/shifts/${shiftId}/force-close`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    emit("toast", { type: "success", message: localize("Cierre forzado registrado") });
    emit("shift-changed");
    await fetchCurrent();
    if (props.canManageShifts) await loadOpenShifts();
  } catch (e) {
    errorText.value = e.message || localize("No se pudo cerrar la caja");
  } finally {
    busy.value = false;
  }
}

async function reclaimTerminal() {
  if (reclaiming.value) return;
  reclaiming.value = true;
  openError.value = "";
  try {
    const res = await apiFetch("/api/pos/shifts/current/reclaim", { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    emit("toast", { type: "success", message: localize("Caja reclamada para este terminal") });
    emit("shift-changed");
    await fetchCurrent();
    if (props.canManageShifts) await loadOpenShifts();
  } catch (e) {
    openError.value = e.message || localize("No se pudo reclamar la caja");
  } finally {
    reclaiming.value = false;
  }
}

function startTakeover() {
  takeoverOpen.value = true;
  takeoverUsd.value = "";
  takeoverBs.value = "";
  takeoverEmpty.value = false;
  takeoverError.value = "";
}

function cancelTakeover() {
  if (takeoverBusy.value) return;
  takeoverOpen.value = false;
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
    const data = await res.json().catch(() => ({}));
    takeoverOpen.value = false;
    emit("toast", { type: "success", message: localize("Caja tomada en este terminal") });
    emit("shift-changed");
    if (props.canManageShifts) {
      await loadOpenShifts();
      if (data?.shift?.id) selectedShiftId.value = data.shift.id;
    }
    await fetchCurrent();
  } catch (e) {
    takeoverError.value = e.message || localize("No se pudo tomar la caja");
  } finally {
    takeoverBusy.value = false;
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
    openingFloatUsd.value = "";
    openingFloatBs.value = "";
    emit("shift-changed");
    emit("toast", { type: "success", message: localize("Caja abierta") });
    await fetchCurrent();
  } catch (e) {
    openError.value = e.message;
  } finally {
    opening.value = false;
  }
}

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return;
    errorText.value = "";
    tab.value = "current";
    selectedShiftId.value = null;
    openShifts.value = [];
    await fetchCurrent();
    if (props.canManageShifts) {
      await loadOpenShifts();
      if (selectedShiftId.value == null && current.value?.shift?.id) {
        selectedShiftId.value = current.value.shift.id;
      }
    }
  },
);

function submitPanel() {
  panelRef.value?.submit?.();
}

function cancelAuth() {
  if (busy.value) return;
  authOpen.value = false;
  authError.value = "";
  authPassword.value = "";
  pendingClose.value = null;
}

async function submitAuth() {
  const password = authPassword.value.trim();
  if (!password) {
    authError.value = localize("Ingrese la contraseña de administrador");
    return;
  }
  await performClose(pendingClose.value, { auth_mode: "password", authorization: password });
}

// 面板只负责“数完、填原因”，权限判定和提交留在弹窗里，和钱箱页保持一致。
function handlePanelClose(payload) {
  pendingClose.value = payload;
  if (!props.canCloseCash) {
    authOpen.value = true;
    authError.value = "";
    authPassword.value = "";
    nextTick(() => authPasswordRef.value?.focus?.());
    return;
  }
  performClose(payload);
}

async function performClose(payload, auth = null) {
  if (!payload) return;
  busy.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/cash-close/close", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        ...(props.canManageShifts && selectedShiftId.value
          ? { shift_id: selectedShiftId.value }
          : {}),
        ...(auth || {}),
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    authOpen.value = false;
    authError.value = "";
    pendingClose.value = null;
    emit("toast", { message: localize("Cierre de caja guardado"), type: "success" });
    emit("shift-changed");
  } catch (e) {
    if (auth) authError.value = e.message;
    else errorText.value = e.message;
  } finally {
    busy.value = false;
  }
}

async function printSummary(shiftId) {
  if (!shiftId || printing.value) return;
  printing.value = true;
  errorText.value = "";
  const win = isDesktopShell() ? null : window.open("", "_blank");
  try {
    const res = await apiFetch(`/api/pos/cash-close/summary.pdf?shift_id=${shiftId}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const filename = `resumen_caja_${shiftId}.pdf`;
    if (await sendA4(blob, filename)) return;
    const url = URL.createObjectURL(blob);
    presentPdf(url, { filename, win });
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    if (win) win.close();
    errorText.value = e.message;
  } finally {
    printing.value = false;
  }
}

async function printPdf(shiftId) {
  if (!shiftId || printing.value) return;
  printing.value = true;
  errorText.value = "";
  const win = isDesktopShell() ? null : window.open("", "_blank");
  try {
    const res = await apiFetch(`/api/pos/shift-records/${shiftId}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const filename = `cierre_caja_${shiftId}.pdf`;
    if (await sendA4(blob, filename)) return;
    const url = URL.createObjectURL(blob);
    presentPdf(url, { filename, win });
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    if (win) win.close();
    errorText.value = e.message;
  } finally {
    printing.value = false;
  }
}

function closeModal() {
  emit("update:visible", false);
}
</script>

<style scoped>
.shift-input::-webkit-outer-spin-button,
.shift-input::-webkit-inner-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
.shift-input {
  -moz-appearance: textfield;
}
</style>
