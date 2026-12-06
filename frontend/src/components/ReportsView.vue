<!-- src/components/ReportsView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 一级导航：与 Inventarios / Compras 共用 AppSegmented，尺寸和选中态保持一致 -->
    <div class="flex flex-wrap items-center justify-between gap-3 pb-2">
      <AppSegmented
        :model-value="currentSection"
        :items="reportTabItems"
        size="md"
        :aria-label="$tv('Secciones de reportes')"
        @update:model-value="selectSection"
      />
      <AppButton
        variant="primary"
        size="md"
        :icon="Layers"
        :disabled="isLoading || !canExportAll"
        :title="text.exportAllTitle"
        @click="openExportCenter"
      >
        {{ text.exportAll }}
      </AppButton>
    </div>

    <div v-if="sectionReports.length" class="flex flex-wrap items-center justify-between gap-3">
      <AppSegmented
        :model-value="currentReport"
        :items="subreportItems"
        size="sm"
        :aria-label="$tv('Subreportes')"
        @update:model-value="selectSubreport"
      />
      <div v-if="isProductsReport" class="flex items-center gap-2">
        <span class="text-[11px] text-muted">{{ text.modeLabel }}:</span>
        <AppSegmented
          :model-value="currentMode"
          :items="modeItems"
          size="sm"
          :aria-label="$tv('Modo de reporte')"
          @update:model-value="selectMode"
        />
      </div>
    </div>

    <!-- 统一工具条 -->
    <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4">
      <div class="flex min-w-0 flex-1 flex-wrap items-center gap-3">
        <div v-if="currentSection !== 'summary' && !isOverviewReport" class="w-full sm:w-[260px]">
          <BaseSearchInput
            v-model="search"
            :placeholder="text.searchPlaceholder"
            @search="handleSearch"
          />
        </div>
        <template v-for="filter in filterDefs" :key="filter.key">
          <div class="w-full sm:w-[190px]">
            <BaseSelect
              :model-value="activeFilters[filter.key] || ''"
              :options="filterSelectOptions(filter)"
              :placeholder="filterText(filter.all_label)"
              searchable
              clearable
              size="md"
              @update:model-value="onFilterChange(filter.key, $event)"
            />
          </div>
        </template>
        <template v-if="showDateRange">
          <BaseDateRange
            :start-date="startDate"
            :end-date="endDate"
            :include-all="false"
            :clearable="false"
            test-id="report-date-range"
            @update:startDate="onStartDate"
            @update:endDate="onEndDate"
            @change="handleDateChange"
          />
          <AppButton variant="secondary" size="md" @click="setToday">
            {{ $tv("Hoy") }}
          </AppButton>
          <!-- 税务台账按整月申报：一键铺满本月，不用再点日历两天 -->
          <AppButton
            v-if="isTaxBook"
            variant="secondary"
            size="md"
            data-testid="report-full-month"
            :title="$tv('Del 1 del mes al último día')"
            @click="setFullMonth"
          >
            {{ $tv("Mes completo") }}
          </AppButton>
        </template>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <AppButton
          variant="secondary"
          size="md"
          :icon="Download"
          :disabled="isLoading || !currentSection || !canExportCurrent"
          :title="text.exportCurrentTitle"
          @click="currentExportVisible = true"
        >
          {{ text.exportCurrent }}
        </AppButton>
      </div>
    </div>

    <div v-if="loadError" class="flex items-center justify-between gap-4 rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
      <span>{{ loadError }}</span>
      <AppButton variant="secondary" size="sm" @click="loadReport(false)">{{ text.retry }}</AppButton>
    </div>

    <div
      v-if="currentSection !== 'summary' && hasMissingMargin"
      class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/5 px-4 py-2.5 text-[11px] leading-relaxed text-warning"
    >
      <Info :size="13" class="mt-0.5 shrink-0" />
      <span>{{ text.marginMissing }}</span>
    </div>

    <!-- 汇总 -->
    <div v-if="currentSection === 'summary'" class="space-y-4">
      <div class="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <div
          v-for="card in summaryCards"
          :key="card.key"
          class="rounded-xl border border-line/80 bg-surface px-4 py-3 shadow-xs"
        >
          <p class="text-[11px] font-semibold uppercase tracking-wide text-muted">{{ card.label }}</p>
          <p class="mt-1 text-xl font-black tabular-nums" :class="card.tone">{{ card.value }}</p>
          <p class="mt-0.5 text-[11px] text-muted">{{ card.sub }}</p>
        </div>
      </div>
      <div
        v-if="Number(summary.cost_missing_count || 0) > 0"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/5 px-4 py-2.5 text-[11px] leading-relaxed text-warning"
      >
        <Info :size="13" class="mt-0.5 shrink-0" />
        <span>{{ text.costIncomplete.replace("{n}", String(summary.cost_missing_count)) }}</span>
      </div>
      <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <div class="flex items-center justify-between border-b border-line/60 px-4 py-3">
          <h2 class="text-sm font-bold text-primary">{{ text.topProducts }}</h2>
          <span class="text-[11px] text-muted">{{ text.topProductsHint }}</span>
        </div>
        <BaseTable
          v-if="topProductRows.length"
          embedded
          :columns="topProductColumns"
          :data="topProductRows"
          row-key="id"
          min-width="min-w-[620px]"
        />
        <div v-else class="px-4 py-10 text-center text-xs text-muted">{{ text.noTopProducts }}</div>
      </div>
    </div>

    <!-- Ventas / Caja 概览 -->
    <div v-else-if="isOverviewReport" class="space-y-4">
      <div v-if="scopeNote" class="flex items-start gap-2 rounded-xl border border-line/60 bg-surface-raised/50 px-4 py-2.5 text-[11px] leading-relaxed text-muted">
        <Info :size="13" class="mt-0.5 shrink-0" />
        <span>{{ scopeNote }}</span>
      </div>
      <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <div class="flex items-center justify-between border-b border-line/60 px-4 py-3">
          <h2 class="text-sm font-bold text-primary">{{ text.topProducts }}</h2>
          <span class="text-[11px] text-muted">{{ text.topProductsHint }}</span>
        </div>
        <BaseTable
          v-if="topProductRows.length"
          embedded
          :columns="topProductColumns"
          :data="topProductRows"
          row-key="id"
          min-width="min-w-[620px]"
        />
        <div v-else class="px-4 py-10 text-center text-xs text-muted">{{ text.noTopProducts }}</div>
      </div>
    </div>

    <!-- 明细表 -->
    <div
      v-if="currentSection !== 'summary' && !isOverviewReport"
      class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs"
    >
      <div v-if="scopeNote" class="flex items-start gap-2 border-b border-line/60 bg-surface-raised/50 px-4 py-2.5 text-[11px] leading-relaxed text-muted">
        <Info :size="13" class="mt-0.5 shrink-0" />
        <span>{{ scopeNote }}</span>
      </div>

      <div v-if="isLoading && !hasLoaded" class="space-y-3 p-4">
        <div v-for="n in 6" :key="n" class="h-9 animate-pulse rounded-md bg-surface-raised" />
      </div>

      <BaseTable
        v-else
        embedded
        :columns="tableColumns"
        :data="dataRows"
        row-key="id"
        :min-width="tableMinWidth"
        :empty-text="text.noData"
        @row-click="handleReportRowClick"
      >
        <template
          v-for="col in tableColumns"
          :key="'cell-' + col.key"
          v-slot:[`cell-${col.key}`]="{ row }"
        >
          <!-- 超限/超期这类风险标记用标签，比 Si/No 更容易一眼扫到；
               点标签等于点行，直接进对账单/未付单据。 -->
          <StatusBadge
            v-if="col.key === 'over_limit'"
            :type="row[col.key] ? 'danger' : 'gray'"
            dot
          >
            {{ row[col.key] ? $tv("Sobre límite") : $tv("Dentro del límite") }}
          </StatusBadge>
          <StatusBadge
            v-else-if="isStatusColumn(col)"
            :type="badgeType(col, row[col.key])"
          >
            {{ statusLabel(col, row[col.key]) }}
          </StatusBadge>
          <span
            v-else-if="col.kind === 'money'"
            class="font-mono tabular-nums"
            :class="[
              col.key === 'difference_usd' ? differenceClass(row[col.key]) : '',
              row.over_limit && (col.key === 'debt' || col.key === 'debt_usd') ? 'font-bold text-danger' : '',
            ]"
          >
            {{ formatMoney(row[col.key], col.key) }}
          </span>
          <span v-else-if="col.kind === 'int'" class="font-mono tabular-nums">
            {{ formatInt(row[col.key]) }}
          </span>
          <span v-else-if="col.kind === 'pct'" class="font-mono tabular-nums">
            {{ formatPct(row[col.key]) }}
          </span>
          <span v-else-if="col.kind === 'bool'" class="text-xs">
            {{ boolLabel(col, row[col.key]) }}
          </span>
          <span v-else :class="cellClass(col)">
            {{ formatText(col, row[col.key]) }}
          </span>
        </template>
      </BaseTable>

      <div
        v-if="totalItems.length"
        class="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-line/60 bg-surface-raised/30 px-4 py-3 text-xs text-muted"
      >
        <span v-for="item in totalItems" :key="item.key">
          {{ item.label }}:
          <strong class="ml-1 font-mono font-bold text-primary">{{ item.value }}</strong>
        </span>
      </div>

      <div v-if="!isLoading && total > pageSize">
        <BasePagination
          :currentPage="page"
          :totalPages="totalPages"
          :totalItems="total"
          :infoText="pageInfo"
          @change-page="changePage($event)"
        />
      </div>
    </div>

    <div class="flex items-center justify-end gap-2 text-[11px] text-muted">
      <span>{{ text.updatedAt }}: {{ stampText }}</span>
    </div>

    <PurchaseOrderModal
      :visible="purchaseModalVisible"
      :order-id="purchaseOrderId"
      @close="purchaseModalVisible = false"
    />

    <RecordDetailModal
      :visible="recordModalVisible"
      :title="recordModalTitle"
      :columns="tableColumns"
      :row="recordModalRow"
      @close="recordModalVisible = false"
    />

    <ClientStatementModal
      v-model:visible="clientStatementVisible"
      :client="selectedStatementClient"
      :statement-data="clientStatementData"
      :loading="clientStatementLoading"
      :t-ext="{ generatedTime: $tv('Generado') }"
      @download-pdf="downloadClientStatement"
      @print="printClientStatement"
    />

    <SupplierUnpaidDocsModal
      :visible="supplierDocsVisible"
      :supplier="supplierDocsSupplier"
      :data="supplierDocsData"
      :loading="supplierDocsLoading"
      @close="supplierDocsVisible = false"
    />

    <ExportDialog
      :visible="currentExportVisible"
      :title="text.exportCurrentTitle"
      :default-lang="lang"
      default-format="xlsx"
      :allowed-formats="currentExportFormats"
      @cancel="currentExportVisible = false"
      @confirm="handleCurrentExport"
    />
    <ReportExportCenter
      :visible="exportCenterVisible"
      :lang="lang"
      :start-date="startDate"
      :end-date="endDate"
      :default-targets="defaultExportTargets"
      :sections="exportSections"
      @cancel="exportCenterVisible = false"
      @confirm="handleExportCenter"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import {
  ChevronDown,
  Download,
  Info,
  Layers,
} from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { formatNumber, formatPercent } from "../utils/money";
import { apiDownload } from "../utils/download";
import { useI18n } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import StatusBadge from "./ui/StatusBadge.vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import ReportExportCenter from "./ReportExportCenter.vue";
import PurchaseOrderModal from "./reports/PurchaseOrderModal.vue";
import RecordDetailModal from "./reports/RecordDetailModal.vue";
import ClientStatementModal from "./ClientStatementModal.vue";
import SupplierUnpaidDocsModal from "./SupplierUnpaidDocsModal.vue";

