<!-- src/components/GastosView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- ==================== 第一层：页面大标题 ==================== -->

    <!-- 统一工具栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <BaseSearchInput
            data-testid="search-expenses"
            v-model="searchQuery"
            :placeholder="$tv('Buscar gasto...')"
          />
        </div>
        <BaseDateRange
          v-model:start-date="expenseStartDate"
          v-model:end-date="expenseEndDate"
        />
      </div>
      <div class="flex items-center gap-3 shrink-0">
        <button
          @click="isAddModalOpen = true"
          class="flex items-center justify-center gap-2 h-10 bg-accent hover:bg-accent-hover text-white px-5 rounded-xl font-bold text-sm shadow-sm transition-all cursor-pointer"
        >
          <Plus :size="16" /> {{ t.expenses.addBtn || "Registrar Gasto" }}
        </button>
      </div>
    </div>

    <!-- ==================== 第三层：数据表格 ==================== -->
    <div
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <div class="overflow-x-auto">
        <BaseTable
          :columns="expenseColumns"
          :data="paginatedExpenses"
          :emptyText="tExt.empty"
          :isRowActive="(item) => detailDrawerVisible && currentExpense?.id === item.id"
          @row-click="openDetailDrawer"
          minWidth="min-w-[900px]"
        >
          <template #cell-expense_date="{ row: item }">
            <span class="font-mono font-bold text-primary">{{ item.expense_date }}</span>
          </template>

          <template #cell-category="{ row: item }">
            <span
              class="px-2.5 py-1 rounded-md text-[11px] font-bold border" 
              :class="getCategoryColorClass(item.category || currentExpense?.category)"
            >
              {{ getCategoryLabel(item.category) }}
            </span>
          </template>

          <template #cell-description="{ row: item }">
            <span class="font-medium text-primary">{{ item.description || "-" }}</span>
          </template>

          <template #cell-amount="{ row: item }">
            <span
              class="font-mono font-black"
              :class="item.currency === 'USD' ? 'text-emerald-600 dark:text-emerald-400' : 'text-accent dark:text-accent'"
            >
              {{ item.currency === "USD" ? "$" : "Bs." }}{{ Number(item.amount).toFixed(2) }}
            </span>
          </template>

          <template #cell-amount_usd="{ row: item }">
            <span class="font-mono font-bold text-muted">
              ${{ (item.currency === "USD" ? item.amount : item.amount / item.exchange_rate).toFixed(2) }}
            </span>
          </template>

          <template #cell-payment_method="{ row: item }">
            <span class="text-xs font-semibold text-muted">{{ getPaymentMethodLabel(item.payment_method) }}</span>
          </template>

          <template #cell-created_by="{ row: item }">
            <span class="text-xs text-muted">{{ item.created_by }}</span>
          </template>

          <template #cell-action="{ row: item }">
            <div @click.stop>
              <ActionButton
                icon="Trash2"
                color="rose"
                :tooltip="t.common.delete"
                @click="confirmDelete(item.id)"
              />
            </div>
          </template>
        </BaseTable>
    
    <!-- 分页器 -->
    <div v-if="totalPages > 1" class="flex flex-wrap items-center justify-between gap-4 mt-4 px-2 py-3 bg-surface rounded-xl border border-line">
      <span class="text-xs text-muted font-bold">
        {{ localizeTemplate('Mostrando {start} - {end} de {total} gastos', { start: (currentPage - 1) * pageSize + 1, end: Math.min(currentPage * pageSize, filteredExpenses.length), total: filteredExpenses.length }) }}
      </span>
      
      <div class="flex items-center gap-1.5">
        <button 
          @click="handlePageChange(currentPage - 1)" 
          :disabled="currentPage === 1"
          class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer text-xs"
        >
          {{ $tv('Anterior') }}
        </button>
        
        <span class="px-3 py-1 font-mono font-bold text-primary text-xs">
          {{ currentPage }} / {{ totalPages }}
        </span>
        
        <button 
          @click="handlePageChange(currentPage + 1)" 
          :disabled="currentPage === totalPages"
          class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer text-xs"
        >
          {{ $tv('Siguiente') }}
        </button>
      </div>
    </div>

      </div>
    </div>

    <!-- 通用右侧 Drawer (保持原样) -->
    <SideDrawer
      :overlay="false"
      :visible="detailDrawerVisible"
      :title="
        drawerMode === 'read'
          ? tExt.detailTitle
          : currentExpense?.id
            ? tExt.editTitle
            : tExt.addTitle
      "
      @close="detailDrawerVisible = false"
    >
      <!-- 只读详情模式 -->
      <div v-if="drawerMode === 'read'" class="p-6 space-y-5">
        <div class="bg-surface-raised p-4 rounded-xl border border-line">
          <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Descripción') }}</div>
          <div class="text-base font-bold text-primary">{{ currentExpense?.description || '-' }}</div>
        </div>
        
        <div class="grid grid-cols-2 gap-4">
          <div class="bg-surface-raised p-4 rounded-xl border border-line">
            <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Fecha') }}</div>
            <div class="font-mono text-primary font-bold">{{ currentExpense?.expense_date }}</div>
          </div>
          <div class="bg-surface-raised p-4 rounded-xl border border-line">
            <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Categoría') }}</div>
            <div class="text-primary font-bold">{{ getCategoryLabel(currentExpense?.category) }}</div>
          </div>
          <div class="bg-surface-raised p-4 rounded-xl border border-line">
            <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Monto') }}</div>
            <div class="font-mono text-primary font-black text-lg">
              {{ currentExpense?.currency === 'USD' ? '$' : 'Bs.' }} {{ Number(currentExpense?.amount || 0).toFixed(2) }}
            </div>
          </div>
          <div class="bg-surface-raised p-4 rounded-xl border border-line">
            <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Método de Pago') }}</div>
            <div class="text-primary font-bold">{{ getPaymentMethodLabel(currentExpense?.payment_method) }}</div>
          </div>
          <div class="bg-surface-raised p-4 rounded-xl border border-line col-span-2" v-if="currentExpense?.currency !== 'USD'">
            <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Tasa de Cambio') }}</div>
            <div class="font-mono text-primary font-bold">{{ currentExpense?.exchange_rate }} Bs/$</div>
          </div>
          <div class="bg-surface-raised p-4 rounded-xl border border-line col-span-2">
            <div class="text-xs text-muted font-bold uppercase mb-1">{{ $tv('Registrado por') }}</div>
            <div class="text-primary font-bold">{{ currentExpense?.created_by || '-' }}</div>
          </div>
        </div>

        <div class="flex gap-3 mt-8">
          
          <button @click="deleteExpense(currentExpense?.id)" class="flex-1 py-3 bg-rose-500/10 hover:bg-rose-500/20 text-rose-500 font-bold rounded-xl transition-colors">
            {{ $tv('Eliminar') }}
          </button>
        </div>
      </div>

      <!-- 编辑/新增模式 -->
      <div v-else class="p-6 space-y-4">
        <div>
          <label class="block text-xs font-bold text-muted mb-1">{{ $tv('Descripción') }}</label>
          <input v-model="formData.description" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-accent font-bold text-primary" :placeholder="tExt.phDesc" />
        </div>
        
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-bold text-muted mb-1">{{ $tv('Categoría') }}</label>
            <select v-model="formData.category" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-accent font-bold text-primary">
              <option value="Alquiler">{{ tExt.catRent }}</option>
              <option value="Nómina">{{ tExt.catSalary }}</option>
              <option value="Servicios">{{ tExt.catUtilities }}</option>
              <option value="Flete">{{ tExt.catLogistics }}</option>
              <option value="Impuestos">{{ tExt.catTaxes }}</option>
              <option value="Varios">{{ tExt.catMisc }}</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1">{{ $tv('Método de Pago') }}</label>
            <select v-model="formData.payment_method" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-accent font-bold text-primary">
              <option value="Efectivo USD">{{ tExt.pmCashUsd }}</option>
              <option value="Efectivo Bs">{{ tExt.pmCashBs }}</option>
              <option value="Pago Móvil">{{ tExt.pmPagoMovil || 'Pago Móvil' }}</option>
              <option value="Transferencia">{{ tExt.pmTransfer || 'Transferencia' }}</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-bold text-muted mb-1">{{ $tv('Monto') }}</label>
            <input v-model.number="formData.amount" type="number" step="0.01" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-accent font-mono font-bold text-primary" />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1">{{ $tv('Moneda') }}</label>
            <select v-model="formData.currency" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-accent font-bold text-primary">
              <option value="USD">{{ tExt.curUsd }}</option>
              <option value="BS">{{ tExt.curBs }}</option>
            </select>
          </div>
        </div>

        <div v-if="formData.currency === 'BS'">
          <label class="block text-xs font-bold text-muted mb-1">{{ $tv('Tasa de Cambio') }}</label>
          <input v-model.number="formData.exchange_rate" type="number" step="0.01" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2 text-sm outline-none focus:border-accent font-mono font-bold text-primary" />
        </div>

        <div class="flex gap-3 mt-8">
          <button @click="detailDrawerVisible = false" class="flex-1 py-3 bg-surface-muted hover:bg-line text-secondary font-bold rounded-xl transition-colors">
            {{ $t('common.cancel') || 'Cancelar' }}
          </button>
          <button @click="saveExpense" class="flex-1 py-3 bg-accent hover:bg-accent-hover text-white font-black rounded-xl shadow-md transition-colors">
            {{ $t('common.save') || 'Guardar' }}
          </button>
        </div>
      </div>
    </SideDrawer>
  </div>

  <!-- ==================== 新增开销弹窗 ==================== -->
  <div
    v-if="isAddModalOpen"
    @click.self="isAddModalOpen = false"
    class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center z-[9999] p-4 transition-opacity"
  >
    <div
      class="bg-surface rounded-xl shadow-2xl w-full max-w-5xl overflow-hidden border border-line flex flex-col max-h-[90vh]"
    >
      <div
        class="px-6 py-4 border-b border-line flex justify-between items-center bg-surface-raised/50"
      >
        <h3 class="font-bold text-primary">{{ $tv("Registrar Nuevo Gasto") }}</h3>
        <button
          @click="isAddModalOpen = false"
          class="text-muted hover:text-primary dark:hover:text-slate-200 transition-colors"
        >
          ×
        </button>
      </div>
      <div class="p-6 space-y-4">
      <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
        
        <div>
          <label
            class="block text-xs font-bold text-muted uppercase tracking-wider mb-1"
            >{{ $tv("Categoría *") }}</label
          >
          <select
            v-model="newExpense.category"
            class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent"
          >
            <option value="Alquiler">{{ t.expense_ext.rent }}</option>
            <option value="Salarios">{{ t.expense_ext.salary }}</option>
            <option value="Servicios">{{ t.expense_ext.utilities }}</option>
            <option value="Logística">{{ t.expense_ext.logistics }}</option>
            <option value="Otros">{{ t.expense_ext.misc }}</option>
          </select>
        </div>
        <div>
          <label
            class="block text-xs font-bold text-muted uppercase tracking-wider mb-1"
            >{{ $tv("Descripción *") }}</label
          >
          <input
            v-model="newExpense.description"
            type="text"
            :placeholder="$tv('Ej: Pago de luz del local...')"
            class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent"
          />
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="block text-xs font-bold text-muted uppercase tracking-wider mb-1"
              >{{ $tv('Monto *') }}</label
            >
            <input
              v-model.number="newExpense.amount"
              type="number"
              step="0.01"
              class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent"
            />
          </div>
          <div>
            <label
              class="block text-xs font-bold text-muted uppercase tracking-wider mb-1"
              >{{ $tv('Moneda') }}</label
            >
            <select
              v-model="newExpense.currency"
              class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent"
            >
              <option value="USD">USD ($)</option>
              <option value="VES">{{ $tv('VES (Bs.)') }}</option>
            </select>
          </div>
        </div>
        <div>
          <label
            class="block text-xs font-bold text-muted uppercase tracking-wider mb-1"
            >{{ $tv("Método de Pago") }}</label
          >
          <select
            v-model="newExpense.payment_method"
            class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent"
          >
            <option value="Cash_USD">{{ $tv('Efectivo USD') }}</option>
            <option value="Cash_BS">{{ $tv('Efectivo Bs.') }}</option>
            <option value="Pago_Movil">{{ $tv("Pago Móvil") }}</option>
            <option value="Transferencia">{{ $tv('Transferencia') }}</option>
          </select>
        </div>
      
      </div>
    </div>
      <div
        class="px-6 py-4 border-t border-line flex justify-end gap-3 bg-surface-raised/50"
      >
        <button
          @click="isAddModalOpen = false"
          class="px-5 py-2.5 bg-slate-200 hover:bg-slate-300 text-primary rounded-xl text-sm font-bold transition-colors"
        > {{ $tv('Cancelar') }} </button>
        <button
          @click="handleCreateExpense"
          :disabled="isSubmittingExpense"
          class="px-5 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-sm font-bold shadow-sm transition-all disabled:opacity-50"
        >
          {{ isSubmittingExpense ? "Guardando..." : $tv('Guardar Gasto') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>

// 🌟 分类标签智能配色（适配深色模式）
const getCategoryColorClass = (category) => {
  const cat = String(category || "").toLowerCase();
  if (cat.includes("alquiler") || cat.includes("renta")) return "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-transparent";
  if (cat.includes("nomina") || cat.includes("sueldo") || cat.includes("salario")) return "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-transparent";
  if (cat.includes("servicio") || cat.includes("luz") || cat.includes("agua")) return "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-transparent";
  if (cat.includes("logistica") || cat.includes("flete") || cat.includes("transporte")) return "bg-cyan-500/10 text-cyan-700 dark:text-cyan-400 border-transparent";
  return "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-transparent";
};
const searchQuery = ref("");

const expenseStartDate = ref("");
const expenseEndDate = ref("");

import BaseDateRange from "./ui/BaseDateRange.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";

import {
  RefreshCw,
  Banknote,
  Plus,
  TrendingDown,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";

import { ref, computed, onMounted , onUnmounted, watch } from "vue";;;
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useAuth } from "../composables/useAuth";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";
import BaseTable from "./ui/BaseTable.vue";
import ActionButton from "./ui/ActionButton.vue";

const { t } = useI18n();
const { showToast } = useNotifications();
const { currentUserObj } = useAuth();

const tExt = computed(() => {
  return localize({
    title: "Gestión de Gastos",
    subtitle:
      "Registre alquiler, salarios, servicios para calcular la ganancia neta.",
    addBtn: "Registrar Gasto",
    colDate: "Fecha",
    colCategory: "Categoría",
    colDesc: "Descripción",
    colAmount: "Monto",
    colAmountUsd: "Equiv. USD",
    colMethod: "Método de Pago",
    colUser: "Registrado por",
    empty: "No hay gastos registrados en este período",
    detailTitle: "Detalle de Gasto",
    addTitle: "Nuevo Gasto",
    editTitle: "Editar Gasto",
    phDesc: "Ej: Alquiler de octubre",
    currency: "Moneda",
    curUsd: "Dólar (USD)",
    curBs: "Bolívar (Bs.)",
    exchangeRate: "Tasa de Cambio",
    catRent: "Alquiler",
    catSalary: "Nómina",
    catUtilities: "Servicios",
    catLogistics: "Flete / Logística",
    catMisc: "Varios",
    catTaxes: "Impuestos",
    pmCashUsd: "Efectivo USD",
    pmCashBs: "Efectivo Bs.",
    pmPagoMovil: "Pago Móvil",
    pmCardPos: "Punto de Venta",
    pmTransfer: "Transferencia",
    deleteTitle: "Eliminar Gasto",
    deleteMsg: "¿Está seguro de eliminar este gasto?",
    toastSaved: "Gasto guardado con éxito",
    toastDeleted: "Registro eliminado",
    toastInvalid: "Ingrese un monto válido",
  });
});

const expenses = ref([]);
const filterMonth = ref(new Date().toLocaleDateString('en-CA', { timeZone: 'America/Caracas' }).slice(0, 7));

const detailDrawerVisible = ref(false);
const drawerMode = ref("read");
const currentExpense = ref(null);
const isSubmitting = ref(false);

const isDeleteVisible = ref(false);
const deleteTargetId = ref(null);

const formData = ref({});

const getCategoryLabel = (cat) => {
  const map = {
    Alquiler: tExt.value.catRent,
    Nomina: tExt.value.catSalary,
    Servicios: tExt.value.catUtilities,
    Flete: tExt.value.catLogistics,
    Varios: tExt.value.catMisc,
    Impuestos: tExt.value.catTaxes,
    "Alquiler": tExt.value.catRent,
    "Nómina": tExt.value.catSalary,
    "Servicios": tExt.value.catUtilities,
    "Flete": tExt.value.catLogistics,
    "Varios": tExt.value.catMisc,
    "Impuestos": tExt.value.catTaxes,
  };
  return map[cat] || cat;
};

const getPaymentMethodLabel = (pm) => {
  const map = {
    Cash_USD: tExt.value.pmCashUsd,
    Cash_BS: tExt.value.pmCashBs,
    Pago_Movil: tExt.value.pmPagoMovil,
    Card_POS: tExt.value.pmCardPos,
    Bank_Transfer: tExt.value.pmTransfer,
    Zelle: "Zelle",
  };
  return map[pm] || pm;
};

const fetchExpenses = async () => {
  try {
    const url = filterMonth.value
      ? `/api/expenses?month=${filterMonth.value}`
      : "/api/expenses";
    const res = await apiFetch(url);
    if (res.ok) expenses.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};


const expenseColumns = computed(() => [
  { key: 'expense_date', label: tExt.value.colDate, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'category', label: tExt.value.colCategory, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'description', label: tExt.value.colDesc, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'amount', label: tExt.value.colAmount, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'amount_usd', label: tExt.value.colAmountUsd, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'payment_method', label: tExt.value.colMethod, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'created_by', label: tExt.value.colUser, headerClass: 'py-4 px-6', cellClass: 'py-4 px-6' },
  { key: 'action', label: t.value.common.actions, headerClass: 'py-4 px-6 text-center', cellClass: 'py-4 px-6 text-center whitespace-nowrap', align: 'center' },
])

const filteredExpenses = computed(() => {
  let result = expenses.value || [];

  // 1. 搜索过滤 (匹配描述或分类)
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(
      (e) =>
        (e.description && e.description.toLowerCase().includes(q)) ||
        (e.category && e.category.toLowerCase().includes(q)),
    );
  }

  // 2. 日期过滤 (兼容可能存在的变量名)
  const sDate =
    typeof expenseStartDate !== "undefined"
      ? expenseStartDate.value
      : typeof startDate !== "undefined"
        ? startDate.value
        : "";
  const eDate =
    typeof expenseEndDate !== "undefined"
      ? expenseEndDate.value
      : typeof endDate !== "undefined"
        ? endDate.value
        : "";

  if (sDate) result = result.filter((e) => e.expense_date >= sDate);
  if (eDate) result = result.filter((e) => e.expense_date <= eDate);

  return result;
});
// ==================== 分页逻辑 ====================
const currentPage = ref(1);
const pageSize = 20;

const totalPages = computed(() => Math.ceil(filteredExpenses.value.length / pageSize) || 1);
const paginatedExpenses = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredExpenses.value.slice(start, start + pageSize);
});

