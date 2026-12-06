<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cierre de caja')"
    size="standard"
    body-class="p-0 overflow-hidden"
    :panel-class="authOpen ? '!w-[560px] !max-w-[95vw] !h-auto !max-h-[90vh]' : '!h-[90vh] !w-[95vw] !max-w-[1280px] !max-h-[90vh]'"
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
          <AppSegmented v-model="tab" :items="tabs" size="lg" />

          <div
            v-if="canManageShifts && tab === 'current'"
            class="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-surface-raised px-3 py-2"
          >
            <span class="text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv("Cajero / Caja") }}</span>
            <select
              v-model.number="selectedShiftId"
              data-testid="shift-selector"
              class="h-9 min-w-0 w-full flex-1 rounded-lg border border-line bg-surface px-2 text-sm font-bold text-primary outline-none focus:border-accent sm:max-w-[320px]"
              @change="changeShift"
            >
              <option v-for="shift in openShifts" :key="shift.id" :value="shift.id">
                #{{ shift.id }} · {{ shift.operator }} · {{ formatDateTime(shift.opened_at) }}
              </option>
            </select>
            <span v-if="openShifts.length === 0" class="text-[11px] font-bold text-muted">
              {{ $tv("No hay cajas abiertas") }}
            </span>
          </div>

          <div v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
            {{ errorText }}
          </div>

          <div v-if="tab === 'history'">
            <PosShiftHistory :active="tab === 'history'" :visible="visible" />
          </div>

          <div v-else-if="loading" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>

          <div v-else-if="current && !current.shift" class="mx-auto w-full max-w-[460px] space-y-4 py-4">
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
            <div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
              <section class="min-w-0 overflow-hidden rounded-xl border border-line bg-surface">
                <div class="flex items-center justify-between gap-4 border-b border-line px-4 py-3">
                  <div class="min-w-0">
                    <p class="text-[11px] font-bold uppercase tracking-wide" :class="isClosed ? 'text-success' : 'text-accent'">
                      {{ isClosed ? $tv("Cierre") : $tv("Caja") }}
                      <span class="text-muted">#{{ current.shift.id }}</span>
                    </p>
                    <p class="mt-0.5 text-[11px] text-muted">
                      {{ $tv("Apertura") }}: {{ formatDateTime(current.shift.opened_at) }}
                      <span v-if="isClosed"> · {{ $tv("Cierre") }}: {{ formatDateTime(current.shift.closed_at) }}</span>
                    </p>
                  </div>
                  <span
                    class="inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-wide"
                    :class="statusPill.class"
                  >
                    <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
                    {{ statusPill.text }}
                  </span>
                </div>

                <div class="grid grid-cols-3 gap-4 border-b border-line px-4 py-2.5">
                  <div>
                    <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Cajero") }}</p>
                    <p class="mt-0.5 truncate text-[13px] font-bold text-primary">{{ cashierName }}</p>
                  </div>
                  <div>
                    <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Tasa BCV") }}</p>
                    <p class="mt-0.5 font-mono text-[13px] font-bold text-primary">{{ formatNumber(rate, 4) }}</p>
                  </div>
                  <div>
                    <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Diferencia total USD") }}</p>
                    <p class="mt-0.5 font-mono text-[13px] font-extrabold" :class="diffTone(diff)">
                      {{ diff === null ? "—" : signedMoney(diff) }}
                    </p>
                  </div>
                </div>

                <div v-if="current.stale && !isClosed" class="border-b border-warning/30 bg-warning/10 px-4 py-2.5 text-[13px] text-warning">
                  {{ $tv("Esta caja viene de un día anterior sin cerrar. Ciérrela antes de continuar.") }}
                </div>

                <div class="border-b border-line px-4 py-3.5">
                  <div class="mb-2.5 flex items-center justify-between gap-3">
                    <h2 class="text-base font-black text-primary">{{ $tv("Resumen por módulo") }}</h2>
                    <span class="text-[11px] font-bold text-muted">{{ $tv("Solo lectura") }}</span>
                  </div>
                  <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
                    <div
                      v-for="scope in scopeSummary"
                      :key="scope.key"
                      class="rounded-lg border px-3 py-2.5"
                      :class="scope.key === 'total' ? 'border-accent/30 bg-accent/5' : 'border-line bg-surface-muted'"
                    >
                      <div class="flex items-baseline justify-between gap-2">
                        <span class="truncate text-[13px] font-extrabold" :class="scope.key === 'total' ? 'text-accent' : 'text-primary'">
                          {{ $tv(scope.label) }}
                        </span>
                        <span class="shrink-0 text-[11px] font-bold text-muted">{{ scope.tickets }} {{ $tv("fact.") }}</span>
                      </div>
                      <p class="mt-1 font-mono text-[18px] font-black text-primary">{{ formatMoney(scope.net_sales_usd) }}</p>
                      <div class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-bold text-muted">
                        <span>{{ $tv("Cobrado") }} <span class="font-mono text-secondary">{{ formatMoney(scope.collected_usd) }}</span></span>
                        <span v-if="scope.refunds_usd > 0">{{ $tv("Devuelto") }} <span class="font-mono text-danger">{{ formatMoney(scope.refunds_usd) }}</span></span>
                      </div>
                    </div>
                  </div>
                  <p class="mt-2 text-[11px] leading-4 text-muted">
                    {{ $tv("Los módulos son subtotales de la misma caja. El conteo y el cierre se hacen una sola vez en Total.") }}
                  </p>
                </div>

                <div class="px-4 py-3.5">
                  <h2 class="mb-2.5 text-[15px] font-black text-primary">{{ $tv("Formas de pago · arqueo") }}</h2>

                  <div class="overflow-hidden rounded-lg border border-line">
                    <div class="hidden grid-cols-[minmax(0,1.35fr)_minmax(0,0.9fr)_minmax(0,1fr)_minmax(0,0.85fr)] gap-3 border-b border-line bg-surface-muted px-3 py-2 text-[11px] font-extrabold uppercase tracking-wide text-muted sm:grid">
                      <span>{{ $tv("Canal") }}</span>
                      <span class="text-right">{{ $tv("Esperado") }}</span>
                      <span class="text-right">{{ $tv("Contado") }}</span>
                      <span class="text-right">{{ $tv("Diferencia") }}</span>
                    </div>

                    <div
                      v-for="channel in channelRows"
                      :key="channel.key"
                      class="grid grid-cols-1 gap-2 border-b border-line px-3 py-2.5 last:border-b-0 sm:grid-cols-[minmax(0,1.35fr)_minmax(0,0.9fr)_minmax(0,1fr)_minmax(0,0.85fr)] sm:items-center sm:gap-3"
                    >
                      <div class="flex min-w-0 items-center gap-2.5">
                        <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg" :class="channel.iconTone">
                          <component :is="channel.icon" :size="15" :stroke-width="1.8" />
                        </span>
                        <span class="truncate text-sm font-bold text-primary">{{ channel.label }}</span>
                      </div>

                      <div class="flex items-center justify-between gap-3 sm:justify-end sm:text-right">
                        <span class="text-[11px] font-bold uppercase text-muted sm:hidden">{{ $tv("Esperado") }}</span>
                        <span class="whitespace-nowrap font-mono text-sm font-semibold text-secondary">{{ channel.expectedText }}</span>
                      </div>

                      <div class="flex items-center justify-between gap-3 sm:justify-end">
                        <span class="text-[11px] font-bold uppercase text-muted sm:hidden">{{ $tv("Contado") }}</span>
                        <div
                          v-if="!isClosed"
                          class="flex h-9 w-full max-w-[240px] items-center rounded-lg border border-line-strong bg-surface pl-2.5 transition focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/10 sm:max-w-none"
                        >
                          <span class="shrink-0 text-[11px] font-bold text-muted">
                            {{ channel.currency === "USD" ? "$" : "Bs" }}
                          </span>
                          <input
                            v-model="actualCounts[channel.key]"
                            class="shift-input h-full w-full min-w-0 border-0 rounded-none bg-transparent px-2 text-right font-mono text-base font-bold text-primary shadow-none outline-none focus:border-0 focus:shadow-none focus:outline-none"
                            type="text"
                            inputmode="decimal"
                            autocomplete="off"
                            :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
                            :aria-label="channelInputLabel(channel)"
                            :data-testid="channelTestId(channel.key)"
                          />
                        </div>
                        <div v-else class="whitespace-nowrap font-mono text-sm font-bold text-primary sm:text-right">
                          {{ channel.actualText }}
                        </div>
                      </div>

                      <div class="flex items-center justify-between gap-3 sm:justify-end">
                        <span class="text-[11px] font-bold uppercase text-muted sm:hidden">{{ $tv("Diferencia") }}</span>
                        <span class="whitespace-nowrap font-mono text-sm font-extrabold" :class="diffTone(channel.diff)">
                          {{ channel.diffText }}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div v-if="!isClosed" class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <BaseLabel>
                        {{ $tv("Motivo de diferencia") }}
                        <span v-if="needsReason" class="text-warning">*</span>
                      </BaseLabel>
                      <textarea
                        data-testid="daily-cash-difference-reason"
                        v-model="differenceReason"
                        class="min-h-[64px] w-full resize-y rounded-lg border bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
                        :class="needsReason ? 'border-warning/60' : 'border-line-strong'"
                        :placeholder="$tv('Describe la diferencia')"
                      ></textarea>
                    </div>
                    <div>
                      <BaseLabel>{{ $tv("Observaciones") }}</BaseLabel>
                      <textarea
                        v-model="note"
                        class="min-h-[64px] w-full resize-y rounded-lg border border-line-strong bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
                        :placeholder="$tv('Observaciones adicionales')"
                      ></textarea>
                    </div>
                  </div>

                  <div v-else class="mt-3 grid grid-cols-1 gap-3 rounded-lg border border-line bg-surface-raised px-4 py-3 sm:grid-cols-2">
                    <div>
                      <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Motivo de diferencia") }}</p>
                      <p class="mt-1 text-sm text-primary">{{ current.shift.difference_reason || $tv("Sin diferencia") }}</p>
                    </div>
                    <div>
                      <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Observaciones") }}</p>
                      <p class="mt-1 text-sm text-primary">{{ current.shift.notes || "—" }}</p>
                    </div>
                  </div>
                </div>
              </section>

              <aside class="min-w-0">
                <section class="rounded-xl border border-line bg-surface shadow-sm">
                  <div class="border-b border-line px-4 py-3">
                    <h2 class="text-base font-black text-primary">{{ $tv("Resumen del cierre") }}</h2>
                  </div>

                  <div class="space-y-2.5 px-4 py-3">
                    <div class="flex items-baseline justify-between gap-3 text-xs">
                      <span class="text-muted">{{ $tv("Esperado en Bs") }}</span>
                      <span class="font-mono font-bold text-secondary">{{ formatBsAmount(closeSummary.expectedBs, { withSymbol: false }) }}</span>
                    </div>
                    <div class="flex items-baseline justify-between gap-3 text-xs">
                      <span class="text-muted">{{ $tv("Contado en Bs") }}</span>
                      <span class="font-mono font-bold text-secondary">{{ bareOrDash(closeSummary.countedBs, "Bs") }}</span>
                    </div>
                    <div class="flex items-baseline justify-between gap-3 text-xs">
                      <span class="text-muted">{{ $tv("Diferencia en Bs") }}</span>
                      <span class="font-mono font-bold" :class="diffTone(closeSummary.diffBs)">
                        {{ bareSigned(closeSummary.diffBs, "Bs") }}
                      </span>
                    </div>
                    <div class="flex items-baseline justify-between gap-3 text-xs">
                      <span class="text-muted">{{ $tv("Esperado en USD") }}</span>
                      <span class="font-mono font-bold text-secondary">{{ formatMoney(closeSummary.expectedUsd, { withSymbol: false }) }}</span>
                    </div>
                    <div class="flex items-baseline justify-between gap-3 text-xs">
                      <span class="text-muted">{{ $tv("Contado en USD") }}</span>
                      <span class="font-mono font-bold text-secondary">{{ bareOrDash(closeSummary.countedUsd, "USD") }}</span>
                    </div>
                    <div class="flex items-baseline justify-between gap-3 text-xs">
                      <span class="text-muted">{{ $tv("Diferencia en USD") }}</span>
                      <span class="font-mono font-bold" :class="diffTone(closeSummary.diffUsd)">
                        {{ bareSigned(closeSummary.diffUsd, "USD") }}
                      </span>
                    </div>
                  </div>

                  <div class="border-t border-line px-4 py-4">
                    <p class="text-[11px] font-extrabold uppercase tracking-wide text-muted">{{ $tv("Diferencia total USD") }}</p>
                    <p class="mt-1 font-mono text-[26px] font-black tracking-tight" :class="totalTone">
                      {{ diff === null ? "—" : signedMoney(diff) }}
                    </p>
                  </div>
                </section>
              </aside>
            </div>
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
      <div v-else class="flex w-full flex-wrap items-center justify-between gap-3">
        <p v-if="current && tab === 'current'" class="text-sm font-bold" :class="actionState.tone">
          {{ actionState.text }}
        </p>
        <div class="ml-auto flex items-center gap-2">
          <AppButton v-if="current && !isClosed && tab === 'current'" variant="secondary" size="lg" :disabled="busy" @click="resetCount">
            {{ $tv("Restablecer") }}
          </AppButton>
          <AppButton variant="secondary" size="lg" @click="closeModal">{{ $tv("Cerrar") }}</AppButton>
          <AppButton
            v-if="current && !isClosed && tab === 'current'"
            variant="primary"
            size="lg"
            :disabled="!canClose"
            :loading="busy"
            @click="closeCash"
          >{{ canCloseCash ? $tv("Cerrar caja y guardar") : $tv("Cerrar con autorización") }}</AppButton>
          <AppButton
            v-else-if="current && isClosed && tab === 'current'"
            variant="secondary"
            size="lg"
            :icon="FileText"
            :loading="printing"
            @click="printPdf(current.shift.id)"
          >{{ $tv("Ver PDF del cierre") }}</AppButton>
        </div>
      </div>
    </template>

  </BaseModal>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import PosShiftHistory from "./PosShiftHistory.vue";
