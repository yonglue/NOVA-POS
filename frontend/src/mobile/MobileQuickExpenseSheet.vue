<template>
  <!-- 登记费用：移动端全屏表单 -->
  <MobileDetailSheet
    :open="open"
    :title="$tv(editingTitleKey)"
    body-class="space-y-3 p-4"
    :before-close="guardCloseExpense"
    @close="closeExpense"
  >
    <p
      v-if="!isMobileOnline"
      data-testid="quick-expense-offline"
      class="flex items-start gap-1.5 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold text-warning-dark"
    >
      <WifiOff :size="14" class="mt-0.5 shrink-0" />
      {{ $tv(offlineMessageKey) }}
    </p>
    <div class="rounded-xl border border-line bg-surface p-3">
      <label for="quick-expense-desc" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Descripción") }} *</label>
      <input
        id="quick-expense-desc"
        v-model="expense.description"
        type="text"
        maxlength="255"
        :placeholder="$tv('Ej.: Alquiler del local')"
        class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent"
      />
    </div>

    <div class="rounded-xl border border-line bg-surface p-3">
      <label for="quick-expense-amount" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Monto") }} *</label>
      <div class="mt-1.5 flex items-center gap-2">
        <input
          id="quick-expense-amount"
          v-model="expense.amount"
          type="text"
          inputmode="decimal"
          autocomplete="off"
          enterkeyhint="done"
          placeholder="0,00"
          class="min-w-0 flex-1 bg-transparent font-mono text-2xl font-black tabular-nums text-primary outline-none"
          @focus="$event.target.select()"
        />
        <MobileSegment
          class="w-28 shrink-0"
          :model-value="expense.currency"
          :options="currencyOptions"
          @update:model-value="setExpenseCurrency"
        />
      </div>
      <div v-if="expense.currency === 'VES'" class="mt-3 border-t border-line pt-3">
        <label for="quick-expense-rate" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Tasa de Cambio (Bs/$)") }} *</label>
        <input
          id="quick-expense-rate"
          v-model="expense.exchange_rate"
          type="text"
          inputmode="decimal"
          autocomplete="off"
          enterkeyhint="done"
          placeholder="0,00"
          class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-base font-bold tabular-nums text-primary outline-none focus:border-accent"
        />
        <div class="mt-1.5 flex items-center justify-between gap-2 text-[10px] text-muted">
          <span v-if="bcvRate > 0">{{ $tv("BCV del día") }}: <span class="font-mono font-bold text-secondary">{{ formatNumber(bcvRate) }}</span></span>
          <button v-if="bcvRate > 0" type="button" class="shrink-0 font-semibold text-accent underline" @click="expense.exchange_rate = formatRateInput(bcvRate)">
            {{ $tv("Usar BCV") }}
          </button>
        </div>
        <p class="mt-1.5 font-mono text-[11px] font-semibold tabular-nums text-accent">≈ {{ formatMoney(expensePreviewUsd) }}</p>
      </div>
    </div>

    <div class="grid grid-cols-2 gap-3">
      <div class="rounded-xl border border-line bg-surface p-3">
        <label for="quick-expense-category" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Categoría") }}</label>
        <select id="quick-expense-category" v-model="expense.category" class="mt-1.5 h-10 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none">
          <option v-for="cat in categories" :key="cat.value" :value="cat.value">{{ cat.label }}</option>
        </select>
      </div>
      <div class="rounded-xl border border-line bg-surface p-3">
        <label for="quick-expense-date" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Fecha") }}</label>
        <input id="quick-expense-date" v-model="expense.expense_date" type="date" class="mt-1.5 h-10 w-full rounded-xl border border-line bg-surface px-2 font-mono text-sm font-semibold text-primary outline-none" />
      </div>
    </div>

    <div v-if="expense.category === EXPENSE_CUSTOM_CATEGORY" class="rounded-xl border border-line bg-surface p-3">
      <label for="quick-expense-category-custom" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Categoría personalizada") }}</label>
      <input
        id="quick-expense-category-custom"
        v-model="expense.custom_category"
        type="text"
        maxlength="50"
        autocomplete="off"
        :placeholder="$tv('Escribe la categoría')"
        class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
      />
    </div>

    <div class="rounded-xl border border-line bg-surface p-3">
      <label for="quick-expense-method" class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Método de Pago") }}</label>
      <select id="quick-expense-method" v-model="expense.payment_method" class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none">
        <option v-for="method in paymentMethods" :key="method.value" :value="method.value">{{ method.label }}</option>
      </select>
    </div>

    <label class="flex cursor-pointer items-start gap-3 rounded-xl border border-line bg-surface p-3">
      <input v-model="expense.pay_from_shift" type="checkbox" class="mt-0.5 h-4 w-4 shrink-0 accent-accent" />
      <span class="min-w-0">
        <span class="block text-xs font-bold text-primary">{{ $tv("Pagado desde la caja del turno") }}</span>
        <span class="mt-0.5 block text-[10px] leading-relaxed text-muted">{{ $tv("Márcalo solo si el dinero salió del cajón del cajero. Si lo pagó el dueño o por banco, déjalo desmarcado y quedará como cuenta de la empresa.") }}</span>
      </span>
    </label>

    <div class="rounded-xl border border-line bg-surface p-3">
      <label class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Comprobante (opcional)") }}</label>
      <input
        ref="receiptInput"
        id="quick-expense-receipt-file"
        type="file"
        accept="image/*"
        class="hidden"
        @change="onReceiptSelected"
      />
      <template v-if="expense.receipt_url">
        <a
          v-if="isImageReceiptUrl(expense.receipt_url)"
          :href="expense.receipt_url"
          target="_blank"
          rel="noopener"
          class="mt-2 block overflow-hidden rounded-xl border border-line bg-white receipt-paper"
          :title="$tv('Ver comprobante')"
        >
          <img :src="expense.receipt_url" :alt="$tv('Comprobante')" decoding="async" loading="lazy" class="max-h-48 w-full object-contain" />
        </a>
        <a
          v-else
          :href="expense.receipt_url"
          target="_blank"
          rel="noopener"
          class="mt-2 block truncate text-xs font-semibold text-accent underline"
        >
          {{ expense.receipt_url }}
        </a>
        <div class="mt-2 flex flex-wrap gap-2">
          <MobileButton size="sm" variant="secondary" :disabled="receiptUploading || !isMobileOnline" @click="pickReceipt">
            <Loader2 v-if="receiptUploading" :size="15" class="animate-spin" />
            <Upload v-else :size="15" />
            {{ receiptUploading ? $tv("Subiendo...") : $tv("Cambiar imagen") }}
          </MobileButton>
          <MobileButton size="sm" variant="ghost" :disabled="receiptUploading" @click="removeReceipt">
            {{ $tv("Quitar") }}
          </MobileButton>
        </div>
      </template>
      <div v-else class="mt-2">
        <MobileButton size="sm" variant="secondary" :disabled="receiptUploading || !isMobileOnline" @click="pickReceipt">
          <Loader2 v-if="receiptUploading" :size="15" class="animate-spin" />
          <Upload v-else :size="15" />
          {{ receiptUploading ? $tv("Subiendo...") : $tv("Subir imagen") }}
        </MobileButton>
      </div>
      <p class="mt-1.5 text-[10px] leading-relaxed text-muted">
        {{ $tv("JPG, PNG o WebP, máximo 5MB. La imagen se comprime automáticamente.") }}
      </p>
      <p v-if="receiptError" class="mt-1 text-[11px] font-semibold text-danger">{{ receiptError }}</p>
    </div>

    <p v-if="expenseError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-bold text-danger">{{ expenseError }}</p>

    <template #footer>
      <MobileButton block :disabled="expenseSubmitting || receiptUploading || !isMobileOnline" @click="saveExpense">
        <Loader2 v-if="expenseSubmitting" :size="17" class="animate-spin" />
        <Receipt v-else :size="17" />
        {{ expenseSubmitting ? $tv("Guardando...") : $tv("Guardar") }}
      </MobileButton>
    </template>
  </MobileDetailSheet>

  <MobileConfirmDialog
    :visible="showDiscardExpenseConfirm"
    :title="$tv('Cambios sin guardar')"
    :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
    :cancel-text="$tv('Cancelar')"
    :confirm-text="$tv('Descartar')"
    danger
    @cancel="showDiscardExpenseConfirm = false"
    @confirm="confirmDiscardExpense"
  />
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Loader2, Receipt, Upload, WifiOff } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { formatMoney, formatNumber, parseMoneyInput } from "../utils/money";
import {
  EXPENSE_CATEGORY_OPTIONS,
  EXPENSE_CUSTOM_CATEGORY,
  isKnownExpenseCategory,
  resolveExpenseCategory,
} from "../utils/expenseCategories";
import { isImageReceiptUrl, uploadExpenseReceipt } from "../utils/expenseReceipt";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localize, localizeTemplate, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import MobileButton from "./ui/MobileButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  initialExpense: { type: Object, default: null },
});

