<!-- src/components/AuditLogsView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 第一层：页面大标题 -->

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
              { label: getRoleLabel('super_admin'), value: 'super_admin' },
              { label: getRoleLabel('admin'), value: 'admin' },
              { label: getRoleLabel('staff'), value: 'staff' },
              { label: getRoleLabel('cashier'), value: 'cashier' },
              { label: getRoleLabel('warehouse'), value: 'warehouse' },
            ]"
          />
        </div>
        <BaseDateRange
          v-model:start-date="filterStart"
          v-model:end-date="filterEnd"
          :show-presets="true"
          test-id="audit-date-range"
          @change="onDateChange"
        />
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
        <AppButton variant="secondary" size="md" :icon="Download" @click="exportAuditLogsCsv">
          {{ tExt.exportBtn }}
        </AppButton>
        <AppButton variant="secondary" size="md" :icon="RefreshCw" @click="fetchLogs">
          {{ t.common.refresh }}
        </AppButton>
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
        <BaseTable
          :columns="logColumns"
          :data="paginatedLogs"
          :emptyText="tExt.emptyData"
          minWidth="min-w-[1120px]"
        >
          <template #cell-id="{ row: log }">
            <span class="font-mono text-muted">#{{ log.id }}</span>
          </template>
          <template #cell-username="{ row: log }">
            <div class="font-bold text-primary flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-accent"></span>
              {{ log.username }}
            </div>
          </template>
          <template #cell-role="{ row: log }">
            <span class="whitespace-nowrap px-2 py-0.5 rounded-sm font-bold text-[11px] border tracking-wide uppercase" :class="getRoleColorClass(log.role)">
              {{ getRoleLabel(log.role) }}
            </span>
          </template>
          <template #cell-action="{ row: log }">
            <span class="whitespace-nowrap font-mono font-semibold text-primary px-2 py-0.5 rounded-sm text-[11px] border" :class="getActionColorClass(log.action)">
              {{ getActionLabel(log.action) }}
            </span>
          </template>
          <template #cell-details="{ row: log }">
            <span class="text-secondary max-w-xs truncate cursor-help" :title="formatAuditDetails(log.details)">{{ formatAuditDetails(log.details) }}</span>
          </template>
          <template #cell-created_at="{ row: log }">
            <span class="font-mono text-muted">{{ log.created_at }}</span>
          </template>
        </BaseTable>
      </div>

      <!-- 新增：分页组件 -->
      <div
        v-if="totalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs"
      >
        <span class="text-muted font-medium">
          {{
            localizeTemplate("Mostrando {start} a {end} de {total} registros", {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, filteredLogs.length),
              total: filteredLogs.length,
            })
          }}
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ $tv('Ir a') }}</span>
            <input
              type="number"
              min="1"
              :max="totalPages"
              v-model.number="jumpPageInput"
              @keyup.enter="handleJumpPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ totalPages }} {{ tExt.pageSuffix }}</span
            >
            <AppButton variant="secondary" size="xs" @click="handleJumpPage">{{ $tv('Ir') }}</AppButton>
          </div>

          <div class="flex items-center gap-1.5">
            <AppButton variant="secondary" size="xs" :disabled="currentPage === 1" @click="currentPage--">
              {{ $tv('Anterior') }}
            </AppButton>
            <span class="px-3 py-1 font-mono font-bold text-primary">
              {{ currentPage }} / {{ totalPages }}
            </span>
            <AppButton variant="secondary" size="xs" :disabled="currentPage === totalPages" @click="currentPage++">
              {{ $tv('Siguiente') }}
            </AppButton>
          </div>
        </div>
      </div>
    </div>

    <!-- 提示弹窗 -->
    <BaseModal
      :visible="warningModalVisible"
      :title="tExt.tipTitle"
      size="sm"
      body-class="p-6 space-y-4 text-center"
      @update:visible="warningModalVisible = $event"
    >
      <div class="w-10 h-10 rounded-lg bg-warning/10 text-warning mx-auto flex items-center justify-center">
        <AlertTriangle :size="20" />
      </div>
      <p class="text-xs text-muted leading-relaxed">{{ warningMessage }}</p>
      <template #footer>
        <div class="flex justify-end">
          <AppButton variant="primary" size="md" @click="warningModalVisible = false">
            {{ t.common.confirm }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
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
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import PageHeader from "./ui/PageHeader.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";

import { ref, computed, onMounted, watch } from "vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { apiFetch } from "../utils/api";

const { t, currentLang } = useI18n();
const logsList = ref([]);
const loading = ref(false);

// 筛选条件状态
const filterUsername = ref("");
const filterRole = ref("");
const filterAction = ref("");
const filterStart = ref("");
const filterEnd = ref("");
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
  "UPDATE_QUOTATION",
  "DELETE_QUOTATION",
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
  "EXPORT_FINANCIAL",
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
      zh: "创建报价单",
      es: "Crear Cotización",
      en: "Create Quotation",
    },
    UPDATE_QUOTATION: {
      zh: "更新报价单",
      es: "Actualizar Cotización",
      en: "Update Quotation",
    },
    DELETE_QUOTATION: {
      zh: "删除报价单",
      es: "Eliminar Cotización",
      en: "Delete Quotation",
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
    EXPORT_FINANCIAL: {
      zh: "导出财务报表",
      es: "Exportar Informe Financiero",
      en: "Export Financial Report",
    },
  };

  if (dict[code]) {
    return dict[code][currentLang.value] || dict[code].es;
  }
  return code;
};

