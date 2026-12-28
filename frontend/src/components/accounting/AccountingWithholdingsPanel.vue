<script setup>
import { Upload, Plus } from "lucide-vue-next";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import StatusBadge from "../ui/StatusBadge.vue";
import { money, withholdingSourceLabel } from "./contabilidadConfig";

defineProps({
  withholdings: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  filter: { type: String, default: "ALL" },
  filterItems: { type: Array, default: () => [] },
  columns: { type: Array, default: () => [] },
  totals: { type: Object, default: () => ({ purchases: 0, sales: 0, net: 0 }) },
  canManage: { type: Boolean, default: false },
});
defineEmits(["update:filter", "import", "create"]);
</script>

<template>
  <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs" data-testid="withholdings-panel">
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line/70 px-4 py-3">
      <div class="min-w-0">
        <div class="text-sm font-bold text-primary">{{ $tv("Retenciones de IVA") }}</div>
        <div class="mt-0.5 text-[11px] text-muted">
          {{ $tv("Comprobantes manuales, importados o recibidos del sistema externo.") }}
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <AppSegmented
          :model-value="filter"
          :items="filterItems"
          size="sm"
          :aria-label="$tv('Filtrar retenciones')"
          @update:model-value="$emit('update:filter', $event)"
        />
        <AppButton
          variant="secondary"
          size="sm"
          :icon="Upload"
          :disabled="!canManage"
          data-testid="withholdings-import-btn"
          @click="$emit('import')"
        >
          {{ $tv("Importar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="sm"
          :icon="Plus"
          :disabled="!canManage"
          data-testid="withholdings-create-btn"
          @click="$emit('create')"
        >
          {{ $tv("Registrar retención") }}
        </AppButton>
      </div>
    </div>

    <div v-if="loading" class="p-8 text-center text-sm text-muted">
      {{ $tv("Cargando...") }}
    </div>
    <BaseTable
      v-else
      :columns="columns"
      :data="withholdings"
      row-key="id"
      min-width="min-w-[1080px]"
      :empty-text="$tv('Sin retenciones en este período')"
      :empty-description="$tv('Registre un comprobante o importe el archivo del período.')"
      :row-attrs="() => ({ 'data-testid': 'withholding-row' })"
    >
      <template #cell-certificate_no="{ row }">
        <span class="font-mono text-[11px] font-semibold">{{ row.certificate_no }}</span>
      </template>
      <template #cell-direction="{ row }">
        <StatusBadge :type="row.direction === 'SALES' ? 'info' : 'gray'">
          {{ row.direction === 'SALES' ? $tv("Venta") : $tv("Compra") }}
        </StatusBadge>
      </template>
      <template #cell-subject_name="{ row }">
        <div class="max-w-[180px] truncate" :title="row.subject_name">{{ row.subject_name || "—" }}</div>
        <div class="font-mono text-[10px] text-muted">{{ row.subject_rif }}</div>
      </template>
      <template #cell-base_bs="{ row }">{{ money(row.base_bs, false) }}</template>
      <template #cell-iva_bs="{ row }">{{ money(row.iva_bs, false) }}</template>
      <template #cell-retencion_pct="{ row }">{{ Number(row.retencion_pct || 0).toFixed(0) }}%</template>
      <template #cell-retencion_bs="{ row }">
        <span class="font-mono text-[11px] font-bold">{{ money(row.retencion_bs, false) }}</span>
      </template>
      <template #cell-period="{ row }">
        <span class="font-mono text-[10px]">{{ row.period_start }} → {{ row.period_end }}</span>
      </template>
      <template #cell-source_channel="{ row }">
        <span class="text-[10px] text-muted">{{ withholdingSourceLabel(row.source_channel) }}</span>
      </template>
      <template #cell-status="{ row }"><StatusBadge :status="row.status" /></template>
    </BaseTable>
    <div v-if="withholdings.length" class="flex flex-wrap items-center justify-end gap-4 border-t border-line/70 px-4 py-2 text-[11px] text-muted">
      <span>{{ $tv("Retenido compras") }}: <span class="font-mono font-bold text-primary">{{ money(totals.purchases) }}</span></span>
      <span>{{ $tv("Retenido ventas") }}: <span class="font-mono font-bold text-primary">{{ money(totals.sales) }}</span></span>
      <span>{{ $tv("Neto") }}: <span class="font-mono font-bold text-primary">{{ money(totals.net) }}</span></span>
    </div>
  </div>
</template>
