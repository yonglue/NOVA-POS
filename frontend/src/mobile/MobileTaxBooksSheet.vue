<template>
  <MobileBottomSheet :open="open" :title="$tv('Libros fiscales')" body-class="px-4 py-3" @close="$emit('close')">
    <div class="space-y-3" data-testid="mobile-tax-books-sheet">
      <div v-if="error" class="rounded-xl border border-danger/30 bg-danger/5 p-3 text-xs font-semibold text-danger">
        {{ error }}
        <MobileButton variant="ghost" size="sm" class="mt-1" @click="load">{{ $tv("Reintentar") }}</MobileButton>
      </div>
      <div v-else-if="loading && !periods.length" class="space-y-2">
        <div class="h-16 animate-pulse rounded-xl bg-surface-muted" />
        <div class="h-24 animate-pulse rounded-xl bg-surface-muted" />
      </div>
      <template v-else>
        <div v-if="!profile" class="rounded-xl border border-warning/30 bg-warning/5 p-3 text-xs text-warning">
          {{ $tv("Esta tienda aún no tiene perfil fiscal configurado.") }}
        </div>
        <template v-else>
          <div class="rounded-xl border border-line bg-surface p-3 shadow-sm">
            <p class="truncate text-xs font-bold text-primary">{{ profile.legal_name }}</p>
            <p class="mt-0.5 font-mono text-[10px] text-muted">RIF {{ profile.rif }} · {{ profile.period_frequency || "—" }}</p>
          </div>

          <div class="flex gap-1.5 overflow-x-auto pb-1">
            <MobileChip
              v-for="p in periods"
              :key="p.period_start"
              :active="period?.period_start === p.period_start"
              @click="selectPeriod(p)"
            >
              {{ p.period_start }} ~ {{ p.period_end }}
            </MobileChip>
          </div>

          <template v-if="period">
            <div class="grid grid-cols-2 gap-2">
              <MobileChip :active="book === 'SALES'" block @click="setBook('SALES')">{{ $tv("Ventas") }}</MobileChip>
              <MobileChip :active="book === 'PURCHASES'" block @click="setBook('PURCHASES')">{{ $tv("Compras") }}</MobileChip>
            </div>

            <section v-if="summary" class="grid grid-cols-3 gap-2">
              <div class="rounded-xl border border-line bg-surface p-2.5 shadow-sm">
                <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Base imponible") }}</p>
                <p class="mt-1 font-mono text-sm font-black tabular-nums">{{ formatBs(currentTotals.base_bs) }}</p>
              </div>
              <div class="rounded-xl border border-line bg-surface p-2.5 shadow-sm">
                <p class="text-[10px] font-bold uppercase text-muted">IVA</p>
                <p class="mt-1 font-mono text-sm font-black tabular-nums text-accent">{{ formatBs(currentTotals.iva_bs) }}</p>
              </div>
              <div class="rounded-xl border border-line bg-surface p-2.5 shadow-sm">
                <p class="text-[10px] font-bold uppercase text-muted">{{ $tv("Total") }}</p>
                <p class="mt-1 font-mono text-sm font-black tabular-nums">{{ formatBs(currentTotals.total_bs) }}</p>
              </div>
            </section>

            <div class="rounded-xl border border-line bg-surface p-3 text-[11px] text-secondary shadow-sm">
              <p>{{ $tv("IVA por pagar") }}: <b class="font-mono">{{ formatBs(summary?.iva_por_pagar_bs) }}</b></p>
              <p class="mt-1">
                {{ book === "SALES" ? $tv("Ventas") : $tv("Compras") }}:
                <b class="font-mono">{{ statusLabel(currentTotals.status) }}</b>
                <span v-if="currentTotals.version" class="text-muted"> · v{{ currentTotals.version }}</span>
              </p>
            </div>

            <div v-if="currentTotals.run_id && canManage" class="grid grid-cols-2 gap-2">
              <MobileButton
                v-if="currentTotals.status !== 'LOCKED'"
                variant="secondary"
                size="sm"
                :loading="saving"
                @click="lockRun"
              >
                {{ $tv("Bloquear libro") }}
              </MobileButton>
              <MobileButton
                v-if="canReissue && currentTotals.status === 'LOCKED'"
                variant="secondary"
                size="sm"
                :loading="saving"
                @click="reissueRun"
              >
                {{ $tv("Reemitir") }}
              </MobileButton>
            </div>

            <MobileButton
              v-if="canManage"
              variant="primary"
              size="md"
              block
              :loading="saving"
              @click="generate"
            >
              {{ $tv("Generar libro") }}
            </MobileButton>
            <p v-else class="text-center text-[10px] text-muted">{{ $tv("Solo lectura") }}</p>
          </template>
          <MobileEmpty v-else :text="$tv('Sin períodos fiscales disponibles')" />
        </template>
      </template>
    </div>
    <MobilePromptSheet
      :open="reissueOpen"
      :title="'Motivo de reemisión'"
      :placeholder="'Motivo de reemisión'"
      :confirm-text="'Reemitir'"
      @confirm="confirmReissue"
      @close="reissueOpen = false"
    />
  </MobileBottomSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { localize } from "../composables/useI18n";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobilePromptSheet from "./ui/MobilePromptSheet.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import { apiFetch, getActiveStoreId, readApiError } from "../utils/api";
