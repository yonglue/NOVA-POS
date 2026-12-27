<!-- src/components/AuditLogsView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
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
        <div class="w-44 shrink-0">
          <BaseSelect
            v-model="filterRole"
            :options="[
              { label: tExt.allRoles, value: '' },
              { label: getRoleLabel('super_admin'), value: 'super_admin' },
              { label: getRoleLabel('admin'), value: 'admin' },
              { label: getRoleLabel('manager'), value: 'manager' },
              { label: getRoleLabel('accountant'), value: 'accountant' },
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
        />
        <div class="w-44 shrink-0">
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
        <AppButton variant="ghost" size="md" :icon="XCircle" @click="resetFilters">
          {{ tExt.resetBtn }}
        </AppButton>
        <AppButton variant="secondary" size="md" :icon="Download" :loading="exporting" @click="exportAuditLogsCsv">
          {{ tExt.exportBtn }}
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
          <strong class="text-primary">{{ rangeStart }}–{{ rangeEnd }}</strong> /
          {{ tExt.total }} {{ totalCount }} {{ tExt.records }}</span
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
            <!-- 有前后值的行可点开详情：审计的价值在于「改成了什么」，不是一句摘要 -->
            <button
              type="button"
              class="inline-flex max-w-[420px] items-center gap-1.5 text-left align-middle text-secondary transition-colors hover:text-accent"
              :title="formatAuditDetails(log.details)"
              :data-testid="`audit-open-${log.id}`"
              @click="openLogDetail(log)"
            >
              <span class="truncate">{{ formatAuditDetails(log.details) }}</span>
              <ChevronRight v-if="hasSnapshot(log)" :size="13" class="shrink-0 text-accent" />
            </button>
          </template>
          <template #cell-created_at="{ row: log }">
            <span class="block font-mono text-muted leading-tight">
              <span class="block">{{ stampText(log.created_at).date }}</span>
              <span class="block text-[10px] text-muted/70">{{ stampText(log.created_at).time }}</span>
            </span>
          </template>
        </BaseTable>
      </div>

      <!-- 分页 -->
      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="totalCount"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total} registros', {
              start: rangeStart,
              end: rangeEnd,
              total: totalCount,
            })
          "
          @change-page="changePage"
        />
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

    <!-- 审计详情：变更前 / 变更后 -->
    <BaseModal
      :visible="detailVisible"
      :title="tExt.detailTitle"
      size="2xl"
      body-class="p-0"
      panel-class="max-h-[92vh]"
      @close="detailVisible = false"
    >
      <div v-if="detailLog" class="space-y-4 p-5">
        <div class="grid grid-cols-2 gap-3 text-xs">
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colUser }}</div>
            <div class="mt-0.5 font-bold text-primary">{{ detailLog.username }}</div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colTime }}</div>
            <div class="mt-0.5 font-mono text-primary">{{ detailLog.created_at }}</div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colAction }}</div>
            <div class="mt-0.5 font-mono text-[11px] font-bold text-primary">
              {{ detailLog.action }} · {{ getActionLabel(detailLog.action) }}
            </div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colRole }}</div>
            <div class="mt-0.5 font-bold text-primary">{{ getRoleLabel(detailLog.role) }}</div>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/50 px-3 py-2">
            <div class="text-[10px] uppercase tracking-wide text-muted">{{ tExt.colIp }}</div>
            <div class="mt-0.5 font-mono text-primary">{{ detailLog.ip_address || "—" }}</div>
          </div>
        </div>

        <div class="rounded-lg border border-line/70 px-3 py-2 text-xs leading-relaxed text-secondary">
          {{ formatAuditDetails(detailLog.details) }}
        </div>

        <div v-if="detailRows.length" class="overflow-hidden rounded-lg border border-line/80">
          <BaseTable
            embedded
            fixed
            :columns="detailColumns"
            :data="detailRows"
            row-key="field"
            min-width="min-w-0"
            :sticky-first-column="false"
            :empty-text="tExt.noSnapshot"
          >
            <template #cell-field="{ row }">
              <span class="font-mono text-[11px] text-muted">{{ row.field }}</span>
            </template>
            <template #cell-before="{ row }">
              <span class="break-words text-secondary line-through decoration-danger/40">{{ row.before }}</span>
            </template>
            <template #cell-after="{ row }">
              <span class="break-words font-semibold text-primary">{{ row.after }}</span>
            </template>
          </BaseTable>
        </div>
        <div v-else class="rounded-lg border border-dashed border-line px-3 py-6 text-center text-xs text-muted">
          {{ tExt.noSnapshot }}
        </div>
      </div>
    </BaseModal>
  </div>
