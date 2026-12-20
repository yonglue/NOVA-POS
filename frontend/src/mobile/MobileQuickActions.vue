<template>
  <!-- 首页右下角 + 快速登记 -->
  <button
    v-if="showFab"
    type="button"
    data-testid="mobile-quick-add"
    :aria-label="$tv('Registro rápido')"
    class="fixed right-4 bottom-[calc(84px+env(safe-area-inset-bottom))] z-[var(--mobile-z-quick-fab)] flex h-14 w-14 items-center justify-center rounded-full bg-accent text-white shadow-lg shadow-accent/30 transition-transform active:scale-90"
    :class="sheetMode === 'actions' ? 'rotate-45' : ''"
    :aria-expanded="sheetMode === 'actions'"
    @click="sheetMode === 'actions' ? closeActions() : openActions()"
  >
    <Plus :size="26" :stroke-width="2.4" />
  </button>

  <!-- 点击空白关闭 -->
  <div
    v-if="sheetMode === 'actions'"
    class="fixed inset-0 z-[var(--mobile-z-quick-scrim)] bg-scrim/25"
    aria-hidden="true"
    @click="closeActions"
  ></div>

  <!-- 从 + 上方弹出的快捷胶囊按钮 -->
  <Transition name="qa-pop">
    <div
      v-if="sheetMode === 'actions'"
      role="dialog"
      :aria-label="$tv('Registro rápido')"
      class="fixed right-4 bottom-[calc(152px+env(safe-area-inset-bottom))] z-[var(--mobile-z-quick-menu)] flex flex-col items-end gap-2"
      @keydown.esc.stop.prevent="closeActions"
    >
      <button
        v-if="canCollect"
        type="button"
        data-testid="quick-action-payment"
        class="flex h-11 items-center gap-2 rounded-full border border-line bg-surface px-4 shadow-lg shadow-black/10 transition-transform active:scale-95"
        @click="goFromActions('payment')"
      >
        <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-success/10 text-success">
          <HandCoins :size="16" />
        </span>
        <span class="whitespace-nowrap text-sm font-bold text-primary">{{ $tv("Registrar cobro") }}</span>
      </button>

      <button
        v-if="canExpense"
        type="button"
        data-testid="quick-action-expense"
        class="flex h-11 items-center gap-2 rounded-full border border-line bg-surface px-4 shadow-lg shadow-black/10 transition-transform active:scale-95"
        @click="goFromActions('expense')"
      >
        <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-warning/10 text-warning">
          <Receipt :size="16" />
        </span>
        <span class="whitespace-nowrap text-sm font-bold text-primary">{{ $tv("Registrar gasto") }}</span>
      </button>
    </div>
  </Transition>

  <!-- 登记费用：移动端全屏表单 -->
  <MobileDetailSheet
    :open="sheetMode === 'expense'"
    :title="$tv('Registrar gasto')"
    body-class="space-y-3 p-4"
    @close="closeExpense"
  >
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
          <img :src="expense.receipt_url" :alt="$tv('Comprobante')" class="max-h-48 w-full object-contain" />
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
          <MobileButton size="sm" variant="secondary" :disabled="receiptUploading" @click="pickReceipt">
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
        <MobileButton size="sm" variant="secondary" :disabled="receiptUploading" @click="pickReceipt">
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
      <MobileButton block :disabled="expenseSubmitting" @click="saveExpense">
        <Loader2 v-if="expenseSubmitting" :size="17" class="animate-spin" />
        <Receipt v-else :size="17" />
        {{ expenseSubmitting ? $tv("Guardando...") : $tv("Guardar") }}
      </MobileButton>
    </template>
  </MobileDetailSheet>

  <!-- 客户回款：先选客户 -->
  <MobileDetailSheet
    :open="sheetMode === 'payment'"
    :title="$tv('Registrar cobro')"
    body-class="space-y-3 p-4"
    @close="closeClientPicker"
  >
    <MobileSearchInput
      v-model="clientQuery"
      :placeholder="$tv('Buscar cliente con deuda...')"
      :clear-label="$tv('Limpiar')"
      @input="onClientSearchInput"
      @clear="clearClientSearch"
    />

    <div v-if="clientsLoading && clients.length === 0" class="space-y-2">
      <div v-for="i in 4" :key="i" class="h-16 animate-pulse rounded-xl border border-line bg-surface"></div>
    </div>

    <div v-else-if="clientsError && clients.length === 0" class="rounded-xl border border-line bg-surface px-4 py-8 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadClients()">{{ $tv("Reintentar") }}</MobileButton>
    </div>

    <MobileEmpty v-else-if="clients.length === 0" :text="$tv('No hay clientes con deuda.')" />

    <div
      v-else
      class="space-y-2 transition-opacity duration-150"
      :class="clientsRefreshing ? 'opacity-60' : 'opacity-100'"
    >
      <button
        v-for="client in clients"
        :key="client.id"
        type="button"
        class="flex w-full items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3 text-left transition-transform active:scale-[0.98]"
        @click="chooseClient(client)"
      >
        <span class="min-w-0 flex-1">
          <span class="block truncate text-sm font-bold text-primary">{{ clientDisplayName(client) }}</span>
          <span class="mt-0.5 block truncate text-[10px] text-muted">
            {{ client.client_code || "S/N" }}<template v-if="client.rif_or_cedula"> · {{ client.rif_or_cedula }}</template>
          </span>
        </span>
        <span class="shrink-0 text-right">
          <span class="block text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ $tv("Deuda") }}</span>
          <span class="mt-0.5 block font-mono text-sm font-black tabular-nums text-danger">{{ formatMoney(client.debt) }}</span>
        </span>
        <ChevronRight :size="16" class="shrink-0 text-muted" />
      </button>
    </div>
  </MobileDetailSheet>

  <!-- 复用现有回款面板 -->
  <MobilePaymentSheet
    :open="paymentOpen"
    :client="selectedClient"
    @close="closePayment"
    @saved="onPaymentSaved"
  />
