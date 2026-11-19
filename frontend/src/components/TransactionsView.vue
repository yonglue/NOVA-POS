<!-- src/components/TransactionsView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 第一层：页面大标题 -->

    <!-- 统计卡片已按需求移除 -->

    <!-- 第三层：操作工具栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <!-- 左侧：Tab、搜索、日期 -->
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <!-- 搜索框 -->
        <select v-model="selectedCategory" class="bg-surface-raised border border-line rounded-lg px-3 py-2 text-sm font-bold outline-none focus:border-accent shrink-0">
          <option value="ALL">{{ $tv("Todas las Categorías") }}</option>
          <option v-for="c in categoriesList.filter(c => c.name !== 'General')" :key="c.id" :value="c.name">{{ c.name }}</option>
        </select>
        <div class="w-56 shrink-0">
          <BaseSearchInput
            v-model="txSearchQuery"
            :placeholder="$tv('Buscar documento...')"
          />
        </div>

        <!-- 金额区间输入 -->
        <div class="flex items-center gap-1 shrink-0">
          <input v-model="txMinAmount" type="number" placeholder="Min $" class="w-20 bg-surface-raised border border-line rounded-lg px-2 py-1.5 text-xs outline-none focus:border-accent" />
          <span class="text-muted text-xs">-</span>
          <input v-model="txMaxAmount" type="number" placeholder="Max $" class="w-20 bg-surface-raised border border-line rounded-lg px-2 py-1.5 text-xs outline-none focus:border-accent" />
        </div>

        <!-- 切换 Tab -->
        <div
          class="flex items-center gap-1 bg-surface-muted p-1 rounded-lg border border-line shrink-0"
        >
          <AppSegmented
            :model-value="currentTab"
            :items="txTabItems"
            size="md"
            @update:model-value="switchTab($event)"
          />
        </div>

        <!-- 日期 -->
        <BaseDateRange
          v-model:start-date="txStartDate"
          v-model:end-date="txEndDate"
        />
      </div>

      <!-- 右侧：操作按钮 -->
      <div class="flex items-center gap-3 shrink-0">
        <AppButton variant="secondary" size="md" :icon="Download" @click="handleExport">{{ tExt.exportExcel }}</AppButton>
        <AppButton v-if="canAdjustStock" variant="primary" size="md" :icon="Plus" @click="$emit('open-tx-modal')">{{ tExt.newTx }}</AppButton>
      </div>
    </div>

    <!-- 第四层：数据表格（直接用服务端返回的当前页，不再本地 filter） -->
    <div
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <div class="overflow-x-auto">
        <BaseTable
          :columns="txColumns"
          :data="transactionsList"
          :emptyText="tExt.emptyData"
          :isRowActive="(tx) => detailDrawerVisible && String(currentTx?.id) === String(tx.id)"
          @row-click="openDetailDrawer"
          minWidth="min-w-[900px]"
        >
          <template #cell-timestamp="{ row: tx }">
            <span class="text-xs text-muted font-mono">{{ tx.timestamp }}</span>
          </template>
          <template #cell-part_oem="{ row: tx }">
            <span class="font-mono font-bold text-accent dark:text-accent">{{ tx.part_oem }}</span>
          </template>
          <template #cell-part_name="{ row: tx }">
            <span class="font-bold text-primary">{{ tx.part_name }}</span>
          </template>
          <template #cell-type="{ row: tx }">
            <StatusBadge :type="['IN', 'PURCHASE_RECEIVE'].includes(tx.type) ? 'success' : tx.type === 'REFUND' ? 'danger' : 'warning'">
              {{ ['IN', 'PURCHASE_RECEIVE'].includes(tx.type) ? $tv("Carga de inventario") : tx.type === "REFUND" ? tExt.typeRefund : $tv("Descargar de inventario") }}
            </StatusBadge>
          </template>
          <template #cell-quantity="{ row: tx }">
            <span class="font-mono font-bold">{{ tx.quantity }}</span>
            <span v-if="tx.reason" class="block text-[10px] font-normal text-muted">{{ tx.reason }}</span>
          </template>
          <template #cell-unit_price="{ row: tx }">
            <span class="font-mono text-secondary">{{ formatMoney(tx.unit_price) }}</span>
          </template>
          <template #cell-total_amount="{ row: tx }">
            <span class="font-mono font-bold text-primary">{{ formatMoney(tx.total_amount) }}</span>
          </template>
          <template #cell-customer_or_supplier="{ row: tx }">
            <span class="text-secondary">{{ tx.customer_or_supplier || "-" }}</span>
          </template>
          <template #cell-action="{ row: tx }">
            <div @click.stop>
              <ActionButton v-if="tx.type !== 'REFUND' && canAdjustStock" icon="Trash2" color="rose" :tooltip="tExt.btnDelete" @click="$emit('delete-tx', tx)" />
            </div>
          </template>
        </BaseTable>
      </div>

      <!-- 分页条 (组件化) -->
      <BasePagination
        :currentPage="meta.page || 1"
        :totalPages="totalPages"
        :totalItems="meta.total || 0"
        @change-page="gotoPage"
      />
    </div>

    <!-- ==================== 通用右侧 Drawer（保持原样） ==================== -->
    <SideDrawer
      :overlay="false"
      :visible="detailDrawerVisible"
      :title="tExt.detailTitle"
      icon="Recibo"
      @close="closeDrawer"
    >
      <div class="p-6 space-y-6" v-if="currentTx">
        <div
          class="flex items-center justify-between border-b border-line pb-4"
        >
          <div>
            <BaseLabel>{{ tExt.colTime }}</BaseLabel>
            <p class="font-mono text-sm font-bold text-primary">
              {{ currentTx.timestamp }}
            </p>
            <div class="mt-1 flex flex-wrap gap-x-3 text-[11px] text-muted">
              <span>{{ tExt.batchLabel }}: {{ currentTxMetadata.batch }}</span>
              <span>{{ tExt.operatorLabel }}: {{ currentTxMetadata.operator }}</span>
            </div>
          </div>
          <span
            class="px-3 py-1.5 rounded-lg text-sm font-bold border"
            :class="[
              ['IN', 'PURCHASE_RECEIVE'].includes(currentTx.type)
                ? 'bg-success/10  text-success '
                : currentTx.type === 'REFUND'
                  ? 'bg-danger/10  text-danger '
                  : 'bg-warning/10  text-warning ',
              ['IN', 'PURCHASE_RECEIVE'].includes(currentTx.type)
                ? 'border-transparent'
                : currentTx.type === 'REFUND'
                  ? 'border-transparent'
                  : 'border-transparent',
            ]"
          >
            {{
              ['IN', 'PURCHASE_RECEIVE'].includes(currentTx.type)
                ? $tv("Carga de inventario")
                : currentTx.type === "REFUND"
                  ? tExt.typeRefund
                  : $tv("Descargar de inventario")
            }}
          </span>
        </div>

        <div
          class="bg-surface-raised/50 p-4 rounded-xl border border-line space-y-3"
        >
          <div class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">{{
              tExt.colOem
            }}</span>
            <span class="font-mono font-bold text-accent dark:text-accent">{{
              currentTx.part_oem
            }}</span>
          </div>
          <div class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">{{
              tExt.colName
            }}</span>
            <span class="font-bold text-primary">{{
              currentTx.part_name
            }}</span>
          </div>
          <div class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">{{
              tExt.colTarget
            }}</span>
            <span class="font-bold text-primary">{{
              currentTx.customer_or_supplier || "-"
            }}</span>
          </div>
          <div v-if="currentTx.reason" class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">{{ tExt.colReason }}</span>
            <span class="font-medium text-primary">{{ currentTx.reason }}</span>
          </div>
        </div>

        <div class="space-y-3">
          <div class="flex justify-between items-center text-sm">
            <span class="text-muted"
              >{{ tExt.colQty }} × {{ tExt.colPrice }}</span
            >
            <span class="font-mono text-primary"
              >{{ currentTx.quantity }} × {{ formatMoney(currentTx.unit_price, { withSymbol: false }) }}</span
            >
          </div>
          <div class="h-px w-full bg-surface-muted"></div>
          <div class="flex justify-between items-center">
            <span class="text-sm font-bold text-primary">{{
              tExt.colTotal
            }}</span>
            <span
              class="text-xl font-black font-mono"
              :class="
                ['IN', 'PURCHASE_RECEIVE'].includes(currentTx.type)
                  ? 'text-success '
                  : 'text-primary'
              "
            >
              {{ formatMoney(currentTx.total_amount) }}
            </span>
          </div>
        </div>

        <div class="pt-6">
          <AppButton
            v-if="currentTx.type !== 'REFUND'"
            variant="ghost"
            size="lg"
            block
            class="text-danger bg-danger/10 hover:bg-danger/15"
            :icon="Trash2"
            @click="handleDeleteFromDrawer"
          >{{ tExt.btnDelete }} {{ tExt.docSuffix }}</AppButton>
          <p v-else class="text-center text-xs text-muted">
            * {{ tExt.refundNoDelete }}
          </p>
        </div>
      </div>
    </SideDrawer>
  </div>
  <ExportDialog
    :visible="exportDialogVisible"
    :default-lang="exportLang"
    default-format="xlsx"
    @cancel="exportDialogVisible = false"
    @confirm="confirmExport"
  />
