<!-- src/components/TransactionsView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 第一层：页面大标题 -->
    <PageHeader
      :icon="History"
      :title="tExt.pageTitle"
      :subtitle="$tv('Ver todos los documentos y descargas de inventario.')"
    />

    <!-- 第二层：顶部指标卡片（数据来自后端 summary，不再本地 reduce） -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
      <div
        class="bg-surface p-5 rounded-xl border border-line/80 shadow-xs space-y-2"
      >
        <p class="text-xs font-bold text-muted uppercase tracking-wider">
          {{ tExt.totalTx }}
        </p>
        <h3
          class="text-2xl font-black text-accent dark:text-accent font-mono"
          data-testid="tx-total"
        >
          {{ meta.total || 0 }} <span class="text-sm">{{ tExt.unit }}</span>
        </h3>
      </div>
      <div
        class="bg-surface p-5 rounded-xl border border-line/80 shadow-xs space-y-2"
      >
        <p class="text-xs font-bold text-muted uppercase tracking-wider">
          {{ tExt.totalOut }}
        </p>
        <h3
          class="text-2xl font-black text-amber-600 dark:text-amber-500 dark:text-amber-500 font-mono"
          data-testid="tx-sum-out"
        >
          $ {{ Number(meta.summary?.out_total || 0).toFixed(2) }}
        </h3>
      </div>
      <div
        class="bg-surface p-5 rounded-xl border border-line/80 shadow-xs space-y-2"
      >
        <p class="text-xs font-bold text-muted uppercase tracking-wider">
          {{ tExt.totalIn }}
        </p>
        <h3
          class="text-2xl font-black text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 font-mono"
          data-testid="tx-sum-in"
        >
          $ {{ Number(meta.summary?.in_total || 0).toFixed(2) }}
        </h3>
      </div>
    </div>

    <!-- 第三层：操作工具栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <!-- 左侧：Tab、搜索、日期 -->
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <!-- 搜索框 -->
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
          <button
            data-testid="tx-tab-all"
            @click="switchTab('ALL')"
            :class="
              currentTab === 'ALL'
                ? 'bg-surface  text-accent dark:text-accent dark:text-accent shadow-sm'
                : 'text-muted hover:text-primary'
            "
            class="px-4 py-1.5 rounded-md text-sm font-bold transition-all cursor-pointer"
          >
            Todo
          </button>
          <button
            data-testid="tx-tab-out"
            @click="switchTab('OUT')"
            :class="
              currentTab === 'OUT'
                ? 'bg-surface  text-accent dark:text-accent dark:text-accent shadow-sm'
                : 'text-muted hover:text-primary'
            "
            class="px-4 py-1.5 rounded-md text-sm font-bold transition-all cursor-pointer"
          >
            {{ $tv("Descargar de inventario") }}
          </button>
          <button
            data-testid="tx-tab-in"
            @click="switchTab('IN')"
            :class="
              currentTab === 'IN'
                ? 'bg-surface  text-accent dark:text-accent dark:text-accent shadow-sm'
                : 'text-muted hover:text-primary'
            "
            class="px-4 py-1.5 rounded-md text-sm font-bold transition-all cursor-pointer"
          >
            {{ $tv("Carga de inventario") }}
          </button>
        </div>

        <!-- 日期 -->
        <BaseDateRange
          v-model:start-date="txStartDate"
          v-model:end-date="txEndDate"
        />
      </div>

      <!-- 右侧：操作按钮 -->
      <div class="flex items-center gap-3 shrink-0">
        <button
          @click="handleExport"
          class="flex items-center justify-center gap-2 h-10 bg-emerald-500/10 dark:bg-emerald-950/30 hover:bg-emerald-100 text-emerald-700 dark:text-emerald-400 border px-4 rounded-xl text-xs font-bold shadow-xs transition-all cursor-pointer"
        >
          {{ tExt.exportExcel }}
        </button>
        <button
          @click="$emit('open-tx-modal')"
          class="flex items-center justify-center gap-2 h-10 bg-accent hover:bg-accent-hover text-white px-5 rounded-xl text-sm font-bold shadow-sm transition-all cursor-pointer"
        >
          {{ tExt.newTx }}
        </button>
      </div>
    </div>

    <!-- 第四层：数据表格（直接用服务端返回的当前页，不再本地 filter） -->
    <div
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
            >
              <th class="py-2 px-3 w-12 text-center">
                <input
                  type="checkbox"
                  class="rounded border-line-strong text-accent dark:text-accent w-4 h-4 pointer-events-none"
                />
              </th>
              <th class="py-2 px-3">{{ tExt.colTime }}</th>
              <th class="py-2 px-3">{{ tExt.colOem }}</th>
              <th class="py-2 px-3">{{ tExt.colName }}</th>
              <th class="py-2 px-3">{{ tExt.colType }}</th>
              <th class="py-2 px-3">{{ tExt.colQty }}</th>
              <th class="py-2 px-3">{{ tExt.colPrice }}</th>
              <th class="py-2 px-3">{{ tExt.colTotal }}</th>
              <th class="py-2 px-3">{{ tExt.colTarget }}</th>
              <th class="py-2 px-3 text-center">{{ tExt.colActions }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-sm">
            <tr
              v-for="tx in transactionsList"
              :key="tx.id"
              :class="[
                'transition-colors cursor-pointer group border-l-4 align-middle',
                detailDrawerVisible && String(currentTx?.id) === String(tx.id)
                  ? 'bg-accent/5 dark:bg-accent/10 border-l-accent'
                  : 'hover:bg-surface-raised/50 border-l-transparent',
              ]"
              @click.stop="openDetailDrawer(tx)"
            >
              <td class="py-2 px-3 text-center" @click.stop>
                <input
                  type="checkbox"
                  class="rounded border-line-strong text-accent dark:text-accent w-4 h-4"
                />
              </td>
              <td class="py-2 px-3 text-xs text-muted font-mono">
                {{ tx.timestamp }}
              </td>
              <td class="py-2 px-3 font-mono font-bold text-accent dark:text-accent">
                {{ tx.part_oem }}
              </td>
              <td class="py-2 px-3 font-bold text-primary">
                {{ tx.part_name }}
              </td>
              <td class="py-2 px-3">
                <span
                  class="px-2.5 py-1 rounded-md text-xs font-bold border"
                  :class="[
                    ['IN', 'PURCHASE_RECEIVE'].includes(tx.type)
                      ? 'bg-emerald-500/10 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
                      : tx.type === 'REFUND'
                        ? 'bg-rose-500/10 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 dark:text-rose-400'
                        : 'bg-amber-500/10 dark:bg-amber-950/30 text-amber-600 dark:text-amber-500 dark:text-amber-500',
                    ['IN', 'PURCHASE_RECEIVE'].includes(tx.type)
                      ? 'border-transparent'
                      : tx.type === 'REFUND'
                        ? 'border-transparent'
                        : 'border-transparent',
                  ]"
                >
                  {{
                    ['IN', 'PURCHASE_RECEIVE'].includes(tx.type)
                      ? $tv("Carga de inventario")
                      : tx.type === "REFUND"
                        ? tExt.typeRefund
                        : $tv("Descargar de inventario")
                  }}
                </span>
              </td>
              <td class="py-2 px-3 font-mono font-bold">
                {{ tx.quantity }}
                <span v-if="tx.reason" class="block text-[10px] font-normal text-muted">
                  {{ tx.reason }}
                </span>
              </td>
              <td class="py-2 px-3 font-mono text-secondary">
                $ {{ Number(tx.unit_price || 0).toFixed(2) }}
              </td>
              <td class="py-2 px-3 font-mono font-bold text-primary">
                $ {{ Number(tx.total_amount || 0).toFixed(2) }}
              </td>
              <td class="py-2 px-3 text-secondary">
                {{ tx.customer_or_supplier || "-" }}
              </td>
              <td class="py-2 px-3 text-center" @click.stop>
                <ActionButton
                  v-if="tx.type !== 'REFUND'"
                  icon="Trash2"
                  color="rose"
                  :tooltip="tExt.btnDelete"
                  @click="$emit('delete-tx', tx)"
                />
              </td>
            </tr>
            <tr v-if="transactionsList.length === 0">
              <td colspan="10" class="py-16 text-center text-muted text-xs">
                {{ tExt.emptyData }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页条（内联，跟列表页风格对齐） -->
      <div
        class="px-6 py-4 border-t border-line flex flex-wrap items-center justify-between gap-3"
      >
        <p class="text-xs text-muted" data-testid="tx-page-indicator">
          {{ tExt.pageInfo(meta.page || 1, totalPages, meta.total || 0) }}
        </p>
        <div class="flex items-center gap-1.5">
          <button
            data-testid="tx-page-prev"
            @click="gotoPage((meta.page || 1) - 1)"
            :disabled="(meta.page || 1) <= 1"
            class="px-3 py-1.5 text-xs font-semibold rounded-lg border border-line text-secondary hover:bg-surface-raised disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
          >
            ‹ {{ tExt.prev }}
          </button>
          <button
            v-for="p in pageNumbers"
            :key="p"
            :data-testid="`tx-page-${p}`"
            @click="gotoPage(p)"
            :class="
              p === (meta.page || 1)
                ? 'bg-accent text-white border-blue-600 dark:bg-accent  shadow-sm'
                : 'bg-surface  text-secondary  border-line  hover:bg-surface-raised'
            "
            class="min-w-[34px] px-2 py-1.5 text-xs font-bold rounded-lg border transition-colors cursor-pointer"
          >
            {{ p }}
          </button>
          <button
            data-testid="tx-page-next"
            @click="gotoPage((meta.page || 1) + 1)"
            :disabled="(meta.page || 1) >= totalPages"
            class="px-3 py-1.5 text-xs font-semibold rounded-lg border border-line text-secondary hover:bg-surface-raised disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
          >
            {{ tExt.next }} ›
          </button>
        </div>
      </div>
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
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colTime }}
            </p>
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
                ? 'bg-emerald-500/10 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
                : currentTx.type === 'REFUND'
                  ? 'bg-rose-500/10 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 dark:text-rose-400'
                  : 'bg-amber-500/10 dark:bg-amber-950/30 text-amber-600 dark:text-amber-500 dark:text-amber-500',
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
              >{{ currentTx.quantity }} × $
              {{ Number(currentTx.unit_price || 0).toFixed(2) }}</span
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
                  ? 'text-emerald-600 dark:text-emerald-400'
                  : 'text-primary'
              "
            >
              $ {{ Number(currentTx.total_amount || 0).toFixed(2) }}
            </span>
          </div>
        </div>

        <div class="pt-6">
          <button
            v-if="currentTx.type !== 'REFUND'"
            @click="handleDeleteFromDrawer"
            class="w-full py-3 bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 rounded-xl font-bold transition-colors flex justify-center items-center gap-2 cursor-pointer"
          >
            {{ tExt.btnDelete }} {{ tExt.docSuffix }}
          </button>
          <p v-else class="text-center text-xs text-muted">
            * {{ tExt.refundNoDelete }}
          </p>
        </div>
      </div>
    </SideDrawer>
  </div>
</template>

<script setup>
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import ActionButton from "./ui/ActionButton.vue";
const txSearchQuery = ref("");
const txMinAmount = ref("");
const txMaxAmount = ref("");
const txStartDate = ref("");
const txEndDate = ref("");

import {
  ClipboardList,
  Trash2,
  Download,
  Plus,
  History,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import { ref, computed, watch, onMounted, onUnmounted } from "vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import SideDrawer from "./SideDrawer.vue";

const props = defineProps({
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

const handleExport = () => {
  emit("export-transactions", {
    q: txSearchQuery.value,
    txType: currentTab.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value,
    minAmount: txMinAmount.value,
    maxAmount: txMaxAmount.value,
  });
};

const currentTab = ref("ALL");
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
