<!-- src/components/PayrollConceptsView.vue -->
<!-- 工资法定概念：员工扣款与雇主成本，费率可按公司口径配置。 -->
<template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Conceptos de nómina') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('Configura deducciones y aportes patronales; el período guarda una copia de las tarifas al crearse.') }}
          </p>
        </div>
        <div class="flex items-center gap-3">
          <span class="text-[11px] font-mono text-muted">{{ activeCount }} / {{ concepts.length }} {{ $tv('activos') }}</span>
          <AppButton
            v-if="canManage"
            variant="primary"
            size="sm"
            :icon="Plus"
            write-action
            data-testid="payroll-concept-create-btn"
            @click="openCreate"
          >{{ $tv('Nuevo concepto') }}</AppButton>
        </div>
      </div>

      <BaseTable
        :columns="columns"
        :data="concepts"
        embedded
        row-key="id"
        min-width="min-w-[900px]"
        :empty-text="$tv('Aún no hay conceptos configurados')"
        :empty-icon="Scale"
        :row-attrs="(row) => ({ 'data-testid': `payroll-concept-${row.id}` })"
        @row-click="openEdit"
      >
        <template #cell-code="{ row }">
          <p class="font-mono text-xs font-bold text-primary">{{ row.code }}</p>
          <p class="text-[11px] text-secondary">{{ row.name }}</p>
        </template>
        <template #cell-kind="{ row }">
          <span class="px-2 py-0.5 rounded-sm text-[11px] font-bold border" :class="kindClass(row.kind)">
            {{ kindLabel(row.kind) }}
          </span>
        </template>
        <template #cell-calc="{ row }">
          <p class="text-xs text-primary">{{ calcLabel(row.calculation) }}</p>
          <p class="text-[10px] text-muted">{{ baseLabel(row.base_type) }}</p>
        </template>
        <template #cell-value="{ row }">
          <span class="font-mono text-xs font-bold text-primary">{{ valueLabel(row) }}</span>
          <p v-if="row.cap_amount > 0" class="text-[10px] text-muted">
            {{ $tv('Tope') }}: {{ money(row.cap_amount, row.currency || 'USD') }}
          </p>
        </template>
        <template #cell-active="{ row }">
          <span
            class="px-2 py-0.5 rounded-sm text-[11px] font-bold border"
            :class="row.is_active ? 'bg-success/10 text-success border-success/40' : 'bg-surface-raised text-muted border-line'"
          >{{ row.is_active ? $tv('Activo') : $tv('Inactivo') }}</span>
        </template>
        <template #cell-arrow="{ row }">
          <div class="flex justify-end gap-1">
            <button
              v-if="canManage"
              type="button"
              class="p-1.5 rounded-md text-muted hover:text-accent hover:bg-accent/10"
              @click.stop="openEdit(row)"
            ><Pencil :size="14" /></button>
            <button
              v-if="canManage"
              type="button"
              class="p-1.5 rounded-md text-muted hover:text-danger hover:bg-danger/10"
              @click.stop="removeConcept(row)"
            ><Trash2 :size="14" /></button>
          </div>
        </template>
      </BaseTable>
    </div>

    <BaseModal
      :visible="formVisible"
      :title="editing ? $tv('Editar concepto') : $tv('Nuevo concepto')"
      size="xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @close="formVisible = false"
    >
      <div class="grid grid-cols-1 gap-3">
        <FormSection :icon="Calculator" :title="$tv('Definición')">
          <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
            <BaseInput v-model="form.code" :label="$tv('Código')" placeholder="IVSS" data-testid="payroll-concept-code" />
            <BaseInput v-model="form.name" :label="$tv('Nombre')" :placeholder="$tv('Seguro social')" data-testid="payroll-concept-name" />
            <BaseSelect v-model="form.kind" :options="kindOptions" :label="$tv('Tipo')" />
            <BaseSelect v-model="form.calculation" :options="calculationOptions" :label="$tv('Cálculo')" />
            <BaseSelect
              v-model="form.base_type"
              :options="baseOptions"
              :label="$tv('Base de cálculo')"
              :disabled="form.calculation === 'FIXED'"
            />
            <BaseInput
              v-model="form.value"
              type="number"
              :label="form.calculation === 'PERCENT' ? $tv('Porcentaje') : $tv('Monto fijo')"
              data-testid="payroll-concept-value"
            />
            <BaseInput v-model="form.cap_amount" type="number" :label="$tv('Tope de base (0 = sin tope)')" />
            <div class="flex items-end pb-2">
              <label class="flex items-center gap-2 text-xs font-semibold text-secondary">
                <input v-model="form.is_active" type="checkbox" class="h-4 w-4 rounded border-line text-accent" />
                {{ $tv('Activo para nómina') }}
              </label>
            </div>
          </div>
        </FormSection>

        <FormSection :icon="Calendar" :title="$tv('Vigencia')">
          <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
            <BaseInput v-model="form.effective_from" type="date" :label="$tv('Vigencia desde')" />
            <BaseInput v-model="form.effective_to" type="date" :label="$tv('Vigencia hasta')" />
            <div class="sm:col-span-2">
              <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Notas (opcional)') }}</label>
              <textarea
                v-model="form.notes"
                rows="2"
                class="w-full resize-y rounded-md border border-line bg-surface px-2.5 py-2 text-[13px] leading-relaxed text-primary outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20"
              ></textarea>
            </div>
          </div>
          <p class="mt-2.5 text-[11px] leading-relaxed text-muted">
            {{ $tv('Las tarifas legales cambian; este sistema no trae valores por defecto. Confirma cada tasa con tu contador.') }}
          </p>
        </FormSection>
      </div>
      <template #footer>
        <div class="flex w-full items-center justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="formVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            write-action
            :loading="saving"
            data-testid="payroll-concept-save"
            @click="saveConcept"
          >{{ $tv('Guardar concepto') }}</AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { formatMoney, formatBsAmount } from "../utils/money";
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import FormSection from "./ui/FormSection.vue";
import { Calendar, Calculator, Plus, Pencil, Trash2, Scale } from "lucide-vue-next";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const props = defineProps({
  canManage: { type: Boolean, default: false },
});
const emit = defineEmits(["changed"]);