</template>

<script setup>
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseTable from "./ui/BaseTable.vue";
import { formatMoney } from "../utils/money";
import ActionButton from "./ui/ActionButton.vue";
import BaseLabel from "./ui/BaseLabel.vue";
import StatusBadge from "./ui/StatusBadge.vue";
import BasePagination from "./ui/BasePagination.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import { usePermissions } from "../composables/usePermissions";
const txSearchQuery = ref("");
const selectedCategory = ref("ALL");
const txMinAmount = ref("");
const txMaxAmount = ref("");
const txStartDate = ref("");
const txEndDate = ref("");
const { hasPermission } = usePermissions();
const canAdjustStock = hasPermission("parts:stock_adjust");

import {
  ClipboardList,
  Trash2,
  Download,
  Plus,
  History,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import PageHeader from "./ui/PageHeader.vue";

import { ref, computed, watch, onMounted, onUnmounted } from "vue";
import { useI18n, localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import SideDrawer from "./SideDrawer.vue";

const props = defineProps({
  categoriesList: { type: Array, default: () => [] },
  transactionsList: { type: Array, default: () => [] },
  meta: {
    type: Object,
    default: () => ({
      total: 0,
      page: 1,
      page_size: 20,
      summary: { in_total: 0, out_total: 0 },
    }),
  },
});

// 监听搜索词和日期变化，触发防抖查询
let searchTimer = null;
watch([txSearchQuery, txStartDate, txEndDate, txMinAmount, txMaxAmount], () => {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    emit("search-change", {
      q: txSearchQuery.value,
      category: selectedCategory.value,
      startDate: txStartDate.value,
      endDate: txEndDate.value,
      minAmount: txMinAmount.value,
      maxAmount: txMaxAmount.value,
    });
  }, 300);
});

