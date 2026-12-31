<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Gastos')"
    body-class="pb-4"
    @close="emit('close')"
  >
    <template #actions>
      <MobileIconButton
        tone="outline"
        v-if="canExport"
        :aria-label="$tv('Exportar')"
        :title="$tv('Exportar')"
        :disabled="loading || refreshing"
        data-testid="btn-mobile-expenses-export"
        @click="exportSheetOpen = true"
      >
        <Download :size="18" />
      </MobileIconButton>
    </template>

    <div class="space-y-2.5 px-4 pt-4">
      <p
        v-if="!isMobileOnline"
        data-testid="expense-offline-note"
        class="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        {{ $tv("Sin conexión: los gastos son de solo lectura.") }}
      </p>
      <MobilePeriodPicker
        :preset="periodPreset"
        :start-date="startDate"
        :end-date="endDate"
        :show-range-label="false"
        @change="onPeriodChange"
      />

      <div class="grid grid-cols-2 gap-2">
        <MobileStatCard
          :label="$tv('Total gastos')"
          :value="formatMoney(summary.totalUsd)"
          data-testid="expense-summary-total"
        />
        <MobileStatCard
          :label="$tv('Efectivo USD')"
          :value="formatMoney(summary.cashUsd)"
          tone="success"
          data-testid="expense-summary-cash-usd"
        />
        <MobileStatCard
          :label="$tv('Efectivo Bs')"
          :value="formatBsAmount(summary.cashBs)"
          :hint="`≈ ${formatMoney(summary.cashBsUsd)}`"
          data-testid="expense-summary-cash-bs"
        />
        <MobileStatCard
          :label="$tv('Electrónico')"
          :value="formatMoney(summary.electronicUsd)"
          tone="info"
          data-testid="expense-summary-electronic"
        />
      </div>

      <MobileSearchInput
        v-model="searchQuery"
        :placeholder="$tv('Buscar gasto...')"
        :clear-label="$tv('Limpiar')"
      />

      <div class="flex min-w-0 gap-1.5 overflow-x-auto pb-0.5">
        <label class="shrink-0">
          <span class="sr-only">{{ $tv('Categoría') }}</span>
          <select
            v-model="filterCategory"
            data-testid="expense-filter-category"
            class="h-10 max-w-[16rem] rounded-xl border border-line bg-surface px-2 text-[11px] font-semibold text-secondary outline-none focus:border-accent"
          >
            <option value="">{{ $tv('Todas las categorías') }}</option>
            <option v-for="category in categoryOptions" :key="category" :value="category">
              {{ categoryLabel(category) }}
            </option>
          </select>
        </label>
        <label class="shrink-0">
          <span class="sr-only">{{ $tv('Método de Pago') }}</span>
          <select
            v-model="filterMethod"
            data-testid="expense-filter-method"
            class="h-10 max-w-[16rem] rounded-xl border border-line bg-surface px-2 text-[11px] font-semibold text-secondary outline-none focus:border-accent"
          >
            <option value="">{{ $tv('Todos los métodos') }}</option>
            <option value="cash_usd">{{ $tv('Efectivo USD') }}</option>
            <option value="cash_bs">{{ $tv('Efectivo Bs') }}</option>
            <option value="electronic">{{ $tv('Electrónico') }}</option>
          </select>
        </label>
      </div>
    </div>

    <div v-if="staleError" class="mx-4 mt-3 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-[11px] font-semibold text-danger">
      {{ staleError }}
    </div>

    <div v-if="loadError && expenses.length === 0" class="mx-4 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ loadError }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadExpenses">
        {{ $tv('Reintentar') }}
      </MobileButton>
    </div>

    <div v-else-if="loading && expenses.length === 0" class="space-y-2 px-4 pt-3">
      <div v-for="i in 4" :key="i" class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
    </div>

    <div v-else class="px-4 pt-3">
      <MobileEmpty v-if="filteredExpenses.length === 0" :text="$tv('No hay gastos registrados en este período')" />
      <div v-else class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <button
          v-for="item in filteredExpenses"
          :key="item.id"
          type="button"
          class="block w-full border-b border-line/60 px-3 py-2.5 text-left transition-colors last:border-0 active:bg-surface-muted"
          data-testid="expense-card"
          @click="openDetail(item)"
        >
          <div class="flex items-start justify-between gap-2.5">
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold leading-tight text-primary">
                {{ item.description || categoryLabel(item.category) || "—" }}
              </p>
              <div class="mt-1 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-1">
                <MobileBadge tone="neutral">{{ categoryLabel(item.category) }}</MobileBadge>
                <span class="min-w-0 truncate text-[10px] text-muted">
                  {{ formatDate(item.expense_date) }} · {{ paymentMethodLabel(item.payment_method) || '—' }} ·
                  {{ item.shift_id ? $tv('Caja del turno') : $tv('Cuenta de la empresa') }}
                </span>
              </div>
            </div>
            <div class="flex shrink-0 items-center gap-1">
              <div class="text-right">
                <p class="font-mono text-[13px] font-black leading-tight tabular-nums text-primary">
                  {{ formatMoney(toUsd(item)) }}
                </p>
                <p v-if="!isUsd(item.currency)" class="mt-0.5 font-mono text-[10px] text-muted">
                  {{ formatBsAmount(item.amount) }}
                </p>
              </div>
              <ChevronRight :size="14" class="shrink-0 text-muted/60" />
            </div>
          </div>
        </button>
      </div>
    </div>

    <template v-if="canWrite" #footer>
      <MobileButton
        block
        data-testid="btn-mobile-expense-new"
        :disabled="!isMobileOnline"
        @click="openCreate"
      >
        <Plus :size="17" />
        {{ $tv('Registrar gasto') }}
      </MobileButton>
    </template>

    <MobileDetailSheet
      :open="Boolean(selectedExpense)"
      :title="$tv(detailMode === 'void' ? 'Anular gasto' : 'Detalle de Gasto')"
      body-class="space-y-3 p-4"
      @close="closeDetail"
    >
      <template v-if="selectedExpense && detailMode === 'read'">
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-sm font-black text-primary">{{ selectedExpense.description || "—" }}</p>
          <p class="mt-1 text-[11px] font-semibold text-muted">
            {{ formatDate(selectedExpense.expense_date) }} · {{ categoryLabel(selectedExpense.category) }}
          </p>
          <div class="mt-2 flex items-baseline justify-between gap-2 border-t border-line/60 pt-2">
            <span class="text-[11px] font-semibold text-muted">{{ $tv('Monto') }}</span>
            <div class="text-right">
              <p class="font-mono text-base font-black tabular-nums text-primary">
                {{ formatMoney(toUsd(selectedExpense)) }}
              </p>
              <p v-if="!isUsd(selectedExpense.currency)" class="mt-0.5 font-mono text-[11px] text-muted">
                {{ formatBsAmount(selectedExpense.amount) }}
              </p>
            </div>
          </div>
        </div>

        <div class="overflow-hidden rounded-xl border border-line bg-surface">
          <div
            v-for="row in detailRows"
            :key="row.label"
            class="flex items-start justify-between gap-3 border-b border-line/60 px-3 py-2.5 last:border-0"
          >
            <span class="w-[42%] shrink-0 text-[11px] font-semibold text-muted">{{ row.label }}</span>
            <span class="min-w-0 flex-1 break-words text-right text-xs font-semibold text-primary">{{ row.value }}</span>
          </div>
        </div>

        <a
          v-if="selectedExpense.receipt_url"
          :href="selectedExpense.receipt_url"
          target="_blank"
          rel="noopener"
          class="block rounded-xl border border-line bg-surface p-3 text-xs font-bold text-accent underline"
        >
          {{ $tv('Ver comprobante') }}
        </a>

        <p v-if="voidError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">
          {{ voidError }}
        </p>
      </template>

      <template v-else-if="selectedExpense">
        <p class="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-xs leading-relaxed text-warning-dark">
          {{ $tv("El gasto no se borra: queda registrado como anulado y deja de contar en caja, utilidad y reportes.") }}
        </p>
        <label class="block rounded-xl border border-line bg-surface p-3">
          <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv('Motivo de anulación') }} *</span>
          <input
            v-model="voidReason"
            data-testid="expense-void-reason"
            type="text"
            maxlength="255"
            :placeholder="$tv('Ej.: cargado dos veces')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
          />
        </label>
        <p v-if="voidError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">
          {{ voidError }}
        </p>
      </template>

      <template v-if="canWrite" #footer>
        <div v-if="detailMode === 'read'" class="flex gap-2">
          <MobileButton
            variant="secondary"
            block
            :disabled="!isMobileOnline"
            data-testid="btn-mobile-expense-edit"
            @click="openEdit"
          >
            {{ $tv('Editar') }}
          </MobileButton>
          <MobileButton
            variant="danger"
            block
            :disabled="!isMobileOnline"
            data-testid="btn-mobile-expense-void"
            @click="startVoid"
          >
            {{ $tv('Anular') }}
          </MobileButton>
        </div>
        <div v-else class="flex gap-2">
          <MobileButton variant="secondary" block :disabled="voiding" @click="detailMode = 'read'">
            {{ $tv('Cancelar') }}
          </MobileButton>
          <MobileButton
            variant="danger"
            block
            data-testid="expense-void-confirm"
            :disabled="voidReason.trim().length < 3 || voiding || !isMobileOnline"
            @click="executeVoid"
          >
            <Loader2 v-if="voiding" :size="16" class="animate-spin" />
            {{ voiding ? $tv('Anulando...') : $tv('Anular') }}
          </MobileButton>
        </div>
      </template>
    </MobileDetailSheet>

    <MobileQuickExpenseSheet
      v-if="formOpen"
      :open="formOpen"
      :initial-expense="editingExpense"
      @close="closeForm"
      @saved="handleFormSaved"
    />

    <MobileExportSheet
      v-if="exportSheetOpen"
      :open="exportSheetOpen"
      :title="$tv('Exportar')"
      :default-lang="currentLang"
      :allowed-formats="['xlsx', 'csv']"
      @cancel="exportSheetOpen = false"
      @confirm="handleExportConfirm"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { ChevronRight, Download, Loader2, Plus } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatBsAmount, formatMoney } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { EXPENSE_CATEGORY_VALUES } from "../utils/expenseCategories";