const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const { showToast } = useNotifications();

const TABS = [
  { key: "summary", perms: ["financial:view"] },
  { key: "sales", perms: ["financial:view"] },
  { key: "sales_book", perms: ["financial:view"] },
  { key: "purchases_book", perms: ["financial:view"] },
  { key: "vat_summary", perms: ["financial:view"] },
  { key: "purchases", perms: ["procurement:view"] },
  { key: "cartera", perms: ["clients:view", "procurement:view"] },
];

const SECTION_REPORTS = {
  sales: [
    { key: "overview", defaultMode: "" },
    { key: "products", defaultMode: "resumido", modes: ["resumido", "detallado"] },
    { key: "daily", defaultMode: "" },
    { key: "sellers", defaultMode: "" },
    { key: "payments", defaultMode: "" },
    { key: "items", defaultMode: "" },
    { key: "refunds", defaultMode: "" },
    { key: "orders", defaultMode: "" },
  ],
  cartera: [
    { key: "clients", defaultMode: "", perms: ["clients:view"] },
    { key: "suppliers", defaultMode: "", perms: ["procurement:view"] },
  ],
};

const TEXT = {
  es: {
    tabs: {
      summary: "Resumen",
      sales: "Ventas",
      sales_book: "Libro de Ventas",
      purchases_book: "Libro de Compras",
      vat_summary: "Resumen IVA",
      purchases: "Compras",
      inventory: "Inventario",
      cartera: "Cartera",
      clients: "Clientes",
      suppliers: "Proveedores",
      cash: "Caja",
      expenses: "Gastos",
      audit: "Auditoría",
    },
    subreports: {
      overview: "Resumen",
      products: "Productos",
      daily: "Por día",
      sellers: "Por vendedor",
      payments: "Pagos",
      items: "Transacciones por producto",
      refunds: "Devoluciones",
      orders: "Órdenes",
      clients: "Cuentas por Cobrar",
      suppliers: "Cuentas por Pagar",
      sessions: "Sesiones",
      by_cashier: "Por cajero",
      audit: "Auditoría de caja",
    },
    modes: { resumido: "Resumido", detallado: "Detallado" },
    modeLabel: "Modo",
    searchPlaceholder: "Buscar en este reporte...",
    refresh: "Actualizar",
    exportCurrent: "Exportar vista",
    exportAll: "Exportar paquete",
    exportCurrentTitle: "Exportar la vista que está en pantalla",
    exportAllTitle: "Exportar el paquete completo del período",
    allCashiers: "Todos los cajeros",
    retry: "Reintentar",
    noData: "Sin registros para este filtro.",
    noTopProducts: "Sin ventas en el período seleccionado.",
    costIncomplete: "Costo incompleto: {n} línea(s) sin costo; el margen s/ costo no se calcula.",
    marginMissing: "Este reporte contiene filas sin costo; el margen s/ costo no se calcula.",
    topProducts: "Top 5 productos por ventas",
    topProductsHint: "Ordenado por monto vendido",
    updatedAt: "Actualizado",
    previous: "Anterior",
    next: "Siguiente",
    pageInfo: "Mostrando {start} a {end} de {total} registros",
    total: "Total",
    yes: "Sí",
    no: "No",
    active: "Activo",
    inactive: "Inactivo",
    overLimit: "Sobre límite",
    withinLimit: "Dentro del límite",
    exportStarted: "Exportación iniciada.",
    exportFailed: "No se pudo exportar.",
    cards: {
      revenue_net: "Ingresos netos",
      gross_profit: "Utilidad bruta",
      net_profit: "Utilidad neta",
      orders: "Órdenes",
      ar: "Cuentas por cobrar",
      ap: "Cuentas por pagar",
      inventory_cost: "Inventario a costo",
      low_stock: "Stock bajo",
    },
    cardSub: {
      revenue_total: "Total facturado",
      margin: "Margen sobre costo",
      expenses: "Gastos del período",
      avg_ticket: "Venta promedio",
      ar: "Saldo actual de clientes",
      ap: "Saldo actual de proveedores",
      inventory_retail: "Valor a venta",
      low_stock: "Productos con stock ≤ 5",
    },
    topProduct: "Producto",
    qty: "Cant.",
    amount: "Monto (USD)",
  },
  zh: {
    tabs: {
      summary: "汇总",
      sales: "销售",
      sales_book: "销售台账",
      purchases_book: "采购台账",
      vat_summary: "IVA 汇总",
      purchases: "采购",
      inventory: "库存",
      cartera: "往来账",
      clients: "客户",
      suppliers: "供应商",
      cash: "收银",
      expenses: "支出",
      audit: "审计",
    },
    subreports: {
      overview: "概览",
      products: "商品",
      daily: "按日",
      sellers: "销售员",
      payments: "支付",
      items: "商品明细",
      refunds: "退款",
      orders: "订单明细",
      clients: "应收账款",
      suppliers: "应付账款",
      sessions: "关班记录",
      by_cashier: "按收银员",
      audit: "收银审计",
    },
    modes: { resumido: "汇总", detallado: "明细" },
    modeLabel: "模式",
    searchPlaceholder: "搜索当前报表...",
    refresh: "刷新",
    exportCurrent: "导出当前视图",
    exportAll: "导出数据包",
    exportCurrentTitle: "导出屏幕上这一张表",
    exportAllTitle: "导出本期的整套报表包",
    allCashiers: "所有收银员",
    retry: "重试",
    noData: "当前筛选条件下没有记录。",
    noTopProducts: "所选期间没有销售数据。",
    costIncomplete: "成本不完整：{n} 行未录入成本，成本加成率不计算。",
    marginMissing: "本报表包含未录成本的行，成本加成率不计算。",
    topProducts: "销量前 5 商品",
    topProductsHint: "按销售金额排序",
    updatedAt: "更新时间",
    previous: "上一页",
    next: "下一页",
    pageInfo: "正在显示第 {start} 至 {end} 条，共 {total} 条记录",
    total: "合计",
    yes: "是",
    no: "否",
    active: "启用",
    inactive: "停用",
    overLimit: "超额",
    withinLimit: "额度内",
    exportStarted: "已开始导出。",
    exportFailed: "导出失败。",
    cards: {
      revenue_net: "净营收",
      gross_profit: "毛利润",
      net_profit: "净利润",
      orders: "订单数",
      ar: "应收账款",
      ap: "应付账款",
      inventory_cost: "库存成本",
      low_stock: "低库存",
    },
    cardSub: {
      revenue_total: "含税总额",
      margin: "成本加成率",
      expenses: "本期支出",
      avg_ticket: "平均客单价",
      ar: "客户当前欠款",
      ap: "供应商当前欠款",
      inventory_retail: "零售价值",
      low_stock: "库存 ≤ 5 的商品",
    },
    topProduct: "商品",
    qty: "数量",
    amount: "金额（USD）",
  },
  en: {
    tabs: {
      summary: "Summary",
      sales: "Sales",
      sales_book: "Sales Book",
      purchases_book: "Purchases Book",
      vat_summary: "VAT Summary",
      purchases: "Purchases",
      inventory: "Inventory",
      cartera: "Receivables / Payables",
      clients: "Clients",
      suppliers: "Suppliers",
      cash: "Cash Register",
      expenses: "Expenses",
      audit: "Audit Log",
    },
    subreports: {
      overview: "Overview",
      products: "Products",
      daily: "By Day",
      sellers: "By Seller",
      payments: "Payments",
      items: "Product Detail",
      refunds: "Refunds",
      orders: "Orders",
      clients: "Accounts Receivable",
      suppliers: "Accounts Payable",
      sessions: "Sessions",
      by_cashier: "By Cashier",
      audit: "Cash Audit",
    },
    modes: { resumido: "Summary", detallado: "Detailed" },
    modeLabel: "Mode",
    searchPlaceholder: "Search this report...",
    refresh: "Refresh",
    exportCurrent: "Export view",
    exportAll: "Export package",
    exportCurrentTitle: "Export the view on screen",
    exportAllTitle: "Export the full package for the period",
    allCashiers: "All cashiers",
    retry: "Retry",
    noData: "No records for this filter.",
    noTopProducts: "No sales in the selected period.",
    costIncomplete: "Incomplete cost: {n} line(s) without cost; markup is not calculated.",
    marginMissing: "This report contains rows without cost; markup is not calculated.",
    topProducts: "Top 5 Products by Sales",
    topProductsHint: "Sorted by sold amount",
    updatedAt: "Updated",
    previous: "Previous",
    next: "Next",
    pageInfo: "Showing {start} to {end} of {total} records",
    total: "Total",
    yes: "Yes",
    no: "No",
    active: "Active",
    inactive: "Inactive",
    overLimit: "Over limit",
    withinLimit: "Within limit",
    exportStarted: "Export started.",
    exportFailed: "Export failed.",
    cards: {
      revenue_net: "Net Revenue",
      gross_profit: "Gross Profit",
      net_profit: "Net Profit",
      orders: "Orders",
      ar: "Accounts Receivable",
      ap: "Accounts Payable",
      inventory_cost: "Inventory at Cost",
      low_stock: "Low Stock",
    },
    cardSub: {
      revenue_total: "Total billed",
      margin: "Markup on cost",
      expenses: "Period expenses",
      avg_ticket: "Average ticket",
      ar: "Current client balance",
      ap: "Current supplier balance",
      inventory_retail: "Retail value",
      low_stock: "Items with stock ≤ 5",
    },
    topProduct: "Product",
    qty: "Qty.",
    amount: "Amount (USD)",
  },
};