const handlePageChange = (page) => {
  if (page >= 1 && page <= totalPages.value) {
    currentPage.value = page;
  }
};

// 当搜索词或过滤条件变化时，重置到第一页
watch(() => filteredExpenses.value.length, () => {
  currentPage.value = 1;
});
// =================================================


// ================= 抽屉关闭逻辑 =================
const handleKeydown = (e) => {
  if (e.key === "Escape" && detailDrawerVisible.value) {
    detailDrawerVisible.value = false;
  }
};

const handleDocumentClick = (e) => {
  if (!detailDrawerVisible.value) return;
  
  // 如果点击的是抽屉内部，或者触发抽屉打开的行/按钮，则不关闭
  if (
    e.target.closest("#side-drawer-panel") ||
    e.target.closest("tr") ||
    e.target.closest("button") ||
    e.target.closest("input") ||
    e.target.closest("select")
  ) {
    return;
  }
  
  detailDrawerVisible.value = false;
};

const handleEscape = (e) => {
  if (e.key === 'Escape' && isAddModalOpen.value) {
    isAddModalOpen.value = false;
  }
};

onMounted(() => {
  window.addEventListener("keydown", handleEscape);
  window.addEventListener("keydown", handleKeydown);
  document.addEventListener("mousedown", handleDocumentClick);
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleEscape);
  window.removeEventListener("keydown", handleKeydown);
  document.removeEventListener("mousedown", handleDocumentClick);
});
// ===============================================

