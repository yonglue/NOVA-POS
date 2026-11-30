<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cierre de caja')"
    size="standard"
    body-class="p-0 overflow-hidden"
    panel-class="!h-[589px] !w-[94vw] !max-w-[1180px] !max-h-[88vh]"
    @close="closeModal"
  >
    <div class="flex h-full min-h-0 flex-col">
      <div class="min-h-0 flex-1 overflow-y-auto p-4">
        <div class="space-y-3">
          <AppSegmented v-model="tab" :items="tabs" size="lg" />

          <div v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
            {{ errorText }}
          </div>

          <div v-if="tab === 'history'">
            <PosShiftHistory :active="tab === 'history'" :visible="visible" />
          </div>

          <div v-else-if="loading" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>

          <template v-else-if="current">
            <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised/40 px-4 py-2">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide" :class="isClosed ? 'text-success' : 'text-accent'">
                  {{ isClosed ? $tv("Caja cerrada") : $tv("Caja abierta") }}
                  <span class="text-muted">#{{ current.shift.id }}</span>
                </p>
                <p class="mt-1 text-[11px] text-muted">
                  {{ $tv("Apertura") }}: {{ current.shift.opened_at || "-" }}
                  <span v-if="isClosed"> · {{ $tv("Cierre") }}: {{ current.shift.closed_at || "-" }}</span>
                </p>
              </div>

              <div class="flex items-center gap-6">
                <div>
                  <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Cajero") }}</p>
                  <p class="mt-0.5 text-xs font-semibold text-primary">{{ cashierName }}</p>
                </div>
                <div class="text-right">
                  <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Tasa BCV") }}</p>
                  <p class="mt-0.5 font-mono text-sm font-bold text-primary">{{ formatNumber(rate, 4) }}</p>
                </div>
                <div class="text-right">
                  <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Diferencia total USD") }}</p>
                  <p class="mt-0.5 font-mono text-sm font-bold" :class="diffClass">
                    {{ diff === null ? "—" : signedMoney(diff) }}
                  </p>
                </div>
              </div>
            </div>

            <div v-if="current.stale && !isClosed" class="rounded-lg border border-warning/40 bg-warning/10 px-4 py-2.5 text-xs text-warning">
              {{ $tv("Esta caja viene de un día anterior sin cerrar. Ciérrela antes de continuar.") }}
            </div>

            <div>
              <div class="mb-2 flex items-center justify-between px-1">
                <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Formas de pago · Arqueo") }}</p>
                <p class="text-[11px] text-muted">{{ isClosed ? $tv("Conteo guardado") : $tv("Ingrese lo realmente recibido en cada canal") }}</p>
              </div>

              <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                <div v-for="channel in channelRows" :key="channel.key" class="rounded-xl border border-line bg-surface px-3.5 py-2.5">
                  <div class="flex items-start justify-between gap-3">
                    <div class="min-w-0">
                      <p class="truncate text-[13px] font-bold text-primary">{{ channel.label }}</p>
                      <p class="mt-0.5 text-[11px] text-muted">
                        {{ $tv("Esperado") }}:
                        <span class="font-mono font-bold text-secondary">{{ channel.expectedText }}</span>
                      </p>
                    </div>
                    <span
                      class="shrink-0 rounded-full px-2 py-0.5 font-mono text-[11px] font-bold"
                      :class="chipTone(channel.diff)"
                    >{{ channel.diffText }}</span>
                  </div>

                  <div v-if="!isClosed" class="relative mt-2">
                    <span class="pointer-events-none absolute left-3 top-1/2 z-10 -translate-y-1/2 text-xs font-bold text-muted">
                      {{ channel.currency === "USD" ? "$" : "Bs" }}
                    </span>
                    <BaseInput
                      v-model.number="actualCounts[channel.key]"
                      type="number"
                      step="0.01"
                      min="0"
                      :class="channel.currency === 'USD' ? '!h-10 !pl-8 text-right font-mono text-base font-bold' : '!h-10 !pl-10 text-right font-mono text-base font-bold'"
                      placeholder="0.00"
                    />
                  </div>
                  <div v-else class="mt-2 flex items-center justify-between rounded-lg bg-surface-raised px-3 py-2">
                    <span class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Contado") }}</span>
                    <span class="font-mono text-sm font-black text-primary">{{ channel.actualText }}</span>
                  </div>
                </div>
              </div>

              <div class="mt-2.5 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                <div>
                  <BaseLabel>{{ $tv("Nota / motivo de diferencia") }}</BaseLabel>
                  <BaseInput
                    v-model="differenceReason"
                    :placeholder="$tv('Obligatorio si hay faltante o sobrante')"
                    :class="needsReason ? 'border-danger' : ''"
                  />
                </div>
                <div>
                  <BaseLabel>{{ $tv("Observaciones") }}</BaseLabel>
                  <BaseInput v-model="note" :placeholder="$tv('Opcional')" />
                </div>
              </div>
            </div>

            <div v-if="isClosed" class="space-y-3">
              <div class="rounded-xl border border-line bg-surface-raised px-4 py-2.5 space-y-1">
                <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Notas") }}</p>
                <p class="text-sm text-primary">{{ current.shift.difference_reason || $tv("Sin diferencia") }}</p>
                <p v-if="current.shift.notes" class="text-xs text-muted">{{ current.shift.notes }}</p>
              </div>
              <AppButton variant="secondary" size="md" block :icon="FileText" :loading="printing" @click="printPdf(current.shift.id)">
                {{ $tv("Ver PDF del cierre") }}
              </AppButton>
            </div>

            <p class="text-[11px] leading-relaxed text-muted">
              {{ $tv("Al guardar, la caja queda bloqueada hasta el próximo día.") }}
            </p>
          </template>

          <div v-else class="rounded-xl border border-dashed border-line p-8 text-center text-sm text-muted">
            {{ $tv("No se pudo cargar la caja del día.") }}
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-end gap-2">
        <AppButton variant="secondary" size="lg" @click="closeModal">{{ $tv("Cerrar") }}</AppButton>
        <AppButton
          v-if="current && !isClosed && tab === 'current'"
          variant="primary"
          size="lg"
          :disabled="!canClose"
          :loading="busy"
          @click="closeCash"
        >{{ $tv("Cerrar caja y guardar") }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import PosShiftHistory from "./PosShiftHistory.vue";
import { FileText } from "lucide-vue-next";
import { apiFetch, readApiError } from "../../utils/api";
import { formatBsAmount, formatMoney, formatNumber } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({ visible: { type: Boolean, default: false } });
const emit = defineEmits(["update:visible", "toast", "shift-changed"]);

const tab = ref("current");
const current = ref(null);
const loading = ref(false);
const busy = ref(false);
const printing = ref(false);
const errorText = ref("");
const differenceReason = ref("");
const note = ref("");

const CHANNEL_DEFS = [
  { key: "cardPos", label: "Punto de venta", currency: "Bs" },
  { key: "pagoMovil", label: "Pago Móvil", currency: "Bs" },
  { key: "cashBs", label: "Efectivo Bs", currency: "Bs" },
  { key: "cashUsd", label: "Efectivo USD", currency: "USD" },
];
const actualCounts = ref(Object.fromEntries(CHANNEL_DEFS.map((def) => [def.key, null])));

const tabs = computed(() => [
  { value: "current", label: localize("Caja del día") },
  { value: "history", label: localize("Historial") },
]);
const cash = computed(() => current.value?.cash || {});
const channels = computed(() => current.value?.channels || {});
const isClosed = computed(() => Boolean(current.value?.closed));
const rate = computed(() => Number(cash.value.bcv_rate || 0));
const cashierName = computed(
  () =>
    current.value?.shift?.operator ||
    current.value?.shift?.opened_by ||
    current.value?.shift?.closed_by ||
    "—",
);
const isBlank = (value) => value === null || value === undefined || value === "";
const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;
const formatChannel = (value, currency) =>
  currency === "USD" ? formatMoney(value) : formatBsAmount(value);
const signedChannel = (value, currency) => {
  if (value === null) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  return `${sign}${formatChannel(Math.abs(value), currency)}`;
};
const channelRows = computed(() =>
  CHANNEL_DEFS.map((def) => {
    const expected = Number(channels.value?.[def.key]?.expected || 0);
    const rawActual = isClosed.value
      ? Number(channels.value?.[def.key]?.actual || 0)
      : actualCounts.value[def.key];
    const actual = isBlank(rawActual) ? null : Number(rawActual) || 0;
    const diff = actual === null ? null : round2(actual - expected);
    return {
      ...def,
      label: localize(def.label),
      expected,
      actual,
      diff,
      expectedText: formatChannel(expected, def.currency),
      actualText: formatChannel(actual || 0, def.currency),
      diffText: signedChannel(diff, def.currency),
    };
  }),
);
const diff = computed(() => {
  if (isClosed.value) return Number(cash.value.difference_usd ?? 0);
  if (channelRows.value.some((channel) => channel.actual === null)) return null;
  return round2(
    channelRows.value.reduce(
      (total, channel) =>
        total + (channel.diff || 0) / (channel.currency === "Bs" ? rate.value || 1 : 1),
      0,
    ),
  );
});
const diffClass = computed(() =>
  diff.value === null ? "text-muted" : Math.abs(diff.value) < 0.01 ? "text-success" : "text-danger",
);
const chipTone = (value) =>
  value === null
    ? "bg-surface-muted text-muted"
    : Math.abs(value) < 0.01
      ? "bg-success/10 text-success"
      : "bg-danger/10 text-danger";
const signedMoney = (value) => {
  if (value === null) return "—";
  const sign = Number(value) > 0 ? "+" : Number(value) < 0 ? "-" : "";
  return `${sign}${formatMoney(Math.abs(Number(value) || 0))}`;
};
const needsReason = computed(() => diff.value !== null && Math.abs(diff.value) > 0.01 && !differenceReason.value.trim());
const canClose = computed(() => current.value && !isClosed.value && diff.value !== null && !needsReason.value && !busy.value);

function resetCount() {
  actualCounts.value = Object.fromEntries(CHANNEL_DEFS.map((def) => [def.key, null]));
  differenceReason.value = "";
  note.value = "";
}

async function fetchCurrent(reset = false) {
  loading.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/cash-close");
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    if (reset) resetCount();
    if (current.value?.closed) {
      const saved = {};
      for (const def of CHANNEL_DEFS) {
        saved[def.key] = Number(current.value.channels?.[def.key]?.actual || 0);
      }
      actualCounts.value = saved;
      differenceReason.value = current.value.shift?.difference_reason || "";
    }
  } catch (e) {
    current.value = null;
    errorText.value = e.message;
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    errorText.value = "";
    tab.value = "current";
    fetchCurrent(true);
  },
);