const getRoleLabel = (role) => {
  const labels = {
    super_admin: localize("Superadministrador"),
    admin: localize("Administrador"),
    manager: localize("Manager"),
    cashier: localize("Cashier"),
    warehouse: localize("Warehouse"),
    accountant: localize("Contador"),
    staff: localize("Staff"),
  };
  return labels[role] || role || "-";
};

const formatAuditDetails = (details) => {
  if (!details) return "";
  return String(details).replace(
    "Exportó informe de ganancias",
    localize("Exportó informe de ganancias")
  );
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
    return "bg-success/10 text-success  border-transparent";
  }
  if (
    [
      "DELETE_PART",
      "DELETE_CLIENT",
      "DELETE_STAFF",
      "DELETE_QUOTATION",
    ].includes(code)
  ) {
    return "bg-danger/10 text-danger  border-transparent";
  }
  if (
    [
      "UPDATE_STOCK",
      "CLIENT_REPAYMENT",
      "UPDATE_CLIENT",
      "UPDATE_QUOTATION",
    ].includes(code)
  ) {
    return "bg-accent/10 text-accent  border-transparent";
  }
  return "bg-surface-muted text-secondary border-transparent";
};

// 角色标签配色
const getRoleColorClass = (role) => {
  if (role === "super_admin")
    return "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-transparent";
  if (role === "admin")
    return "bg-accent/10 text-accent  border-transparent";
  if (role === "cashier")
    return "bg-warning/10 text-warning  border-transparent";
  return "bg-surface-muted text-secondary border-transparent";
};

const showWarning = (msg) => {
  warningMessage.value = msg;
  warningModalVisible.value = true;
};

const fetchLogs = async () => {
  loading.value = true;
  try {
    const params = new URLSearchParams({ skip: "0", limit: "500" });
    if (filterStart.value) params.set("start_date", filterStart.value);
    if (filterEnd.value) params.set("end_date", filterEnd.value);
    const res = await apiFetch(`/api/audit-logs?${params.toString()}`);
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

  const dateStr = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Caracas' });
  link.setAttribute("download", `tos_audit_logs_${dateStr}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
};

// 前端高能过滤计算属性

const onDateChange = () => {
  currentPage.value = 1;
  fetchLogs();
};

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


const logColumns = computed(() => [
  { key: 'id', label: tExt.value.colId, headerClass: 'px-3 w-16', cellClass: 'px-3' },
  { key: 'username', label: tExt.value.colUser, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'role', label: tExt.value.colRole, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'action', label: tExt.value.colAction, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'details', label: tExt.value.colDetails, headerClass: 'px-3', cellClass: 'px-3 min-w-[320px] whitespace-nowrap' },
  { key: 'created_at', label: tExt.value.colTime, headerClass: 'px-3 text-right whitespace-nowrap', cellClass: 'px-3 text-right whitespace-nowrap', align: 'right' },
])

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