const emit = defineEmits(["close", "saved"]);

const { showToast } = useNotifications();
const { currentLang } = useI18n();

const bcvRate = ref(0);
const expenseSubmitting = ref(false);
const expenseError = ref("");
const expense = ref(blankExpense());
const initialSnapshot = ref("");
const showDiscardExpenseConfirm = ref(false);
const EXPENSE_OFFLINE_MESSAGE = "Sin conexión: registrar gastos y subir comprobantes requieren conexión.";
const EXPENSE_EDIT_OFFLINE_MESSAGE = "Sin conexión: editar gastos requiere conexión.";
const isEditing = computed(() => Boolean(props.initialExpense?.id));
const editingTitleKey = computed(() => (isEditing.value ? "Editar Gasto" : "Registrar gasto"));
const offlineMessageKey = computed(() =>
  isEditing.value ? EXPENSE_EDIT_OFFLINE_MESSAGE : EXPENSE_OFFLINE_MESSAGE,
);

const currencyOptions = [
  { key: "USD", label: "USD", tone: "primary" },
  { key: "VES", label: "Bs", tone: "primary" },
];
const receiptInput = ref(null);
const receiptUploading = ref(false);
const receiptError = ref("");

const categories = computed(() => {
  void currentLang.value;
  return EXPENSE_CATEGORY_OPTIONS.map((opt) => ({
    value: opt.value,
    label: opt.value === EXPENSE_CUSTOM_CATEGORY ? localize("Otros…") : localize(opt.labelKey),
  }));
});