import { localize, localizeReactive, useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { veAddDays, veDateKey, veMonthStart } from "../utils/veDate";
import { formatMobileDateOnly } from "./dateFormat";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileExportSheet from "./ui/MobileExportSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobilePeriodPicker from "./ui/MobilePeriodPicker.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileStatCard from "./ui/MobileStatCard.vue";
import MobileQuickExpenseSheet from "./MobileQuickExpenseSheet.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "saved"]);

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const { currentUserObj } = useAuth();
const { showToast } = useNotifications();
const { exportReportes } = useExports();

const labels = localizeReactive({
  loadFailed: "No se pudieron cargar los gastos.",
  stale: "No se pudo actualizar. Mostrando datos anteriores.",
  voidedShift: "Gasto anulado; la caja del turno se actualizó",
  voided: "Gasto anulado",
});

const expenses = ref([]);
const loading = ref(false);
const refreshing = ref(false);
const loadError = ref("");
const staleError = ref("");
const hasLoaded = ref(false);
const periodPreset = ref("month");
const initialRange = presetRange(periodPreset.value);
const startDate = ref(initialRange.start);
const endDate = ref(initialRange.end);
const searchQuery = ref("");
const filterCategory = ref("");
const filterMethod = ref("");
const selectedExpense = ref(null);
const detailMode = ref("read");
const voidReason = ref("");
const voiding = ref(false);
const voidError = ref("");
const formOpen = ref(false);
const editingExpense = ref(null);
const exportSheetOpen = ref(false);

const canExport = computed(() => hasPermission("financial:view"));
const canWrite = computed(
  () => currentUserObj.value?.role === "manager" || hasPermission("financial:manage"),
);

function presetRange(key) {
  const today = veDateKey();
  if (key === "today") return { start: today, end: today };
  if (key === "7d") return { start: veAddDays(today, -6), end: today };
  if (key === "month") return { start: veMonthStart(today), end: today };
  if (key === "all") return { start: "", end: "" };
  return { start: today, end: today };
}

function onPeriodChange({ preset, start, end }) {
  periodPreset.value = preset;
  startDate.value = start;
  endDate.value = end;
  loadExpenses();
}

const isUsd = (currency) => String(currency || "USD").trim().toUpperCase() === "USD";
const toUsd = (item) => {
  if (!item) return 0;
  const amount = Number(item.amount) || 0;
  if (isUsd(item.currency)) return amount;
  const rate = Number(item.exchange_rate) || 1;
  return amount / rate;
};

const methodGroup = (pm) => {
  const value = String(pm || "").toUpperCase().replace(/[\s-]+/g, "_");
  if (value.includes("CASH_USD") || value.includes("EFECTIVO_USD")) return "cash_usd";
  if (value.includes("CASH_BS") || value.includes("EFECTIVO_BS")) return "cash_bs";
  if (
    value.includes("PAGO_MOVIL") ||
    value.includes("PAGO_MOVI") ||
    value.includes("CARD_POS") ||
    value.includes("PUNTO_DE_VENTA") ||
    value.includes("BANK_TRANSFER") ||
    value.includes("TRANSFERENCIA") ||
    value.includes("ZELLE")
  ) {
    return "electronic";
  }
  return "other";
};

const categoryOptions = computed(() => {
  const seen = new Set();
  for (const item of expenses.value || []) {
    if (item.category) seen.add(item.category);
  }
  return [...seen].sort((a, b) => a.localeCompare(b, "es"));
});

const categoryLabel = (value) => {
  const raw = String(value || "").trim();
  if (!raw) return "—";
  if (EXPENSE_CATEGORY_VALUES.includes(raw)) return localize(raw);
  return raw;
};

const filteredExpenses = computed(() => {
  let result = expenses.value || [];
  const q = searchQuery.value.trim().toLowerCase();
  if (q) {
    result = result.filter(
      (item) =>
        String(item.description || "").toLowerCase().includes(q) ||
        String(item.category || "").toLowerCase().includes(q) ||
        String(item.created_by || "").toLowerCase().includes(q),
    );
  }
  if (filterCategory.value) result = result.filter((item) => item.category === filterCategory.value);
  if (filterMethod.value) result = result.filter((item) => methodGroup(item.payment_method) === filterMethod.value);
  return result;
});

const summary = computed(() => {
  let totalUsd = 0;
  let cashUsd = 0;
  let cashBs = 0;
  let cashBsUsd = 0;
  let electronicUsd = 0;
  for (const item of filteredExpenses.value) {
    const usd = toUsd(item);
    totalUsd += usd;
    const group = methodGroup(item.payment_method);
    if (group === "cash_usd") cashUsd += usd;
    else if (group === "cash_bs") {
      cashBs += isUsd(item.currency) ? 0 : Number(item.amount) || 0;
      cashBsUsd += usd;
    } else if (group === "electronic") electronicUsd += usd;
  }
  return { totalUsd, cashUsd, cashBs, cashBsUsd, electronicUsd };
});

const detailRows = computed(() => {
  const item = selectedExpense.value;
  if (!item) return [];
  const rows = [
    { label: localize("Método de Pago"), value: paymentMethodLabel(item.payment_method) || "—" },
    { label: localize("Origen"), value: item.shift_id ? localize("Caja del turno") : localize("Cuenta de la empresa") },
  ];
  if (!isUsd(item.currency)) {
    rows.push({ label: localize("Tasa de Cambio"), value: `Bs/$ ${Number(item.exchange_rate || 0).toLocaleString("es-VE", { maximumFractionDigits: 2 })}` });
  }
  if (item.created_by) rows.push({ label: localize("Registrado por"), value: item.created_by });
  return rows;
});

const formatDate = (value) => formatMobileDateOnly(value, currentLang.value) || "—";

let loadSeq = 0;

async function loadExpenses() {
  const seq = ++loadSeq;
  const initial = !hasLoaded.value;
  if (initial) loading.value = true;
  else refreshing.value = true;
  try {
    const params = new URLSearchParams({ limit: "500" });
    if (periodPreset.value !== "all") {
      if (startDate.value) params.set("start_date", startDate.value);
      if (endDate.value) params.set("end_date", endDate.value);
    }
    const res = await fetchMobileCached(`/api/expenses?${params.toString()}`);
    if (seq !== loadSeq) return;
    if (!res.ok) throw new Error("expenses_load_failed");
    expenses.value = Array.isArray(res.data) ? res.data : [];
    hasLoaded.value = true;
    loadError.value = "";
    staleError.value = res.fromCache ? localize(labels.stale) : "";
  } catch (error) {
    if (seq !== loadSeq) return;
    if (expenses.value.length > 0) {
      staleError.value = localize(labels.stale);
    } else {
      loadError.value = localize(labels.loadFailed);
    }
  } finally {
    if (seq === loadSeq) {
      loading.value = false;
      refreshing.value = false;
    }
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    const range = presetRange(periodPreset.value);
    startDate.value = range.start;
    endDate.value = range.end;
    searchQuery.value = "";
    filterCategory.value = "";
    filterMethod.value = "";
    selectedExpense.value = null;
    detailMode.value = "read";
    formOpen.value = false;
    editingExpense.value = null;
    loadExpenses();
  },
  { immediate: true },
);

function openDetail(item) {
  selectedExpense.value = { ...item };
  detailMode.value = "read";
  voidReason.value = "";
  voidError.value = "";
}

function closeDetail() {
  if (voiding.value) return;
  if (formOpen.value) return;
  selectedExpense.value = null;
  detailMode.value = "read";
}

function openCreate() {
  if (!canWrite.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: registrar gastos requiere conexión."), "error");
    return;
  }
  editingExpense.value = null;
  formOpen.value = true;
}

function openEdit() {
  if (!canWrite.value || !selectedExpense.value?.id) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: editar gastos requiere conexión."), "error");
    return;
  }
  editingExpense.value = { ...selectedExpense.value };
  formOpen.value = true;
}

