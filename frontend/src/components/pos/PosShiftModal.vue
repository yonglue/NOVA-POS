<script setup>
import { computed, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import AppButton from "../ui/AppButton.vue";
import PosShiftHistory from "./PosShiftHistory.vue";
import { Wallet } from "lucide-vue-next";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney, formatNumber } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({ visible: { type: Boolean, default: false } });
const emit = defineEmits(["update:visible", "toast", "shift-changed"]);

const tab = ref("current");
const current = ref(null);
const loading = ref(false);
const busy = ref("");
const errorText = ref("");
const openingUsd = ref(null);
const openingBs = ref(null);
const authorizedBy = ref("");
const closeResult = ref(null);
const printingFlow = ref(false);
const movement = ref({ movement_type: "CASH_IN", amount: null, currency: "USD" });
const actual = ref({
  cashUsd: null,
  cashBs: null,
  cardPos: null,
  pagoMovil: null,
  transfer: null,
  zelle: null,
  usdt: null,
});

const channels = [
  { key: "cashUsd", apiKey: "actual_cash_usd", label: "Efectivo USD", unit: "$" },
  { key: "cashBs", apiKey: "actual_cash_bs", label: "Efectivo Bs", unit: "Bs" },
  { key: "cardPos", apiKey: "actual_card_pos_bs", label: "Punto de venta", unit: "Bs" },
  { key: "pagoMovil", apiKey: "actual_pago_movil_bs", label: "Pago Móvil", unit: "Bs" },
  { key: "transfer", apiKey: "actual_transfer_bs", label: "Transferencia", unit: "Bs" },
  { key: "zelle", apiKey: "actual_zelle_usd", label: "Zelle", unit: "$" },
  { key: "usdt", apiKey: "actual_usdt_usd", label: "USDT", unit: "$" },
];

const summary = computed(() => current.value?.summary?.summary || null);
const pendingFloat = computed(() => Boolean(current.value?.shift?.opening_float_pending));
const expected = computed(() => current.value?.summary?.expected_cash_drawer || {});
const rate = computed(() => Number(summary.value?.bcv_rate) || 1);
const toUsd = (channel, amount) => (channel.unit === "Bs" ? amount / rate.value : amount);
const expectedTotal = computed(() =>
  channels.reduce((sum, c) => sum + toUsd(c, Number(expected.value[c.key] || 0)), 0),
);
const counted = (key) => actual.value[key] !== null && actual.value[key] !== "";
const required = (c) =>
  c.key === "cashUsd" || c.key === "cashBs" || Math.abs(Number(expected.value[c.key] || 0)) > 0.005;
const totalDiff = computed(() =>
  channels.reduce((sum, c) => {
    if (!counted(c.key)) return sum;
    return sum + toUsd(c, Number(actual.value[c.key] || 0) - Number(expected.value[c.key] || 0));
  }, 0),
);
const needsAuth = computed(() => Math.abs(totalDiff.value) > 0.01 && !authorizedBy.value.trim());
const canClose = computed(
  () =>
    current.value &&
    !pendingFloat.value &&
    channels.filter(required).every((c) => counted(c.key)) &&
    !needsAuth.value &&
    !busy.value,
);

const apply = (data, resetActual = false) => {
  current.value = data?.shift ? data : null;
  if (current.value) {
    openingUsd.value = Number(current.value.shift.opening_float_usd || 0);
    openingBs.value = Number(current.value.shift.opening_float_bs || 0);
  } else {
    // 关班或未开班时不沿用上一个钱箱的备用金，必须重新确认
    openingUsd.value = null;
    openingBs.value = null;
  }
  if (resetActual) {
    Object.keys(actual.value).forEach((key) => (actual.value[key] = null));
    authorizedBy.value = "";
  }
};

const fetchCurrent = async (resetActual = false) => {
  loading.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/shifts/current");
    if (!res.ok) throw new Error(await readApiError(res));
    apply(await res.json(), resetActual);
  } catch (e) {
    errorText.value = e.message;
  } finally {
    loading.value = false;
  }
};

watch(
  () => props.visible,
  (visible) => {
    if (visible) {
      closeResult.value = null;
      errorText.value = "";
      tab.value = "current";
      fetchCurrent(true);
    }
  },
);