import { Banknote, CreditCard, DollarSign, FileText, Fingerprint, Smartphone } from "lucide-vue-next";
import { apiFetch, readApiError } from "../../utils/api";
import { formatBsAmount, formatMoney, formatNumber, parseMoneyInput } from "../../utils/money";
import { getLanguage, localize, localizeTemplate } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  canCloseCash: { type: Boolean, default: true },
  canManageShifts: { type: Boolean, default: false },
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
const differenceReason = ref("");
const note = ref("");
const openingFloatUsd = ref("");
const openingFloatBs = ref("");
const opening = ref(false);
const openError = ref("");
const authOpen = ref(false);
const authPassword = ref("");
const authError = ref("");
const authPasswordRef = ref(null);

const CHANNEL_DEFS = [
  { key: "cardPos", label: "Punto de venta", currency: "Bs", icon: CreditCard, iconTone: "bg-accent/10 text-accent" },
  { key: "biopago", label: "Biopago", currency: "Bs", icon: Fingerprint, iconTone: "bg-accent/10 text-accent" },
  { key: "pagoMovil", label: "Pago Móvil", currency: "Bs", icon: Smartphone, iconTone: "bg-success/10 text-success" },
  { key: "cashBs", label: "Efectivo Bs", currency: "Bs", icon: Banknote, iconTone: "bg-warning/10 text-warning" },
  { key: "cashUsd", label: "Efectivo USD", currency: "USD", icon: DollarSign, iconTone: "bg-surface-muted text-secondary" },
];
const actualCounts = ref(Object.fromEntries(CHANNEL_DEFS.map((def) => [def.key, null])));