const { t } = useI18n();
const { showToast } = useNotifications();

const concepts = ref([]);
const formVisible = ref(false);
const editing = ref(null);
const saving = ref(false);

const kindOptions = computed(() => [
  { value: "EMPLOYEE_DEDUCTION", label: localize("Deducción al empleado") },
  { value: "EMPLOYER_CONTRIBUTION", label: localize("Aporte patronal") },
]);
const calculationOptions = computed(() => [
  { value: "PERCENT", label: localize("Porcentaje") },
  { value: "FIXED", label: localize("Monto fijo") },
]);
const baseOptions = computed(() => [
  { value: "GROSS", label: localize("Salario bruto") },
  { value: "BASE_SALARY", label: localize("Sueldo base") },
]);

const columns = computed(() => [
  { key: "code", label: localize("Código / Nombre"), headerClass: "px-3", cellClass: "px-3" },
  { key: "kind", label: localize("Tipo"), headerClass: "px-3", cellClass: "px-3" },
  { key: "calc", label: localize("Cálculo / Base"), headerClass: "px-3", cellClass: "px-3" },
  { key: "value", label: localize("Valor"), headerClass: "px-3", cellClass: "px-3" },
  { key: "active", label: localize("Estado"), headerClass: "px-3 w-24", cellClass: "px-3 w-24" },
  { key: "arrow", label: "", headerClass: "px-2 w-24", cellClass: "px-2", align: "right" },
]);

const activeCount = computed(() => concepts.value.filter((row) => row.is_active).length);

const emptyForm = () => ({
  code: "",
  name: "",
  kind: "EMPLOYEE_DEDUCTION",
  calculation: "PERCENT",
  base_type: "GROSS",
  value: 0,
  cap_amount: 0,
  is_active: true,
  effective_from: "",
  effective_to: "",
  notes: "",
});

const form = ref(emptyForm());

const kindLabel = (value) =>
  value === "EMPLOYER_CONTRIBUTION" ? localize("Aporte patronal") : localize("Deducción al empleado");
const kindClass = (value) =>
  value === "EMPLOYER_CONTRIBUTION"
    ? "bg-warning/10 text-warning border-warning/40"
    : "bg-accent/10 text-accent border-accent/30";
const calcLabel = (value) => (value === "FIXED" ? localize("Monto fijo") : localize("Porcentaje"));
const baseLabel = (value) => (value === "BASE_SALARY" ? localize("Sueldo base") : localize("Salario bruto"));
const money = (value, currency = "USD") =>
  String(currency).toUpperCase() === "VES" ? formatBsAmount(value) : formatMoney(value);
const valueLabel = (row) =>
  row.calculation === "FIXED" ? money(row.value, row.currency || "USD") : `${Number(row.value || 0)}%`;

const fetchConcepts = async () => {
  try {
    const res = await apiFetch("/api/payroll/concepts");
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    if (!Array.isArray(payload)) throw new Error(localize("Respuesta inválida del servidor"));
    concepts.value = payload;
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const openCreate = () => {
  editing.value = null;
  form.value = emptyForm();
  formVisible.value = true;
};

const openEdit = (row) => {
  editing.value = row;
  form.value = {
    code: row.code,
    name: row.name,
    kind: row.kind,
    calculation: row.calculation,
    base_type: row.base_type,
    value: row.value,
    cap_amount: row.cap_amount,
    is_active: row.is_active,
    effective_from: row.effective_from || "",
    effective_to: row.effective_to || "",
    notes: row.notes || "",
  };
  formVisible.value = true;
};

const saveConcept = async () => {
  if (saving.value) return;
  if (!form.value.code.trim() || !form.value.name.trim()) {
    showToast(localize("Indica código y nombre"), "error");
    return;
  }
  saving.value = true;
  try {
    const res = await apiFetch(
      editing.value ? `/api/payroll/concepts/${editing.value.id}` : "/api/payroll/concepts",
      {
        method: editing.value ? "PUT" : "POST",
        body: JSON.stringify({
          ...form.value,
          code: form.value.code.trim().toUpperCase(),
          value: Number(form.value.value) || 0,
          cap_amount: Number(form.value.cap_amount) || 0,
          effective_from: form.value.effective_from || null,
          effective_to: form.value.effective_to || null,
          notes: form.value.notes.trim() || null,
        }),
      },
    );
    if (!res.ok) throw new Error(await readApiError(res));
    formVisible.value = false;
    await fetchConcepts();
    emit("changed");
    showToast(localize("Concepto guardado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

const removeConcept = async (row) => {
  if (!window.confirm(localize("¿Eliminar este concepto? Los períodos ya creados conservan su copia."))) return;
  try {
    const res = await apiFetch(`/api/payroll/concepts/${row.id}`, { method: "DELETE" });
    if (!res.ok) throw new Error(await readApiError(res));
    await fetchConcepts();
    emit("changed");
    showToast(localize("Concepto eliminado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

onMounted(fetchConcepts);
</script>
