<!-- src/components/AuditLogsView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 第一层：页面大标题 -->
    <PageHeader
      :icon="ShieldAlert"
      :title="tExt.title"
      :subtitle="tExt.subtitle"
      variant="page"
    />

    <!-- 第二层：统一操作栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <BaseSearchInput
            v-model="filterUsername"
            :placeholder="$tv('Buscar usuario...')"
          />
        </div>
        <!-- 角色和动作筛选保留 -->
        <div class="w-36 shrink-0">
          <BaseSelect
            v-model="filterRole"
            :options="[
              { label: tExt.allRoles, value: '' },
              { label: 'SUPER_ADMIN', value: 'super_admin' },
              { label: 'ADMIN', value: 'admin' },
              { label: 'STAFF', value: 'staff' },
              { label: 'CASHIER', value: 'cashier' },
              { label: 'WAREHOUSE', value: 'warehouse' },
            ]"
          />
        </div>
        <div class="w-36 shrink-0">
          <BaseSelect
            v-model="filterAction"
            :options="[
              { label: tExt.allActions, value: '' },
              ...actionOptions.map((act) => ({
                label: getActionLabel(act),
                value: act,
              })),
            ]"
          />
        </div>
      </div>

      <div class="flex items-center gap-3 shrink-0">
        <button
          @click="exportAuditLogsCsv"
          class="flex items-center justify-center gap-2 h-10 bg-emerald-500/10 dark:bg-emerald-950/30 hover:bg-emerald-100 text-emerald-700 dark:text-emerald-400 border px-4 rounded-xl text-xs font-bold shadow-xs transition-all cursor-pointer"
        >
          {{ tExt.exportBtn }}
        </button>
        <button
          @click="fetchLogs"
          class="flex items-center justify-center gap-2 h-10 bg-surface border border-line hover:bg-surface-raised text-primary px-4 rounded-xl text-xs font-bold transition-all cursor-pointer"
        >
          {{ t.common.refresh }}
        </button>
      </div>
    </div>

    <!-- 日志表格 -->
    <div
      class="bg-surface rounded-xl shadow-xs border border-line/80 overflow-hidden"
    >
      <div
        class="px-6 py-3 bg-surface-raised/50 border-b border-line flex items-center justify-between text-xs text-muted"
      >
        <span
          >{{ tExt.showing }}
          <strong class="text-primary">{{ filteredLogs.length }}</strong> /
          {{ tExt.total }} {{ logsList.length }} {{ tExt.records }}</span
        >
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-[11px] font-bold text-muted uppercase tracking-wider"
            >
              <th class="px-6 py-3 w-16">{{ tExt.colId }}</th>
              <th class="px-6 py-3">{{ tExt.colUser }}</th>
              <th class="px-6 py-3">{{ tExt.colRole }}</th>
              <th class="px-6 py-3">{{ tExt.colAction }}</th>
              <th class="px-6 py-3">{{ tExt.colDetails }}</th>
              <th class="px-6 py-3 text-right">{{ tExt.colTime }}</th>
            </tr>
          </thead>
          <tbody
            class="divide-y divide-slate-100 dark:divide-slate-700 text-xs"
          >
            <tr
              v-for="log in paginatedLogs"
              :key="log.id"
              class="hover:bg-surface-raised  hover:bg-surface-raised/50 transition-colors"
            >
              <td class="px-6 py-4 font-mono text-muted">
                #{{ log.id }}
              </td>
              <td
                class="px-6 py-4 font-bold text-primary flex items-center gap-2"
              >
                <span class="w-2 h-2 rounded-full bg-accent"></span>
                {{ log.username }}
              </td>
              <td class="px-6 py-4">
                <span
                  class="px-2.5 py-1 rounded-md font-bold text-[10px] border tracking-wide uppercase"
                  :class="getRoleColorClass(log.role)"
                >
                  {{ log.role || "" }}
                </span>
              </td>
              <td class="px-6 py-4 font-mono font-semibold text-primary">
                <span
                  class="px-2.5 py-1 rounded-md text-[11px] border font-semibold"
                  :class="getActionColorClass(log.action)"
                >
                  {{ getActionLabel(log.action) }}
                </span>
              </td>
              <td
                class="px-6 py-4 text-secondary max-w-xs truncate cursor-help"
                :title="log.details"
              >
                {{ log.details }}
              </td>
              <td
                class="px-6 py-4 text-right font-mono text-muted"
              >
                {{ log.created_at }}
              </td>
            </tr>
            <tr v-if="paginatedLogs.length === 0 && !loading">
              <td
                colspan="6"
                class="px-6 py-16 text-center text-muted font-bold"
              >
                {{ tExt.emptyData }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 新增：分页组件 -->
      <div
        v-if="totalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs"
      >
        <span class="text-muted font-medium">
          {{ "Mostrando" }}
          <strong class="text-primary">{{
            (currentPage - 1) * pageSize + 1
          }}</strong>
          {{ "a" }}
          <strong class="text-primary">{{
            Math.min(currentPage * pageSize, filteredLogs.length)
          }}</strong>
          {{ "de" }}
          <strong class="text-primary">{{ filteredLogs.length }}</strong>
          {{ "registros" }}
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ "Ir a" }}</span>
            <input
              type="number"
              min="1"
              :max="totalPages"
              v-model.number="jumpPageInput"
              @keyup.enter="handleJumpPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ totalPages }} {{ tExt.pageSuffix }}</span
            >
            <button
              @click="handleJumpPage"
              class="bg-accent/10  /30 hover:bg-blue-100 dark:hover:bg-blue-800 text-accent dark:text-accent dark:text-accent px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ "Ir" }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="currentPage--"
              :disabled="currentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ "Anterior" }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary">
              {{ currentPage }} / {{ totalPages }}
            </span>
            <button
              @click="currentPage++"
              :disabled="currentPage === totalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ "Siguiente" }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 精美现代提示弹窗 -->
    <div
      v-if="warningModalVisible"
      class="fixed inset-0 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center z-50 p-4"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-sm w-full overflow-hidden border border-line p-6 space-y-5 text-center animate-in fade-in zoom-in-95 duration-150"
      >
        <div
          class="w-12 h-12 rounded-xl bg-amber-500 mx-auto flex items-center justify-center text-white shadow-sm text-xl font-bold"
        ></div>
        <div class="space-y-1">
          <h3 class="font-bold text-base text-primary">{{ tExt.tipTitle }}</h3>
          <p class="text-xs text-muted leading-relaxed">{{ warningMessage }}</p>
        </div>
        <button
          @click="warningModalVisible = false"
          class="w-full py-3 bg-slate-900 hover:bg-surface-raised text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer"
        >
          {{ t.common.confirm }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
const logSearchQuery = ref("");

import {
  Package,
  Users,
  AlertTriangle,
  Download,
  XCircle,
  Trash2,
  Plus,
  ShoppingCart,
  FileText,
  RefreshCw,
  Wallet,
  Edit3,
  ShieldAlert,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";

import { ref, computed, onMounted, watch } from "vue";
import { useI18n, localize } from "../composables/useI18n";
import { apiFetch } from "../utils/api";

const { t, currentLang } = useI18n();
const logsList = ref([]);
const loading = ref(false);

// 筛选条件状态
const filterUsername = ref("");
const filterRole = ref("");
const filterAction = ref("");
// 分页状态
const currentPage = ref(1);
const pageSize = 10; // 审计日志一般行高较小，可以一页显示15条
const jumpPageInput = ref(1);

// 现代提示弹窗状态
const warningModalVisible = ref(false);
const warningMessage = ref("");

// 所有支持的动作代码列表，用于下拉框渲染
const actionOptions = [
  "CREATE_QUOTATION",
  "CLIENT_REPAYMENT",
  "DEBT_COLLECTION",
  "POS_ORDER",
  "POS_REFUND",
  "SHIFT_HANDOVER",
  "UPDATE_STOCK",
  "STOCK_IN",
  "CREATE_PART",
  "UPDATE_PART",
  "DELETE_PART",
  "CREATE_CLIENT",
  "UPDATE_CLIENT",
  "DELETE_CLIENT",
  "CREATE_STAFF",
  "UPDATE_STAFF",
  "DELETE_STAFF",
  "CREATE_EXPENSE",
  "UPDATE_EXPENSE",
  "DELETE_EXPENSE",
  "UPDATE_SETTINGS",
  "UPDATE_BCV",
  "DB_CLEANUP",
  "SUPPLIER_PAYMENT",
  "RECEIVE_PURCHASE_ORDER",
  "CREATE_PURCHASE_ORDER",
  "CANCEL_PURCHASE_ORDER",
  "EXPORT_AUDIT_LOGS",
];

const tExt = computed(() => {
  return localize({
    title: "Registros de Auditoría",
    subtitle: "Registre operaciones sensibles, garantice seguridad",
    exportBtn: "Exportar CSV",
    filterUser: "Usuario",
    phUser: "Buscar usuario...",
    filterRole: "Rol",
    allRoles: "Todos los Roles",
    filterAction: "Tipo de Acción",
    allActions: "Todas las Acciones",
    resetBtn: "Limpiar",
    showing: "Mostrando:",
    total: "Total",
    records: "registros",
    colId: "ID",
    colUser: "Usuario",
    colRole: "Rol",
    colAction: "Acción",
    colDetails: "Detalles",
    colTime: "Fecha",
    emptyData: "No hay registros de auditoría",
    tipTitle: "Aviso",
    unknownAction: "Acción Desconocida",
    pageSuffix: "página",
    emptyExport: "No hay datos para exportar",
  });
});

// 将动作代码翻译成业务术语
const getActionLabel = (code) => {
  if (!code) return "-";

  const dict = {
    CREATE_QUOTATION: {
      zh: "开单挂账成交",
      es: "Venta a Crédito",
      en: "Credit Sale",
    },
    POS_ORDER: {
      zh: "POS 销售",
      es: "Venta en POS",
      en: "POS Sale",
    },
    POS_REFUND: {
      zh: "POS 退款",
      es: "Devolución en POS",
      en: "POS Refund",
    },
    SHIFT_HANDOVER: {
      zh: "交班结算",
      es: "Cierre de Caja",
      en: "Shift Handover",
    },
    CLIENT_REPAYMENT: {
      zh: "客户还款销账",
      es: "Cobro de Deuda",
      en: "Client Repayment",
    },
    DEBT_COLLECTION: {
      zh: "客户还款销账",
      es: "Cobro de Deuda",
      en: "Debt Collection",
    },
    UPDATE_STOCK: {
      zh: "库存进出变动",
      es: "Movimiento de Stock",
      en: "Stock Movement",
    },
    STOCK_IN: {
      zh: "商品入库",
      es: "Ingreso de Inventario",
      en: "Stock In",
    },
    CREATE_PART: { zh: "新增商品", es: "Nuevo Producto", en: "Create Product" },
    UPDATE_PART: {
      zh: "修改商品",
      es: "Actualizar Producto",
      en: "Update Product",
    },
    DELETE_PART: {
      zh: "删除商品",
      es: "Eliminar Producto",
      en: "Delete Product",
    },
    CREATE_CLIENT: {
      zh: "新增客户档案",
      es: "Nuevo Cliente",
      en: "Create Client",
    },
    DELETE_CLIENT: {
      zh: "删除客户档案",
      es: "Eliminar Cliente",
      en: "Delete Client",
    },
    UPDATE_CLIENT: {
      zh: "修改客户档案",
      es: "Editar Cliente",
      en: "Update Client",
    },
    CREATE_STAFF: {
      zh: "👨‍💼 新增员工账号",
      es: "Nuevo Empleado",
      en: "Create Staff",
    },
    DELETE_STAFF: {
      zh: "🚫 删除员工账号",
      es: "Eliminar Empleado",
      en: "Delete Staff",
    },
    RECEIVE_PURCHASE_ORDER: {
      zh: "采购收货入库",
      es: "Carga de inventario (Compra)",
      en: "Receive PO",
    },
    CREATE_PURCHASE_ORDER: {
      zh: "创建采购单",
      es: "Nueva Orden de Compra",
      en: "Create PO",
    },
    CANCEL_PURCHASE_ORDER: {
      zh: "取消采购单",
      es: "Anular Orden de Compra",
      en: "Cancel PO",
    },
    CREATE_EXPENSE: {
      zh: "新增费用",
      es: "Nuevo Gasto",
      en: "Create Expense",
    },
    UPDATE_EXPENSE: {
      zh: "修改费用",
      es: "Actualizar Gasto",
      en: "Update Expense",
    },
    DELETE_EXPENSE: {
      zh: "删除费用",
      es: "Eliminar Gasto",
      en: "Delete Expense",
    },
    UPDATE_STAFF: {
      zh: "修改员工账号",
      es: "Actualizar Empleado",
      en: "Update Staff",
    },
    UPDATE_SETTINGS: {
      zh: "更新公司配置",
      es: "Actualizar Configuración",
      en: "Update Settings",
    },
    UPDATE_BCV: {
      zh: "更新汇率",
      es: "Actualizar Tasa BCV",
      en: "Update BCV Rate",
    },
    DB_CLEANUP: {
      zh: "数据库清理",
      es: "Limpieza de Base de Datos",
      en: "Database Cleanup",
    },
    SUPPLIER_PAYMENT: {
      zh: "供应商付款",
      es: "Pago a Proveedor",
      en: "Supplier Payment",
    },
    EXPORT_AUDIT_LOGS: {
      zh: "导出审计日志",
      es: "Exportar Registros de Auditoría",
      en: "Export Audit Logs",
    },
  };

  if (dict[code]) {
    return dict[code][currentLang.value] || dict[code].es;
  }
  return code;
};

// 动作标签配色
const getActionColorClass = (code) => {
  if (
    [
      "CREATE_QUOTATION",
      "RECEIVE_PURCHASE_ORDER",
      "CREATE_PURCHASE_ORDER",
      "CREATE_CLIENT",
      "CREATE_PART",
    ].includes(code)
  ) {
    return "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-transparent";
  }
  if (["DELETE_PART", "DELETE_CLIENT", "DELETE_STAFF"].includes(code)) {
    return "bg-rose-500/10 text-rose-700 dark:text-rose-400 border-transparent";
  }
  if (["UPDATE_STOCK", "CLIENT_REPAYMENT", "UPDATE_CLIENT"].includes(code)) {
    return "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-transparent";
  }
  return "bg-surface-muted text-secondary border-transparent";
};

// 角色标签配色
const getRoleColorClass = (role) => {
  if (role === "super_admin")
    return "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-transparent";
  if (role === "admin")
    return "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-transparent";
  if (role === "cashier")
    return "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-transparent";
  return "bg-surface-muted text-secondary border-transparent";
};

const showWarning = (msg) => {
  warningMessage.value = msg;
  warningModalVisible.value = true;
};

const fetchLogs = async () => {
  loading.value = true;
  try {
    const res = await apiFetch("/api/audit-logs");
    if (res.ok) {
      const resData = await res.json();
      if (Array.isArray(resData)) {
        logsList.value = resData;
      } else if (resData && Array.isArray(resData.data)) {
        logsList.value = resData.data;
      } else {
        logsList.value = [];
      }
    }
  } catch (e) {
    console.error("获取审计日志失败:", e);
  } finally {
    loading.value = false;
  }
};

// 一键导出当前筛选后的审计日志 (CSV)
const exportAuditLogsCsv = () => {
  if (filteredLogs.value.length === 0) {
    showWarning(t.value.messages?.exportEmptyError || tExt.value.emptyExport);
    return;
  }

  let csvContent = "\uFEFF";
  csvContent += `${tExt.value.colId},${tExt.value.colUser},${tExt.value.colRole},${tExt.value.colAction},${tExt.value.colDetails},${tExt.value.colTime}\r\n`;

  filteredLogs.value.forEach((log) => {
    const detailsClean = `"${(log.details || "").replace(/"/g, '""')}"`;
    const row = [
      log.id,
      log.username,
      log.role,
      getActionLabel(log.action),
      detailsClean,
      log.created_at,
    ].join(",");
    csvContent += row + "\r\n";
  });

  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.setAttribute("href", url);

  const dateStr = new Date().toISOString().slice(0, 10);
  link.setAttribute("download", `tos_audit_logs_${dateStr}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
};

// 前端高能过滤计算属性

const filteredLogs = computed(() => {
  let result = logsList.value || [];

  if (logSearchQuery.value) {
    const q = logSearchQuery.value.toLowerCase();
    result = result.filter(
      (l) =>
        (l.username && l.username.toLowerCase().includes(q)) ||
        (l.action && l.action.toLowerCase().includes(q)) ||
        (l.details && l.details.toLowerCase().includes(q)),
    );
  }
  // 保留原有的 role 和 action 筛选
  if (filterRole.value)
    result = result.filter((l) => l.role === filterRole.value);
  if (filterAction.value)
    result = result.filter((l) => l.action === filterAction.value);

  return result;
});

// 分页计算属性
const totalPages = computed(() => {
  return Math.ceil(filteredLogs.value.length / pageSize) || 1;
});

const paginatedLogs = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredLogs.value.slice(start, start + pageSize);
});

// 跳转处理
const handleJumpPage = () => {
  let target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > totalPages.value) target = totalPages.value;
  currentPage.value = target;
  jumpPageInput.value = target;
};

// 监听筛选条件变化，重置页码
watch([filterUsername, filterRole, filterAction], () => {
  currentPage.value = 1;
  jumpPageInput.value = 1;
});

watch(currentPage, (val) => {
  jumpPageInput.value = val;
});

const resetFilters = () => {
  filterUsername.value = "";
  filterRole.value = "";
  filterAction.value = "";
};

onMounted(() => {
  fetchLogs();
});
</script>