</template>

<script setup>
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
  Wallet,
  Edit3,
  ChevronRight,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseModal from "./ui/BaseModal.vue";
import PageHeader from "./ui/PageHeader.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";

import { ref, computed, onMounted, onBeforeUnmount, watch } from "vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { usePagedList } from "../composables/usePagedList";
import { useExports } from "../composables/useExports";
import { apiFetch } from "../utils/api";

const { t, currentLang } = useI18n();

const stampText = (raw) => {
  if (!raw) return { date: "—", time: "" };
  const d = new Date(String(raw).replace(" ", "T"));
  if (Number.isNaN(d.getTime())) return { date: String(raw), time: "" };
  const loc = currentLang.value === "zh" ? "zh-CN" : currentLang.value === "en" ? "en-US" : "es-VE";
  const datePart = d.toLocaleDateString(loc, { day: "2-digit", month: "2-digit", year: "numeric" });
  const timePart = d.toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit", hour12: false });
  return { date: datePart, time: timePart };
};
const logsList = ref([]);
const loading = ref(false);

// 筛选条件状态
const filterUsername = ref("");
const filterRole = ref("");
const filterAction = ref("");
const filterStart = ref("");
const filterEnd = ref("");
// 服务端分页总数与导出状态
const totalCount = ref(0);
const exporting = ref(false);

// 现代提示弹窗状态
const warningModalVisible = ref(false);
const warningMessage = ref("");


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
    colIp: "IP",
    colTime: "Fecha",
    emptyData: "No hay registros de auditoría",
    tipTitle: "Aviso",
    unknownAction: "Acción Desconocida",
    pageSuffix: "página",
    emptyExport: "No hay datos para exportar",
    detailTitle: "Detalle de auditoría",
    beforeHeader: "Antes",
    afterHeader: "Después",
    fieldHeader: "Campo",
    noSnapshot: "Esta acción no registra cambios de campos (solo evento).",
  });
});

