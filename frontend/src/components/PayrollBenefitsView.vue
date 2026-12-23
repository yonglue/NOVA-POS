<!-- src/components/PayrollBenefitsView.vue -->
<!-- P2 福利：年度假期/utilidades 参考额 + prestaciones 季度 15 天台账。 -->
<template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Prestaciones y utilidades') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('Vacaciones y utilidades se calculan sobre salario normal diario; prestaciones usa salario integral diario × 15 días por trimestre.') }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <BaseInput v-model="asOf" type="date" size="sm" class="w-40" @update:modelValue="fetchSummary" />
          <AppButton variant="primary" size="sm" :icon="CalendarPlus" write-action data-testid="payroll-prestaciones-create" @click="openQuarter">
            {{ $tv('Cerrar trimestre') }}
          </AppButton>
        </div>
      </div>

      <div class="px-6 py-3 border-b border-line/60 bg-surface-raised/30 grid gap-3 sm:grid-cols-4">
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Nómina normal') }}</p>
          <p class="text-sm font-mono tabular-nums font-bold text-primary mt-0.5">{{ money(totalNormal) }}</p>
          <p class="text-[10px] text-muted">{{ rows.length }} {{ $tv('empleados') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Vacaciones + bono') }}</p>
          <p class="text-sm font-mono tabular-nums font-bold text-primary mt-0.5">{{ money(totalVacation) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Referencia anual') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Utilidades') }}</p>
          <p class="text-sm font-mono tabular-nums font-bold text-primary mt-0.5">{{ money(totalUtilidades) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Mínimo 30 días') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Prestaciones en libro') }}</p>
          <p class="text-sm font-mono tabular-nums font-bold" :class="totalLedger > 0 ? 'text-success' : 'text-muted'">{{ money(totalLedger) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Acumulado, no pagado') }}</p>
        </div>
      </div>

      <BaseTable
        :columns="columns"
        :data="rows"
        embedded
        row-key="employee_id"
        min-width="min-w-[1080px]"
        :empty-text="$tv('No hay empleados activos con salario VES')"
        :empty-icon="HandCoins"
      >
        <template #cell-employee="{ row }">
          <p class="font-bold text-primary">{{ row.employee_name }}</p>
          <p class="text-[10px] font-mono text-muted">{{ row.employee_code }} · {{ row.hire_date || '—' }}</p>
        </template>
        <template #cell-normal="{ row }">
          <p class="font-mono text-xs text-primary">{{ money(row.monthly_normal_ves) }}</p>
        </template>
        <template #cell-vacation="{ row }">
          <p class="font-mono tabular-nums text-xs text-primary">{{ money(row.vacation_amount_ves) }}</p>
          <p class="text-[10px] text-muted">{{ row.vacation_days }} + {{ row.vacation_bonus_days }} {{ $tv('días') }} = {{ money(row.vacation_amount_ves + row.vacation_bonus_amount_ves) }}</p>
        </template>
        <template #cell-utilidades="{ row }">
          <p class="font-mono tabular-nums text-xs text-primary">{{ money(row.utilidades_amount_ves) }}</p>
          <p class="text-[10px] text-muted">{{ row.utilidades_days }} {{ $tv('días') }}</p>
        </template>
        <template #cell-ledger="{ row }">
          <p class="font-mono text-xs font-bold" :class="row.prestaciones_ledger_ves > 0 ? 'text-success' : 'text-muted'">{{ money(row.prestaciones_ledger_ves) }}</p>
          <p class="text-[10px] text-muted">{{ row.prestaciones_entries }} {{ $tv('trimestres') }}</p>
        </template>
        <template #cell-statutory="{ row }">
          <p class="font-mono text-xs text-secondary">{{ money(row.prestaciones_statutory_ves) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('30 días/año integral') }}</p>
        </template>
        <template #cell-advances="{ row }">
          <p class="font-mono text-xs" :class="row.advances_open_ves + row.advances_open_usd > 0 ? 'text-warning font-bold' : 'text-muted'">{{ money(row.advances_open_ves) }}</p>
          <p v-if="row.advances_open_usd > 0" class="text-[10px] font-mono tabular-nums text-warning">{{ formatMoney(row.advances_open_usd) }}</p>
        </template>
      </BaseTable>
    </div>

    <BaseModal :visible="quarterVisible" :title="$tv('Cerrar trimestre de prestaciones')" size="sm" @close="quarterVisible = false">
      <div class="space-y-4">
        <div class="grid gap-3 sm:grid-cols-2">
          <BaseInput v-model="quarter.period_start" type="date" :label="$tv('Desde')" />
          <BaseInput v-model="quarter.period_end" type="date" :label="$tv('Hasta')" />
          <BaseInput v-model="quarter.deposit_date" type="date" :label="$tv('Fecha de depósito')" />
          <BaseInput v-model="quarter.notes" :label="$tv('Nota')" />
        </div>
        <p class="text-[11px] text-muted">
          {{ $tv('Se registra 15 días de salario integral por empleado activo. Repetir el mismo trimestre no duplica filas.') }}
        </p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="quarterVisible = false">{{ $tv('Cancelar') }}</AppButton>
        <AppButton variant="primary" size="sm" :loading="saving" @click="submitQuarter">{{ $tv('Registrar trimestre') }}</AppButton>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { formatMoney, formatBsAmount } from "../utils/money";
import { CalendarPlus, HandCoins } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseModal from "./ui/BaseModal.vue";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const props = defineProps({ canManage: { type: Boolean, default: false } });
const emit = defineEmits(["changed"]);
const $tv = localize;
const { showToast } = useNotifications();

const rows = ref([]);
const localDate = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const asOf = ref(localDate());
const quarterVisible = ref(false);
const saving = ref(false);
const quarter = ref(defaultQuarter());

function defaultQuarter() {
  const today = new Date();
  const y = today.getFullYear();
  const q = Math.floor(today.getMonth() / 3);
  const start = new Date(y, q * 3, 1);
  const end = new Date(y, q * 3 + 3, 0);
  const fmt = (d) => localDate(d);
  return { period_start: fmt(start), period_end: fmt(end), deposit_date: fmt(end), notes: "" };
}

const money = (value) => {
  const n = Number(value || 0);
  return formatBsAmount(n);
};

const columns = computed(() => [
  { key: "employee", label: $tv("Empleado"), width: "w-[220px]" },
  { key: "normal", label: $tv("Salario normal"), width: "w-[130px]" },
  { key: "vacation", label: $tv("Vacaciones + bono"), width: "w-[180px]" },
  { key: "utilidades", label: $tv("Utilidades"), width: "w-[130px]" },
  { key: "ledger", label: $tv("Prestaciones libro"), width: "w-[150px]" },
  { key: "statutory", label: $tv("30 días/año"), width: "w-[140px]" },
  { key: "advances", label: $tv("Anticipos"), width: "w-[120px]" },
]);

const totalNormal = computed(() => rows.value.reduce((s, r) => s + Number(r.monthly_normal_ves || 0), 0));
const totalVacation = computed(() => rows.value.reduce((s, r) => s + Number(r.vacation_amount_ves || 0) + Number(r.vacation_bonus_amount_ves || 0), 0));
const totalUtilidades = computed(() => rows.value.reduce((s, r) => s + Number(r.utilidades_amount_ves || 0), 0));
const totalLedger = computed(() => rows.value.reduce((s, r) => s + Number(r.prestaciones_ledger_ves || 0), 0));

const fetchSummary = async () => {
  try {
    const res = await apiFetch(`/api/payroll/benefits?as_of=${encodeURIComponent(asOf.value)}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    rows.value = Array.isArray(payload) ? payload : [];
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const openQuarter = () => {
  quarter.value = defaultQuarter();
  quarterVisible.value = true;
};

const submitQuarter = async () => {
  saving.value = true;
  try {
    const res = await apiFetch("/api/payroll/benefits/prestaciones", {
      method: "POST",
      body: JSON.stringify(quarter.value),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    showToast(`${$tv("Trimestre registrado")}: ${payload.created || 0} ${$tv("empleados")}`, "success");
    quarterVisible.value = false;
    await fetchSummary();
    emit("changed");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

onMounted(fetchSummary);
</script>