const tabs = computed(() => [
  { value: "current", label: localize("Caja del día") },
  { value: "history", label: localize("Historial") },
]);
const cash = computed(() => current.value?.cash || {});
const channels = computed(() => current.value?.channels || {});
const isClosed = computed(() => Boolean(current.value?.closed));
const rate = computed(() => Number(cash.value.bcv_rate || 0) || 1);
const cashierName = computed(
  () =>
    current.value?.shift?.operator ||
    current.value?.shift?.opened_by ||
    current.value?.shift?.closed_by ||
    "—",
);
const isBlank = (value) => value === null || value === undefined || value === "";
const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;
const toActual = (value) => {
  if (isBlank(value)) return null;
  const raw = String(value).trim();
  if (!raw) return null;
  const number = parseMoneyInput(raw);
  if (!Number.isFinite(number) || number < 0) return null;
  return round2(number);
};
const formatChannel = (value, currency) =>
  currency === "USD" ? formatMoney(value) : formatBsAmount(value);
const bareChannel = (value, currency) =>
  currency === "USD" ? formatMoney(value, { withSymbol: false }) : formatBsAmount(value, { withSymbol: false });
const bareOrDash = (value, currency) =>
  value === null || value === undefined ? "—" : bareChannel(value, currency);
const bareSigned = (value, currency) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "—";
  return `${value > 0 ? "+" : "−"} ${bareChannel(Math.abs(value), currency)}`;
};
const moneyOrDash = (value, currency) =>
  value === null || value === undefined ? "—" : formatChannel(value, currency);