// 所有动作的中文/西语/英语标签；下拉筛选直接从这里的 key 动态生成，不再手写漏项。
const ACTION_LABELS = {
    DEVICE_ENROLLED: {
      zh: "设备注册",
      es: "Equipo registrado",
      en: "Device enrolled",
    },
    DEVICE_CLAIMED: {
      zh: "设备绑定收银台",
      es: "Equipo vinculado a caja",
      en: "Device claimed",
    },
    DEVICE_RELEASED: {
      zh: "设备解除绑定",
      es: "Equipo liberado",
      en: "Device released",
    },
    ACTIVATE_PAYROLL_PARAMETER: {
      zh: "启用薪资参数",
      es: "Activar parámetro de nómina",
      en: "Activate payroll parameter",
    },
    ARCHIVE_PART: {
      zh: "归档商品",
      es: "Archivar producto",
      en: "Archive product",
    },
    BACKUP_CREATE: {
      zh: "创建备份",
      es: "Crear respaldo",
      en: "Create backup",
    },
    BACKUP_RESTORE: {
      zh: "恢复备份",
      es: "Restaurar respaldo",
      en: "Restore backup",
    },
    BACKUP_RESTORE_UPLOAD: {
      zh: "上传恢复包并还原",
      es: "Restaurar desde archivo subido",
      en: "Restore from uploaded file",
    },
    BATCH_PRICE_UPDATE: {
      zh: "批量调价",
      es: "Actualización masiva de precios",
      en: "Bulk price update",
    },
    CANCEL_PURCHASE_ORDER: {
      zh: "取消采购单",
      es: "Anular orden de compra",
      en: "Cancel PO",
    },
    CLIENT_REPAYMENT: {
      zh: "客户还款销账",
      es: "Cobro de deuda",
      en: "Client Repayment",
    },
    CREATE_CLIENT: {
      zh: "新增客户档案",
      es: "Nuevo cliente",
      en: "Create Client",
    },
    CREATE_EMPLOYEE: {
      zh: "新增员工",
      es: "Crear empleado",
      en: "Create employee",
    },
    CREATE_EXPENSE: {
      zh: "新增费用",
      es: "Nuevo gasto",
      en: "Create Expense",
    },
    CREATE_PAYROLL_ADVANCE: {
      zh: "新增预支",
      es: "Crear anticipo",
      en: "Create payroll advance",
    },
    CREATE_PAYROLL_CONCEPT: {
      zh: "新增薪资概念",
      es: "Crear concepto de nómina",
      en: "Create payroll concept",
    },
    CREATE_PAYROLL_PARAMETER: {
      zh: "新增薪资参数",
      es: "Crear parámetro de nómina",
      en: "Create payroll parameter",
    },
    CREATE_PAYROLL_PERIOD: {
      zh: "新建薪资期间",
      es: "Crear período de nómina",
      en: "Create payroll period",
    },
    CREATE_PAYROLL_SETTLEMENT: {
      zh: "新建结算",
      es: "Crear liquidación",
      en: "Create settlement",
    },
    CREATE_PURCHASE_ORDER: {
      zh: "创建采购单",
      es: "Nueva orden de compra",
      en: "Create PO",
    },
    CREATE_QUOTATION: {
      zh: "创建报价单",
      es: "Crear cotización",
      en: "Create Quotation",
    },
    CREATE_STAFF: {
      zh: "👨‍💼 新增员工账号",
      es: "Nuevo empleado",
      en: "Create Staff",
    },
    DB_CLEANUP: {
      zh: "数据库清理",
      es: "Limpieza de base de datos",
      en: "Database Cleanup",
    },
    DEBT_COLLECTION: {
      zh: "客户还款销账",
      es: "Cobro de deuda",
      en: "Debt Collection",
    },
    DELETE_CLIENT: {
      zh: "删除客户档案",
      es: "Eliminar cliente",
      en: "Delete Client",
    },
    DELETE_EMPLOYEE: {
      zh: "删除员工",
      es: "Eliminar empleado",
      en: "Delete employee",
    },
    DELETE_EXPENSE: {
      zh: "删除费用",
      es: "Eliminar gasto",
      en: "Delete Expense",
    },
    DELETE_PART: {
      zh: "删除商品",
      es: "Eliminar producto",
      en: "Delete Product",
    },
    DELETE_PAYROLL_CONCEPT: {
      zh: "删除薪资概念",
      es: "Eliminar concepto de nómina",
      en: "Delete payroll concept",
    },
    DELETE_QUOTATION: {
      zh: "删除报价单",
      es: "Eliminar cotización",
      en: "Delete Quotation",
    },
    DELETE_STAFF: {
      zh: "🚫 删除员工账号",
      es: "Eliminar empleado",
      en: "Delete Staff",
    },
    EXPORT_AUDIT_LOGS: {
      zh: "导出审计日志",
      es: "Exportar registros de auditoría",
      en: "Export Audit Logs",
    },
    EXPORT_INTEGRITY_CHECK: {
      zh: "导出账实核对",
      es: "Exportar verificación de integridad",
      en: "Export Integrity Check",
    },
    EXPORT_CLIENTS: {
      zh: "导出客户",
      es: "Exportar clientes",
      en: "Export clients",
    },
    EXPORT_FINANCIAL: {
      zh: "导出财务报表",
      es: "Exportar informe financiero",
      en: "Export Financial Report",
    },
    EXPORT_LOW_STOCK: {
      zh: "导出低库存",
      es: "Exportar stock bajo",
      en: "Export low stock",
    },
    EXPORT_PARTS: {
      zh: "导出商品",
      es: "Exportar productos",
      en: "Export products",
    },
    EXPORT_REPORTS: {
      zh: "导出报表",
      es: "Exportar reportes",
      en: "Export reports",
    },
    EXPORT_TRANSACTIONS: {
      zh: "导出流水",
      es: "Exportar movimientos",
      en: "Export transactions",
    },
    FISCAL_DOCUMENT_REPRINTED: {
      zh: "补打税控票",
      es: "Reimpresión de factura fiscal",
      en: "Fiscal invoice reprinted",
    },
    FISCAL_INVOICE_FAILED: {
      zh: "税控开票失败",
      es: "Fallo al emitir factura fiscal",
      en: "Fiscal invoice failed",
    },
    FISCAL_INVOICE_ISSUED: {
      zh: "开具税控发票",
      es: "Factura fiscal emitida",
      en: "Fiscal invoice issued",
    },
    FISCAL_INVOICE_REQUESTED: {
      zh: "申请税控发票",
      es: "Solicitud de factura fiscal",
      en: "Fiscal invoice requested",
    },
    FISCAL_INVOICE_UNKNOWN: {
      zh: "税控结果未知",
      es: "Resultado fiscal desconocido",
      en: "Fiscal invoice unknown",
    },
    FISCAL_MANUAL_ENTERED: {
      zh: "人工回填税控号码",
      es: "Número fiscal registrado manualmente",
      en: "Fiscal number manually entered",
    },
    IMPORT_CLIENTS: {
      zh: "导入客户",
      es: "Importar clientes",
      en: "Import clients",
    },
    IMPORT_PARTS: {
      zh: "导入商品",
      es: "Importar productos",
      en: "Import products",
    },
    IMPORT_SUPPLIERS: {
      zh: "导入供应商",
      es: "Importar proveedores",
      en: "Import suppliers",
    },
    PAY_PAYROLL_ITEM: {
      zh: "发放薪资",
      es: "Pagar nómina del empleado",
      en: "Pay payroll item",
    },
    PAY_PAYROLL_SETTLEMENT: {
      zh: "发放结算",
      es: "Pagar liquidación",
      en: "Pay settlement",
    },
    POS_BELOW_COST_APPROVED: {
      zh: "批准低于成本销售",
      es: "Aprobar venta bajo costo",
      en: "Approve sale below cost",
    },
    POS_MANUAL_PRICE_APPROVED: {
      zh: "批准手工改价",
      es: "Aprobar precio manual",
      en: "Approve manual price",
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
    POS_REFUND_HIGH_VALUE_APPROVED: {
      zh: "批准大额退款",
      es: "Aprobar devolución de alto monto",
      en: "Approve high-value refund",
    },
    PURCHASE_PRICE_ANOMALY_APPROVED: {
      zh: "批准异常采购价",
      es: "Aprobar precio de compra atípico",
      en: "Approve abnormal purchase price",
    },
    PURCHASE_RECEIVE: {
      zh: "采购收货",
      es: "Recepción de compra",
      en: "Purchase receive",
    },
    RECEIVE_PURCHASE_ORDER: {
      zh: "采购收货入库",
      es: "Entrada de mercancía",
      en: "Receive PO",
    },
    REVERSE_PAYROLL_PAYMENT: {
      zh: "冲正薪资发放",
      es: "Reversar pago de nómina",
      en: "Reverse payroll payment",
    },
    REVERSE_PAYROLL_SETTLEMENT_PAYMENT: {
      zh: "冲正结算发放",
      es: "Reversar pago de liquidación",
      en: "Reverse settlement payment",
    },
    SHIFT_AUTO_DAILY: {
      zh: "自动开日班",
      es: "Apertura automática de caja diaria",
      en: "Automatic daily shift open",
    },
    SHIFT_AUTO_OPEN: {
      zh: "自动开班",
      es: "Apertura automática de turno",
      en: "Automatic shift open",
    },
    SHIFT_CASH_MOVEMENT: {
      zh: "现金收支",
      es: "Movimiento de efectivo",
      en: "Cash movement",
    },
    SHIFT_CLOSE: {
      zh: "交班/关账",
      es: "Cierre de turno",
      en: "Close shift",
    },
    SHIFT_HANDOVER: {
      zh: "交班结算",
      es: "Cierre de caja",
      en: "Shift Handover",
    },
    SHIFT_OPEN: {
      zh: "开班",
      es: "Apertura de turno",
      en: "Open shift",
    },
    SHIFT_OPENING_FLOAT: {
      zh: "登记开班备用金",
      es: "Fondo inicial del turno",
      en: "Opening float",
    },
    STOCK_AUDIT: {
      zh: "库存盘点",
      es: "Conteo de inventario",
      en: "Stock count",
    },
    STOCK_IN: {
      zh: "商品入库",
      es: "Ingreso de inventario",
      en: "Stock In",
    },
    SUPPLIER_PAYMENT: {
      zh: "供应商付款",
      es: "Pago a proveedor",
      en: "Supplier Payment",
    },
    UPDATE_BCV: {
      zh: "更新汇率",
      es: "Actualizar tasa BCV",
      en: "Update BCV Rate",
    },
    UPDATE_CLIENT: {
      zh: "修改客户档案",
      es: "Editar cliente",
      en: "Update Client",
    },
    UPDATE_EMPLOYEE: {
      zh: "修改员工",
      es: "Actualizar empleado",
      en: "Update employee",
    },
    UPDATE_EXPENSE: {
      zh: "修改费用",
      es: "Actualizar gasto",
      en: "Update Expense",
    },
    VOID_EXPENSE: {
      zh: "作废开支",
      es: "Anular gasto",
      en: "Void expense",
    },
    VOID_CLIENT_PAYMENT: {
      zh: "作废客户回款",
      es: "Anular cobro de cliente",
      en: "Void client payment",
    },
    CREATE_SUPPLIER: {
      zh: "创建供应商",
      es: "Crear proveedor",
      en: "Create supplier",
    },
    UPDATE_SUPPLIER: {
      zh: "修改供应商",
      es: "Actualizar proveedor",
      en: "Update supplier",
    },
    DELETE_SUPPLIER: {
      zh: "删除供应商",
      es: "Eliminar proveedor",
      en: "Delete supplier",
    },
    UPDATE_PARALELO: {
      zh: "更新平行汇率",
      es: "Actualizar tasa paralela",
      en: "Update parallel rate",
    },
    UPDATE_PART: {
      zh: "修改商品",
      es: "Actualizar producto",
      en: "Update Product",
    },
    LOW_MARGIN_PRICE: {
      zh: "低毛利保存",
      es: "Guardado con margen bajo",
      en: "Low-margin save",
    },
    INITIAL_STOCK_CORRECTED: {
      zh: "修正期初库存",
      es: "Corrección de carga inicial",
      en: "Initial stock corrected",
    },
    UPDATE_PAYROLL_CONCEPT: {
      zh: "修改薪资概念",
      es: "Actualizar concepto de nómina",
      en: "Update payroll concept",
    },
    UPDATE_PAYROLL_ITEMS: {
      zh: "修改薪资明细",
      es: "Actualizar renglones de nómina",
      en: "Update payroll items",
    },
    UPDATE_QUOTATION: {
      zh: "更新报价单",
      es: "Actualizar cotización",
      en: "Update Quotation",
    },
    UPDATE_SETTINGS: {
      zh: "更新公司配置",
      es: "Actualizar configuración",
      en: "Update Settings",
    },
    UPDATE_STAFF: {
      zh: "修改员工账号",
      es: "Actualizar empleado",
      en: "Update Staff",
    },
    UPDATE_STOCK: {
      zh: "库存进出变动",
      es: "Movimiento de stock",
      en: "Stock Movement",
    },
    UPSERT_PAYROLL_PROFILE: {
      zh: "保存薪资档案",
      es: "Guardar perfil salarial",
      en: "Save payroll profile",
    },
    VOID_PAYROLL_ADVANCE: {
      zh: "作废预支",
      es: "Anular anticipo",
      en: "Void payroll advance",
    },
    VOID_PAYROLL_SETTLEMENT: {
      zh: "作废结算",
      es: "Anular liquidación",
      en: "Void settlement",
    },
    LOGIN_SUCCESS: {
      zh: "登录成功",
      es: "Inicio de sesión exitoso",
      en: "Login success",
    },
    LOGOUT: {
      zh: "退出登录",
      es: "Cierre de sesión",
      en: "Logout",
    },
    LOGIN_FAILED: {
      zh: "登录失败",
      es: "Inicio de sesión fallido",
      en: "Login failed",
    },
    LOGIN_LOCKED: {
      zh: "登录已锁定",
      es: "Inicio de sesión bloqueado",
      en: "Login locked",
    },
    LOGIN_SUPERADMIN_DENIED: {
      zh: "拒绝超级管理员非本机登录",
      es: "Inicio de sesión de superadmin rechazado",
      en: "Superadmin login denied",
    },
    RESET_ADMIN_PASSWORD: {
      zh: "重置管理员密码",
      es: "Restablecer contraseña de administrador",
      en: "Reset admin password",
    },
    CHANGE_PASSWORD: {
      zh: "修改密码",
      es: "Cambiar contraseña",
      en: "Change password",
    },
    SETUP_ADMIN: {
      zh: "初始化超级管理员",
      es: "Inicializar administrador",
      en: "Setup admin",
    },
    BACKFILL_TAX_DATA: {
      zh: "回填税务数据",
      es: "Rellenar datos fiscales",
      en: "Backfill tax data",
    },
    BIND_FISCAL_TERMINAL: {
      zh: "绑定税务终端",
      es: "Vincular terminal fiscal",
      en: "Bind fiscal terminal",
    },
    UNBIND_FISCAL_TERMINAL: {
      zh: "解绑税务终端",
      es: "Desvincular terminal fiscal",
      en: "Unbind fiscal terminal",
    },
    BULK_CREATE_PARTS: {
      zh: "批量创建商品",
      es: "Creación masiva de productos",
      en: "Bulk create products",
    },
    CREATE_PART: {
      zh: "创建商品",
      es: "Crear producto",
      en: "Create product",
    },
    DELETE_FISCAL_AGENT: {
      zh: "删除税务代理",
      es: "Eliminar agente fiscal",
      en: "Delete fiscal agent",
    },
    ROTATE_AGENT_KEY: {
      zh: "轮换代理密钥",
      es: "Rotar clave del agente",
      en: "Rotate agent key",
    },
    EXPORT_TAX_BOOK: {
      zh: "导出税务账簿",
      es: "Exportar libro fiscal",
      en: "Export tax book",
    },
    GENERATE_TAX_BOOK: {
      zh: "生成税务账簿",
      es: "Generar libro fiscal",
      en: "Generate tax book",
    },
    REISSUE_TAX_BOOK: {
      zh: "重新签发税务账簿",
      es: "Reemitir libro fiscal",
      en: "Reissue tax book",
    },
    LOCK_TAX_BOOK: {
      zh: "锁定税务账簿",
      es: "Bloquear libro fiscal",
      en: "Lock tax book",
    },
    IMPORT_WITHHOLDINGS: {
      zh: "导入预扣税",
      es: "Importar retenciones",
      en: "Import withholdings",
    },
    RECORD_WITHHOLDING: {
      zh: "登记预扣税",
      es: "Registrar retención",
      en: "Record withholding",
    },
    RECEIVE_WITHHOLDING_INTEGRATION: {
      zh: "接收预扣税集成",
      es: "Recibir integración de retenciones",
      en: "Receive withholding integration",
    },
    IMPORT_Z_REPORTS: {
      zh: "导入 Z 报表",
      es: "Importar reportes Z",
      en: "Import Z reports",
    },
    RECORD_Z_REPORT: {
      zh: "登记 Z 报表",
      es: "Registrar reporte Z",
      en: "Record Z report",
    },
    UPDATE_TAX_PROFILE: {
      zh: "更新税务资料",
      es: "Actualizar perfil fiscal",
      en: "Update tax profile",
    },
};

const actionOptions = Object.keys(ACTION_LABELS);

// 将动作代码翻译成业务术语
const getActionLabel = (code) => {
  if (!code) return "-";
  const item = ACTION_LABELS[code];
  if (item) return item[currentLang.value] || item.es;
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
    system: localize("Sistema"),
    unknown: localize("Desconocido"),
  };
  return labels[role] || role || "-";
};

