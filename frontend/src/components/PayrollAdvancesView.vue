<!-- src/components/PayrollAdvancesView.vue -->
<!-- 预支/POS 借支台账：这里只登记“已付给员工的钱”；真正冲减工资发生在建期时。 -->
<template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Anticipos y POS') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('Se descuentan del neto de la misma moneda al crear el período; no cambian IVSS, FAOV ni costo patronal.') }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <BaseSelect
            v-model="statusFilter"
            :options="statusOptions"
            size="sm"
            class="w-40"
            @update:modelValue="fetchAdvances"
          />
          <AppButton
            v-if="canManage"
            variant="primary"
            size="sm"
            :icon="Plus"
            write-action
            data-testid="payroll-advance-create"
            @click="openCreate"
          >{{ $tv('Nuevo anticipo') }}</AppButton>
        </div>
      </div>

      <div class="px-6 py-3 border-b border-line/60 bg-surface-raised/30 grid gap-3 sm:grid-cols-3">
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Pendiente VES') }}</p>
          <p class="text-sm font-mono font-bold text-primary mt-0.5">{{ money(openVes, 'VES') }}</p>
          <p class="text-[10px] text-muted">{{ openCount }} {{ $tv('anticipos abiertos') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Pendiente USD') }}</p>
          <p class="text-sm font-mono font-bold text-primary mt-0.5">{{ money(openUsd, 'USD') }}</p>
          <p class="text-[10px] text-muted">{{ $tv('Se descuenta solo de nómina USD') }}</p>
        </div>
        <div>
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv('Salidas de caja') }}</p>
          <p class="text-sm font-mono font-bold" :class="cashTotal > 0 ? 'text-warning' : 'text-muted'">
            {{ money(cashTotal, 'USD') }}
          </p>
          <p class="text-[10px] text-muted">{{ $tv('Anticipos en efectivo registrados en POS') }}</p>
        </div>
      </div>

      <BaseTable
        :columns="columns"
        :data="advances"
        embedded
        row-key="id"
        min-width="min-w-[980px]"
        :empty-text="$tv('Aún no hay anticipos registrados')"
        :empty-icon="HandCoins"
        :row-attrs="(row) => ({ 'data-testid': `payroll-advance-${row.id}` })"
      >
        <template #cell-employee="{ row }">
          <p class="font-bold text-primary">{{ row.employee_name }}</p>
          <p class="text-[10px] font-mono text-muted">{{ row.employee_code }}</p>
        </template>
        <template #cell-date="{ row }">
          <p class="font-mono text-xs text-primary">{{ row.advance_date }}</p>
          <p class="text-[10px] text-muted">{{ row.created_by || '—' }}</p>
        </template>
        <template #cell-amount="{ row }">
          <p class="font-mono text-xs font-bold text-primary">{{ money(row.amount, row.currency) }}</p>
          <p class="text-[10px] text-muted font-mono">
            {{ money(row.amount_ves, 'VES') }} · {{ money(row.amount_usd, 'USD') }}
          </p>
        </template>
        <template #cell-applied="{ row }">
          <p class="font-mono text-xs text-secondary">{{ money(row.deducted_amount, row.currency) }}</p>
        </template>
        <template #cell-outstanding="{ row }">
          <p class="font-mono text-xs font-bold" :class="row.outstanding_amount > 0 ? 'text-warning' : 'text-success'">
            {{ money(row.outstanding_amount, row.currency) }}
          </p>
        </template>
        <template #cell-method="{ row }">
          <p class="text-xs text-primary">{{ methodLabel(row.payment_method) }}</p>
          <p class="text-[10px]" :class="row.affects_cash ? 'text-warning font-bold' : 'text-muted'">
            {{ row.affects_cash ? $tv('Sale de caja') : $tv('Banco / manual') }}
            <span v-if="row.shift_id"> · #{{ row.shift_id }}</span>
          </p>
        </template>
        <template #cell-status="{ row }">
          <span class="px-2 py-0.5 rounded-sm text-[11px] font-bold border" :class="statusClass(row.status)">
            {{ statusLabel(row.status) }}
          </span>
          <div class="mt-1 flex flex-wrap gap-x-3 gap-y-1">
            <button
              v-if="canManage && row.status === 'OPEN' && Number(row.deducted_amount || 0) === 0"
              type="button"
              class="text-[10px] font-bold text-muted hover:underline"
              @click="openVoid(row)"
            >{{ $tv('Anular') }}</button>
          </div>
          <p v-if="row.reference" class="text-[10px] text-muted font-mono mt-1 truncate max-w-[150px]">{{ row.reference }}</p>
          <p v-if="row.status === 'VOID'" class="text-[10px] text-muted mt-1">{{ $tv('Motivo') }}: {{ row.void_reason }}</p>
        </template>
      </BaseTable>
    </div>

    <BaseModal
      :visible="createVisible"
      :title="$tv('Nuevo anticipo')"
      size="md"
      @close="createVisible = false"
    >
      <div class="space-y-4">
        <div class="grid gap-3 sm:grid-cols-2">
          <BaseSelect
            v-model="form.employee_id"
            :options="employeeOptions"
            :label="$tv('Empleado')"
            searchable
            data-testid="payroll-advance-employee"
          />
          <BaseInput
            v-model="form.advance_date"
            type="date"
            :label="$tv('Fecha de entrega')"
          />
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <BaseInput
            v-model="form.amount"
            type="number"
            :label="$tv('Monto entregado')"
            placeholder="0.00"
          />
          <BaseSelect
            v-model="form.currency"
            :options="currencyOptions"
            :label="$tv('Moneda')"
            @update:modelValue="onCurrencyChange"
          />
        </div>
        <BaseInput
          v-if="form.currency === 'USD'"
          v-model="form.bcv_rate"
          type="number"
          :label="$tv('Tasa BCV (opcional)')"
          :hint="$tv('Si se deja vacío, se intenta la tasa BCV vigente al registrar.')"
        />
        <BaseSelect
          v-model="form.payment_method"
          :options="paymentOptions"
          :label="$tv('Forma de entrega')"
        />
        <div
          v-if="isCash"
          class="rounded-lg border border-warning/30 bg-warning-soft px-3 py-2 text-[11px] text-warning"
        >
          {{ $tv('Esta entrega saldrá de tu caja abierta como CASH_OUT. Si no hay caja abierta, el registro se rechaza.') }}
        </div>
        <div class="grid gap-3 sm:grid-cols-2">
          <BaseInput v-model="form.reference" :label="$tv('Referencia (opcional)')" placeholder="ADV-001" />
          <BaseInput v-model="form.notes" :label="$tv('Nota (opcional)')" />
        </div>
      </div>
      <template #footer>
        <div class="flex items-center justify-end gap-3 w-full">
          <AppButton variant="secondary" size="md" @click="createVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            write-action
            :loading="saving"
            :disabled="!form.employee_id || Number(form.amount) <= 0"
            data-testid="payroll-advance-confirm"
            @click="submit"
          >{{ $tv('Registrar anticipo') }}</AppButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal :visible="voidVisible" :title="$tv('Anular anticipo')" size="sm" @close="voidVisible = false">
      <div v-if="voidRow" class="space-y-3">
        <p class="text-xs text-muted">
          {{ voidRow.employee_name }} · {{ money(voidRow.amount, voidRow.currency) }} · {{ voidRow.advance_date }}
        </p>
        <BaseInput v-model="voidReason" :label="$tv('Motivo de anulación')" />
        <p v-if="voidRow.affects_cash" class="text-[11px] text-warning">
          {{ $tv('Este anticipo salió de caja; la anulación exige una caja abierta y registra CASH_IN.') }}
        </p>
        <p v-else class="text-[11px] text-muted">
          {{ $tv('Solo se anulan anticipos sin deducciones aplicadas.') }}
        </p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="sm" @click="voidVisible = false">{{ $tv('Cancelar') }}</AppButton>
        <AppButton variant="danger" size="sm" :loading="voiding" @click="submitVoid">{{ $tv('Confirmar anulación') }}</AppButton>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { HandCoins, Plus } from "lucide-vue-next";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const props = defineProps({
  canManage: { type: Boolean, default: false },
});
const emit = defineEmits(["changed"]);