import { usePermissions } from "../composables/usePermissions";
import { formatBsAmount } from "../utils/money";

const props = defineProps({ open: { type: Boolean, default: false } });
defineEmits(["close"]);
const { hasPermission } = usePermissions();
const canManage = computed(() => hasPermission("accounting:manage"));
const canReissue = computed(() => hasPermission("accounting:reissue"));
const formatBs = formatBsAmount;

const profile = ref(null);
const periods = ref([]);
const period = ref(null);
const book = ref("SALES");
const summary = ref(null);
const loading = ref(false);
const saving = ref(false);
const reissueOpen = ref(false);
const error = ref("");

const currentTotals = computed(() => {
  if (!summary.value) return {};
  return book.value === "SALES" ? summary.value.sales || {} : summary.value.purchases || {};
});

async function loadSummary() {
  if (!period.value) {
    summary.value = null;
    return;
  }
  const storeQs = getActiveStoreId() ? `&store_id=${getActiveStoreId()}` : "";
  const qs = `period_start=${period.value.period_start}&period_end=${period.value.period_end}${storeQs}`;
  const res = await apiFetch(`/api/accounting/vat-summary?${qs}`);
  if (!res.ok) throw new Error(await readApiError(res));
  const data = await res.json();
  summary.value = data.summary || null;
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const storeQs = getActiveStoreId() ? `?store_id=${getActiveStoreId()}` : "";
    const res = await apiFetch(`/api/accounting/tax-periods${storeQs}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    profile.value = data.profile || null;
    periods.value = data.periods || [];
    if (profile.value && periods.value.length) {
      const keep = periods.value.find((p) => period.value && p.period_start === period.value.period_start);
      period.value = keep || periods.value[0];
      await loadSummary();
    } else {
      period.value = null;
      summary.value = null;
    }
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    loading.value = false;
  }
}

async function selectPeriod(p) {
  if (period.value?.period_start === p.period_start) return;
  period.value = p;
  try {
    await loadSummary();
  } catch (e) {
    error.value = String(e?.message || e);
  }
}

function statusLabel(status) {
  if (!status) return localize("Sin generar");
  const map = { LOCKED: "Bloqueado", DRAFT: "Borrador" };
  return localize(map[status] || status);
}

function setBook(value) {
  book.value = value;
}

async function lockRun() {
  if (!currentTotals.value.run_id || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const res = await apiFetch(`/api/accounting/tax-books/${currentTotals.value.run_id}/lock`, { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    await loadSummary();
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
}

function reissueRun() {
  if (!currentTotals.value.run_id || saving.value) return;
  reissueOpen.value = true;
}

async function confirmReissue(reason) {
  if (!currentTotals.value.run_id || saving.value || !reason) return;
  reissueOpen.value = false;
  saving.value = true;
  error.value = "";
  try {
    const res = await apiFetch(`/api/accounting/tax-books/${currentTotals.value.run_id}/reissue`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    await loadSummary();
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
}

async function generate() {
  if (!canManage.value || !period.value || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const storeQs = getActiveStoreId() ? `?store_id=${getActiveStoreId()}` : "";
    const res = await apiFetch(`/api/accounting/tax-books${storeQs}`, {
      method: "POST",
      body: JSON.stringify({
        book: book.value,
        period_start: period.value.period_start,
        period_end: period.value.period_end,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    await loadSummary();
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) load();
  },
);
</script>