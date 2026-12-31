<template>
  <section class="min-w-0 overflow-hidden rounded-xl border border-line bg-surface" data-testid="shift-close-panel">
    <!-- 身份条 -->
    <div class="flex flex-wrap items-center justify-between gap-3 px-4 py-3 md:px-5">
      <div class="min-w-0">
        <div class="flex items-center gap-2">
          <span class="text-[13px] font-black text-primary">
            {{ $tv("Caja") }} #{{ current?.shift?.id }}
          </span>
          <span
            class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-black uppercase tracking-wide"
            :class="statusPill.class"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
            {{ statusPill.text }}
          </span>
        </div>
        <p class="mt-1 truncate text-xs text-muted">
          {{ cashierName }}
          <span class="mx-1.5 text-line-strong">·</span>
          {{ formatDateTime(current?.shift?.opened_at) }}
          <span v-if="isClosed"> → {{ formatDateTime(current?.shift?.closed_at) }}</span>
          <span class="mx-1.5 text-line-strong">·</span>
          {{ $tv("Tasa BCV") }} <span class="font-mono">{{ formatNumber(rate, 4) }}</span>
        </p>
      </div>
    </div>

    <div
      v-if="current?.stale && !isClosed"
      class="border-y border-warning/30 bg-warning/10 px-4 py-2.5 text-[13px] text-warning md:px-5"
    >
      {{ $tv("Esta caja viene de un día anterior sin cerrar. Ciérrela antes de continuar.") }}
    </div>

    <!-- 汇总：小字标签 + 一处强调差额，不再四块等权卡片 -->
    <div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 border-t border-line bg-surface-muted/40 px-4 py-3 md:px-5">
      <dl class="flex flex-wrap items-baseline gap-x-6 gap-y-2">
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-semibold text-muted">{{ $tv("Ventas netas del día") }}</dt>
          <dd class="font-mono text-[15px] font-bold text-primary">{{ formatMoney(day.net_sales_usd ?? day.total_sales_usd) }}</dd>
        </div>
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-semibold text-muted">{{ $tv("Gastos") }}</dt>
          <dd class="font-mono text-[15px] font-bold text-primary">{{ formatMoney(day.expenses_usd) }}</dd>
        </div>
        <div class="flex items-baseline gap-2">
          <dt class="text-[11px] font-semibold text-muted">{{ $tv("Devoluciones") }}</dt>
          <dd class="font-mono text-[15px] font-bold" :class="Number(day.refunds_usd || 0) > 0 ? 'text-primary' : 'text-muted'">
            {{ Number(day.refunds_usd || 0) > 0 ? "-" + formatMoney(day.refunds_usd) : "—" }}
          </dd>
        </div>
      </dl>
      <div class="flex items-baseline gap-2">
        <span class="text-[11px] font-semibold text-muted">{{ $tv("Diferencia") }}</span>
        <span class="font-mono text-[19px] font-black leading-none" :class="totalTone">
          {{ diff === null ? "—" : signedMoney(diff) }}
        </span>
      </div>
    </div>

    <!-- 点钞 -->
    <div class="px-4 pb-3.5 pt-3.5 md:px-5">
      <div class="mb-2.5 flex flex-wrap items-baseline justify-between gap-2">
        <h2 class="text-[14px] font-black text-primary">{{ $tv("Formas de pago") }}</h2>
        <p v-if="blind" class="text-[11px] font-semibold text-muted">
          {{ $tv("Cuente cada canal; el esperado se calcula al cerrar.") }}
        </p>
      </div>

      <div class="overflow-hidden rounded-xl border border-line">
        <div
          class="hidden items-center gap-3 border-b border-line bg-surface-muted px-4 py-2 text-[10px] font-bold uppercase tracking-wide text-muted md:grid"
          :class="blind ? 'grid-cols-[minmax(0,1fr)_minmax(0,1fr)]' : 'grid-cols-[minmax(0,1.2fr)_minmax(0,0.9fr)_minmax(0,1fr)]'"
        >
          <span>{{ $tv("Canal") }}</span>
          <template v-if="!blind">
            <span class="text-right">{{ $tv("Esperado") }}</span>
            <span class="text-right">{{ $tv("Contado") }}</span>
          </template>
          <span v-else class="text-right">{{ $tv("Contado") }}</span>
        </div>

        <div
          v-for="row in visibleRows"
          :key="row.key"
          class="grid grid-cols-1 items-center gap-2 border-b border-line px-3.5 py-2 last:border-b-0 md:gap-3 md:px-4"
          :class="blind ? 'md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]' : 'md:grid-cols-[minmax(0,1.2fr)_minmax(0,0.9fr)_minmax(0,1fr)]'"
        >
          <div class="flex min-w-0 items-center gap-2.5">
            <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-md" :class="row.iconTone">
              <component :is="row.icon" :size="14" :stroke-width="1.8" />
            </span>
            <span class="truncate text-[13px] font-bold text-primary">{{ row.label }}</span>
          </div>

          <div v-if="!blind" class="flex items-center justify-between gap-3 md:justify-end">
            <span class="text-[10px] font-bold uppercase text-muted md:hidden">{{ $tv("Esperado") }}</span>
            <span class="whitespace-nowrap font-mono text-[13px] tabular-nums text-secondary">{{ row.expectedText }}</span>
          </div>

          <div class="flex items-center justify-between gap-3 md:justify-end">
            <span class="text-[10px] font-bold uppercase text-muted md:hidden">{{ $tv("Contado") }}</span>
            <div
              v-if="!isClosed"
              class="flex w-[220px] max-w-[68%] flex-col items-end gap-1 md:w-full md:max-w-none"
            >
              <div class="flex h-9 w-full items-center rounded-lg border border-line-strong bg-surface pl-2.5 transition focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/10">
                <span class="shrink-0 text-[11px] font-bold text-muted">{{ row.currency === "USD" ? "$" : "Bs" }}</span>
                <input
                  v-model="actuals[row.key]"
                  class="cash-input h-full w-full min-w-0 rounded-none border-0 bg-transparent px-2 text-right font-mono text-[15px] font-bold text-primary shadow-none outline-none focus:border-0 focus:shadow-none focus:outline-none"
                  type="text"
                  inputmode="decimal"
                  autocomplete="off"
                  placeholder="—"
                  :aria-label="channelInputLabel(row)"
                  :data-testid="channelTestId(row.key)"
                />
              </div>
              <span
                v-if="!blind && row.actual !== null && Math.abs(row.diff) >= 0.01"
                class="pr-1 font-mono text-[11px] font-bold tabular-nums"
                :class="diffTone(row.diff)"
              >
                {{ row.diffText }}
              </span>
            </div>
            <div v-else class="whitespace-nowrap font-mono text-[13px] font-bold tabular-nums text-primary md:text-right">
              {{ row.actualText }}
            </div>
          </div>

        </div>

        <div
          v-if="hiddenRows.length"
          class="border-t border-line bg-surface-raised px-3.5 py-2 md:px-4"
          data-testid="zero-channels-row"
        >
          <p class="text-[11px] font-semibold text-muted">
            {{ hiddenRows.length }} {{ $tv("Canales sin movimiento") }}
            <template v-if="!isClosed">
              <span class="mx-1 text-line-strong">·</span>
              {{ $tv("se cuentan como 0") }}
            </template>
          </p>
        </div>
      </div>

      <div v-if="!isClosed && hasDiff" class="mt-3">
        <BaseLabel>
          {{ $tv("Motivo de diferencia") }}
          <span class="text-warning">*</span>
        </BaseLabel>
        <textarea
          v-model="differenceReason"
          class="min-h-[60px] w-full resize-y rounded-lg border bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
          :class="needsReason ? 'border-warning/60' : 'border-line-strong'"
          :placeholder="$tv('Describe la diferencia')"
          data-testid="daily-cash-difference-reason"
        ></textarea>
      </div>

      <div v-if="!isClosed" class="mt-2 flex flex-wrap items-center justify-between gap-2">
        <button
          v-if="!noteOpen && !note"
          type="button"
          class="text-[12px] font-semibold text-accent transition hover:underline"
          data-testid="add-note-toggle"
          @click="noteOpen = true"
        >
          + {{ $tv("Agregar nota") }}
        </button>
        <div v-else class="w-full">
          <BaseLabel>{{ $tv("Observaciones") }}</BaseLabel>
          <textarea
            v-model="note"
            class="min-h-[52px] w-full resize-y rounded-lg border border-line-strong bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
            :placeholder="$tv('Observaciones adicionales')"
            data-testid="daily-cash-notes"
          ></textarea>
        </div>
        <p v-if="!isClosed && diff !== null" class="text-[11px] font-semibold text-muted">
          {{ $tv("Contado en Bs") }} <span class="font-mono">{{ bareChannel(countedBs, "Bs") }}</span>
          <span class="mx-1.5">·</span>
          {{ $tv("Contado en USD") }} <span class="font-mono">{{ bareChannel(countedUsd, "USD") }}</span>
        </p>
      </div>

      <div v-else class="mt-3 space-y-1.5 rounded-lg border border-line bg-surface-raised px-3.5 py-2.5">
        <p class="flex gap-2 text-[12px] leading-5">
          <span class="w-[150px] shrink-0 font-semibold text-muted">{{ $tv("Motivo de diferencia") }}</span>
          <span class="min-w-0 flex-1 text-primary">{{ current?.shift?.difference_reason || $tv("Sin diferencia") }}</span>
        </p>
        <p v-if="current?.shift?.notes" class="flex gap-2 text-[12px] leading-5">
          <span class="w-[150px] shrink-0 font-semibold text-muted">{{ $tv("Observaciones") }}</span>
          <span class="min-w-0 flex-1 text-primary">{{ current.shift.notes }}</span>
        </p>
      </div>

      <div class="mt-3 rounded-lg border border-line bg-surface-raised/50" data-testid="shift-cash-movements">
        <div class="flex items-center justify-between gap-2 px-3 py-2">
          <p class="text-[12px] font-black text-primary">
            {{ $tv("Movimientos de efectivo") }}
            <span class="ml-1 font-mono text-[11px] font-bold text-muted">{{ movements.length }}</span>
          </p>
          <AppButton
            v-if="!isClosed && canEditMovements"
            variant="secondary"
            size="sm"
            :icon="Plus"
            data-testid="add-cash-movement"
            @click="movementModalVisible = true"
          >
            {{ $tv("Registrar movimiento") }}
          </AppButton>
        </div>

        <p v-if="!movements.length" class="border-t border-line px-3 py-2 text-[11px] text-muted">
          {{ $tv("No hay movimientos en este turno") }}
        </p>
        <ul v-else class="max-h-44 divide-y divide-line overflow-y-auto border-t border-line">
          <li
            v-for="movement in movementRows"
            :key="movement.id"
            class="flex items-start justify-between gap-3 px-3 py-2"
          >
            <div class="min-w-0">
              <p class="flex flex-wrap items-center gap-x-1.5 text-[12px] font-bold text-primary">
                <span
                  class="font-mono text-[13px] leading-none"
                  :class="movement.movement_type === 'CASH_IN' ? 'text-success' : 'text-danger'"
                >{{ movement.movement_type === "CASH_IN" ? "+" : "−" }}</span>
                <span>{{ $tv(cashMovementCategoryKey(movement.category)) }}</span>
                <span class="text-[10px] font-normal text-muted">{{ movementTime(movement.created_at) }}</span>
              </p>
              <p v-if="movementDescription(movement)" class="mt-0.5 truncate text-[11px] text-muted">
                {{ movementDescription(movement) }}
              </p>
            </div>
            <span
              class="shrink-0 whitespace-nowrap font-mono text-[13px] font-bold tabular-nums"
              :class="movement.movement_type === 'CASH_IN' ? 'text-success' : 'text-danger'"
            >{{ movementAmountText(movement) }}</span>
          </li>
        </ul>
      </div>

      <details class="group mt-3" data-testid="close-detail">
        <summary class="flex cursor-pointer list-none items-center gap-1.5 py-1 text-[12px] font-semibold text-secondary">
          <ChevronDown :size="14" class="text-muted transition-transform group-open:rotate-180" />
          {{ $tv("Ver detalle del día") }}
        </summary>
        <div class="mt-2 rounded-lg border border-line bg-surface px-3 py-3">
          <div class="grid grid-cols-2 gap-x-5 gap-y-2">
            <div v-for="scope in scopeSummary" :key="scope.key" class="flex items-baseline justify-between gap-3">
              <span class="truncate text-[11px] font-semibold text-muted">
                {{ $tv(scope.label) }}
                <span class="ml-1 text-[10px] text-muted/80">{{ scope.tickets }} {{ $tv("fact.") }}</span>
              </span>
              <span class="font-mono text-[13px] font-bold tabular-nums" :class="scope.net_sales_usd < 0 ? 'text-danger' : 'text-primary'">
                {{ formatMoney(scope.net_sales_usd) }}
              </span>
            </div>
          </div>

          <div class="mt-3 grid grid-cols-2 gap-x-5 gap-y-1.5 border-t border-line pt-2.5 text-[12px] md:grid-cols-3">
            <div class="flex justify-between gap-3">
              <span class="text-muted">{{ $tv("Ventas a crédito del día") }}</span>
              <span class="font-mono font-bold text-warning">{{ formatMoney(day.wholesale_credit_usd) }}</span>
            </div>
            <div class="flex justify-between gap-3">
              <span class="text-muted">{{ $tv("Devoluciones") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(day.refunds_usd) }}</span>
            </div>
            <div class="flex justify-between gap-3">
              <span class="text-muted">{{ $tv("Fondo inicial") }}</span>
              <span class="font-mono font-bold text-primary">
                {{ formatMoney(current?.shift?.opening_float_usd) }} + {{ formatBsAmount(current?.shift?.opening_float_bs) }}
              </span>
            </div>
          </div>

          <p class="mt-2.5 text-[11px] leading-4 text-muted">
            {{ $tv("La tasa BCV queda bloqueada al abrir el día; el cierre usa ese mismo valor.") }}
          </p>
        </div>
      </details>
    </div>

    <!-- 底栏：页面里自成一栏；放进弹窗时由弹窗统一出操作栏 -->
    <div
      v-if="showFooter"
      class="z-20 flex flex-col gap-3 border-t border-line bg-surface px-4 py-3 md:flex-row md:items-center md:justify-between md:px-5 xl:sticky xl:bottom-0"
    >
      <p class="text-sm font-bold" :class="actionState.tone">{{ actionState.text }}</p>
      <div class="flex items-center justify-end gap-2">
        <AppButton variant="secondary" :icon="FileText" @click="emit('print')">
          {{ $tv("Imprimir resumen") }}
        </AppButton>
        <template v-if="!isClosed">
          <AppButton
            variant="ghost"
            icon-only
            :icon="RotateCcw"
            :tooltip="$tv('Restablecer')"
            :disabled="busy"
            @click="resetCount"
          />
          <AppButton
            variant="primary"
            write-action
            :loading="busy"
            :disabled="!canSubmit"
            data-testid="daily-cash-close-btn"
            @click="submit"
          >
            {{ busy ? $tv("Guardando...") : canCloseCash ? $tv("Cerrar caja y guardar") : $tv("Cerrar con autorización") }}
          </AppButton>
        </template>
      </div>
    </div>

    <CashMovementModal
      :visible="movementModalVisible"
      :shift-id="shift.id"
      :mode="movementMode"
      @update:visible="movementModalVisible = $event"
      @saved="handleMovementSaved"
    />
  </section>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { ChevronDown, FileText, Plus, RotateCcw } from "lucide-vue-next";