const signedChannel = (value, currency) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "—";
  return `${value > 0 ? "+" : "−"} ${formatChannel(Math.abs(value), currency)}`;
};
const signedMoney = (value) => {
  if (value === null || value === undefined) return "—";
  if (Math.abs(value) < 0.005) return formatMoney(0);
  return `${value > 0 ? "+" : "−"} ${formatMoney(Math.abs(value))}`;
};
const scopeSummary = computed(() =>
  (current.value?.scope_summary || []).map((scope) => ({
    ...scope,
    net_sales_usd: Number(scope.net_sales_usd || 0),
    collected_usd: Number(scope.collected_usd || 0),
    refunds_usd: Number(scope.refunds_usd || 0),
  })),
);
// 盲点关班：未关账时后端不下发系统应收，收银员先数钱，差额等提交后才知道。
const blind = computed(() => Boolean(current.value?.blind) && !isClosed.value);
const channelRows = computed(() =>
  CHANNEL_DEFS.map((def) => {
    const payload = channels.value?.[def.key] || {};
    const expected = round2(payload.expected ?? 0);
    const rawActual = isClosed.value ? payload.actual : actualCounts.value[def.key];
    const actual = toActual(rawActual);
    const diff = actual === null || blind.value ? null : round2(actual - expected);
    return {
      ...def,
      label: localize(def.label),
      expected,
      actual,
      diff,
      expectedText: blind.value ? "—" : formatChannel(expected, def.currency),
      actualText: formatChannel(actual ?? 0, def.currency),
      diffText: signedChannel(diff, def.currency),
    };
  }),
);
const allCounted = computed(() => channelRows.value.every((channel) => channel.actual !== null));
const diff = computed(() => {
  if (isClosed.value) return Number(cash.value.difference_usd ?? 0);
  if (!allCounted.value) return null;
  return round2(
    channelRows.value.reduce(
      (total, channel) =>
        total + (channel.diff || 0) / (channel.currency === "Bs" ? rate.value : 1),
      0,
    ),
  );
});
const hasDiff = computed(() => diff.value !== null && Math.abs(diff.value) >= 0.01);
const diffTone = (value) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "text-muted";
  return value < 0 ? "text-danger" : "text-warning";
};
const totalTone = computed(() => {
  if (diff.value === null) return "text-muted";
  if (Math.abs(diff.value) < 0.01) return "text-success";
  return diff.value < 0 ? "text-danger" : "text-warning";
});
const closeSummary = computed(() => {
  const bsRows = channelRows.value.filter((channel) => channel.currency === "Bs");
  const usdRow = channelRows.value.find((channel) => channel.key === "cashUsd");
  const bsComplete = bsRows.every((channel) => channel.actual !== null);
  const expectedBs = blind.value
    ? null
    : round2(bsRows.reduce((total, channel) => total + channel.expected, 0));
  const countedBs = bsComplete
    ? round2(bsRows.reduce((total, channel) => total + (channel.actual || 0), 0))
    : null;
  const diffBs = bsComplete
    ? round2(bsRows.reduce((total, channel) => total + (channel.diff || 0), 0))
    : null;
  return {
    expectedBs,
    countedBs,
    diffBs,
    expectedUsd: blind.value ? null : round2(usdRow?.expected ?? 0),
    countedUsd: usdRow?.actual ?? null,
    diffUsd: usdRow?.diff ?? null,
  };
});
const statusPill = computed(() => {
  if (isClosed.value) return { text: localize("Cerrada"), class: "border-success/20 bg-success/10 text-success" };
  if (diff.value === null) return { text: localize("Caja abierta"), class: "border-accent/20 bg-accent/10 text-accent" };
  if (hasDiff.value) return { text: localize("Con diferencia"), class: "border-warning/25 bg-warning/10 text-warning" };
  return { text: localize("Cuadrado"), class: "border-success/20 bg-success/10 text-success" };
});
const actionState = computed(() => {
  if (isClosed.value) return { text: localize("Cierre guardado"), tone: "text-success" };
  if (!props.canCloseCash) return { text: localize("Cierre requiere autorización de administrador"), tone: "text-warning" };
  if (diff.value === null) {
    return {
      text: localizeTemplate("Complete el contado de los {count} canales", { count: CHANNEL_DEFS.length }),
      tone: "text-warning",
    };
  }
  if (hasDiff.value && !differenceReason.value.trim()) {
    return { text: localize("Falta el motivo de la diferencia"), tone: "text-warning" };
  }
  if (hasDiff.value) return { text: localize("Listo para cerrar"), tone: "text-success" };
  return { text: localize("Caja cuadrada"), tone: "text-success" };
});
const needsReason = computed(() => hasDiff.value && !differenceReason.value.trim());
const canClose = computed(
  () =>
    Boolean(current.value) &&
    !isClosed.value &&
    // 盲点模式下前端算不出差额，只要渠道都数完就允许提交，差额由服务端判定
    (diff.value !== null || (blind.value && allCounted.value)) &&
    !needsReason.value &&
    !busy.value,
);