const text = computed(() => TEXT[currentLang.value] || TEXT.es);
const lang = computed(() => currentLang.value || "es");
const locale = computed(() =>
  lang.value === "zh" ? "zh-CN" : lang.value === "en" ? "en-US" : "es-VE",
);

const hasAnyPermission = (perms) => perms.some((permission) => hasPermission(permission));
const canExportAll = computed(
  () => hasPermission("data:cost_view") && hasPermission("data:profit_view"),
);
const canExportCurrent = computed(() => {
  const section = dataSection.value;
  if (["summary", "sales", "cash"].includes(section))
    return hasPermission("data:cost_view") && hasPermission("data:profit_view");
  if (["purchases", "inventory"].includes(section))
    return hasPermission("data:cost_view");
  return true;
});

const availableTabs = computed(() => TABS.filter((tab) => hasAnyPermission(tab.perms)));
const reportTabItems = computed(() =>
  availableTabs.value.map((tab) => ({
    value: tab.key,
    label: text.value.tabs[tab.key] || tab.key,
    testId: `report-tab-${tab.key}`,
  })),
);

const currentSection = ref("summary");
const currentReport = ref("");
const currentMode = ref("");
const dataSection = computed(() => {
  if (currentSection.value !== "cartera") return currentSection.value;
  return currentReport.value === "suppliers" ? "suppliers" : "clients";
});
const DATE_FILTER_SECTIONS = new Set([
  "summary",
  "sales",
  "sales_book",
  "purchases_book",
  "vat_summary",
  "purchases",
  "cash",
  "expenses",
  "audit",
]);
const TAX_BOOKS = new Set(["sales_book", "purchases_book", "vat_summary"]);
// 用 currentSection 判断：切到 Cartera 时 dataSection 会变成 clients/suppliers
const isTaxBook = computed(() => TAX_BOOKS.has(currentSection.value));

