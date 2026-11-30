<!-- src/components/PayrollParametersView.vue -->
<!-- 工资法定参数：版本化、带生效日和法律依据；只读，避免在界面里偷偷改法律数字。 -->
<template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Parámetros legales') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('Cada período guarda una copia; si cambia la ley, crea una nueva versión con su fecha de vigencia.') }}
          </p>
        </div>
        <span class="text-[11px] font-mono text-muted">{{ parameters.length }}</span>
      </div>

      <BaseTable
        :columns="columns"
        :data="parameters"
        embedded
        row-key="id"
        min-width="min-w-[900px]"
        :empty-text="$tv('Aún no hay parámetros legales')"
        :empty-icon="Scale"
        :row-attrs="(row) => ({ 'data-testid': `payroll-parameter-${row.id}` })"
      >
        <template #cell-code="{ row }">
          <p class="font-mono text-xs font-bold text-primary">{{ row.code }}</p>
          <p class="text-[11px] text-secondary">{{ row.name }}</p>
        </template>
        <template #cell-value="{ row }">
          <span class="font-mono text-xs font-bold text-primary">{{ valueLabel(row) }}</span>
          <p class="text-[10px] text-muted">{{ row.category }} · {{ row.currency }}</p>
        </template>
        <template #cell-effective="{ row }">
          <p class="font-mono text-xs text-primary">{{ row.effective_from }}</p>
          <p class="text-[10px] text-muted">{{ row.effective_to || $tv('sin fin') }}</p>
        </template>
        <template #cell-version="{ row }">
          <p class="font-mono text-[11px] text-secondary">{{ row.version }}</p>
          <p class="text-[10px] text-muted">{{ row.approved_by || $tv('sin aprobar') }}</p>
        </template>
        <template #cell-status="{ row }">
          <span class="px-2 py-0.5 rounded-sm text-[11px] font-bold border" :class="statusClass(row.status)">
            {{ statusLabel(row.status) }}
          </span>
        </template>
        <template #cell-legal="{ row }">
          <p class="text-[11px] text-secondary max-w-[280px] truncate">{{ row.legal_ref || '—' }}</p>
        </template>
      </BaseTable>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import BaseTable from "./ui/BaseTable.vue";
import { Scale } from "lucide-vue-next";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const $tv = localize;
const { showToast } = useNotifications();
const parameters = ref([]);

const columns = computed(() => [
  { key: "code", label: $tv("Parámetro"), width: "w-[300px]" },
  { key: "value", label: $tv("Valor"), width: "w-[160px]" },
  { key: "effective", label: $tv("Vigencia"), width: "w-[130px]" },
  { key: "version", label: $tv("Versión"), width: "w-[130px]" },
  { key: "status", label: $tv("Estado"), width: "w-[110px]" },
  { key: "legal", label: $tv("Base legal"), width: "w-[280px]" },
]);

const money = (value, currency = "VES") => {
  const n = Number(value || 0);
  return `${currency === "USD" ? "$" : "Bs"} ${n.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

const formatLocal = (value, decimals = 2) =>
  Number(value || 0).toLocaleString("es-VE", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

const valueLabel = (row) => {
  const value = Number(row.value || 0);
  if (row.unit === "PERCENT") return `${formatLocal(value * 100)}%`;
  if (row.unit === "MULTIPLIER") return `${formatLocal(value)}×`;
  if (row.unit === "DAYS") return `${formatLocal(value, 0)} ${$tv("días")}`;
  return money(value, row.currency || "VES");
};

const statusLabel = (status) => ({
  ACTIVE: $tv("Activo"),
  DRAFT: $tv("Borrador"),
  SUPERSEDED: $tv("Reemplazado"),
}[status] || status);

const statusClass = (status) => ({
  ACTIVE: "bg-success-soft text-success border-success/40",
  DRAFT: "bg-warning-soft text-warning border-warning/40",
  SUPERSEDED: "bg-surface-raised text-muted border-line",
}[status] || "bg-surface-raised text-muted border-line");

const fetchParameters = async () => {
  try {
    const res = await apiFetch("/api/payroll/parameters");
    if (!res.ok) throw new Error(await readApiError(res));
    parameters.value = await res.json();
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

onMounted(fetchParameters);
</script>