const paymentMethods = computed(() => {
  void currentLang.value;
  const base = [
    { value: "Cash_USD", label: localize("Efectivo USD") },
    { value: "Cash_BS", label: localize("Efectivo Bs") },
    { value: "Pago_Movil", label: localize("Pago Móvil") },
    { value: "Card_POS", label: localize("Punto de venta") },
    { value: "Bank_Transfer", label: localize("Transferencia") },
    { value: "Zelle", label: "Zelle" },
    { value: "USDT", label: "USDT" },
  ];
  const current = String(expense.value?.payment_method || "").trim();
  if (current && !base.some((item) => item.value === current)) {
    base.push({ value: current, label: paymentMethodLabel(current) || current });
  }
  return base;
});

function todayVe() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
}
function formatRateInput(rate) {
  return String(rate ?? "").replace(".", ",");
}

function blankExpense() {
  return {
    description: "",
    category: "Alquiler",
    custom_category: "",
    amount: "",
    currency: "USD",
    exchange_rate: formatRateInput(bcvRate.value),
    payment_method: "Cash_USD",
    expense_date: todayVe(),
    pay_from_shift: false,
    receipt_url: "",
  };
}

function expenseSnapshot() {
  const current = expense.value;
  return JSON.stringify({
    description: String(current.description || ""),
    category: current.category,
    custom_category: String(current.custom_category || ""),
    amount: String(current.amount || ""),
    currency: current.currency,
    exchange_rate: String(current.exchange_rate || ""),
    payment_method: current.payment_method,
    expense_date: current.expense_date,
    pay_from_shift: Boolean(current.pay_from_shift),
    receipt_url: String(current.receipt_url || ""),
  });
}

const isExpenseDirty = computed(
  () => Boolean(initialSnapshot.value) && expenseSnapshot() !== initialSnapshot.value,
);

const expensePreviewUsd = computed(() => {
  const amount = parseMoneyInput(expense.value.amount);
  if (expense.value.currency === "USD") return amount;
  const rate = parseMoneyInput(expense.value.exchange_rate);
  return rate > 0 ? amount / rate : 0;
});

function setExpenseCurrency(currency) {
  expense.value.currency = currency;
  if (currency === "VES" && !parseMoneyInput(expense.value.exchange_rate) && bcvRate.value > 0) {
    expense.value.exchange_rate = formatRateInput(bcvRate.value);
  }
}

async function loadBcvRate() {
  try {
    const res = await fetchMobileCached("/api/settings/bcv-rate", { timeoutMs: 6000 });
    if (!res.ok) return;
    const data = res.data || {};
    bcvRate.value = Number(data.rate || 0);
    if (
      !isEditing.value &&
      expense.value.currency === "VES" &&
      !parseMoneyInput(expense.value.exchange_rate) &&
      bcvRate.value > 0
    ) {
      expense.value.exchange_rate = formatRateInput(bcvRate.value);
    }
  } catch (error) {
    // 汇率只用于默认值，失败不影响手填。
  }
}

function expenseFromRecord(record) {
  const rawCategory = String(record.category || "").trim();
  const known = isKnownExpenseCategory(rawCategory);
  return {
    description: String(record.description || ""),
    category: known ? rawCategory : rawCategory ? EXPENSE_CUSTOM_CATEGORY : "Alquiler",
    custom_category: known ? "" : rawCategory,
    amount: String(record.amount ?? "").replace(".", ","),
    currency: record.currency === "VES" ? "VES" : "USD",
    exchange_rate: formatRateInput(record.exchange_rate ?? ""),
    payment_method: record.payment_method || "Cash_USD",
    expense_date: record.expense_date || todayVe(),
    pay_from_shift: Boolean(record.shift_id),
    receipt_url: record.receipt_url || "",
  };
}