const showDateRange = computed(() => DATE_FILTER_SECTIONS.has(dataSection.value));
const startDate = ref(monthStart());
const endDate = ref(todayIso());
const search = ref("");
const filterDefs = ref([]);
const activeFilters = ref({});
const remoteCatalog = ref({});
const purchaseModalVisible = ref(false);
const purchaseOrderId = ref(null);
const recordModalVisible = ref(false);
const recordModalTitle = ref("");
const recordModalRow = ref(null);
const clientStatementVisible = ref(false);
const clientStatementLoading = ref(false);
const clientStatementData = ref(null);
const selectedStatementClient = ref(null);
const supplierDocsVisible = ref(false);
const supplierDocsLoading = ref(false);
const supplierDocsData = ref(null);
const supplierDocsSupplier = ref(null);
const page = ref(1);
const pageSize = 50;
const isLoading = ref(false);
const hasLoaded = ref(false);
const loadError = ref("");
const updatedAt = ref("");
const stampText = computed(() => {
  const raw = updatedAt.value;
  if (!raw) return "—";
  const d = new Date(String(raw).replace(" ", "T"));
  if (Number.isNaN(d.getTime())) return raw;
  const loc = currentLang.value === "zh" ? "zh-CN" : currentLang.value === "en" ? "en-US" : "es-VE";
  return d.toLocaleString(loc, { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
});
const data = ref({
  columns: [],
  rows: [],
  totals: {},
  summary: {},
  top_products: [],
  kpis: [],
  report: "",
  mode: "",
  total: 0,
  scope_note: "",
});
const currentExportVisible = ref(false);
const exportCenterVisible = ref(false);
let requestSeq = 0;

function filterText(value) {
  if (!value) return "";
  if (typeof value === "string") return value;
  return value[lang.value] || value.es || Object.values(value)[0] || "";
}

function filterSelectOptions(filter) {
  const current = activeFilters.value[filter.key] || "";
  const options = [
    { label: filterText(filter.all_label), value: "" },
    ...(filter.options || []),
  ];
  if (current && !options.some((option) => option.value === current)) {
    options.push({ label: current, value: current });
  }
  return options;
}

const currentTab = computed(() => availableTabs.value.find((tab) => tab.key === currentSection.value));
function reportsFor(section) {
  const remote = remoteCatalog.value[section];
  const source =
    Array.isArray(remote) && remote.length
      ? remote
      : SECTION_REPORTS[section] || [];
  return source.filter((report) => !report.perms || hasAnyPermission(report.perms));
}
const sectionReports = computed(() => reportsFor(currentSection.value));
const subreportItems = computed(() =>
  sectionReports.value.map((report) => ({
    value: report.key,
    label: report.title || text.value.subreports?.[report.key] || report.key,
    testId: `report-subtab-${report.key}`,
  })),
);
const modeItems = computed(() =>
  ["resumido", "detallado"].map((mode) => ({
    value: mode,
    label: text.value.modes?.[mode] || mode,
  })),
);
const exportSections = computed(() => {
  const sections = [];
  for (const tab of availableTabs.value) {
    if (tab.key === "cartera") {
      for (const report of reportsFor("cartera")) {
        sections.push({
          key: report.key,
          label: text.value.subreports?.[report.key] || report.key,
          reports: [],
        });
      }
      continue;
    }
    sections.push({
      key: tab.key,
      label: text.value.tabs[tab.key],
      reports: reportsFor(tab.key).map((report) => ({
        key: report.key,
        label: report.title || text.value.subreports?.[report.key] || report.key,
      })),
    });
  }
  return sections;
});
const currentExportSection = computed(() => dataSection.value);
const defaultExportTargets = computed(() => {
  if (!currentSection.value) return [];
  if (isAnalysisSection.value && currentReport.value) {
    return [`${currentSection.value}:${currentReport.value}`];
  }
  return [currentExportSection.value];
});
const currentReportDef = computed(() =>
  sectionReports.value.find((report) => report.key === currentReport.value),
);
const isAnalysisSection = computed(() =>
  ["sales", "cash"].includes(currentSection.value),
);
const isDetailReport = computed(() =>
  ["orders", "sessions"].includes(currentReport.value),
);
const isOverviewReport = computed(() => currentReport.value === "overview");
const isProductsReport = computed(() => currentReport.value === "products");
const tableColumns = computed(() =>
  (data.value.columns || []).map((col) => ({
    ...col,
    headerClass: "px-2 whitespace-nowrap",
    cellClass: col.key === "details" ? "px-2 max-w-[360px] truncate" : col.kind === "code" ? "px-2 whitespace-nowrap" : "px-2",
  })),
);
const dataRows = computed(() => data.value.rows || []);
const total = computed(() => Number(data.value.total || 0));
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)));
const scopeNote = computed(() => data.value.scope_note || "");