import BaseLabel from "../ui/BaseLabel.vue";
import AppButton from "../ui/AppButton.vue";
import CashMovementModal from "./CashMovementModal.vue";
import { formatBsAmount, formatMoney, formatNumber, parseMoneyInput } from "../../utils/money";
import { cashMovementCategoryKey } from "../../utils/cashMovements";
import { localize, localizeTemplate, getLanguage } from "../../composables/useI18n";
import {
  SHIFT_CHANNELS as CHANNEL_DEFS,
  blankCounts,
  useShiftCount,
  bareChannel,
  signedMoney,
} from "../../composables/useShiftCount";

const props = defineProps({
  current: { type: Object, default: null },
  canCloseCash: { type: Boolean, default: true },
  canEditMovements: { type: Boolean, default: false },
  movementMode: { type: String, default: "current" },
  busy: { type: Boolean, default: false },
  fiscalModeEnabled: { type: Boolean, default: false },
  // 弹窗里由弹窗外壳统一放操作按钮，避免两排“关闭”打架。
  showFooter: { type: Boolean, default: true },
});

const emit = defineEmits(["close", "print", "movements-changed"]);

const actuals = ref(blankCounts());
const differenceReason = ref("");
const note = ref("");
const noteOpen = ref(false);
const movementModalVisible = ref(false);