const $tv = localize;
const { t } = useI18n();
const { showToast } = useNotifications();

const advances = ref([]);
const profiles = ref([]);
const statusFilter = ref("OPEN");
const createVisible = ref(false);
const saving = ref(false);
const voidVisible = ref(false);
const voiding = ref(false);
const voidRow = ref(null);
const voidReason = ref("");

const emptyForm = () => ({
  employee_id: null,
  amount: "",
  currency: "VES",
  advance_date: new Date().toLocaleDateString('en-CA'),
  bcv_rate: "",
  payment_method: "TRANSFER",
  reference: "",
  notes: "",
});
const form = ref(emptyForm());

const statusOptions = computed(() => [
  { value: "OPEN", label: $tv("Abiertos / parciales") },
  { value: "", label: $tv("Todos") },
  { value: "APPLIED", label: $tv("Aplicados") },
  { value: "VOID", label: $tv("Anulados") },
]);
const currencyOptions = computed(() => [
  { value: "VES", label: "VES · Bolívares" },
  { value: "USD", label: "USD · Dólares" },
]);
const paymentOptions = computed(() =>
  form.value.currency === "USD"
    ? [
        { value: "TRANSFER", label: $tv("Transferencia / banco") },
        { value: "CASH_USD", label: $tv("Efectivo USD (caja)") },
      ]
    : [
        { value: "TRANSFER", label: $tv("Transferencia / banco") },
        { value: "CASH_BS", label: $tv("Efectivo Bs (caja)") },
      ],
);
const employeeOptions = computed(() =>
  profiles.value
    .filter((profile) => profile.employee_id)
    .map((profile) => ({
      value: profile.employee_id,
      label: `${profile.employee_code} · ${profile.employee_name || profile.full_name}`,
    })),
);