const currentExportFormats = computed(() =>
  ["summary", "sales", "sales_book", "purchases_book", "vat_summary", "purchases"].includes(currentExportSection.value)
    ? ["xlsx", "csv", "pdf"]
    : ["xlsx", "csv"],
);
const tableMinWidth = computed(() => {
  const count = tableColumns.value.length;
  if (count >= 14) return "min-w-[1480px]";
  if (count >= 10) return "min-w-[1120px]";
  if (count >= 7) return "min-w-[980px]";
  return "min-w-[720px]";
});

function pad(n) {
  return String(n).padStart(2, "0");
}
function todayIso() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
}
function monthStart() {
  const iso = todayIso();
  return `${iso.slice(0, 7)}-01`;
}

watch(currentLang, () => {
  if (currentSection.value) {
    loadCatalog(currentSection.value);
    loadReport(false);
  }
});

watch(availableTabs, (tabs) => {
  if (tabs.length && !tabs.some((tab) => tab.key === currentSection.value)) {
    currentSection.value = tabs[0].key;
    resetSubreport(currentSection.value);
    loadCatalog(currentSection.value);
    loadReport(true);
  }
});

onMounted(() => {
  const first = availableTabs.value[0];
  if (first) {
    currentSection.value = first.key;
    resetSubreport(first.key);
    loadCatalog(first.key);
  }
  loadReport(true);
});