function formatDateTime(value) {
  if (!value) return "-";
  const [date, time] = String(value).split(" ");
  return time ? `${date} · ${time.slice(0, 5)}` : date;
}

function channelTestId(key) {
  if (key === "cashUsd") return "daily-cash-actual-usd";
  if (key === "cashBs") return "daily-cash-actual-bs";
  return `daily-cash-actual-${key}`;
}

function channelInputLabel(channel) {
  return `${channel.label} · ${localize("Contado")}`;
}

function resetCount() {
  actualCounts.value = Object.fromEntries(CHANNEL_DEFS.map((def) => [def.key, null]));
  differenceReason.value = "";
  note.value = "";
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

async function fetchCurrent(reset = false) {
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

async function changeShift() {
  await fetchCurrent(true);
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
    await fetchCurrent(true);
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
    await fetchCurrent(true);
    if (props.canManageShifts) {
      await loadOpenShifts();
      if (selectedShiftId.value == null && current.value?.shift?.id) {
        selectedShiftId.value = current.value.shift.id;
      }
    }
  },
);

function cancelAuth() {
  if (busy.value) return;
  authOpen.value = false;
  authError.value = "";
  authPassword.value = "";
}

async function submitAuth() {
  const password = authPassword.value.trim();
  if (!password) {
    authError.value = localize("Ingrese la contraseña de administrador");
    return;
  }
  await performClose({ auth_mode: "password", authorization: password });
}

async function closeCash() {
  if (!canClose.value) return;
  if (!props.canCloseCash) {
    authOpen.value = true;
    authError.value = "";
    authPassword.value = "";
    nextTick(() => authPasswordRef.value?.focus?.());
    return;
  }
  await performClose();
}

async function performClose(auth = null) {
  busy.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/cash-close/close", {
      method: "POST",
      body: JSON.stringify({
        actual_cash_usd: parseMoneyInput(actualCounts.value.cashUsd),
        actual_cash_bs: parseMoneyInput(actualCounts.value.cashBs),
        actual_card_pos: parseMoneyInput(actualCounts.value.cardPos),
        actual_biopago: parseMoneyInput(actualCounts.value.biopago),
        actual_pago_movil: parseMoneyInput(actualCounts.value.pagoMovil),
        // 盲点模式下提交前算不出差额，原因也一并带上：真出现差额时服务端就能直接受理
        difference_reason: differenceReason.value.trim(),
        notes: note.value.trim(),
        ...(props.canManageShifts && selectedShiftId.value
          ? { shift_id: selectedShiftId.value }
          : {}),
        ...(auth ? auth : {}),
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    authOpen.value = false;
    authError.value = "";
    emit("toast", { message: localize("Cierre de caja guardado"), type: "success" });
    emit("shift-changed");
  } catch (e) {
    if (auth) authError.value = e.message;
    else errorText.value = e.message;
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