</template>

<script setup>
import { computed, nextTick, onActivated, onDeactivated, onMounted, onUnmounted, ref, watch } from "vue";
import { ChevronRight, HandCoins, Loader2, Plus, Receipt, Upload } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { fetchMobileCached } from "./offline";
import { formatMoney, formatNumber, parseMoneyInput } from "../utils/money";
import { clientDisplayName } from "../utils/clientDisplay";
import {
  EXPENSE_CATEGORY_OPTIONS,
  EXPENSE_CUSTOM_CATEGORY,
  resolveExpenseCategory,
} from "../utils/expenseCategories";
import { isImageReceiptUrl, uploadExpenseReceipt } from "../utils/expenseReceipt";
import { localize, localizeTemplate, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { useAuth } from "../composables/useAuth";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobilePaymentSheet from "./MobilePaymentSheet.vue";
import { lockMobileScroll, useMobileBack, whenMobileBackSettled } from "./ui/overlay";

const emit = defineEmits(["saved"]);

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const { currentUserObj } = useAuth();
const { currentLang } = useI18n();

const sheetMode = ref(null); // actions | expense | payment
const paymentOpen = ref(false);
const paymentReturning = ref(false);
const selectedClient = ref(null);
const canWritePayment = ref(false);
const isActive = ref(true);

const isManager = computed(() => currentUserObj.value?.role === "manager");
const canExpense = computed(() => isManager.value || hasPermission("financial:manage"));
const canCollect = computed(() => canWritePayment.value && (isManager.value || hasPermission("clients:view")));
const showFab = computed(
  () => isActive.value && (!sheetMode.value || sheetMode.value === "actions") && !paymentOpen.value && !paymentReturning.value && (canExpense.value || canCollect.value),
);

let actionScrollRelease = null;
watch(
  () => sheetMode.value === "actions",
  (open) => {
    if (open) {
      if (!actionScrollRelease) actionScrollRelease = lockMobileScroll();
    } else if (actionScrollRelease) {
      actionScrollRelease();
      actionScrollRelease = null;
    }
  },
);

useMobileBack(() => sheetMode.value === "actions", () => {
  sheetMode.value = null;
  return true;
});

function openActions() {
  if (sheetMode.value || paymentOpen.value) return;
  sheetMode.value = "actions";
}

function closeActions() {
  sheetMode.value = null;
}

function goFromActions(mode) {
  if (sheetMode.value !== "actions") return;
  // 同一帧内把状态从快捷菜单切到目标弹层：旧菜单在 Transition 结束后退场，
  // 新弹层立刻盖在上面，不再先关闭菜单、等待返回栈结算而露出首页造成闪屏。
  // 历史标记由 useMobileBack 在后台自动对账（多余的标记会静默回退）。
  if (mode === "expense") openExpense();
  else openClientPicker();
}

// ==================== 登记费用 ====================
const bcvRate = ref(0);
const expenseSubmitting = ref(false);
const expenseError = ref("");
const expense = ref(blankExpense());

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

function pickReceipt() {
  if (receiptUploading.value) return;
  receiptInput.value?.click();
}

async function onReceiptSelected(event) {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (!file) return;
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
const paymentMethods = computed(() => {
  void currentLang.value;
  return [
    { value: "Cash_USD", label: localize("Efectivo USD") },
    { value: "Cash_BS", label: localize("Efectivo Bs") },
    { value: "Pago_Movil", label: localize("Pago Móvil") },
    { value: "Card_POS", label: localize("Punto de venta") },
    { value: "Bank_Transfer", label: localize("Transferencia") },
  ];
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
    if (expense.value.currency === "VES" && !parseMoneyInput(expense.value.exchange_rate) && bcvRate.value > 0) {
      expense.value.exchange_rate = formatRateInput(bcvRate.value);
    }
  } catch (error) {
    // 汇率只用于默认值，失败不影响手填。
  }
}

function openExpense() {
  expenseError.value = "";
  receiptError.value = "";
  receiptUploading.value = false;
  expenseSubmitting.value = false;
  expense.value = blankExpense();
  sheetMode.value = "expense";
  loadBcvRate();
}

function closeExpense() {
  if (expenseSubmitting.value) return;
  sheetMode.value = null;
}

async function saveExpense() {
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
    const res = await apiFetch("/api/expenses", {
      method: "POST",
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
    showToast(localize("Gasto registrado"), "success");
    sheetMode.value = null;
    emit("saved", "expense");
  } catch (error) {
    console.error(error);
    expenseError.value = localize("No se pudo guardar.");
  } finally {
    expenseSubmitting.value = false;
  }
}

// ==================== 客户回款（先选客户） ====================
const clients = ref([]);
const clientsLoading = ref(false);
const clientsRefreshing = ref(false);
const hasLoadedClients = ref(false);
const clientsError = ref(false);
const clientQuery = ref("");
let clientsLoadedQuery = "";
let clientSearchTimer = null;
let clientRequestId = 0;

function cancelClientSearchTimer() {
  if (clientSearchTimer) {
    clearTimeout(clientSearchTimer);
    clientSearchTimer = null;
  }
}

function openClientPicker() {
  // 上次按关键词筛过的列表与清空后的搜索框不一致：丢弃旧筛选结果并重新拉全量列表；
  // 若上次就是全量列表则继续保留并后台刷新，避免每次重开都闪骨架屏。
  if (hasLoadedClients.value && clientsLoadedQuery) {
    clients.value = [];
    hasLoadedClients.value = false;
  }
  cancelClientSearchTimer();
  clientQuery.value = "";
  clientsError.value = false;
  sheetMode.value = "payment";
  loadClients();
}

function closeClientPicker() {
  cancelClientSearchTimer();
  sheetMode.value = null;
}

function onClientSearchInput() {
  cancelClientSearchTimer();
  clientSearchTimer = setTimeout(() => {
    clientSearchTimer = null;
    loadClients();
  }, 350);
}

function clearClientSearch() {
  cancelClientSearchTimer();
  loadClients();
}

async function loadClients() {
  const requestId = ++clientRequestId;
  const initialLoad = !hasLoadedClients.value;
  clientsError.value = false;
  if (initialLoad) {
    clientsLoading.value = true;
    clientsRefreshing.value = false;
  } else {
    clientsRefreshing.value = true;
  }
  try {
    const query = clientQuery.value.trim();
    const q = encodeURIComponent(query);
    const res = await fetchMobileCached(
      `/api/clients/paginated?page=1&page_size=50&q=${q}&status=DEBT`,
    );
    if (!res.ok) throw new Error("clients_load_failed");
    const data = res.data || {};
    if (requestId !== clientRequestId) return;
    const items = Array.isArray(data.items) ? data.items : [];
    clients.value = items.filter((client) => Number(client.debt) > 0);
    clientsLoadedQuery = query;
    hasLoadedClients.value = true;
  } catch (error) {
    if (requestId !== clientRequestId) return;
    if (!hasLoadedClients.value) {
      clients.value = [];
      clientsError.value = true;
    } else {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  } finally {
    if (requestId === clientRequestId) {
      clientsLoading.value = false;
      clientsRefreshing.value = false;
    }
  }
}

function chooseClient(client) {
  if (!client?.id) return;
  // 客户选择页保留在收款面板下方，收款面板滑入/滑出时不再先露出首页造成闪屏；
  // 取消收款时也会自然回到原来的客户列表和搜索词。
  selectedClient.value = client;
  paymentOpen.value = true;
}

async function closePayment() {
  if (!paymentOpen.value) return;
  paymentReturning.value = true;
  paymentOpen.value = false;
  selectedClient.value = null;
  await nextTick();
  await whenMobileBackSettled();
  if (!isActive.value || sheetMode.value || paymentOpen.value) {
    paymentReturning.value = false;
    return;
  }
  // 取消或返回时回到客户选择页，保留刚才的搜索词与列表。
  sheetMode.value = "payment";
  paymentReturning.value = false;
  if (clients.value.length === 0 && !clientsLoading.value && !clientsError.value) loadClients();
}

function onPaymentSaved() {
  paymentOpen.value = false;
  paymentReturning.value = false;
  sheetMode.value = null;
  selectedClient.value = null;
  emit("saved", "payment");
}

// ==================== 权限 ====================
async function fetchPaymentAccess() {
  try {
    const res = await fetchMobileCached("/api/mobile/payments/access");
    if (!res.ok) {
      canWritePayment.value = false;
      return;
    }
    canWritePayment.value = Boolean(res.data?.can_write);
  } catch (error) {
    canWritePayment.value = false;
  }
}

onMounted(() => {
  fetchPaymentAccess();
});

onDeactivated(() => {
  isActive.value = false;
  cancelClientSearchTimer();
  sheetMode.value = null;
  paymentOpen.value = false;
  paymentReturning.value = false;
  selectedClient.value = null;
});

onActivated(() => {
  isActive.value = true;
});

onUnmounted(() => {
  cancelClientSearchTimer();
  if (actionScrollRelease) {
    actionScrollRelease();
    actionScrollRelease = null;
  }
});
</script>

<style scoped>
.qa-sheet-enter-active { transition: all 0.28s cubic-bezier(0.16, 1, 0.3, 1); }
.qa-sheet-leave-active { transition: all 0.22s cubic-bezier(0.4, 0, 1, 1); }
.qa-sheet-enter-from,
.qa-sheet-leave-to { opacity: 0; transform: translateY(100%); }
.qa-pop-enter-active { transition: all 0.22s cubic-bezier(0.16, 1, 0.3, 1); }
.qa-pop-leave-active { transition: all 0.16s ease-in; }
.qa-pop-enter-from,
.qa-pop-leave-to { opacity: 0; transform: translateY(10px) scale(0.92); }
</style>