async function loadCatalog(section) {
  if (!section || section === "cartera") return;
  try {
    const res = await apiFetch(
      `/api/reports/center/${section}/reports?lang=${lang.value}`,
    );
    if (!res.ok) return;
    const payload = await res.json();
    const reports = (payload.reports || []).map((report) => ({
      key: report.key,
      title: report.title,
      defaultMode: report.default_mode || "",
      modes: report.modes || [],
    }));
    if (!reports.length) return;
    remoteCatalog.value[section] = reports;
    if (
      currentSection.value === section &&
      !reports.some((report) => report.key === currentReport.value)
    ) {
      resetSubreport(section);
      loadReport(true);
    }
  } catch (_) {}
}

function resetSubreport(section) {
  const reports = reportsFor(section);
  const first = reports[0];
  currentReport.value = first?.key || "";
  currentMode.value = first?.defaultMode || "";
}

function selectSection(section) {
  if (currentSection.value === section) return;
  currentSection.value = section;
  resetSubreport(section);
  loadCatalog(section);
  page.value = 1;
  search.value = "";
  activeFilters.value = {};
  filterDefs.value = [];
  loadReport(true);
}

function selectSubreport(reportKey) {
  if (currentReport.value === reportKey) return;
  currentReport.value = reportKey;
  const definition = currentReportDef.value;
  currentMode.value = definition?.defaultMode || "";
  page.value = 1;
  search.value = "";
  loadReport(true);
}

function selectMode(mode) {
  if (currentMode.value === mode) return;
  currentMode.value = mode;
  page.value = 1;
  loadReport(true);
}

function handleSearch() {
  page.value = 1;
  loadReport(true);
}

function onStartDate(value) {
  startDate.value = value || "";
}
function onEndDate(value) {
  endDate.value = value || "";
}
function handleDateChange() {
  page.value = 1;
  loadReport(true);
}

function changePage(next) {
  if (next < 1 || next > totalPages.value) return;
  page.value = next;
  loadReport(false);
}

function handleReportRowClick(row) {
  if (!row) return;
  if (
    currentSection.value === "sales" &&
    currentReport.value === "sellers" &&
    row.operator
  ) {
    activeFilters.value = { ...activeFilters.value, operator: row.operator };
    selectSubreport("items");
    return;
  }
  if (currentSection.value === "purchases" && row.id) {
    purchaseOrderId.value = row.id;
    purchaseModalVisible.value = true;
    return;
  }
  if (dataSection.value === "clients" && row.id) {
    openClientStatement(row);
    return;
  }
  if (dataSection.value === "suppliers" && row.id) {
    openSupplierDocs(row);
  }
}

function openRecordDetail(row) {
  recordModalRow.value = row;
  recordModalTitle.value = `${text.value.tabs[currentSection.value] || ""} · ${
    row.order_no || row.po_no || row.name || row.id || ""
  }`;
  recordModalVisible.value = true;
}

async function openClientStatement(row) {
  selectedStatementClient.value = { id: row.id, name: row.name };
  clientStatementData.value = null;
  clientStatementVisible.value = true;
  clientStatementLoading.value = true;
  try {
    const [clientRes, statementRes] = await Promise.all([
      apiFetch(`/api/clients/${row.id}`),
      apiFetch(`/api/clients/${row.id}/statement-data`),
    ]);
    if (!clientRes.ok || !statementRes.ok) throw new Error("No se pudo cargar el estado de cuenta");
    selectedStatementClient.value = await clientRes.json();
    clientStatementData.value = await statementRes.json();
  } catch (err) {
    clientStatementVisible.value = false;
    showToast(err?.message || text.value.exportFailed, "error");
  } finally {
    clientStatementLoading.value = false;
  }
}

async function downloadClientStatement() {
  const clientId = selectedStatementClient.value?.id;
  if (!clientId) return;
  try {
    const res = await apiFetch(`/api/clients/${clientId}/statement`);
    if (!res.ok) throw new Error("No se pudo descargar el PDF");
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `estado_cuenta_${clientId}.pdf`;
    link.click();
    setTimeout(() => window.URL.revokeObjectURL(url), 60_000);
  } catch (err) {
    showToast(err?.message || text.value.exportFailed, "error");
  }
}

function printClientStatement() {
  window.print();
}

async function openSupplierDocs(row) {
  if (!hasAnyPermission(["financial:view", "procurement:pay"])) {
    openRecordDetail(row);
    return;
  }
  supplierDocsSupplier.value = row;
  supplierDocsData.value = null;
  supplierDocsVisible.value = true;
  supplierDocsLoading.value = true;
  try {
    const params = new URLSearchParams({ as_of: endDate.value || todayIso() });
    const res = await apiFetch(`/api/suppliers/aging-report?${params.toString()}`);
    if (!res.ok) throw new Error("No se pudo cargar el estado de cuenta del proveedor");
    const rows = await res.json();
    supplierDocsData.value = Array.isArray(rows)
      ? rows.find((item) => item.supplier_id === row.id) || null
      : null;
  } catch (err) {
    supplierDocsVisible.value = false;
    showToast(err?.message || text.value.exportFailed, "error");
  } finally {
    supplierDocsLoading.value = false;
  }
}

function setToday() {
  const iso = todayIso();
  startDate.value = iso;
  endDate.value = iso;
  handleDateChange();
}

function setFullMonth() {
  const today = todayIso();
  const [y, m] = today.split("-").map(Number);
  startDate.value = `${y}-${String(m).padStart(2, "0")}-01`;
  endDate.value = new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10);
  handleDateChange();
}