function closeForm() {
  formOpen.value = false;
  editingExpense.value = null;
}

async function handleFormSaved(savedRecord) {
  const saved = savedRecord?.data || savedRecord;
  const editingId = editingExpense.value?.id || null;
  formOpen.value = false;
  editingExpense.value = null;
  await loadExpenses();
  if (editingId) {
    const fresh = expenses.value.find((item) => item.id === editingId);
    if (fresh) selectedExpense.value = { ...fresh };
    else if (saved?.id) selectedExpense.value = { ...saved };
    detailMode.value = "read";
  } else {
    selectedExpense.value = null;
  }
  emit("saved");
}

function startVoid() {
  if (!canWrite.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: anular gastos requiere conexión."), "error");
    return;
  }
  voidReason.value = "";
  voidError.value = "";
  detailMode.value = "void";
}

async function executeVoid() {
  const item = selectedExpense.value;
  if (!item?.id || voiding.value || !canWrite.value) return;
  if (voidReason.value.trim().length < 3) return;
  if (!isMobileOnline.value) {
    voidError.value = localize("Sin conexión: anular gastos requiere conexión.");
    return;
  }
  voiding.value = true;
  voidError.value = "";
  try {
    const res = await apiFetch(`/api/expenses/${item.id}/void`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: voidReason.value.trim() }),
    });
    if (!res.ok) {
      voidError.value = await readApiError(res);
      return;
    }
    const payload = await res.json().catch(() => ({}));
    showToast(
      localize(payload.shift_open ? labels.voidedShift : labels.voided),
      "success",
    );
    selectedExpense.value = null;
    detailMode.value = "read";
    await loadExpenses();
    emit("saved");
  } catch (error) {
    voidError.value = localize("No se pudo anular el gasto.");
  } finally {
    voiding.value = false;
  }
}

async function handleExportConfirm({ lang, format }) {
  exportSheetOpen.value = false;
  try {
    const ok = await exportReportes({
      section: "expenses",
      lang,
      format,
      allTime: periodPreset.value === "all",
      startDate: startDate.value,
      endDate: endDate.value,
      q: searchQuery.value.trim(),
    });
    if (ok) showToast(localize("Exportación iniciada."), "success");
    else showToast(localize("No se pudo exportar."), "error");
  } catch (error) {
    showToast(localize("No se pudo exportar."), "error");
  }
}
</script>