const emit = defineEmits([
  "export-transactions",
  "open-tx-modal",
  "delete-tx",
  "change-tab",
  "change-page",
  "search-change",
]);

const exportDialogVisible = ref(false);
const exportLang = computed(() => getLanguage());
const handleExport = () => {
  exportDialogVisible.value = true;
};
const confirmExport = ({ lang, format }) => {
  exportDialogVisible.value = false;
  emit("export-transactions", {
    lang,
    format,
    q: txSearchQuery.value,
      category: selectedCategory.value,
    txType: currentTab.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value,
    minAmount: txMinAmount.value,
    maxAmount: txMaxAmount.value,
  });
};

const currentTab = ref("ALL");

const txColumns = computed(() => [
  { key: 'timestamp', label: tExt.value.colTime, headerClass: 'px-3', cellClass: 'px-3 whitespace-nowrap' },
  { key: 'part_oem', label: tExt.value.colOem, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'part_name', label: tExt.value.colName, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'type', label: tExt.value.colType, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'quantity', label: tExt.value.colQty, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'unit_price', label: tExt.value.colPrice, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'total_amount', label: tExt.value.colTotal, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'customer_or_supplier', label: tExt.value.colTarget, headerClass: 'px-3', cellClass: 'px-3' },
  { key: 'action', label: tExt.value.colActions, headerClass: 'px-3 text-center', cellClass: 'px-3 text-center', align: 'center' },
])

