<!-- src/components/PayrollSettlementsView.vue -->
<!-- P2 离职结算：预览不落库，保存生成 DRAFT；确认后才进入待付款口径。 -->
<template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Liquidación de prestaciones') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('Compara libro vs 30 días por año, suma vacaciones/utilidades y descuenta anticipos. No calcula ISLR ni LOPCYMAT.') }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <BaseSelect v-model="statusFilter" :options="statusOptions" size="sm" class="w-36" @update:modelValue="fetchRows" />
          <AppButton v-if="canManage" variant="primary" size="sm" :icon="Plus" write-action data-testid="payroll-settlement-create" @click="openCreate">
            {{ $tv('Nueva liquidación') }}
          </AppButton>
        </div>
      </div>

      <div class="px-6 py-3 border-b border-line/60 bg-surface-raised/30 grid gap-3 sm:grid-cols-3">
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Liquidaciones') }}</p>
          <p class="text-sm font-mono font-bold text-primary mt-0.5">{{ rows.length }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Borrador + confirmadas') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Pendiente por pagar') }}</p>
          <p class="text-sm font-mono tabular-nums font-bold text-primary mt-0.5">{{ money(totalDue) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Solo estado DRAFT o CONFIRMED') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Anticipos descontados') }}</p>
          <p class="text-sm font-mono tabular-nums font-bold" :class="totalAdvances > 0 ? 'text-warning' : 'text-muted'">{{ money(totalAdvances) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Incluye USD convertido a BCV') }}</p>
        </div>
      </div>

      <BaseTable
        :columns="columns"
        :data="rows"
        embedded
        row-key="id"
        min-width="min-w-[980px]"
        :empty-text="$tv('Aún no hay liquidaciones')"
        :empty-icon="FileText"
      >
        <template #cell-employee="{ row }">
          <p class="font-bold text-primary">{{ row.employee_name }}</p>
          <p class="text-[10px] font-mono text-muted">{{ row.employee_code }}</p>
        </template>
        <template #cell-date="{ row }">
          <p class="font-mono text-xs text-primary">{{ row.termination_date }}</p>
          <p class="text-[10px] text-muted">{{ reasonLabel(row.reason) }} · {{ row.years_of_service }} {{ $tv('años') }}</p>
        </template>
        <template #cell-vacation="{ row }">
          <p class="font-mono tabular-nums text-xs text-primary">{{ amount(row.vacation_amount_ves + row.vacation_bonus_amount_ves) }}</p>
          <p class="text-[10px] text-muted">{{ row.vacation_days }} + {{ row.vacation_bonus_days }} {{ $tv('días') }}</p>
        </template>
        <template #cell-utilidades="{ row }">
          <p class="font-mono tabular-nums text-xs text-primary">{{ amount(row.utilidades_amount_ves) }}</p>
          <p class="text-[10px] text-muted">{{ row.utilidades_days }} {{ $tv('días') }}</p>
        </template>
        <template #cell-prestaciones="{ row }">
          <p class="font-mono tabular-nums text-xs font-bold text-primary">{{ amount(row.prestaciones_payable_ves) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Libro') }} {{ amount(row.prestaciones_ledger_ves) }} · {{ $tv('Legal') }} {{ amount(row.prestaciones_statutory_ves) }}</p>
        </template>
        <template #cell-deductions="{ row }">
          <p class="font-mono tabular-nums text-xs" :class="row.advances_ves + row.other_deductions_ves > 0 ? 'text-warning' : 'text-muted'">{{ amount(row.advances_ves + row.other_deductions_ves) }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Anticipo') }} {{ amount(row.advances_ves) }}</p>
        </template>
        <template #cell-total="{ row }">
          <p class="font-mono tabular-nums text-sm font-bold text-primary">{{ amount(row.total_ves) }}</p>
          <p class="text-[10px] text-muted font-mono">
            {{ $tv('Pagado') }} {{ amount(row.paid_equiv_ves) }} · {{ $tv('Saldo') }} {{ amount(row.remaining_ves) }}
          </p>
        </template>
        <template #cell-status="{ row }">
          <span class="px-2 py-0.5 rounded-sm text-[11px] font-bold border" :class="statusClass(row.status)">{{ statusLabel(row.status) }}</span>
          <div class="mt-1 flex flex-wrap gap-x-3 gap-y-1">
            <button v-if="canApprove && row.status === 'DRAFT'" type="button" class="text-[10px] font-bold text-accent hover:underline" @click="confirm(row)">{{ $tv('Confirmar') }}</button>
            <button v-if="canPay && row.status === 'CONFIRMED'" type="button" class="text-[10px] font-bold text-success hover:underline" @click="openPay(row)">{{ $tv('Pagar') }}</button>
            <button v-if="canPay && row.status !== 'DRAFT' && row.status !== 'VOID'" type="button" class="text-[10px] font-bold text-accent hover:underline" @click="openPayments(row)">{{ $tv('Pagos') }}</button>
            <button v-if="canManage && ['DRAFT', 'CONFIRMED'].includes(row.status)" type="button" class="text-[10px] font-bold text-muted hover:underline" @click="openVoid(row)">{{ $tv('Anular') }}</button>
          </div>
        </template>
      </BaseTable>
    </div>

    <BaseModal :visible="createVisible" :title="$tv('Nueva liquidación')" size="lg" @close="createVisible = false">
      <div class="space-y-4">
        <div class="grid gap-3 sm:grid-cols-3">
          <BaseSelect v-model="form.employee_id" :options="employeeOptions" :label="$tv('Empleado')" searchable @update:modelValue="onEmployeeChange" />
          <BaseInput v-model="form.termination_date" type="date" :label="$tv('Fecha de terminación')" />
          <BaseSelect v-model="form.reason" :options="reasonOptions" :label="$tv('Motivo')" />
          <BaseInput v-model="form.monthly_normal_ves" type="number" :label="$tv('Salario mensual VES')" :placeholder="$tv('Usar perfil')" />
          <BaseInput v-model="form.bcv_rate" type="number" :label="$tv('Tasa BCV (USD)')" :placeholder="$tv('Automática')" />
          <BaseInput v-model="form.years_of_service" type="number" :label="$tv('Años de servicio')" :placeholder="$tv('Calcular por fecha')" />
        </div>
        <div class="grid gap-3 sm:grid-cols-3">
          <BaseInput v-model="form.vacation_days" type="number" :label="$tv('Días vacaciones')" />
          <BaseInput v-model="form.vacation_bonus_days" type="number" :label="$tv('Días bono vacacional')" />
          <BaseInput v-model="form.utilidades_days" type="number" :label="$tv('Días utilidades')" />
          <BaseInput v-model="form.pending_salary_ves" type="number" :label="$tv('Salario pendiente Bs')" />
          <BaseInput v-model="form.other_income_ves" type="number" :label="$tv('Otros ingresos Bs')" />
          <BaseInput v-model="form.other_deductions_ves" type="number" :label="$tv('Otras deducciones Bs')" />
        </div>
        <BaseInput v-model="form.notes" :label="$tv('Nota')" />

        <div v-if="preview" class="rounded-lg border border-line bg-surface-raised/40 p-4 grid gap-2 sm:grid-cols-2 text-xs">
          <p class="flex justify-between"><span class="text-muted">{{ $tv('Vacaciones') }}</span><span class="font-mono tabular-nums font-bold text-primary">{{ money(preview.vacation_amount_ves) }}</span></p>
          <p class="flex justify-between"><span class="text-muted">{{ $tv('Bono vacacional') }}</span><span class="font-mono tabular-nums font-bold text-primary">{{ money(preview.vacation_bonus_amount_ves) }}</span></p>
          <p class="flex justify-between"><span class="text-muted">{{ $tv('Utilidades') }}</span><span class="font-mono tabular-nums font-bold text-primary">{{ money(preview.utilidades_amount_ves) }}</span></p>
          <p class="flex justify-between"><span class="text-muted">{{ $tv('Prestaciones exigibles') }}</span><span class="font-mono font-bold text-primary">{{ money(preview.prestaciones_payable_ves) }}</span></p>
          <p class="flex justify-between"><span class="text-muted">{{ $tv('Anticipos') }}</span><span class="font-mono font-bold" :class="preview.advances_ves > 0 ? 'text-warning' : 'text-muted'">{{ preview.advances_ves > 0 ? '-' : '' }}{{ money(preview.advances_ves) }}</span></p>
          <p class="flex justify-between border-t border-line pt-2 sm:col-span-2"><span class="font-bold text-primary">{{ $tv('Total a pagar') }}</span><span class="font-mono tabular-nums text-sm font-black text-primary">{{ money(preview.total_ves) }}</span></p>
        </div>
        <p class="text-[11px] text-muted">
          {{ $tv('No se calcula ISLR, LOPCYMAT, indemnización por despido injustificado ni intereses. Guardar crea un borrador auditable.') }}
        </p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="createVisible = false">{{ $tv('Cancelar') }}</AppButton>
        <AppButton variant="secondary" size="sm" :loading="previewing" @click="doPreview">{{ $tv('Previsualizar') }}</AppButton>
        <AppButton v-if="canManage" variant="primary" size="sm" :loading="saving" :disabled="!preview" @click="submit">{{ $tv('Guardar borrador') }}</AppButton>
      </template>
    </BaseModal>

    <BaseModal :visible="paymentsVisible" :title="$tv('Pagos de la liquidación')" size="lg" @close="paymentsVisible = false">
      <div v-if="historyRow" class="space-y-4">
        <div class="rounded-lg border border-line bg-surface-raised/40 p-3 grid gap-1 sm:grid-cols-3 text-xs">
          <p><span class="text-muted">{{ $tv('Total') }}</span><br><span class="font-mono tabular-nums font-bold text-primary">{{ money(historyRow.total_ves) }}</span></p>
          <p><span class="text-muted">{{ $tv('Pagado') }}</span><br><span class="font-mono font-bold text-primary">{{ money(historyRow.paid_equiv_ves) }}</span></p>
          <p><span class="text-muted">{{ $tv('Saldo') }}</span><br><span class="font-mono font-bold text-warning">{{ money(historyRow.remaining_ves) }}</span></p>
        </div>
        <div v-if="payments.length === 0" class="py-6 text-center text-xs text-muted">{{ $tv('Aún no hay pagos registrados') }}</div>
        <div v-for="payment in payments" :key="payment.id" class="rounded-lg border border-line/70 p-3 text-xs">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p class="font-mono font-bold text-primary">
                {{ payment.currency }} {{ amount(payment.amount) }}
                <span class="text-muted font-normal">· Bs {{ amount(payment.amount_ves) }}</span>
              </p>
              <p class="text-[10px] text-muted">{{ payment.payment_method }} · {{ payment.paid_at }} · {{ payment.reference || '—' }}</p>
            </div>
            <div class="flex items-center gap-2">
              <span class="px-2 py-0.5 rounded-sm text-[10px] font-bold border" :class="paymentStatusClass(payment.status)">{{ paymentStatusLabel(payment.status) }}</span>
              <button v-if="canPay && payment.status === 'ACTIVE'" type="button" class="text-[10px] font-bold text-warning hover:underline" @click="openReverse(payment)">{{ $tv('Reversar') }}</button>
            </div>
          </div>
          <p v-if="payment.status === 'REVERSED'" class="mt-2 text-[10px] text-muted">{{ $tv('Motivo') }}: {{ payment.reversal_reason }} · {{ payment.reversed_by }}</p>
        </div>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="paymentsVisible = false">{{ $tv('Cerrar') }}</AppButton>
      </template>
    </BaseModal>

    <BaseModal :visible="reverseVisible" :title="$tv('Reversar pago')" size="sm" @close="reverseVisible = false">
      <div v-if="reversePayment" class="space-y-3">
        <p class="text-xs text-muted">
          {{ reversePayment.currency }} {{ amount(reversePayment.amount) }} · Bs {{ amount(reversePayment.amount_ves) }} · {{ reversePayment.payment_method }}
        </p>
        <BaseInput v-model="reverseReason" :label="$tv('Motivo del reverso')" />
        <p class="text-[11px] text-warning">{{ $tv('El reverso devuelve el saldo; si fue efectivo, exige una caja abierta y registra entrada de caja.') }}</p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="reverseVisible = false">{{ $tv('Cancelar') }}</AppButton>
        <AppButton variant="danger" size="sm" :loading="reversing" @click="submitReverse">{{ $tv('Confirmar reverso') }}</AppButton>
      </template>
    </BaseModal>

    <BaseModal :visible="payVisible" :title="$tv('Pagar liquidación')" size="md" @close="payVisible = false">
      <div v-if="payRow" class="space-y-4">
        <div class="rounded-lg border border-line bg-surface-raised/40 p-3 grid gap-1 sm:grid-cols-3 text-xs">
          <p><span class="text-muted">{{ $tv('Total') }}</span><br><span class="font-mono tabular-nums font-bold text-primary">{{ money(payRow.total_ves) }}</span></p>
          <p><span class="text-muted">{{ $tv('Pagado') }}</span><br><span class="font-mono font-bold text-primary">{{ money(payRow.paid_equiv_ves) }}</span></p>
          <p><span class="text-muted">{{ $tv('Saldo') }}</span><br><span class="font-mono font-bold text-warning">{{ money(payRow.remaining_ves) }}</span></p>
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <BaseSelect v-model="payForm.currency" :options="currencyOptions" :label="$tv('Moneda')" @update:modelValue="onPayCurrency" />
          <BaseInput v-model="payForm.amount" type="number" :label="$tv('Monto')" />
          <BaseSelect v-model="payForm.payment_method" :options="methodOptions" :label="$tv('Forma de pago')" />
          <BaseInput v-model="payForm.bcv_rate" type="number" :label="$tv('Tasa BCV (USD)')" />
          <BaseInput v-model="payForm.reference" :label="$tv('Referencia')" />
        </div>
        <p class="text-[11px] text-muted">{{ $tv('El pago en efectivo exige una caja abierta y descuenta de Caja.') }}</p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="payVisible = false">{{ $tv('Cancelar') }}</AppButton>
        <AppButton variant="primary" size="sm" :loading="paying" @click="submitPay">{{ $tv('Registrar pago') }}</AppButton>
      </template>
    </BaseModal>

    <BaseModal :visible="voidVisible" :title="$tv('Anular liquidación')" size="sm" @close="voidVisible = false">
      <div v-if="voidRow" class="space-y-3">
        <p class="text-xs text-muted">{{ voidRow.employee_name }} · {{ money(voidRow.total_ves) }}</p>
        <BaseInput v-model="voidReason" :label="$tv('Motivo')" />
        <p class="text-[11px] text-warning">{{ $tv('Solo se anulan liquidaciones sin pagos registrados.') }}</p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="voidVisible = false">{{ $tv('Cancelar') }}</AppButton>
        <AppButton variant="danger" size="sm" :loading="voiding" @click="submitVoid">{{ $tv('Anular') }}</AppButton>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { formatNumber, formatBsAmount } from "../utils/money";
import { FileText, Plus } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const props = defineProps({
  canManage: { type: Boolean, default: false },
  canApprove: { type: Boolean, default: false },
  canPay: { type: Boolean, default: false },
});
const emit = defineEmits(["changed"]);
const $tv = localize;
const { showToast } = useNotifications();

const rows = ref([]);
const profiles = ref([]);
const statusFilter = ref("");
const createVisible = ref(false);
const previewing = ref(false);
const saving = ref(false);
const preview = ref(null);
const form = ref(emptyForm());
const payVisible = ref(false);
const paying = ref(false);
const payRow = ref(null);
const payForm = ref({ amount: 0, currency: "VES", payment_method: "TRANSFER", bcv_rate: 0, reference: "" });
const voidVisible = ref(false);
const voiding = ref(false);
const voidRow = ref(null);
const voidReason = ref("");
const paymentsVisible = ref(false);
const historyRow = ref(null);
const payments = ref([]);
const reverseVisible = ref(false);
const reversing = ref(false);
const reversePayment = ref(null);
const reverseReason = ref("");

function localDate(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function emptyForm() {
  return {
    employee_id: "",
    termination_date: localDate(),
    reason: "RENUNCIA",
    monthly_normal_ves: "",
    bcv_rate: "",
    years_of_service: "",
    vacation_days: 15,
    vacation_bonus_days: 15,
    utilidades_days: 30,
    pending_salary_ves: 0,
    other_income_ves: 0,
    other_deductions_ves: 0,
    notes: "",
  };
}

const amount = (value) => formatNumber(value, 2);
const money = (value) => formatBsAmount(value);
const reasonLabel = (reason) => ({
  RENUNCIA: $tv("Renuncia"),
  DESPIDO: $tv("Despido"),
  MUTUO_ACUERDO: $tv("Mutuo acuerdo"),
  FIN_CONTRATO: $tv("Fin de contrato"),
  JUBILACION: $tv("Jubilación"),
  OTRO: $tv("Otro"),
})[reason] || reason;
const statusLabel = (status) => ({ DRAFT: $tv("Borrador"), CONFIRMED: $tv("Confirmada"), PAID: $tv("Pagada"), VOID: $tv("Anulada") })[status] || status;
const paymentStatusLabel = (status) => ({ ACTIVE: $tv("Activo"), REVERSED: $tv("Reversado") })[status] || status;
const paymentStatusClass = (status) => ({
  ACTIVE: "bg-success/10 text-success border-success/40",
  REVERSED: "bg-surface-raised text-muted border-line",
})[status] || "bg-surface-raised text-muted border-line";
const statusClass = (status) => ({
  DRAFT: "bg-warning/10 text-warning border-warning/40",
  CONFIRMED: "bg-accent/10 text-accent border-accent/30",
  PAID: "bg-success/10 text-success border-success/40",
  VOID: "bg-surface-raised text-muted border-line",
})[status] || "bg-surface-raised text-muted border-line";

const currencyOptions = computed(() => [
  { value: "VES", label: $tv("Bolívares") },
  { value: "USD", label: $tv("Dólares") },
]);
const methodOptions = computed(() => (
  payForm.value.currency === "USD"
    ? [
        { value: "TRANSFER", label: $tv("Transferencia / banco") },
        { value: "ZELLE", label: "Zelle" },
        { value: "USDT", label: "USDT" },
        { value: "CASH_USD", label: $tv("Efectivo USD (caja)") },
      ]
    : [
        { value: "TRANSFER", label: $tv("Transferencia / banco") },
        { value: "PAGO_MOVIL", label: $tv("Pago móvil") },
        { value: "CARD", label: $tv("Tarjeta / Punto") },
        { value: "CASH_BS", label: $tv("Efectivo Bs (caja)") },
      ]
));
const statusOptions = computed(() => [
  { value: "", label: $tv("Todos") },
  { value: "DRAFT", label: $tv("Borrador") },
  { value: "CONFIRMED", label: $tv("Confirmada") },
  { value: "PAID", label: $tv("Pagada") },
]);
const reasonOptions = computed(() => ["RENUNCIA", "DESPIDO", "MUTUO_ACUERDO", "FIN_CONTRATO", "JUBILACION", "OTRO"].map((value) => ({ value, label: reasonLabel(value) })));
const employeeOptions = computed(() =>
  profiles.value.filter((p) => p.employee_id).map((p) => ({ value: p.employee_id, label: `${p.employee_code} · ${p.employee_name || p.full_name}` })),
);
const columns = computed(() => [
  { key: "employee", label: $tv("Empleado"), width: "w-[145px]" },
  { key: "date", label: $tv("Terminación"), width: "w-[105px]" },
  { key: "vacation", label: `${$tv("Vacaciones")} (Bs)`, width: "w-[115px]" },
  { key: "utilidades", label: `${$tv("Utilidades")} (Bs)`, width: "w-[95px]" },
  { key: "prestaciones", label: `${$tv("Prestaciones")} (Bs)`, width: "w-[150px]" },
  { key: "deductions", label: `${$tv("Deducciones")} (Bs)`, width: "w-[110px]" },
  { key: "total", label: `${$tv("Total / saldo")} (Bs)`, width: "w-[150px]" },
  { key: "status", label: $tv("Estado"), width: "w-[95px]" },
]);
const totalDue = computed(() => rows.value.filter((r) => ["DRAFT", "CONFIRMED"].includes(r.status)).reduce((s, r) => s + Number(r.total_ves || 0), 0));
const totalAdvances = computed(() => rows.value.reduce((s, r) => s + Number(r.advances_ves || 0), 0));

const fetchRows = async () => {
  try {
    const query = statusFilter.value ? `?status=${encodeURIComponent(statusFilter.value)}` : "";
    const res = await apiFetch(`/api/payroll/settlements${query}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    rows.value = Array.isArray(payload) ? payload : [];
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};
const fetchProfiles = async () => {
  try {
    const res = await apiFetch("/api/payroll/profiles");
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    profiles.value = Array.isArray(payload) ? payload : [];
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const openCreate = () => {
  form.value = emptyForm();
  preview.value = null;
  createVisible.value = true;
};
const onEmployeeChange = () => {
  const profile = profiles.value.find((p) => p.employee_id === form.value.employee_id);
  if (!profile) return;
  form.value.vacation_days = profile.vacation_days ?? 15;
  form.value.vacation_bonus_days = profile.vacation_bonus_days ?? 15;
  form.value.utilidades_days = profile.utilidades_days ?? 30;
  preview.value = null;
};

const buildPayload = () => {
  const payload = {
    employee_id: form.value.employee_id,
    termination_date: form.value.termination_date,
    reason: form.value.reason,
    vacation_days: Number(form.value.vacation_days || 0),
    vacation_bonus_days: Number(form.value.vacation_bonus_days || 0),
    utilidades_days: Number(form.value.utilidades_days || 0),
    pending_salary_ves: Number(form.value.pending_salary_ves || 0),
    other_income_ves: Number(form.value.other_income_ves || 0),
    other_deductions_ves: Number(form.value.other_deductions_ves || 0),
    notes: form.value.notes,
  };
  if (Number(form.value.monthly_normal_ves) > 0) payload.monthly_normal_ves = Number(form.value.monthly_normal_ves);
  if (Number(form.value.bcv_rate) > 0) payload.bcv_rate = Number(form.value.bcv_rate);
  if (Number(form.value.years_of_service) > 0) payload.years_of_service = Number(form.value.years_of_service);
  return payload;
};

const doPreview = async () => {
  previewing.value = true;
  try {
    const res = await apiFetch("/api/payroll/settlements/preview", { method: "POST", body: JSON.stringify(buildPayload()) });
    if (!res.ok) throw new Error(await readApiError(res));
    preview.value = await res.json();
  } catch (e) {
    preview.value = null;
    showToast(String(e.message || e), "error");
  } finally {
    previewing.value = false;
  }
};

const submit = async () => {
  if (!preview.value) return;
  saving.value = true;
  try {
    const res = await apiFetch("/api/payroll/settlements", { method: "POST", body: JSON.stringify(buildPayload()) });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast($tv("Liquidación guardada como borrador"), "success");
    createVisible.value = false;
    await fetchRows();
    emit("changed");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

const openPayments = async (row) => {
  historyRow.value = row;
  payments.value = [];
  try {
    const res = await apiFetch(`/api/payroll/settlements/${row.id}/payments`);
    if (!res.ok) throw new Error(await readApiError(res));
    payments.value = await res.json();
    paymentsVisible.value = true;
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};
const openReverse = (payment) => {
  reversePayment.value = payment;
  reverseReason.value = "";
  reverseVisible.value = true;
};
const submitReverse = async () => {
  if (!reverseReason.value.trim()) {
    showToast($tv("Indica el motivo del reverso"), "error");
    return;
  }
  reversing.value = true;
  try {
    const res = await apiFetch(
      `/api/payroll/settlements/${historyRow.value.id}/payments/${reversePayment.value.id}/reverse`,
      { method: "POST", body: JSON.stringify({ reason: reverseReason.value }) },
    );
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    showToast($tv("Pago reversado"), "success");
    reverseVisible.value = false;
    historyRow.value = payload.settlement;
    const history = await apiFetch(`/api/payroll/settlements/${historyRow.value.id}/payments`);
    payments.value = history.ok ? await history.json() : [];
    await fetchRows();
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    reversing.value = false;
  }
};
const openPay = (row) => {
  payRow.value = row;
  payForm.value = {
    amount: Number(row.remaining_ves || 0),
    currency: "VES",
    payment_method: "TRANSFER",
    bcv_rate: Number(row.bcv_rate || 0),
    reference: "",
  };
  payVisible.value = true;
};
const onPayCurrency = () => {
  payForm.value.payment_method = "TRANSFER";
  const rate = Number(payForm.value.bcv_rate || 0);
  payForm.value.amount = payForm.value.currency === "USD" && rate > 0
    ? Number((Number(payRow.value?.remaining_ves || 0) / rate).toFixed(6))
    : Number(payRow.value?.remaining_ves || 0);
};
const submitPay = async () => {
  paying.value = true;
  try {
    const body = {
      amount: Number(payForm.value.amount || 0),
      currency: payForm.value.currency,
      payment_method: payForm.value.payment_method,
      reference: payForm.value.reference,
    };
    if (Number(payForm.value.bcv_rate) > 0) body.bcv_rate = Number(payForm.value.bcv_rate);
    const res = await apiFetch(`/api/payroll/settlements/${payRow.value.id}/payment`, { method: "POST", body: JSON.stringify(body) });
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    showToast(payload.settlement?.status === "PAID" ? $tv("Liquidación pagada") : $tv("Pago parcial registrado"), "success");
    payVisible.value = false;
    await fetchRows();
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    paying.value = false;
  }
};
const openVoid = (row) => {
  voidRow.value = row;
  voidReason.value = "";
  voidVisible.value = true;
};
const submitVoid = async () => {
  if (!voidReason.value.trim()) {
    showToast($tv("Indica el motivo de anulación"), "error");
    return;
  }
  voiding.value = true;
  try {
    const res = await apiFetch(`/api/payroll/settlements/${voidRow.value.id}/void`, {
      method: "POST",
      body: JSON.stringify({ reason: voidReason.value }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast($tv("Liquidación anulada"), "success");
    voidVisible.value = false;
    await fetchRows();
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    voiding.value = false;
  }
};

const confirm = async (row) => {
  try {
    const res = await apiFetch(`/api/payroll/settlements/${row.id}/confirm`, { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast($tv("Liquidación confirmada"), "success");
    await fetchRows();
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

onMounted(async () => { await Promise.all([fetchRows(), fetchProfiles()]); });
</script>
