<!-- src/components/GastosView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- ==================== 第一层：页面大标题 ==================== -->
    <PageHeader
      :icon="TrendingDown"
      :title="tExt.title"
      :subtitle="tExt.subtitle"
    />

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
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
            >
              <th class="py-4 px-6">{{ tExt.colDate }}</th>
              <th class="py-4 px-6">{{ tExt.colCategory }}</th>
              <th class="py-4 px-6">{{ tExt.colDesc }}</th>
              <th class="py-4 px-6">{{ tExt.colAmount }}</th>
              <th class="py-4 px-6">{{ tExt.colAmountUsd }}</th>
              <th class="py-4 px-6">{{ tExt.colMethod }}</th>
              <th class="py-4 px-6">{{ tExt.colUser }}</th>
              <th class="py-4 px-6 text-center">{{ t.common.actions }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-sm">
            <tr
              v-for="item in filteredExpenses"
              :key="item.id"
              :class="[
                'transition-colors cursor-pointer group border-l-4 align-middle',
                detailDrawerVisible && currentExpense?.id === item.id
                  ? 'bg-accent/5 dark:bg-accent/10 border-l-accent'
                  : 'hover:bg-surface-raised/50 border-l-transparent',
              ]"
              @click="openDetailDrawer(item)"
            >
              <td class="py-4 px-6 font-mono font-bold text-primary">
                {{ item.expense_date }}
              </td>
              <td class="py-4 px-6">
                <span
                  class="px-2.5 py-1 rounded-md text-[11px] font-bold border" :class="getCategoryColorClass(item.category || currentExpense?.category)"
                >
                  {{ getCategoryLabel(item.category) }}
                </span>
              </td>
              <td class="py-4 px-6 font-medium text-primary">
                {{ item.description || "-" }}
              </td>
              <td
                class="py-4 px-6 font-mono font-black"
                :class="
                  item.currency === 'USD' ? 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400' : 'text-accent dark:text-accent'
                "
              >
                {{ item.currency === "USD" ? "$" : "Bs." }}
                {{ Number(item.amount).toFixed(2) }}
              </td>
              <td class="py-4 px-6 font-mono font-bold text-muted">
                $
                {{
                  (item.currency === "USD"
                    ? item.amount
                    : item.amount / item.exchange_rate
                  ).toFixed(2)
                }}
              </td>
              <td class="py-4 px-6 text-xs font-semibold text-muted">
                {{ getPaymentMethodLabel(item.payment_method) }}
              </td>
              <td class="py-4 px-6 text-xs text-muted">
                {{ item.created_by }}
              </td>
              <td class="py-4 px-6 text-center whitespace-nowrap" @click.stop>
                <ActionButton
                  icon="Trash2"
                  color="rose"
                  :tooltip="t.common.delete"
                  @click="confirmDelete(item.id)"
                />
              </td>
            </tr>
            <tr v-if="filteredExpenses.length === 0">
              <td colspan="8" class="py-16 text-center text-muted text-sm">
                {{ tExt.empty }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 通用右侧 Drawer (保持原样) -->
    <SideDrawer
      :visible="detailDrawerVisible"
      :title="
        drawerMode === 'read'
          ? tExt.detailTitle
          : currentExpense?.id
            ? tExt.editTitle
            : tExt.addTitle
      "
      :icon="drawerMode === 'read' ? 'Gasto' : 'Nota'"
      @close="closeDrawer"
    >


      <div class="p-6 pb-24 relative">
        <!-- 只读态 -->
        <div v-if="drawerMode === 'read'" class="space-y-5">
          <div
            class="bg-rose-500/10 dark:bg-rose-950/20 dark:bg-rose-950/20 p-4 rounded-xl border border-rose-100 space-y-1 text-center"
          >
            <div class="text-xs text-rose-500 dark:text-rose-400 dark:text-rose-400 font-semibold">
              {{ tExt.colAmount }}
            </div>
            <div class="font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 text-2xl font-mono">
              {{ currentExpense?.currency === "USD" ? "$" : "Bs." }}
              {{ Number(currentExpense?.amount || 0).toFixed(2) }}
            </div>
            <div class="text-xs text-muted font-mono mt-1">
              ≈ ${{
                (currentExpense?.currency === "USD"
                  ? currentExpense?.amount
                  : currentExpense?.amount / currentExpense?.exchange_rate || 0
                ).toFixed(2)
              }}
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
                {{ tExt.colDate }}
              </p>
              <p class="font-mono font-bold text-primary">
                {{ currentExpense?.expense_date }}
              </p>
            </div>
            <div>
              <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
                {{ tExt.colCategory }}
              </p>
              <p class="font-bold text-primary">
                {{ getCategoryLabel(currentExpense?.category) }}
              </p>
            </div>
            <div class="col-span-2">
              <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
                {{ tExt.colDesc }}
              </p>
              <p class="text-primary">
                {{ currentExpense?.description || "-" }}
              </p>
            </div>
            <div>
              <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
                {{ tExt.colMethod }}
              </p>
              <p class="text-primary">
                {{ getPaymentMethodLabel(currentExpense?.payment_method) }}
              </p>
            </div>
            <div>
              <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
                {{ tExt.colUser }}
              </p>
              <p class="text-primary">{{ currentExpense?.created_by }}</p>
            </div>
          </div>
        </div>

        <!-- 编辑/新增态 -->
        <div v-else class="space-y-4">
          <div class="grid grid-cols-2 gap-4">
            <BaseSelect
              v-model="formData.category"
              :label="tExt.colCategory"
              :options="[
                { label: tExt.catRent, value: 'Alquiler' },
                { label: tExt.catSalary, value: 'Nomina' },
                { label: tExt.catUtilities, value: 'Servicios' },
                { label: tExt.catLogistics, value: 'Flete' },
                { label: tExt.catMisc, value: 'Varios' },
                { label: tExt.catTaxes, value: 'Impuestos' },
              ]"
            />
            <BaseInput
              v-model="formData.expense_date"
              type="date"
              lang="es"
              :label="tExt.colDate"
            />
          </div>

          <BaseInput
            v-model="formData.description"
            :label="tExt.colDesc"
            :placeholder="tExt.phDesc"
          />

          <div class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model.number="formData.amount"
              type="number"
              step="0.01"
              min="0"
              :label="tExt.colAmount"
            />
            <BaseSelect
              v-model="formData.currency"
              :label="tExt.currency"
              :options="[
                { label: tExt.curUsd, value: 'USD' },
                { label: tExt.curBs, value: 'BS' },
              ]"
            />
          </div>

          <div v-if="formData.currency === 'BS'" class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model.number="formData.exchange_rate"
              type="number"
              step="0.01"
              min="0"
              :label="tExt.exchangeRate"
            />
            <div class="flex items-end pb-3">
              <span class="text-xs text-muted font-bold"
                >≈ ${{
                  (formData.amount / formData.exchange_rate || 0).toFixed(2)
                }}</span
              >
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4">
            <BaseSelect
              v-model="formData.payment_method"
              :label="tExt.colMethod"
              :options="[
                { label: tExt.pmCashUsd, value: 'Cash_USD' },
                { label: tExt.pmCashBs, value: 'Cash_BS' },
                { label: tExt.pmPagoMovil, value: 'Pago_Movil' },
                { label: tExt.pmCardPos, value: 'Card_POS' },
                { label: tExt.pmTransfer, value: 'Bank_Transfer' },
                { label: 'Zelle', value: 'Zelle' },
              ]"
            />
            <BaseInput v-model="formData.created_by" :label="tExt.colUser" />
          </div>
        </div>
      </div>

      <!-- 底部操作区 -->
      <template #footer>
        <div
          v-if="drawerMode !== 'read'"
          class="px-6 py-4 border-t border-line flex items-center justify-end gap-3"
        >
          <button
            @click="switchToRead"
            class="px-5 py-2.5 bg-surface-muted hover:bg-slate-200 text-secondary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ t.common.cancel }}
          </button>
          <button
            @click="saveExpense"
            :disabled="isSubmitting"
            class="px-6 py-2.5 bg-rose-600 hover:bg-rose-700 disabled:bg-rose-300 text-white rounded-xl text-xs font-bold shadow-md transition-all cursor-pointer"
          >
            {{ isSubmitting ? "..." : t.common.save }}
          </button>
        </div>
      </template>
    
      <!-- 底部固定操作栏 -->
      <div class="absolute bottom-0 left-0 right-0 p-4 bg-surface border-t border-line flex items-center justify-end gap-3 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)] z-10">
        <template v-if="drawerMode === 'read' && currentExpense?.id">
          
        </template>
      </div>

    </SideDrawer>

    <!-- 删除确认 -->
    <ConfirmDialog
      :visible="isDeleteVisible"
      overlay-class="bg-slate-950/60"
      :title="tExt.deleteTitle"
      :message="tExt.deleteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="isDeleteVisible = false"
      @confirm="executeDelete"
    />
  </div>

  <!-- ==================== 新增开销弹窗 ==================== -->
  <div
    v-if="isAddModalOpen"
    class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center z-[9999] p-4 transition-opacity"
  >
    <div
      class="bg-surface rounded-xl shadow-xl w-full max-w-lg overflow-hidden border border-line flex flex-col"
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
            placeholder="Ej: Pago de luz del local..."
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
              <option value="VES">VES (Bs.)</option>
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

import { ref, computed, onMounted } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useAuth } from "../composables/useAuth";
import { useI18n, localize } from "../composables/useI18n";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";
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
const filterMonth = ref(new Date().toISOString().slice(0, 7));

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
    alert(t.value?.expenses_extra?.fillValid || "Complete todos los campos correctamente");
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
      alert(await readApiError(res));
    }
  } catch (e) {
    console.error(e);
  } finally {
    isSubmittingExpense.value = false;
  }
};
</script>