const shift = computed(() => props.current?.shift || {});
const day = computed(() => props.current?.day || {});
const cash = computed(() => props.current?.cash || {});
const channels = computed(() => props.current?.channels || {});
const isClosed = computed(() => Boolean(props.current?.closed));
const rate = computed(() => Number(cash.value.bcv_rate || 0) || 1);
const blind = computed(() => Boolean(props.current?.blind) && !isClosed.value);
const cashierName = computed(
  () => shift.value.operator || shift.value.opened_by || shift.value.closed_by || "—",
);
const movements = computed(() =>
  Array.isArray(props.current?.movements) ? props.current.movements : [],
);
const movementRows = computed(() => [...movements.value].reverse());

const scopeSummary = computed(() =>
  (props.current?.scope_summary || []).map((scope) => ({
    ...scope,
    net_sales_usd: Number(scope.net_sales_usd || 0),
    collected_usd: Number(scope.collected_usd || 0),
    refunds_usd: Number(scope.refunds_usd || 0),
  })),
);

// 有流水的渠道常显；没流水的折成一行，且不填就当 0，不让人每天抄 5 次。
const hasMovement = (key) => Boolean(channels.value?.[key]?.has_movement);
const effectiveActuals = computed(() => {
  const base = { ...actuals.value };
  if (isClosed.value) return base;
  for (const def of CHANNEL_DEFS) {
    if (hasMovement(def.key)) continue;
    const value = base[def.key];
    if (value === null || value === undefined || value === "") base[def.key] = "0";
  }
  return base;
});