// ── 变更前后 ───────────────────────────────────────────────
const detailVisible = ref(false);
const detailLog = ref(null);

function parseSnapshot(raw) {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

function hasSnapshot(log) {
  return Boolean(parseSnapshot(log?.before_json) || parseSnapshot(log?.after_json));
}

function prettifyValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.length ? value.join(", ") : "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

const detailColumns = computed(() => [
  {
    key: "field",
    label: tExt.value.fieldHeader,
    headerClass: "w-1/4 px-3",
    cellClass: "px-3 align-top",
  },
  {
    key: "before",
    label: tExt.value.beforeHeader,
    headerClass: "w-[37.5%] px-3",
    cellClass: "px-3 align-top",
  },
  {
    key: "after",
    label: tExt.value.afterHeader,
    headerClass: "w-[37.5%] px-3",
    cellClass: "px-3 align-top",
  },
]);

const detailRows = computed(() => {
  const before = parseSnapshot(detailLog.value?.before_json) || {};
  const after = parseSnapshot(detailLog.value?.after_json) || {};
  const fields = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  return fields.map((field) => ({
    field,
    before: prettifyValue(before[field]),
    after: prettifyValue(after[field]),
  }));
});

function openLogDetail(log) {
  detailLog.value = log;
  detailVisible.value = true;
}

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
  if (code === "LOW_MARGIN_PRICE") {
    return "bg-warning/10 text-warning border-transparent";
  }
  if (code === "INITIAL_STOCK_CORRECTED") {
    return "bg-accent/10 text-accent border-transparent";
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

const logColumns = computed(() => [
  { key: 'id', label: tExt.value.colId, headerClass: 'px-3 w-16', cellClass: 'px-3' },
  { key: 'username', label: tExt.value.colUser, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'role', label: tExt.value.colRole, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'action', label: tExt.value.colAction, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'details', label: tExt.value.colDetails, headerClass: 'px-3', cellClass: 'px-3 max-w-[260px]' },
  { key: 'created_at', label: tExt.value.colTime, headerClass: 'px-3 text-right whitespace-nowrap', cellClass: 'px-3 min-w-[104px] text-right whitespace-nowrap', align: 'right' },
])

// 服务端分页：每页 10 条，筛选条件全部交给后端，总页数按 total 计算。
const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedLogs,
  rangeStart,
  rangeEnd,
  goToPage,
} = usePagedList(logsList, { pageSize: 10, total: totalCount });

const { exportAuditLogs } = useExports();

let fetchSeq = 0;
let filterTimer = null;

const fetchLogs = async () => {
  const seq = ++fetchSeq;
  loading.value = true;
  try {
    const params = new URLSearchParams({
      skip: String((currentPage.value - 1) * pageSize),
      limit: String(pageSize),
    });
    const q = filterUsername.value.trim();
    if (q) params.set("q", q);
    if (filterRole.value) params.set("role", filterRole.value);
    if (filterAction.value) params.set("action", filterAction.value);
    if (filterStart.value) params.set("start_date", filterStart.value);
    if (filterEnd.value) params.set("end_date", filterEnd.value);
    const res = await apiFetch(`/api/audit-logs?${params.toString()}`);
    if (!res.ok) return;
    const resData = await res.json();
    if (seq !== fetchSeq) return;
    if (Array.isArray(resData)) {
      logsList.value = resData;
      totalCount.value = resData.length;
    } else if (resData && Array.isArray(resData.data)) {
      logsList.value = resData.data;
      totalCount.value = Number(resData.total ?? resData.data.length) || 0;
      const maxPage = Math.max(1, Math.ceil(totalCount.value / pageSize));
      if (currentPage.value > maxPage) {
        currentPage.value = maxPage;
        void fetchLogs();
      }
    } else {
      logsList.value = [];
      totalCount.value = 0;
    }
  } catch (e) {
    console.error("获取审计日志失败:", e);
  } finally {
    if (seq === fetchSeq) loading.value = false;
  }
};

const changePage = (page) => {
  goToPage(page);
  fetchLogs();
};

// 导出走后端 /api/export/audit-logs：由后端写 EXPORT_AUDIT_LOGS 留痕、做 CSV
// 公式注入防护，并导出当前筛选条件下的全部记录（不受列表每页 500 条限制）。
const exportAuditLogsCsv = async () => {
  if (totalCount.value === 0) {
    showWarning(t.value.messages?.exportEmptyError || tExt.value.emptyExport);
    return;
  }
  if (exporting.value) return;
  exporting.value = true;
  try {
    const ok = await exportAuditLogs({
      format: "csv",
      lang: currentLang.value,
      q: filterUsername.value.trim(),
      role: filterRole.value,
      action: filterAction.value,
      startDate: filterStart.value,
      endDate: filterEnd.value,
    });
    if (ok) fetchLogs();
  } finally {
    exporting.value = false;
  }
};

function scheduleReload(delay = 0) {
  if (filterTimer) clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    filterTimer = null;
    currentPage.value = 1;
    fetchLogs();
  }, delay);
}

// 用户名搜索防抖 300ms；角色、动作、日期改完即查。
watch(filterUsername, () => scheduleReload(300));
watch([filterRole, filterAction, filterStart, filterEnd], () => scheduleReload(0));

const resetFilters = () => {
  filterUsername.value = "";
  filterRole.value = "";
  filterAction.value = "";
  filterStart.value = "";
  filterEnd.value = "";
  scheduleReload(0);
};

onMounted(() => {
  fetchLogs();
});

onBeforeUnmount(() => {
  if (filterTimer) clearTimeout(filterTimer);
});
</script>
