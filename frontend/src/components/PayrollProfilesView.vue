<!-- src/components/PayrollProfilesView.vue -->
<!-- 员工薪资档案：默认金额、币种、发薪频率、收款信息与有效期。 --><template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Perfiles salariales') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('Solo los perfiles activos y vigentes se copian al crear un período.') }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <span class="text-[11px] font-mono text-muted">
            {{ configuredCount }} / {{ profiles.length }} {{ $tv('configurados') }}
          </span>
          <AppButton
            v-if="canManage"
            variant="secondary"
            size="sm"
            :icon="UserPlus"
            data-testid="payroll-manage-employees"
            @click="emit('manage-employees')"
          >{{ $tv('Gestionar empleados') }}</AppButton>
        </div>
      </div>
      <div class="px-6 py-2.5 border-b border-line/60 bg-surface-raised/40 text-[11px] text-muted">
        {{ $tv('El empleado es la ficha de nómina; no necesita cuenta de sistema para recibir salario.') }}
      </div>

      <BaseTable
        :columns="columns"
        :data="profiles"
        embedded
        row-key="employee_id"
        min-width="min-w-[980px]"
        :empty-text="$tv('No hay empleados registrados')"
        :empty-icon="Users"
        :row-attrs="(row) => ({ 'data-testid': `payroll-profile-${row.employee_id}` })"
        :is-row-active="(row) => row.employee_id === editing?.employee_id"
        @row-click="openEdit"
      >
        <template #cell-employee="{ row }">
          <div class="flex items-center gap-2">
            <div class="w-7 h-7 rounded-full bg-accent/10 border border-accent/20 flex items-center justify-center text-[10px] font-black text-accent">
              {{ initials(row) }}
            </div>
            <div class="min-w-0">
              <p class="font-bold text-primary truncate">{{ row.employee_name || row.full_name }}</p>
              <p class="text-[10px] font-mono text-muted">
                {{ row.employee_code }}<span v-if="row.linked_username"> · @{{ row.linked_username }}</span>
              </p>
            </div>
          </div>
        </template>
        <template #cell-job="{ row }">
          <p class="text-xs text-secondary">{{ row.position || '—' }}</p>
          <p class="text-[10px] text-muted">{{ row.department || $tv('Sin departamento') }}</p>
        </template>
        <template #cell-salary="{ row }">
          <template v-if="row.configured">
            <p class="text-xs font-bold text-primary">{{ salaryTypeLabel(row.salary_type) }}</p>
            <p class="text-[10px] text-muted">
              {{ row.salary_mode === 'MONTHLY' ? $tv('Mensual LOTTT') : frequencyLabel(row.pay_frequency) }}
            </p>
          </template>
          <span v-else class="text-[11px] font-bold text-warning">{{ $tv('Sin configurar') }}</span>
        </template>
        <template #cell-base="{ row }">
          <div v-if="row.configured" class="space-y-0.5">
            <template v-if="row.salary_mode === 'MONTHLY'">
              <p v-if="row.monthly_base_ves > 0" class="font-mono text-xs font-bold text-primary">
                {{ money(row.monthly_base_ves, 'VES') }}<span class="text-[10px] font-normal text-muted"> /mes</span>
              </p>
              <p v-if="row.monthly_base_usd > 0" class="font-mono text-xs font-bold text-primary">
                {{ money(row.monthly_base_usd, 'USD') }}<span class="text-[10px] font-normal text-muted"> /mes</span>
              </p>
            </template>
            <span v-else class="font-mono text-xs font-bold text-primary">{{ money(row.base_salary, row.currency) }}</span>
            <p v-if="row.cestaticket_usd > 0" class="text-[10px] text-muted">
              Cestaticket {{ money(row.cestaticket_usd, 'USD') }}
            </p>
            <p v-if="row.foreign_bonus_usd > 0" class="text-[10px] text-muted">
              Bono {{ money(row.foreign_bonus_usd, 'USD') }}{{ row.bonus_is_salarial ? ' · salarial' : ' · no salarial' }}
            </p>
          </div>
          <span v-else class="text-muted">—</span>
        </template>
        <template #cell-payment="{ row }">
          <p class="text-xs text-secondary">{{ row.payment_method || '—' }}</p>
          <p v-if="row.bank_name || row.bank_account" class="text-[10px] text-muted truncate max-w-[180px]">
            {{ row.bank_name || $tv('Banco') }} · {{ row.bank_account || '—' }}
          </p>
        </template>
        <template #cell-active="{ row }">
          <span
            class="px-2 py-0.5 rounded-sm text-[10px] font-bold border"
            :class="row.configured && row.is_active ? 'bg-success/10 text-success border-success/40' : 'bg-surface-raised text-muted border-line'"
          >
            {{ row.configured && row.is_active ? $tv('Activo') : $tv('Inactivo') }}
          </span>
        </template>
        <template #cell-arrow="{ row }">
          <div class="flex justify-end">
            <Pencil v-if="canManage" :size="15" class="text-faint" />
            <span v-else class="text-[10px] text-muted">{{ $tv('Solo lectura') }}</span>
          </div>
        </template>
      </BaseTable>
    </div>

    <BaseModal
      :visible="editVisible"
      :title="$tv('Perfil salarial')"
      size="lg"
      @close="editVisible = false"
    >
      <div v-if="editing" class="space-y-4">
        <div class="rounded-lg border border-line bg-surface-raised/50 px-4 py-3">
          <p class="text-sm font-bold text-primary">{{ editing.employee_name || editing.full_name }}</p>
          <p class="text-[11px] text-muted">
            {{ editing.employee_code }}<span v-if="editing.linked_username"> · @{{ editing.linked_username }}</span>
            · {{ editing.position || $tv('Sin cargo') }} · {{ editing.department || $tv('Sin departamento') }}
          </p>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <BaseSelect v-model="form.salary_type" :options="salaryTypeOptions" :label="$tv('Tipo de salario')" />
          <BaseSelect v-model="form.pay_frequency" :options="frequencyOptions" :label="$tv('Frecuencia de pago')" />
          <BaseSelect v-model="form.salary_mode" :options="salaryModeOptions" :label="$tv('Modo de cálculo')" />
          <BaseSelect v-model="form.currency" :options="currencyOptions" :label="$tv('Moneda')" />
          <BaseInput
            v-if="form.salary_mode === 'PERIOD'"
            v-model="form.base_salary"
            type="number"
            :label="$tv('Monto base por período')"
          />
        </div>

        <p class="text-[11px] text-muted -mt-2">
          <template v-if="form.salary_mode === 'PERIOD'">
            {{ $tv('El monto base se copia a cada período; luego puedes ajustarlo en el detalle.') }}
          </template>
          <template v-else>
            {{ $tv('Salario mensual LOTTT: el motor lo divide según los días del período.') }}
          </template>
        </p>

        <div v-if="form.salary_mode === 'MONTHLY'" class="rounded-lg border border-line p-4 space-y-3">
          <div>
            <h4 class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Salario mensual y conceptos') }}</h4>
            <p class="text-[11px] text-muted mt-0.5">
              {{ $tv('Cestaticket y bono no salarial no entran en IVSS/RPE/FAOV; el bono salarial sí.') }}
            </p>
          </div>
          <div class="grid grid-cols-2 gap-4">
            <BaseInput v-model="form.monthly_base_ves" type="number" :label="$tv('Salario mensual VES')" />
            <BaseInput v-model="form.monthly_base_usd" type="number" :label="$tv('Salario mensual USD')" />
            <BaseInput v-model="form.cestaticket_usd" type="number" :label="$tv('Cestaticket mensual USD')" />
            <BaseInput v-model="form.foreign_bonus_usd" type="number" :label="$tv('Bono no salarial USD')" />
            <BaseInput v-model="form.utilidades_days" type="number" :label="$tv('Días utilidades')" />
            <BaseInput v-model="form.vacation_days" type="number" :label="$tv('Días vacaciones')" />
            <BaseInput v-model="form.vacation_bonus_days" type="number" :label="$tv('Días bono vacacional')" />
          </div>
          <p class="text-[11px] leading-relaxed text-muted">
            {{ $tv("Mínimos de ley: 30 días de utilidades, 15 de vacaciones y 15 de bono vacacional.") }}
          </p>
          <label class="flex items-center gap-2 text-xs font-semibold text-secondary cursor-pointer">
            <input v-model="form.bonus_is_salarial" type="checkbox" class="h-4 w-4 rounded border-line text-accent" />
            {{ $tv('El bono USD tiene carácter salarial') }}
          </label>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <BaseInput v-model="form.effective_from" type="date" :label="$tv('Vigencia desde')" />
          <BaseInput v-model="form.effective_to" type="date" :label="$tv('Vigencia hasta')" />
        </div>

        <div class="rounded-lg border border-line p-4 space-y-3">
          <h4 class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Datos de pago') }}</h4>
          <div class="grid grid-cols-2 gap-4">
            <BaseInput v-model="form.payment_method" :label="$tv('Forma de pago')" :placeholder="$tv('Efectivo, transferencia...')" />
            <BaseInput v-model="form.bank_name" :label="$tv('Banco')" />
            <BaseInput v-model="form.bank_account" :label="$tv('Cuenta')" />
            <BaseInput v-model="form.account_holder" :label="$tv('Titular')" />
          </div>
        </div>

        <label class="flex items-center gap-2 text-xs font-semibold text-secondary cursor-pointer">
          <input v-model="form.is_active" type="checkbox" class="h-4 w-4 rounded border-line text-accent" />
          {{ $tv('Activo para nómina') }}
        </label>

        <div>
          <label class="block text-[11px] font-bold text-secondary mb-1.5">{{ $tv('Nota (opcional)') }}</label>
          <textarea
            v-model="form.notes"
            rows="2"
            class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary resize-y focus:outline-none focus:ring-2 focus:ring-accent/30"
            :placeholder="$tv('Ej: aumento aprobado en noviembre')"
          ></textarea>
        </div>
      </div>

      <template #footer>
        <div class="flex items-center justify-end gap-3 w-full">
          <AppButton variant="secondary" size="md" @click="editVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            write-action
            :loading="saving"
            data-testid="payroll-profile-save"
            @click="saveProfile"
          >{{ $tv('Guardar perfil') }}</AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import { formatMoney, formatBsAmount } from "../utils/money";
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { Pencil, Users, UserPlus } from "lucide-vue-next";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const props = defineProps({
  canManage: { type: Boolean, default: false },
});
const emit = defineEmits(["changed", "manage-employees"]);