const { channelRows, allCounted, diff, hasDiff, diffTone, totalTone, closeSummary, statusPill } =
  useShiftCount({ current: computed(() => props.current), actuals: effectiveActuals, isClosed, blind, rate });
const visibleRows = computed(() =>
  channelRows.value.filter(
    (row) => hasMovement(row.key) || (isClosed.value && Math.abs(row.actual || 0) >= 0.005),
  ),
);
const hiddenRows = computed(() => channelRows.value.filter((row) => !visibleRows.value.includes(row)));
const countedBs = computed(() => closeSummary.value.countedBs);
const countedUsd = computed(() => closeSummary.value.countedUsd);

const needsReason = computed(() => hasDiff.value && !differenceReason.value.trim());
const canSubmit = computed(
  () =>
    Boolean(props.current) &&
    !isClosed.value &&
    (diff.value !== null || (blind.value && allCounted.value)) &&
    !needsReason.value &&
    !props.busy,
);

const actionState = computed(() => {
  if (isClosed.value) return { text: localize("Cierre guardado"), tone: "text-success" };
  if (!props.canCloseCash) {
    return { text: localize("Cierre requiere autorización de administrador"), tone: "text-warning" };
  }
  if (diff.value === null) {
    return {
      text: localizeTemplate("Complete el contado de los {count} canales", {
        count: visibleRows.value.filter((row) => row.actual === null).length || visibleRows.value.length,
      }),
      tone: "text-warning",
    };
  }
  if (hasDiff.value && !differenceReason.value.trim()) {
    return { text: localize("Falta el motivo de la diferencia"), tone: "text-warning" };
  }
  if (hasDiff.value) return { text: localize("Listo para cerrar"), tone: "text-success" };
  return { text: localize("Caja cuadrada"), tone: "text-success" };
});