function resetForm() {
  expenseError.value = "";
  receiptError.value = "";
  receiptUploading.value = false;
  expenseSubmitting.value = false;
  showDiscardExpenseConfirm.value = false;
  expense.value = props.initialExpense?.id ? expenseFromRecord(props.initialExpense) : blankExpense();
  initialSnapshot.value = expenseSnapshot();
  loadBcvRate();
}

watch(
  () => [props.open, props.initialExpense?.id],
  ([open]) => {
    if (open) resetForm();
  },
  { immediate: true },
);

function pickReceipt() {
  if (receiptUploading.value) return;
  if (!isMobileOnline.value) {
    const message = localize(offlineMessageKey.value);
    receiptError.value = message;
    showToast(message, "error");
    return;
  }
  receiptInput.value?.click();
}

async function onReceiptSelected(event) {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (!file) return;
  if (!isMobileOnline.value) {
    const message = localize(offlineMessageKey.value);
    receiptError.value = message;
    showToast(message, "error");
    return;
  }
  receiptError.value = "";
  receiptUploading.value = true;
  try {
    expense.value.receipt_url = await uploadExpenseReceipt(file);
    showToast(localize("Comprobante subido"), "success");
  } catch (error) {
    const code = String(error?.message || "");
    if (code === "IMAGE_TOO_LARGE") receiptError.value = localize("La imagen supera 5MB");
    else if (code === "IMAGE_UNSUPPORTED") receiptError.value = localize("Formato no admitido. Use JPG, PNG o WebP");
    else receiptError.value = code || localize("No se pudo subir el comprobante");
    showToast(receiptError.value, "error");
  } finally {
    receiptUploading.value = false;
  }
}

function removeReceipt() {
  expense.value.receipt_url = "";
  receiptError.value = "";
}

function guardCloseExpense() {
  if (expenseSubmitting.value) return false;
  if (receiptUploading.value) {
    showToast(localize("Espera a que termine la subida del comprobante."), "error");
    return false;
  }
  if (isExpenseDirty.value) {
    showDiscardExpenseConfirm.value = true;
    return false;
  }
  return true;
}

function closeExpense() {
  if (expenseSubmitting.value) return;
  emit("close");
}

function confirmDiscardExpense() {
  showDiscardExpenseConfirm.value = false;
  expense.value = props.initialExpense?.id ? expenseFromRecord(props.initialExpense) : blankExpense();
  emit("close");
}

async function saveExpense() {
  if (!isMobileOnline.value) {
    const message = localize(offlineMessageKey.value);
    expenseError.value = message;
    showToast(message, "error");
    return;
  }
  if (receiptUploading.value) {
    showToast(localize("Espera a que termine la subida del comprobante."), "error");
    return;
  }
  const amount = parseMoneyInput(expense.value.amount);
  const rate = parseMoneyInput(expense.value.exchange_rate);
  expenseError.value = "";
  if (!expense.value.description.trim()) {
    expenseError.value = localizeTemplate("{field} es obligatorio", { field: localize("Descripción") });
    return;
  }
  if (!(amount > 0)) {
    expenseError.value = localize("Indique un monto mayor a cero.");
    return;
  }
  if (expense.value.currency === "VES" && !(rate > 0)) {
    expenseError.value = localize("Indique la tasa de cambio");
    return;
  }
  const category = resolveExpenseCategory(expense.value.category, expense.value.custom_category);
  if (!category) {
    expenseError.value = localize("Escriba la categoría");
    return;
  }

  expenseSubmitting.value = true;
  try {
    const url = isEditing.value ? `/api/expenses/${props.initialExpense.id}` : "/api/expenses";
    const res = await apiFetch(url, {
      method: isEditing.value ? "PUT" : "POST",
      body: JSON.stringify({
        description: expense.value.description.trim(),
        category,
        amount,
        currency: expense.value.currency,
        exchange_rate: expense.value.currency === "USD" ? 1 : rate,
        payment_method: expense.value.payment_method,
        expense_date: expense.value.expense_date || todayVe(),
        pay_from_shift: Boolean(expense.value.pay_from_shift),
        receipt_url: expense.value.receipt_url.trim(),
      }),
    });
    if (!res.ok) {
      expenseError.value = await readApiError(res);
      return;
    }
    const savedRecord = await res.json().catch(() => null);
    showToast(localize(isEditing.value ? "Gasto actualizado" : "Gasto registrado"), "success");
    emit("saved", savedRecord);
  } catch (error) {
    expenseError.value = localize("No se pudo guardar.");
  } finally {
    expenseSubmitting.value = false;
  }
}

function dismissConfirm() {
  showDiscardExpenseConfirm.value = false;
}

defineExpose({ dismissConfirm });
</script>