let filterSeq = 0;
async function loadFilters() {
  const section = dataSection.value;
  if (!section) return;
  const seq = ++filterSeq;
  try {
    const params = new URLSearchParams({ lang: lang.value });
    if (startDate.value) params.set("start_date", startDate.value);
    if (endDate.value) params.set("end_date", endDate.value);
    const res = await apiFetch(
      `/api/reports/center/${section}/filters?${params.toString()}`,
    );
    if (!res.ok || seq !== filterSeq) return;
    const payload = await res.json();
    const definitions = payload.filters || [];
    filterDefs.value = definitions;
    const next = {};
    for (const definition of definitions) {
      const current = activeFilters.value[definition.key];
      if (current) next[definition.key] = current;
    }
    activeFilters.value = next;
  } catch (_) {
    if (seq === filterSeq) {
      filterDefs.value = [];
      activeFilters.value = {};
    }
  }
}

function appendActiveFilters(params) {
  for (const [key, value] of Object.entries(activeFilters.value)) {
    if (value) params.set(key, value);
  }
}

function onFilterChange(key, value) {
  activeFilters.value = { ...activeFilters.value, [key]: value || "" };
  page.value = 1;
  loadReport(true);
}

watch(
  [dataSection, startDate, endDate, currentLang],
  loadFilters,
  { immediate: true },
);

async function loadReport(resetPage = false) {
  if (!currentSection.value) return;
  if (resetPage) page.value = 1;
  const section = dataSection.value;
  if (!section) return;
  const seq = ++requestSeq;
  isLoading.value = true;
  loadError.value = "";
  try {
    const params = new URLSearchParams({
      page: String(page.value),
      page_size: String(pageSize),
      lang: lang.value,
    });
    if (startDate.value) params.set("start_date", startDate.value);
    if (endDate.value) params.set("end_date", endDate.value);
    if (search.value.trim()) params.set("q", search.value.trim());
    appendActiveFilters(params);
    if (isAnalysisSection.value && currentReport.value && !isDetailReport.value) {
      params.set("report", currentReport.value);
      if (currentMode.value) params.set("mode", currentMode.value);
    }
    const res = await apiFetch(`/api/reports/center/${section}?${params.toString()}`);
    if (!res.ok) {
      let message = text.value.exportFailed;
      try {
        const body = await res.json();
        message = body.detail || message;
      } catch (_) {}
      throw new Error(message);
    }
    const payload = await res.json();
    if (seq !== requestSeq) return;
    data.value = {
      columns: payload.columns || [],
      rows: payload.rows || [],
      totals: payload.totals || {},
      summary: payload.summary || {},
      top_products: payload.top_products || [],
      kpis: payload.kpis || [],
      report: payload.report || "",
      mode: payload.mode || "",
      total: payload.total || 0,
      scope_note: payload.scope_note || "",
    };
    if (payload.mode) currentMode.value = payload.mode;
    updatedAt.value = payload.generated_at || "";
    hasLoaded.value = true;
  } catch (err) {
    if (seq !== requestSeq) return;
    loadError.value = err?.message || text.value.exportFailed;
  } finally {
    if (seq === requestSeq) isLoading.value = false;
  }
}

function formatInt(value) {
  if (value === null || value === undefined) return "—";
  return Number(value || 0).toLocaleString(locale.value, { maximumFractionDigits: 0 });
}

