<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cierre de caja')"
    size="standard"
    body-class="p-0"
    @close="closeModal"
  >
    <div class="space-y-5 p-6">
      <AppSegmented v-model="tab" :items="tabs" size="lg" />

      <div v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
        {{ errorText }}
      </div>

      <div v-if="tab === 'history'">
        <PosShiftHistory :active="tab === 'history'" :visible="visible" />
      </div>

      <div v-else-if="loading" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>

      <template v-else-if="current">
        <div class="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-line bg-surface-raised/40 p-4">
          <div>
            <p class="text-[11px] font-bold uppercase tracking-wide" :class="isClosed ? 'text-success' : 'text-accent'">
              {{ isClosed ? $tv("Caja cerrada") : $tv("Caja abierta") }}
              <span class="text-muted">#{{ current.shift.id }}</span>
            </p>
            <p class="mt-1 text-xs text-muted">
              {{ $tv("Apertura") }}: {{ current.shift.opened_at || "-" }}
              <span v-if="isClosed"> · {{ $tv("Cierre") }}: {{ current.shift.closed_at || "-" }}</span>
            </p>
          </div>
          <p class="font-mono text-xs text-muted">
            {{ $tv("Tasa BCV") }} {{ formatNumber(current.cash?.bcv_rate || 0, 2) }}
          </p>
        </div>

        <div v-if="current.stale && !isClosed" class="rounded-lg border border-warning/40 bg-warning/10 px-4 py-3 text-xs text-warning">
          {{ $tv("Esta caja viene de un día anterior sin cerrar. Ciérrela antes de continuar.") }}
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="rounded-xl border border-line bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Esperado USD") }}</p>
            <p class="mt-1 font-mono text-lg font-black text-primary">{{ formatMoney(cash.expected_usd) }}</p>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Esperado Bs") }}</p>
            <p class="mt-1 font-mono text-lg font-black text-primary">Bs {{ formatNumber(cash.expected_bs, 2) }}</p>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-3">
            <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Diferencia USD") }}</p>
            <p class="mt-1 font-mono text-lg font-black" :class="diffClass">
              {{ diff === null ? "—" : signedMoney(diff) }}
            </p>
          </div>
        </div>

        <div v-if="!isClosed" class="space-y-4">
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <BaseLabel>{{ $tv("Efectivo real USD") }}</BaseLabel>
              <BaseInput
                v-model.number="actualUsd"
                type="number"
                step="0.01"
                min="0"
                class="!h-11 text-right font-mono text-lg"
                placeholder="0.00"
              />
            </div>
            <div>
              <BaseLabel>{{ $tv("Efectivo real Bs") }}</BaseLabel>
              <BaseInput
                v-model.number="actualBs"
                type="number"
                step="0.01"
                min="0"
                class="!h-11 text-right font-mono text-lg"
                placeholder="0.00"
              />
            </div>
          </div>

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

        <div v-else class="space-y-3">
          <div class="grid grid-cols-2 gap-3">
            <div class="rounded-xl border border-line bg-surface-raised p-3">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Real USD") }}</p>
              <p class="mt-1 font-mono text-lg font-black text-primary">{{ formatMoney(cash.actual_usd) }}</p>
            </div>
            <div class="rounded-xl border border-line bg-surface-raised p-3">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Real Bs") }}</p>
              <p class="mt-1 font-mono text-lg font-black text-primary">Bs {{ formatNumber(cash.actual_bs, 2) }}</p>
            </div>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-3 space-y-1">
            <p class="text-xs font-bold uppercase text-muted">{{ $tv("Notas") }}</p>
            <p class="text-sm text-primary">{{ current.shift.difference_reason || $tv("Sin diferencia") }}</p>
            <p v-if="current.shift.notes" class="text-xs text-muted">{{ current.shift.notes }}</p>
          </div>
          <AppButton variant="secondary" size="md" block :icon="FileText" :loading="printing" @click="printPdf(current.shift.id)">
            {{ $tv("Ver PDF del cierre") }}
          </AppButton>
        </div>

        <p class="text-[11px] leading-relaxed text-muted">
          {{ $tv("Solo se cuenta efectivo USD/Bs. Al guardar, la caja queda bloqueada hasta el próximo día.") }}
        </p>
      </template>

      <div v-else class="rounded-xl border border-dashed border-line p-8 text-center text-sm text-muted">
        {{ $tv("No se pudo cargar la caja del día.") }}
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
import { formatMoney, formatNumber } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({ visible: { type: Boolean, default: false } });
const emit = defineEmits(["update:visible", "toast", "shift-changed"]);

const tab = ref("current");
const current = ref(null);
const loading = ref(false);
const busy = ref(false);
const printing = ref(false);
const errorText = ref("");
const actualUsd = ref(null);
const actualBs = ref(null);
const differenceReason = ref("");
const note = ref("");

const tabs = computed(() => [
  { value: "current", label: localize("Caja del día") },
  { value: "history", label: localize("Historial") },
]);
const cash = computed(() => current.value?.cash || {});
const isClosed = computed(() => Boolean(current.value?.closed));
const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;
const signedMoney = (value) => `${Number(value) > 0 ? "+" : ""}${formatMoney(value)}`;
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
const canClose = computed(() => current.value && !isClosed.value && diff.value !== null && !needsReason.value && !busy.value);

function resetCount() {
  actualUsd.value = null;
  actualBs.value = null;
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
      actualUsd.value = Number(current.value.cash?.actual_usd || 0);
      actualBs.value = Number(current.value.cash?.actual_bs || 0);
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
        actual_cash_usd: Number(actualUsd.value) || 0,
        actual_cash_bs: Number(actualBs.value) || 0,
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