const { t } = useI18n();
const { showToast } = useNotifications();

const profiles = ref([]);
const editVisible = ref(false);
const editing = ref(null);
const saving = ref(false);

const columns = computed(() => [
  { key: "employee", label: localize("Empleado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "job", label: localize("Cargo / Departamento"), headerClass: "px-3", cellClass: "px-3" },
  { key: "salary", label: localize("Tipo / Frecuencia"), headerClass: "px-3", cellClass: "px-3" },
  { key: "base", label: localize("Monto base"), headerClass: "px-3", cellClass: "px-3" },
  { key: "payment", label: localize("Forma de pago"), headerClass: "px-3", cellClass: "px-3" },
  { key: "active", label: localize("Estado"), headerClass: "px-3 w-24", cellClass: "px-3 w-24" },
  { key: "arrow", label: "", headerClass: "px-2 w-16", cellClass: "px-2", align: "right" },
]);

const configuredCount = computed(
  () => profiles.value.filter((row) => row.configured && row.is_active).length,
);

const salaryTypeOptions = computed(() => [
  { value: "MONTHLY", label: localize("Mensual") },
  { value: "BIWEEKLY", label: localize("Quincenal") },
  { value: "WEEKLY", label: localize("Semanal") },
  { value: "DAILY", label: localize("Diario") },
  { value: "HOURLY", label: localize("Por hora") },
]);
const salaryModeOptions = computed(() => [
  { value: "MONTHLY", label: localize("Mensual LOTTT") },
  { value: "PERIOD", label: localize("Monto por período") },
]);
const frequencyOptions = computed(() => [
  { value: "MONTHLY", label: localize("Mensual") },
  { value: "BIWEEKLY", label: localize("Quincenal") },
  { value: "WEEKLY", label: localize("Semanal") },
]);
const currencyOptions = [
  { value: "USD", label: "USD" },
  { value: "VES", label: "VES" },
];

const form = ref({
  salary_type: "MONTHLY",
  salary_mode: "PERIOD",
  monthly_base_ves: 0,
  monthly_base_usd: 0,
  cestaticket_usd: 0,
  foreign_bonus_usd: 0,
  bonus_is_salarial: false,
  utilidades_days: 30,
  vacation_days: 15,
  vacation_bonus_days: 15,
  base_salary: 0,
  currency: "USD",
  pay_frequency: "MONTHLY",
  payment_method: "",
  bank_name: "",
  bank_account: "",
  account_holder: "",
  is_active: true,
  effective_from: "",
  effective_to: "",
  notes: "",
});

const money = (value, currency = "USD") =>
  String(currency).toUpperCase() === "VES" ? formatBsAmount(value) : formatMoney(value);

const initials = (row) => {
  const name = (row.employee_name || row.full_name || row.employee_code || "?").trim();
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
};

const salaryTypeLabel = (value) =>
  salaryTypeOptions.value.find((option) => option.value === value)?.label || value || "—";

const frequencyLabel = (value) =>
  frequencyOptions.value.find((option) => option.value === value)?.label || value || "—";

const fetchProfiles = async () => {
  try {
    const res = await apiFetch("/api/payroll/profiles");
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    if (!Array.isArray(payload)) {
      throw new Error(localize("Respuesta inválida del servidor"));
    }
    profiles.value = payload;
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const openEdit = (row) => {
  if (!props.canManage) return;
  editing.value = row;
  form.value = {
    salary_type: row.salary_type || "MONTHLY",
    salary_mode: row.salary_mode || "PERIOD",
    monthly_base_ves: Number(row.monthly_base_ves) || 0,
    monthly_base_usd: Number(row.monthly_base_usd) || 0,
    cestaticket_usd: Number(row.cestaticket_usd) || 0,
    foreign_bonus_usd: Number(row.foreign_bonus_usd) || 0,
    bonus_is_salarial: Boolean(row.bonus_is_salarial),
    utilidades_days: Number(row.utilidades_days) || 30,
    vacation_days: Number(row.vacation_days) || 15,
    vacation_bonus_days: Number(row.vacation_bonus_days) || 15,
    base_salary: Number(row.base_salary) || 0,
    currency: row.currency || "USD",
    pay_frequency: row.pay_frequency || "MONTHLY",
    payment_method: row.payment_method || "",
    bank_name: row.bank_name || "",
    bank_account: row.bank_account || "",
    account_holder: row.account_holder || "",
    is_active: Boolean(row.is_active),
    effective_from: row.effective_from || "",
    effective_to: row.effective_to || "",
    notes: row.notes || "",
  };
  editVisible.value = true;
};

const saveProfile = async () => {
  if (!editing.value || saving.value) return;
  if (form.value.effective_from && form.value.effective_to && form.value.effective_from > form.value.effective_to) {
    showToast(localize("La vigencia inicial no puede ser posterior a la final"), "error");
    return;
  }
  saving.value = true;
  try {
    const res = await apiFetch(`/api/payroll/profiles/${editing.value.employee_id}`, {
      method: "PUT",
      body: JSON.stringify({
        ...form.value,
        base_salary: Number(form.value.base_salary) || 0,
        monthly_base_ves: Number(form.value.monthly_base_ves) || 0,
        monthly_base_usd: Number(form.value.monthly_base_usd) || 0,
        cestaticket_usd: Number(form.value.cestaticket_usd) || 0,
        foreign_bonus_usd: Number(form.value.foreign_bonus_usd) || 0,
        utilidades_days: Number(form.value.utilidades_days) || 0,
        vacation_days: Number(form.value.vacation_days) || 0,
        vacation_bonus_days: Number(form.value.vacation_bonus_days) || 0,
        effective_from: form.value.effective_from || null,
        effective_to: form.value.effective_to || null,
        payment_method: form.value.payment_method || null,
        bank_name: form.value.bank_name || null,
        bank_account: form.value.bank_account || null,
        account_holder: form.value.account_holder || null,
        notes: form.value.notes || null,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const saved = await res.json();
    const index = profiles.value.findIndex((row) => row.employee_id === saved.employee_id);
    if (index >= 0) profiles.value[index] = saved;
    editVisible.value = false;
    emit("changed");
    showToast(localize("Perfil guardado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

fetchProfiles();
</script>