async function closeCash() {
  if (!canClose.value) return;
  busy.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/cash-close/close", {
      method: "POST",
      body: JSON.stringify({
        actual_cash_usd: Number(actualCounts.value.cashUsd) || 0,
        actual_cash_bs: Number(actualCounts.value.cashBs) || 0,
        actual_card_pos: Number(actualCounts.value.cardPos) || 0,
        actual_pago_movil: Number(actualCounts.value.pagoMovil) || 0,
        difference_reason: Math.abs(diff.value) > 0.01 ? differenceReason.value.trim() : "",
        notes: note.value.trim(),
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    emit("toast", { message: localize("Cierre de caja guardado"), type: "success" });
    emit("shift-changed");
  } catch (e) {
    errorText.value = e.message;
  } finally {
    busy.value = false;
  }
}

async function printPdf(shiftId) {
  if (!shiftId || printing.value) return;
  printing.value = true;
  errorText.value = "";
  const win = window.open("", "_blank");
  try {
    const res = await apiFetch(`/api/pos/shift-records/${shiftId}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const url = URL.createObjectURL(await res.blob());
    if (win) win.location.href = url;
    else {
      const link = document.createElement("a");
      link.href = url;
      link.download = `cierre_caja_${shiftId}.pdf`;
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

function closeModal() {
  emit("update:visible", false);
}
</script>