const columns = computed(() => [
  { key: "employee", label: $tv("Empleado"), width: "w-[200px]" },
  { key: "date", label: $tv("Fecha"), width: "w-[110px]" },
  { key: "amount", label: $tv("Entregado"), width: "w-[170px]" },
  { key: "applied", label: $tv("Descontado"), width: "w-[110px]" },
  { key: "outstanding", label: $tv("Pendiente"), width: "w-[110px]" },
  { key: "method", label: $tv("Entrega"), width: "w-[170px]" },
  { key: "status", label: $tv("Estado"), width: "w-[160px]" },
]);

const isCash = computed(() => form.value.payment_method === "CASH_USD" || form.value.payment_method === "CASH_BS");
const openRows = computed(() => advances.value.filter((row) => ["OPEN", "PARTIAL"].includes(row.status)));
const openCount = computed(() => openRows.value.length);
const openVes = computed(() => openRows.value.filter((row) => row.currency === "VES").reduce((sum, row) => sum + Number(row.outstanding_amount || 0), 0));
const openUsd = computed(() => openRows.value.filter((row) => row.currency === "USD").reduce((sum, row) => sum + Number(row.outstanding_amount || 0), 0));
const cashTotal = computed(() =>
  advances.value.filter((row) => row.affects_cash).reduce((sum, row) => sum + Number(row.amount_usd || 0), 0),
);

const money = (value, currency = "VES") => {
  const n = Number(value || 0);
  return `${currency === "USD" ? "$" : "Bs"} ${n.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};
const statusLabel = (status) => ({
  OPEN: $tv("Pendiente"),
  PARTIAL: $tv("Parcial"),
  APPLIED: $tv("Aplicado"),
  VOID: $tv("Anulado"),
})[status] || status;
const statusClass = (status) => ({
  OPEN: "bg-warning-soft text-warning border-warning/40",
  PARTIAL: "bg-accent-soft text-accent border-accent/30",
  APPLIED: "bg-success-soft text-success border-success/40",
  VOID: "bg-surface-raised text-muted border-line",
})[status] || "bg-surface-raised text-muted border-line";
const methodLabel = (method) => ({
  TRANSFER: $tv("Transferencia"),
  CASH_USD: $tv("Efectivo USD"),
  CASH_BS: $tv("Efectivo Bs"),
})[method] || method || "—";

const fetchAdvances = async () => {
  try {
    const query = statusFilter.value ? `?status=${encodeURIComponent(statusFilter.value)}` : "";
    const res = await apiFetch(`/api/payroll/advances${query}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    advances.value = Array.isArray(payload) ? payload : [];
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
  createVisible.value = true;
};

const onCurrencyChange = () => {
  form.value.payment_method = "TRANSFER";
};

const submit = async () => {
  saving.value = true;
  try {
    const payload = {
      employee_id: form.value.employee_id,
      amount: Number(form.value.amount || 0),
      currency: form.value.currency,
      advance_date: form.value.advance_date,
      payment_method: form.value.payment_method,
      reference: form.value.reference,
      notes: form.value.notes,
    };
    if (form.value.currency === "USD" && Number(form.value.bcv_rate) > 0) {
      payload.bcv_rate = Number(form.value.bcv_rate);
    }
    const res = await apiFetch("/api/payroll/advances", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast($tv("Anticipo registrado"), "success");
    createVisible.value = false;
    await fetchAdvances();
    emit("changed");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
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
    const res = await apiFetch(`/api/payroll/advances/${voidRow.value.id}/void`, {
      method: "POST",
      body: JSON.stringify({ reason: voidReason.value }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast($tv("Anticipo anulado"), "success");
    voidVisible.value = false;
    await fetchAdvances();
    emit("changed");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    voiding.value = false;
  }
};

onMounted(async () => {
  await Promise.all([fetchAdvances(), fetchProfiles()]);
});
</script>