function formatDateTime(value) {
  if (!value) return "-";
  const [date, time] = String(value).split(" ");
  const d = new Date(`${date}T${(time || "00:00").slice(0, 8)}`);
  const shownDate = Number.isNaN(d.getTime())
    ? date
    : d.toLocaleDateString(getLanguage() === "zh" ? "zh-CN" : getLanguage() === "en" ? "en-US" : "es-VE", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
      });
  return time ? `${shownDate} · ${time.slice(0, 5)}` : shownDate;
}

function channelTestId(key) {
  if (key === "cashUsd") return "daily-cash-actual-usd";
  if (key === "cashBs") return "daily-cash-actual-bs";
  return `daily-cash-actual-${key}`;
}

function channelInputLabel(row) {
  return `${row.label} · ${localize("Contado")}`;
}

function resetCount() {
  actuals.value = blankCounts();
  differenceReason.value = "";
  note.value = "";
  noteOpen.value = false;
}

function movementDescription(movement) {
  return [movement?.reference, movement?.notes].filter(Boolean).join(" · ");
}

function movementTime(value) {
  if (!value) return "";
  const raw = String(value);
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(raw) ? raw : `${raw.replace(" ", "T")}Z`;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return raw.slice(11, 16);
  const lang = getLanguage();
  return parsed.toLocaleTimeString(lang === "zh" ? "zh-CN" : lang === "en" ? "en-US" : "es-VE", {
    timeZone: "America/Caracas",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function movementAmountText(movement) {
  const amount = Math.abs(Number(movement?.amount || 0));
  const isBs = ["BS", "VES"].includes(String(movement?.currency || "").toUpperCase());
  const text = isBs ? formatBsAmount(amount) : formatMoney(amount);
  return `${movement?.movement_type === "CASH_OUT" ? "-" : "+"}${text}`;
}

function handleMovementSaved() {
  emit("movements-changed");
}

function submit() {
  if (!canSubmit.value) return;
  emit("close", {
    actual_cash_usd: parseMoneyInput(actuals.value.cashUsd),
    actual_cash_bs: parseMoneyInput(actuals.value.cashBs),
    actual_card_pos: parseMoneyInput(actuals.value.cardPos),
    actual_biopago: parseMoneyInput(actuals.value.biopago),
    actual_pago_movil: parseMoneyInput(actuals.value.pagoMovil),
    difference_reason: differenceReason.value.trim(),
    notes: note.value.trim(),
  });
}

function syncFromCurrent(reset) {
  if (reset) resetCount();
  if (!props.current?.closed) return;
  const saved = {};
  for (const def of CHANNEL_DEFS) {
    saved[def.key] = Number(channels.value?.[def.key]?.actual || 0);
  }
  actuals.value = saved;
  differenceReason.value = shift.value.difference_reason || "";
  note.value = shift.value.notes || "";
}

watch(
  () => props.current?.shift?.id,
  () => syncFromCurrent(true),
  { immediate: true },
);
watch(
  () => props.current?.closed,
  (closed) => syncFromCurrent(false),
);

defineExpose({ resetCount, submit, canSubmit, actionState });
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
