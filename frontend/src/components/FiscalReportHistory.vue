<!-- src/components/FiscalReportHistory.vue -->
<template>
  <div class="rounded-xl border border-line bg-surface p-6 shadow-sm space-y-3" data-testid="fiscal-report-history">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div>
        <h4 class="text-sm font-black text-primary">{{ $tv("Historial de reportes X/Z") }}</h4>
        <p class="mt-0.5 text-[11px] text-muted">{{ $tv("Los últimos 50 reportes impresos desde las cajas.") }}</p>
      </div>
      <AppButton variant="secondary" size="sm" :loading="loading" @click="load">
        {{ $tv("Actualizar") }}
      </AppButton>
    </div>

    <BaseTable
      :columns="columns"
      :data="events"
      row-key="id"
      :empty-text="$tv('Todavía no se ha impreso ningún reporte')"
      min-width="min-w-[560px]"
    >
      <template #cell-report_type="{ row }">
        <span
          class="rounded-md px-2 py-0.5 text-[11px] font-black"
          :class="row.report_type === 'Z' ? 'bg-danger/10 text-danger' : 'bg-surface text-secondary'"
        >
          {{ row.report_type }}
        </span>
      </template>
      <template #cell-printed_at="{ row }">
        <span class="font-mono text-xs text-secondary">{{ formatReportTime(row.printed_at) }}</span>
      </template>
      <template #cell-z_no="{ row }">
        <span class="font-mono text-xs text-secondary">{{ row.z_no || "-" }}</span>
      </template>
      <template #cell-last_invoice_no="{ row }">
        <span class="font-mono text-xs text-secondary">{{ row.last_invoice_no || "-" }}</span>
      </template>
      <template #cell-printed_by="{ row }">
        <span class="text-xs text-secondary">{{ row.printed_by || "-" }}</span>
      </template>
    </BaseTable>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const { showToast } = useNotifications();
const events = ref([]);
const loading = ref(false);
const columns = computed(() => [
  { key: "report_type", label: localize("Tipo"), align: "center" },
  { key: "printed_at", label: localize("Fecha") },
  { key: "z_no", label: localize("Z N°") },
  { key: "last_invoice_no", label: localize("Última factura") },
  { key: "printed_by", label: localize("Usuario") },
]);

const formatReportTime = (value) => {
  if (!value) return "-";
  const raw = String(value).replace("T", " ");
  const [date, time] = raw.split(" ");
  return time ? `${date} · ${time.slice(0, 5)}` : date;
};

const load = async () => {
  loading.value = true;
  try {
    const res = await apiFetch("/api/fiscal/report-events?limit=50");
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    events.value = data.events || [];
  } catch (e) {
    showToast(e.message || localize("Error de red"), "error");
  } finally {
    loading.value = false;
  }
};

onMounted(load);
</script>
