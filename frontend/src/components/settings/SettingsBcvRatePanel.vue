<template>
<div class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
  <div class="min-w-0 space-y-4">
    <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
      <div class="flex items-start gap-3 border-b border-line pb-4">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <TrendingUp :size="20" />
        </div>
        <div class="min-w-0">
          <h3 class="text-base font-bold text-primary">{{ $tv("Configuración de Tasa") }}</h3>
        </div>
        <span
          data-testid="system-rate-lock"
          class="ml-auto shrink-0 rounded-md px-2 py-1 text-[10px] font-black uppercase tracking-wider"
          :class="showBillingRate ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'"
        >
          {{ showBillingRate ? $tv("Bloqueada hoy") : $tv("Sin bloqueo") }}
        </span>
      </div>

      <div class="mt-5">
        <label class="text-sm font-black text-primary">{{ tExt.rateTitle }}</label>
        <p class="mt-1 text-xs leading-relaxed text-secondary">{{ tExt.rateDesc }}</p>
        <div class="mt-3 flex items-center gap-3">
          <div class="relative flex-1">
            <span class="absolute left-4 top-1/2 -translate-y-1/2 text-sm font-bold text-muted">Bs.</span>
            <input
              v-model.number="rateInput"
              data-testid="system-bcv-rate"
              type="number"
              step="0.0001"
              :disabled="!canManageRate"
              class="w-full rounded-xl border border-line bg-surface py-4 pl-12 pr-4 text-2xl font-black font-mono text-primary outline-none transition-colors focus:border-accent disabled:cursor-not-allowed disabled:opacity-60"
            />
          </div>
          <div class="whitespace-nowrap text-xs font-bold text-muted">/ 1 USD</div>
        </div>
      </div>

      <div class="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div class="rounded-lg border border-line bg-surface px-4 py-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Fuente") }}</p>
          <p class="mt-1 text-sm font-black text-primary">{{ rateSourceLabel }}</p>
        </div>
        <div class="rounded-lg border border-line bg-surface px-4 py-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Última actualización") }}</p>
          <p class="mt-1 text-sm font-black text-primary">{{ rateUpdatedLabel }}</p>
        </div>
        <div class="rounded-lg border border-line bg-surface px-4 py-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Bloqueada para") }}</p>
          <p class="mt-1 font-mono text-sm font-black text-primary">{{ rateMeta.lock_date || "—" }}</p>
        </div>
      </div>

      <p v-if="referenceRateLabel" class="mt-3 text-[11px] font-bold text-muted">
        {{ referenceRateLabel }}
      </p>

      <div v-if="canManageRate" class="mt-5 flex flex-wrap items-center justify-end gap-2 border-t border-line pt-4">
        <AppButton
          variant="secondary"
          class="h-11 min-w-[150px]"
          :loading="isFetchingRate"
          :icon="RefreshCw"
          @click="emit('auto-fetch')"
        >
          {{ isFetchingRate ? tExt.fetching : tExt.btnFetchOnline }}
        </AppButton>
        <AppButton
          variant="primary"
          class="h-11 min-w-[150px]"
          data-testid="system-save-rate"
          :icon="Save"
          write-action
          @click="emit('save')"
        >
          {{ tExt.btnSaveRate }}
        </AppButton>
      </div>
    </div>

    <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
        <div>
          <h3 class="text-base font-bold text-primary">{{ $tv("Historial de tasa BCV") }}</h3>
          <p class="mt-0.5 text-xs text-muted">{{ $tv("Un valor por día; las ventas guardan su propia tasa.") }}</p>
        </div>
      </div>

      <div v-if="isLoadingRateHistory && rateHistory.length === 0" class="py-8 text-center text-sm text-muted">
        {{ $tv("Cargando...") }}
      </div>
      <div v-else-if="rateHistory.length === 0" class="py-8 text-center text-sm text-muted">
        {{ $tv("Todavía no hay tasas registradas.") }}
      </div>
      <BaseTable
        v-else
        embedded
        class="mt-3"
        :columns="rateColumns"
        :data="rateHistory"
        row-key="date"
        min-width="min-w-[520px]"
        :sticky-first-column="false"
        :empty-text="$tv('Todavía no hay tasas registradas.')"
      >
        <template #cell-date="{ row }">
          <span class="font-mono text-[13px] font-bold text-primary">{{ row.date }}</span>
        </template>
        <template #cell-rate="{ row }">
          <span class="font-mono text-[13px] font-black text-primary tabular-nums">
            {{ formatNumber(row.rate, 4) }}
          </span>
        </template>
        <template #cell-source="{ row }">
          <span
            class="rounded px-1.5 py-0.5 text-[10px] font-black uppercase"
            :class="row.source === 'manual' ? 'bg-warning/10 text-warning' : 'bg-accent/10 text-accent'"
          >
            {{ row.source === 'manual' ? $tv("Manual") : $tv("Oficial") }}
          </span>
        </template>
        <template #cell-operator="{ row }">
          <span class="text-[13px] text-secondary">{{ row.operator || "—" }}</span>
        </template>
      </BaseTable>
    </div>
  </div>

  <aside class="min-w-0 space-y-4">
    <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
      <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Tasa vigente") }}</p>
      <p class="mt-1 font-mono text-3xl font-black text-primary">{{ formattedRate }}</p>
      <p class="text-xs font-bold text-muted">Bs / USD</p>
      <div class="mt-4 flex flex-wrap items-center gap-2">
        <span
          class="rounded-md px-2 py-1 text-[10px] font-black uppercase"
          :class="rateMeta.stale ? 'bg-warning/10 text-warning' : 'bg-success/10 text-success'"
        >
          {{ rateMeta.stale ? $tv("Desactualizada") : $tv("Actualizada") }}
        </span>
        <span class="text-[11px] font-bold text-muted">{{ rateSourceLabel }}</span>
      </div>
    </div>

    <div class="rounded-xl border border-line bg-surface p-5 text-xs leading-relaxed text-muted shadow-sm">
      <p class="font-bold text-primary">{{ $tv("Cómo se aplica") }}</p>
      <ul class="mt-2 space-y-2">
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("La tasa se bloquea una vez al día; la actualización automática no la cambia.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Obtener Online cambia a modo automático; si el día ya está bloqueado, no lo reemplaza.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Las ventas ya guardadas conservan su tasa histórica.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Caja y reportes del día usan la tasa bloqueada.") }}</span></li>
      </ul>
    </div>
  </aside>
</div>
</template>

<script setup>
import { TrendingUp, RefreshCw, Save } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseTable from "../ui/BaseTable.vue";
import { formatNumber } from "../../utils/money";

const rateInput = defineModel("rateInput", { type: [Number, String], default: "" });

defineProps({
  showBillingRate: { type: Boolean, default: false },
  canManageRate: { type: Boolean, default: false },
  tExt: { type: Object, required: true },
  rateSourceLabel: { type: String, default: "" },
  rateUpdatedLabel: { type: String, default: "" },
  rateMeta: { type: Object, default: () => ({}) },
  referenceRateLabel: { type: String, default: "" },
  isFetchingRate: { type: Boolean, default: false },
  rateHistory: { type: Array, default: () => [] },
  rateColumns: { type: Array, default: () => [] },
  formattedRate: { type: [String, Number], default: "" },
  isLoadingRateHistory: { type: Boolean, default: false },
});

const emit = defineEmits(["auto-fetch", "save"]);
</script>