const openShift = async () => {
  if (openingUsd.value === null || openingUsd.value === "" || openingBs.value === null || openingBs.value === "") {
    errorText.value = localize("Indique el fondo inicial en USD y Bs (puede ser 0).");
    return;
  }
  busy.value = "open";
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/shifts/open", {
      method: "POST",
      body: JSON.stringify({
        opening_float_usd: Number(openingUsd.value) || 0,
        opening_float_bs: Number(openingBs.value) || 0,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    apply(await res.json());
    emit("shift-changed");
    emit("toast", { message: localize("Caja abierta"), type: "success" });
  } catch (e) {
    errorText.value = e.message;
  } finally {
    busy.value = "";
  }
};

const saveFloat = async () => {
  busy.value = "float";
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/shifts/current/opening-float", {
      method: "POST",
      body: JSON.stringify({
        opening_float_usd: Number(openingUsd.value) || 0,
        opening_float_bs: Number(openingBs.value) || 0,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    apply(await res.json());
    emit("shift-changed");
    emit("toast", { message: localize("Fondo actualizado"), type: "success" });
  } catch (e) {
    errorText.value = e.message;
  } finally {
    busy.value = "";
  }
};

const addMovement = async () => {
  const amount = Number(movement.value.amount);
  if (!amount || amount <= 0) {
    errorText.value = localize("Indique un monto positivo");
    return;
  }
  busy.value = "movement";
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/shifts/current/movements", {
      method: "POST",
      body: JSON.stringify({
        movement_type: movement.value.movement_type,
        amount,
        currency: movement.value.currency,
        reference: "",
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    movement.value = { movement_type: "CASH_IN", amount: null, currency: "USD" };
    await fetchCurrent(false);
    emit("toast", { message: localize("Movimiento registrado"), type: "success" });
  } catch (e) {
    errorText.value = e.message;
  } finally {
    busy.value = "";
  }
};

const closeShift = async () => {
  busy.value = "close";
  errorText.value = "";
  try {
    const payload = {};
    channels.forEach((c) => {
      payload[c.apiKey] = Number(actual.value[c.key]) || 0;
    });
    payload.authorized_by = authorizedBy.value.trim();
    payload.difference_reason =
      Math.abs(totalDiff.value) <= 0.01 ? "" : totalDiff.value < 0 ? "Faltante" : "Sobrante";
    payload.notes = "Cerrado desde POS";

    const res = await apiFetch("/api/pos/shifts/current/close", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    closeResult.value = { id: data.shift.id, difference: data.difference_usd };
    emit("toast", { message: localize("Caja cerrada correctamente"), type: "success" });
    apply(null, true);
    emit("shift-changed");
  } catch (e) {
    errorText.value = e.message;
  } finally {
    busy.value = "";
  }
};

const printFlow = async (shiftId) => {
  if (!shiftId || printingFlow.value) return;
  printingFlow.value = true;
  errorText.value = "";
  const win = window.open("", "_blank");
  try {
    const res = await apiFetch(`/api/pos/shifts/${shiftId}/flow.pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const url = URL.createObjectURL(await res.blob());
    if (win) win.location.href = url;
    else {
      const link = document.createElement("a");
      link.href = url;
      link.download = `flujo_z_${shiftId}.pdf`;
      link.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    if (win) win.close();
    errorText.value = e.message;
  } finally {
    printingFlow.value = false;
  }
};

const closeModal = () => emit("update:visible", false);
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Caja y turnos')"
    size="xl"
    panel-class="max-w-5xl"
    body-class="p-0"
    @close="closeModal"
  >
    <div class="space-y-5 p-6">
      <div v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
        {{ errorText }}
      </div>

      <div
        v-if="pendingFloat && tab === 'current'"
        class="rounded-lg border border-warning/40 bg-warning/10 px-4 py-3 text-sm text-warning"
        data-testid="shift-float-pending"
      >
        {{ $tv("Turno abierto automáticamente por la primera venta. Registre el fondo de caja antes de cerrar.") }}
      </div>

      <div class="inline-flex flex-wrap gap-1 rounded-xl border border-line bg-surface-raised/40 p-1.5">
        <button
          type="button"
          class="rounded-lg px-4 py-2 text-sm font-bold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          :class="tab === 'current' ? 'bg-accent text-white shadow-sm' : 'text-secondary hover:bg-surface hover:text-primary'"
          :aria-pressed="tab === 'current'"
          @click="tab = 'current'"
        >
          {{ $tv('Turno actual') }}
        </button>
        <button
          type="button"
          class="rounded-lg px-4 py-2 text-sm font-bold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          :class="tab === 'history' ? 'bg-accent text-white shadow-sm' : 'text-secondary hover:bg-surface hover:text-primary'"
          :aria-pressed="tab === 'history'"
          @click="tab = 'history'"
        >
          {{ $tv('Mis turnos') }}
        </button>
      </div>

      <div v-if="closeResult && tab === 'current'" class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-success/30 bg-success/10 px-3 py-2 text-sm text-success">
        <span>
          {{ $tv('Caja cerrada') }} #{{ closeResult.id }} · {{ $tv('Diferencia') }}:
          <span class="font-mono font-bold">{{ formatMoney(closeResult.difference) }}</span>
        </span>
        <AppButton variant="secondary" size="sm" :loading="printingFlow" @click="printFlow(closeResult.id)">
          {{ $tv('Imprimir flujo') }}
        </AppButton>
      </div>

      <div v-if="tab === 'history'">
        <PosShiftHistory :active="tab === 'history'" :visible="visible" />
      </div>

      <div v-else-if="loading" class="py-8 text-center text-sm text-muted">{{ $tv('Cargando...') }}</div>

      <template v-else>
        <div
          v-if="!current"
          class="grid gap-6 rounded-2xl border border-line bg-surface-raised/30 p-6 md:grid-cols-[minmax(0,1.15fr)_minmax(20rem,0.85fr)]"
        >
          <div class="flex items-start gap-4">
            <div class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
              <Wallet :size="24" />
            </div>
            <div class="min-w-0">
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv('Caja cerrada') }}</p>
              <h3 class="mt-1 text-xl font-black text-primary">{{ $tv('Abrir un nuevo turno') }}</h3>
              <p class="mt-2 max-w-md text-sm leading-relaxed text-muted">
                {{ $tv('Cuente el fondo inicial antes de la primera venta; puede ser 0.') }}
              </p>
              <p class="mt-3 max-w-md text-xs leading-relaxed text-muted">
                {{ $tv('Al cerrar se archiva el arqueo y no se puede reabrir el mismo turno.') }}
              </p>
            </div>
          </div>

          <div class="space-y-4 rounded-xl border border-line bg-surface p-5 shadow-sm">
            <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <BaseLabel>{{ $tv('Fondo USD') }}</BaseLabel>
                <BaseInput v-model="openingUsd" type="number" step="0.01" min="0" class="!h-10" />
              </div>
              <div>
                <BaseLabel>{{ $tv('Fondo Bs') }}</BaseLabel>
                <BaseInput v-model="openingBs" type="number" step="0.01" min="0" class="!h-10" />
              </div>
            </div>
            <AppButton
              variant="primary"
              size="md"
              class="w-full"
              :loading="busy === 'open'"
              @click="openShift"
            >{{ $tv('Abrir caja') }}</AppButton>
          </div>
        </div>

        <template v-else>
          <div
            class="flex flex-wrap items-end justify-between gap-4 rounded-xl border p-4 md:p-5"
            :class="pendingFloat ? 'border-warning/40 bg-warning/5' : 'border-success/30 bg-success/5'"
          >
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide" :class="pendingFloat ? 'text-warning' : 'text-success'">
                {{ pendingFloat ? $tv('Caja abierta · fondo pendiente') : $tv('Caja abierta') }}
                <span class="text-muted">#{{ current.shift.id }}</span>
              </p>
              <p class="mt-1 text-sm text-secondary">
                {{ $tv('Apertura:') }} {{ current.shift.opened_at }} · {{ $tv('Operador:') }}
                {{ current.shift.opened_by || current.shift.operator }}
              </p>
            </div>
            <div class="flex flex-wrap items-end gap-3">
              <div class="w-32">
                <BaseLabel>{{ $tv('Fondo USD') }}</BaseLabel>
                <BaseInput v-model="openingUsd" type="number" step="0.01" min="0" class="!h-10" />
              </div>
              <div class="w-36">
                <BaseLabel>{{ $tv('Fondo Bs') }}</BaseLabel>
                <BaseInput v-model="openingBs" type="number" step="0.01" min="0" class="!h-10" />
              </div>
              <AppButton
                variant="secondary"
                size="md"
                :loading="busy === 'float'"
                @click="saveFloat"
              >{{ pendingFloat ? $tv('Registrar fondo') : $tv('Actualizar fondo') }}</AppButton>
            </div>
          </div>

          <template v-if="summary">
            <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div class="rounded-xl border border-line bg-surface-raised p-4">
                <p class="text-[11px] uppercase font-bold text-muted">{{ $tv('Ventas Totales') }}</p>
                <p class="mt-1 font-mono text-lg font-black text-primary">{{ formatMoney(summary.total_sales_usd) }}</p>
              </div>
              <div class="rounded-xl border border-line bg-surface-raised p-4">
                <p class="text-[11px] uppercase font-bold text-muted">{{ $tv('Tickets') }}</p>
                <p class="mt-1 font-mono text-lg font-black text-primary">{{ summary.ticket_count || 0 }}</p>
              </div>
              <div class="rounded-xl border border-line bg-surface-raised p-4">
                <p class="text-[11px] uppercase font-bold text-muted">{{ $tv('Teórico caja') }}</p>
                <p class="mt-1 font-mono text-lg font-black text-primary">{{ formatMoney(expectedTotal) }}</p>
              </div>
            </div>

            <div class="overflow-hidden rounded-xl border border-line">
              <div class="grid grid-cols-12 bg-surface-raised px-4 py-3 text-[11px] uppercase font-bold text-muted">
                <span class="col-span-5">{{ $tv('Canal') }}</span>
                <span class="col-span-3 text-right">{{ $tv('Esperado') }}</span>
                <span class="col-span-4 text-right">{{ $tv('Real') }}</span>
              </div>
              <div
                v-for="c in channels"
                :key="c.key"
                class="grid grid-cols-12 items-center gap-3 border-t border-line/60 px-4 py-2.5"
              >
                <span class="col-span-5 text-sm font-medium text-primary">
                  {{ $tv(c.label) }}<span v-if="required(c)" class="text-danger">*</span>
                </span>
                <span class="col-span-3 text-right font-mono text-sm text-secondary">
                  {{ c.unit }} {{ formatNumber(expected[c.key] || 0, 2) }}
                </span>
                <div class="col-span-4 flex justify-end">
                  <BaseInput v-model="actual[c.key]" type="number" step="0.01" class="!h-10 w-full max-w-[12rem] text-right" />
                </div>
              </div>
            </div>

            <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line px-4 py-3">
              <span class="text-sm font-medium text-muted">{{ $tv('Diferencia') }}</span>
              <span class="font-mono text-xl font-black" :class="Math.abs(totalDiff) > 0.01 ? 'text-danger' : 'text-success'">
                {{ formatMoney(totalDiff) }}
              </span>
            </div>
            <div v-if="Math.abs(totalDiff) > 0.01">
              <BaseLabel>{{ $tv('Autorizado por') }} *</BaseLabel>
              <BaseInput v-model="authorizedBy" :placeholder="$tv('Nombre del supervisor')" class="!h-10" />
            </div>

            <div class="space-y-3 rounded-xl border border-line p-4">
              <div class="flex items-center justify-between">
                <p class="text-xs font-bold uppercase text-muted">
                  {{ $tv('Movimientos de efectivo') }} ({{ current.movements?.length || 0 }})
                </p>
              </div>
              <div class="flex flex-wrap items-end gap-3">
                <div class="w-32">
                  <BaseLabel>{{ $tv('Tipo') }}</BaseLabel>
                  <select v-model="movement.movement_type" class="h-10 w-full rounded border border-line bg-surface px-2 text-sm text-primary">
                    <option value="CASH_IN">{{ $tv('Entrada') }}</option>
                    <option value="CASH_OUT">{{ $tv('Salida') }}</option>
                  </select>
                </div>
                <div class="w-32">
                  <BaseLabel>{{ $tv('Monto') }}</BaseLabel>
                  <BaseInput v-model="movement.amount" type="number" step="0.01" min="0.01" class="!h-10" />
                </div>
                <div class="w-24">
                  <BaseLabel>{{ $tv('Moneda') }}</BaseLabel>
                  <select v-model="movement.currency" class="h-10 w-full rounded border border-line bg-surface px-2 text-sm text-primary">
                    <option value="USD">USD</option>
                    <option value="BS">Bs</option>
                  </select>
                </div>
                <AppButton variant="secondary" size="md" :loading="busy === 'movement'" @click="addMovement">
                  {{ $tv('Registrar') }}
                </AppButton>
              </div>
            </div>
          </template>

          <p class="text-xs leading-relaxed text-muted">
            {{ $tv('Al cerrar se archiva el arqueo y no se puede reabrir el mismo turno.') }}
          </p>
        </template>
      </template>
    </div>

    <template #footer>
      <div class="flex items-center justify-end gap-2">
        <AppButton variant="ghost" size="sm" @click="closeModal">{{ $tv('Cerrar ventana') }}</AppButton>
        <AppButton
          v-if="current && tab === 'current'"
          variant="primary"
          size="md"
          :disabled="!canClose"
          :loading="busy === 'close'"
          @click="closeShift"
        >{{ $tv('Confirmar y cerrar caja') }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>