const detailDrawerVisible = ref(false);
const currentTx = ref(null);
const currentTxMetadata = computed(() => {
  const legacyParts = String(currentTx.value?.customer_or_supplier || "").split("|");
  return {
    batch: currentTx.value?.batch_no || legacyParts[1] || "-",
    operator: currentTx.value?.operator || legacyParts[2] || "-",
  };
});

const tExt = computed(() => {
  return localize({
    pageTitle: "Movimientos de Inventario",
    totalTx: "Total Transacciones",
    totalOut: "Total Ventas",
    totalIn: "Entradas",
    unit: "trans.",
    tabAll: "Todos los Tipos",
    tabOut: "Descargar de inventario",
    tabIn: "Carga de inventario",
    exportExcel: "Exportar Excel",
    newTx: "Nuevo Registro",
    colTime: "Hora",
    colOem: "Código/OEM",
    colName: "Producto",
    colType: "Tipo",
    colQty: "Cant.",
    colPrice: "Precio Unit.",
    colTotal: "Total",
    colTarget: "Cliente / Proveedor",
    colReason: "Nota",
    colActions: "Acciones",
    typeIn: "Carga de inventario",
    typeOut: "Descargar de inventario",
    typeRefund: "REEMBOLSO",
    btnDelete: "Eliminar",
    emptyData: "No se encontraron registros de inventario",
    detailTitle: "Detalle de Transacción",
    batchLabel: "Lote",
    operatorLabel: "Operador",
    refundNoDelete:
      "Los reembolsos generados por el sistema no se pueden eliminar.",
    prev: "Anterior",
    next: "Siguiente",
    pageInfo: (p, t, n) => localizeTemplate("Página {p} de {t} ({n} registros)", { p, t, n }),
    docSuffix: "documento(s)",
  });
});

const totalPages = computed(() => {
  const ps = props.meta.page_size || 20;
  const total = props.meta.total || 0;
  return Math.max(1, Math.ceil(total / ps));
});

const pageNumbers = computed(() => {
  const tp = totalPages.value;
  const cur = props.meta.page || 1;
  const start = Math.max(1, cur - 2);
  const end = Math.min(tp, start + 4);
  const begin = Math.max(1, end - 4);
  const arr = [];
  for (let i = begin; i <= end; i++) arr.push(i);
  return arr;
});

const txTabItems = computed(() => [
  { value: "ALL", label: localize("Todo"), testId: "tx-tab-all" },
  { value: "OUT", label: localize("Descargar de inventario"), testId: "tx-tab-out" },
  { value: "IN", label: localize("Carga de inventario"), testId: "tx-tab-in" },
]);

const switchTab = (tab) => {
  if (tab === currentTab.value) return;
  currentTab.value = tab;
  emit("change-tab", tab);
};

const gotoPage = (p) => {
  if (p < 1 || p > totalPages.value) return;
  if (p === (props.meta.page || 1)) return;
  emit("change-page", p);
};

const openDetailDrawer = (tx) => {
  currentTx.value = tx;
  detailDrawerVisible.value = true;
};

const closeDrawer = () => {
  detailDrawerVisible.value = false;
  currentTx.value = null;
};

const handleDeleteFromDrawer = () => {
  if (!currentTx.value) return;
  emit("delete-tx", currentTx.value);
  closeDrawer();
};

const handleDocumentClick = (e) => {
  if (!detailDrawerVisible.value) return;
  if (e.target.closest("#side-drawer-panel")) return;
  if (
    e.target.closest("tr") ||
    e.target.closest("button") ||
    e.target.closest("input") ||
    e.target.closest("select")
  )
    return;
  closeDrawer();
};

const handleKeydown = (e) => {
  if (e.key === "Escape" && detailDrawerVisible.value) {
    closeDrawer();
  }
};

onMounted(() => {
  document.addEventListener("mousedown", handleDocumentClick);
  window.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
  document.removeEventListener("mousedown", handleDocumentClick);
  window.removeEventListener("keydown", handleKeydown);
});
</script>