function formatMoney(value, key = "") {
  if (value === null || value === undefined) return "—";
  const number = Number(value || 0);
  const formatted = number.toLocaleString(locale.value, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  if (key === "bcv_rate_snapshot" || key === "bcv_rate" || key === "exchange_rate") {
    return formatted;
  }
  if (key === "amount") return formatted;
  if (key === "total_bs" || key.endsWith("_bs")) return `Bs. ${formatted}`;
  return `$${formatted}`;
}

function formatText(col, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (col.value_labels?.[value]) return col.value_labels[value];
  if (col.kind === "date") {
    return String(value).replace("T", " ").replace("Z", "").slice(0, 16);
  }
  return String(value);
}

function formatPct(value) {
  if (value === null || value === undefined || value === "") return "—";
  const rendered = formatNumber(value, 2);
  return `${currentLang.value === "es" ? rendered.replace(".", ",") : rendered}%`;
}



function boolLabel(col, value) {
  if (col.key === "over_limit") return value ? text.value.overLimit : text.value.withinLimit;
  if (col.key === "is_active") return value ? text.value.active : text.value.inactive;
  return value ? text.value.yes : text.value.no;
}

function isStatusColumn(col) {
  return ["order_status", "po_status", "payment_status"].includes(col.kind) ||
    (col.kind === "bool" && ["over_limit", "is_active"].includes(col.key));
}

function statusLabel(col, value) {
  if (col.kind === "bool") return boolLabel(col, value);
  return col.value_labels?.[value] ?? String(value ?? "—");
}

function badgeType(col, value) {
  if (col.kind === "order_status") {
    return { COMPLETED: "success", REFUNDED: "danger", PENDING: "warning", CANCELLED: "gray" }[value] || "gray";
  }
  if (col.kind === "po_status") {
    return { PENDING: "warning", PARTIALLY_RECEIVED: "warning", RECEIVED: "success", CANCELLED: "gray" }[value] || "gray";
  }
  if (col.kind === "payment_status") {
    return { PAID: "success", PARTIAL: "warning", UNPAID: "danger" }[value] || "gray";
  }
  if (col.kind === "bool") {
    if (col.key === "over_limit") return value ? "danger" : "gray";
    if (col.key === "is_active") return value ? "success" : "gray";
    return value ? "success" : "gray";
  }
  return "gray";
}

function differenceClass(value) {
  const number = Number(value || 0);
  if (number < 0) return "text-danger";
  if (number > 0) return "text-success";
  return "text-muted";
}

function cellClass(col) {
  if (col.key === "phone") return "font-mono text-xs whitespace-nowrap";
  if (col.kind === "code") return "font-mono text-xs";
  if (col.kind === "date") return "font-mono text-xs text-muted whitespace-nowrap";
  if (col.key === "details") return "max-w-[360px] truncate";
  return "";
}

const pageInfo = computed(() => {
  const start = total.value ? (page.value - 1) * pageSize + 1 : 0;
  const end = Math.min(page.value * pageSize, total.value);
  return text.value.pageInfo
    .replace("{start}", String(start))
    .replace("{end}", String(end))
    .replace("{total}", String(total.value));
});

const totalItems = computed(() => {
  const totals = data.value.totals || {};
  return tableColumns.value
    .filter((col) => totals[col.key] !== undefined)
    .map((col) => ({
      key: col.key,
      label: col.label,
      value: col.kind === "money" ? formatMoney(totals[col.key], col.key) : formatInt(totals[col.key]),
    }));
});

const summary = computed(() => data.value.summary || {});
const hasMissingMargin = computed(() => {
  const rows = data.value.rows || [];
  if (rows.some((row) => row && row.margin === null)) return true;
  return (data.value.kpis || []).some((kpi) => kpi.key === "margin" && kpi.value == null);
});

const summaryCards = computed(() => {
  const s = summary.value;
  const label = text.value.cards || {};
  const sub = text.value.cardSub || {};
  const money = (key, fallback = "—") =>
    s[key] == null ? fallback : formatMoney(Number(s[key]));
  const pct = (key) => (s[key] == null ? "—" : formatPercent(Number(s[key]), 1));
  return [
    {
      key: "revenue_net",
      label: label.revenue_net,
      value: money("revenue_net"),
      sub: `${sub.revenue_total}: ${money("revenue_total")}`,
      tone: "text-primary",
    },
    {
      key: "gross_profit",
      label: label.gross_profit,
      value: money("gross_profit"),
      sub: `${sub.margin}: ${pct("margin")}`,
      tone: "text-success",
    },
    {
      key: "net_profit",
      label: label.net_profit,
      value: money("net_profit"),
      sub: `${sub.expenses}: ${money("expenses")}`,
      tone: Number(s.net_profit || 0) < 0 ? "text-danger" : "text-primary",
    },
    {
      key: "orders",
      label: label.orders,
      value: formatInt(s.orders || 0),
      sub: `${sub.avg_ticket}: ${money("avg_ticket")}`,
      tone: "text-primary",
    },
    {
      key: "ar",
      label: label.ar,
      value: money("ar"),
      sub: sub.ar,
      tone: "text-warning",
    },
    {
      key: "ap",
      label: label.ap,
      value: money("ap"),
      sub: sub.ap,
      tone: "text-danger",
    },
    {
      key: "inventory_cost",
      label: label.inventory_cost,
      value: money("inventory_cost"),
      sub: `${sub.inventory_retail}: ${money("inventory_retail")}`,
      tone: "text-primary",
    },
    {
      key: "low_stock",
      label: label.low_stock,
      value: formatInt(s.low_stock || 0),
      sub: sub.low_stock,
      tone: Number(s.low_stock || 0) > 0 ? "text-warning" : "text-muted",
    },
  ].filter((card) => {
    if (["gross_profit", "net_profit"].includes(card.key))
      return hasPermission("data:profit_view");
    if (card.key === "inventory_cost") return hasPermission("data:cost_view");
    return true;
  });
});


const topProductColumns = computed(() => [
  { key: "name", label: text.value.topProduct },
  { key: "qty", label: text.value.qty, align: "right" },
  { key: "amount", label: text.value.amount, align: "right" },
]);

const topProductRows = computed(() =>
  (data.value.top_products || []).map((row, idx) => ({
    id: idx,
    oem: row.oem || "",
    name: row.name || row.oem || "—",
    qty: formatInt(row.qty),
    amount: formatMoney(row.amount),
  })),
);

async function handleCurrentExport({ lang: exportLang, format }) {
  currentExportVisible.value = false;
  await downloadReport(currentSection.value, exportLang, format);
}

function openExportCenter() {
  exportCenterVisible.value = true;
}

async function handleExportCenter({ targets, lang: exportLang, format, startDate: exportStart, endDate: exportEnd, mode: exportMode }) {
  exportCenterVisible.value = false;
  try {
    const params = new URLSearchParams({
      reports: targets,
      format,
      lang: exportLang,
    });
    if (exportStart) params.set("start_date", exportStart);
    if (exportEnd) params.set("end_date", exportEnd);
    if (exportMode) params.set("mode", exportMode);
    appendActiveFilters(params);
    const ok = await apiDownload(
      `/api/export/reportes?${params.toString()}`,
      `TOS_Reportes_Seleccion.${format}`,
    );
    if (ok) showToast(text.value.exportStarted, "success");
  } catch (err) {
    showToast(text.value.exportFailed, "error");
  }
}

async function downloadReport(section, exportLang, format) {
  try {
    const exportSection = section === "cartera" ? dataSection.value : section;
    const params = new URLSearchParams({
      section: exportSection,
      format,
      lang: exportLang,
    });
    if (startDate.value) params.set("start_date", startDate.value);
    if (endDate.value) params.set("end_date", endDate.value);
    if (exportSection !== "all" && search.value.trim()) params.set("q", search.value.trim());
    if (section === currentSection.value) appendActiveFilters(params);
    if (section === currentSection.value && isAnalysisSection.value && currentReport.value && !isDetailReport.value) {
      params.set("report", currentReport.value);
      if (currentMode.value) params.set("mode", currentMode.value);
    }
    const ok = await apiDownload(
      `/api/export/reportes?${params.toString()}`,
      `TOS_Reporte_${exportSection}.${format}`,
    );
    if (ok) showToast(text.value.exportStarted, "success");
  } catch (err) {
    showToast(text.value.exportFailed, "error");
  }
}
</script>


<style>
@media print {
  body * {
    visibility: hidden;
  }
  #statement-print-area,
  #statement-print-area * {
    visibility: visible;
  }
  #statement-print-area {
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    padding: 20px;
    background: white;
  }
}
</style>