const openDetailDrawer = (item) => {
  if (item) {
    currentExpense.value = { ...item };
    drawerMode.value = "read";
  } else {
    currentExpense.value = {};
    formData.value = {
      category: "Alquiler",
      description: "",
      amount: 0,
      currency: "USD",
      exchange_rate: 36.5,
      payment_method: "Cash_USD",
      created_by: currentUserObj.value?.username || "Admin",
      // 用委内瑞拉时区，和后端记录的 time 字段同源；
      // toISOString() 是 UTC，当地 20:00 后会得到"明天"。
      expense_date: new Date().toLocaleDateString("en-CA", {
        timeZone: "America/Caracas",
      }),
    };
    drawerMode.value = "edit";
  }
  detailDrawerVisible.value = true;
};

const switchToEdit = () => {
  formData.value = { ...currentExpense.value };
  drawerMode.value = "edit";
};
const switchToRead = () => {
  drawerMode.value = "read";
};
const closeDrawer = () => {
  detailDrawerVisible.value = false;
  drawerMode.value = "read";
};

const saveExpense = async () => {
  if (formData.value.amount <= 0)
    return showToast(tExt.value.toastInvalid);
  isSubmitting.value = true;
  const isEdit = !!currentExpense.value?.id;
  try {
    const res = await apiFetch(
      isEdit ? `/api/expenses/${currentExpense.value.id}` : "/api/expenses",
      {
        method: isEdit ? "PUT" : "POST",
        body: JSON.stringify(formData.value),
      },
    );
    if (res.ok) {
      showToast(tExt.value.toastSaved);
      const savedData = await res.json();
      currentExpense.value = isEdit
        ? { ...currentExpense.value, ...formData.value }
        : savedData;
      drawerMode.value = "read";
      fetchExpenses();
    } else {
      showToast(`${await readApiError(res)}`);
    }
  } catch (e) {
    console.error(e);
  } finally {
    isSubmitting.value = false;
  }
};

const confirmDelete = (id) => {
  deleteTargetId.value = id;
  isDeleteVisible.value = true;
};

const executeDelete = async () => {
  if (!deleteTargetId.value) return;
  try {
    const res = await apiFetch(`/api/expenses/${deleteTargetId.value}`, {
      method: "DELETE",
    });
    if (res.ok) {
      showToast("" + tExt.value.toastDeleted);
      fetchExpenses();
      if (currentExpense.value?.id === deleteTargetId.value) closeDrawer();
    }
  } catch (e) {
    console.error(e);
  } finally {
    isDeleteVisible.value = false;
    deleteTargetId.value = null;
  }
};

onMounted(() => {
  fetchExpenses();
});

// ==================== 弹窗新增逻辑 ====================
const isAddModalOpen = ref(false);
const isSubmittingExpense = ref(false);
const newExpense = ref({
  category: "Otros",
  description: "",
  amount: null,
  currency: "USD",
  payment_method: "Cash_USD",
});

const handleCreateExpense = async () => {
  if (
    !newExpense.value.description ||
    !newExpense.value.amount ||
    newExpense.value.amount <= 0
  ) {
    showToast(t.value?.expenses_extra?.fillValid || "Complete todos los campos correctamente", 'error');
    return;
  }
  isSubmittingExpense.value = true;
  try {
    const res = await apiFetch("/api/expenses", {
      method: "POST",
      body: JSON.stringify(newExpense.value),
    });
    if (res.ok) {
      isAddModalOpen.value = false;
      newExpense.value = {
        category: "Otros",
        description: "",
        amount: null,
        currency: "USD",
        payment_method: "Cash_USD",
      };
      showToast(t.value?.expenses_extra?.success || "Gasto guardado con éxito");
      fetchExpenses();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    console.error(e);
  } finally {
    isSubmittingExpense.value = false;
  }
};
</script>
