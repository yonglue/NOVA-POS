<!-- src/components/CashRegisterView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 第一层：页面大标题 -->
    <PageHeader
      :icon="FileText"
      :title="tExt.title"
      :subtitle="tExt.subtitle"
      variant="page"
    />

    <!-- 第二层：统一工具栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <BaseSearchInput v-model="regSearchQuery" placeholder="Buscar..." />
        </div>
        <BaseDateRange
          v-model:start-date="regStartDate"
          v-model:end-date="regEndDate"
        />
      </div>
      <div class="flex items-center gap-3 shrink-0">
        <button
          @click="
            regStartDate = '';
            regEndDate = '';
          "
          class="flex items-center justify-center gap-2 h-10 bg-surface border border-line hover:bg-surface-raised text-primary px-4 rounded-xl text-xs font-bold transition-all cursor-pointer"
        >
          {{ tExt.allBtn || "Todos" }}
        </button>
      </div>
    </div>

    <!-- 三个核心指标卡 -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-6">
      <div
        class="bg-gradient-to-br from-blue-600 to-indigo-700 p-6 rounded-xl shadow-lg text-white space-y-2 relative overflow-hidden hover:scale-[1.01] transition-transform"
      >
        <p class="text-xs font-bold text-blue-100 uppercase tracking-wider">
          {{ tExt.cardSelectedRevenue }}
        </p>
        <h3 class="text-3xl font-black font-mono">
          $ {{ formatNum(summary.selectedRevenue) }}
        </h3>
        <p class="text-xs text-blue-200 font-mono">
          = Bs. {{ formatNum(summary.selectedRevenue * bcvRate) }} (BCV)
        </p>
      </div>

      <div
        class="bg-gradient-to-br from-emerald-500 to-emerald-700 p-6 rounded-xl shadow-lg text-white space-y-2 hover:scale-[1.01] transition-transform"
      >
        <p class="text-xs font-bold text-emerald-100 uppercase tracking-wider">
          {{ tExt.cardTotalRevenue }}
        </p>
        <h3 class="text-3xl font-black font-mono">
          $ {{ formatNum(summary.totalRevenue) }}
        </h3>
        <p class="text-xs text-emerald-200 font-semibold">
          {{ tExt.totalOrders }}: {{ summary.totalOrders }} {{ tExt.unitOrder }}
        </p>
      </div>

      <div
        class="bg-gradient-to-br from-slate-800 to-slate-900 p-6 rounded-xl shadow-lg text-white space-y-2 hover:scale-[1.01] transition-transform"
      >
        <p class="text-xs font-bold text-slate-300 uppercase tracking-wider">
          {{ tExt.cardTotalQty }}
        </p>
        <h3 class="text-3xl font-black font-mono">
          {{ summary.totalQty }}
          <span class="text-sm font-sans">{{ tExt.unitItem }}</span>
        </h3>
        <p class="text-xs text-muted font-semibold">{{ tExt.stockStatus }}</p>
      </div>
    </div>

    <!-- 收款渠道拆分 -->
    <div
      class="bg-surface/75 backdrop-blur-xl p-6 rounded-xl border border-white/80 shadow-lg space-y-4"
    >
      <h3 class="font-bold text-primary text-base flex items-center gap-2">
        <span></span> {{ tExt.paySplitTitle }}
      </h3>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div
          class="bg-surface border border-line/80 p-4 rounded-xl space-y-1 shadow-2xs hover:border-blue-300 transition-colors"
        >
          <span class="text-xs font-bold text-muted">{{
            tExt.payCashUSD
          }}</span>
          <div class="text-lg font-black text-primary font-mono">
            $ {{ formatNum(paymentSplit.cashUsd) }}
          </div>
        </div>
        <div
          class="bg-surface border border-line/80 p-4 rounded-xl space-y-1 shadow-2xs hover:border-blue-300 transition-colors"
        >
          <span class="text-xs font-bold text-muted">{{ tExt.payZelle }}</span>
          <div class="text-lg font-black text-primary font-mono">
            $ {{ formatNum(paymentSplit.zelle) }}
          </div>
        </div>
        <div
          class="bg-surface border border-line/80 p-4 rounded-xl space-y-1 shadow-2xs hover:border-blue-300 transition-colors"
        >
          <span class="text-xs font-bold text-muted">{{
            tExt.payPagoMovil
          }}</span>
          <div class="text-lg font-black text-primary font-mono">
            $ {{ formatNum(paymentSplit.pagoMovil) }}
          </div>
        </div>
        <div
          class="bg-surface border border-line/80 p-4 rounded-xl space-y-1 shadow-2xs hover:border-blue-300 transition-colors"
        >
          <span class="text-xs font-bold text-muted">{{
            tExt.payTransfer
          }}</span>
          <div class="text-lg font-black text-primary font-mono">
            $ {{ formatNum(paymentSplit.transferBs) }}
          </div>
        </div>
        <div
          class="bg-surface border border-line/80 p-4 rounded-xl space-y-1 shadow-2xs hover:border-blue-300 transition-colors"
        >
          <span class="text-xs font-bold text-muted">{{ tExt.payUsdt }}</span>
          <div class="text-lg font-black text-primary font-mono">
            $ {{ formatNum(paymentSplit.usdt) }}
          </div>
        </div>
      </div>
    </div>

    <!-- 历史交接班对账表 -->
    <div
      class="bg-surface/75 backdrop-blur-xl rounded-xl border border-white/80 shadow-lg overflow-hidden"
    >
      <div
        class="p-6 border-b border-line/60 flex items-center justify-between"
      >
        <h3 class="font-bold text-primary text-base">{{ tExt.tableTitle }}</h3>
        <span class="text-xs text-muted font-bold"
          >{{ tExt.totalRecords }} {{ shiftRecords.length }}
          {{ tExt.unitRecord }}</span
        >
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
            >
              <th class="py-3.5 px-6">{{ tExt.colTime }}</th>
              <th class="py-3.5 px-6">{{ tExt.colOperator }}</th>
              <th class="py-3.5 px-6">{{ tExt.colSystemCash }}</th>
              <th class="py-3.5 px-6">{{ tExt.colActualCash }}</th>
              <th class="py-3.5 px-6">{{ tExt.colZellePago }}</th>
              <th class="py-3.5 px-6">{{ tExt.colDiff }}</th>
              <th class="py-3.5 px-6">{{ tExt.colNotes }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-sm">
            <tr
              v-for="(r, i) in shiftRecords"
              :key="i"
              class="hover:bg-accent/10 dark:bg-accent/20 transition-colors"
            >
              <td class="py-4 px-6 font-mono text-xs text-muted">
                {{ r.closed_at }}
              </td>
              <td class="py-4 px-6 font-bold text-primary">{{ r.operator }}</td>
              <td class="py-4 px-6 font-mono text-secondary">
                $ {{ formatNum(r.system_cash_usd) }}
              </td>
              <td class="py-4 px-6 font-mono font-bold text-primary">
                $ {{ formatNum(r.actual_cash_usd) }}
              </td>
              <td class="py-4 px-6 font-mono text-secondary">
                <div class="text-[11px]">
                  Zelle: ${{ formatNum(r.actual_zelle) }}
                </div>
                <div class="text-[11px]">
                  Pago: Bs.{{ formatNum(r.actual_pago_movil) }}
                </div>
              </td>
              <td class="py-4 px-6">
                <!-- 盈亏差额高亮显示 -->
                <span
                  class="px-2.5 py-1 rounded-md font-mono font-bold border text-xs"
                  :class="
                    Number(r.actual_cash_usd || 0) -
                      Number(r.system_cash_usd || 0) >=
                    0
                      ? 'text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 border-emerald-200'
                      : 'text-rose-700 bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 border-rose-200'
                  "
                >
                  {{
                    Number(r.actual_cash_usd || 0) -
                      Number(r.system_cash_usd || 0) >=
                    0
                      ? "+"
                      : ""
                  }}{{
                    formatNum(
                      Number(r.actual_cash_usd || 0) -
                        Number(r.system_cash_usd || 0),
                    )
                  }}
                </span>
              </td>
              <td
                class="py-4 px-6 text-xs text-muted max-w-[150px] truncate"
                :title="r.notes"
              >
                {{ r.notes || "-" }}
              </td>
            </tr>
            <tr v-if="shiftRecords.length === 0">
              <td
                colspan="7"
                class="py-16 text-center text-muted text-xs font-bold"
              >
                {{ tExt.emptyRecords }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
const regSearchQuery = ref("");
const regStartDate = ref("");
const regEndDate = ref("");

import {
  ClipboardList,
  CreditCard,
  BarChart3,
  Zap,
  DollarSign,
  FileText,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import { ref, computed, onMounted, watch } from "vue";
import { useI18n } from "../composables/useI18n";
import { useInventory } from "../composables/useInventory";
import { apiFetch } from "../utils/api";

const { bcvRate } = useInventory();

const tExt = computed(() => {
  return {
    title: "Resumen de Ventas y Cierre de Caja",
    subtitle:
      "Monitoreo en tiempo real de ingresos diarios, desglose de pagos y auditoría de cierres.",
    selectDate: "Seleccionar Fecha",
    todayBtn: "Hoy",
    allBtn: "Todos",
    cardSelectedRevenue: "Ingresos del Día",
    cardTotalRevenue: "Ingresos Históricos Totales",
    cardTotalQty: "Total Productos Vendidos",
    totalOrders: "Total Pedidos",
    unitOrder: "pedidos",
    unitItem: "ítems",
    stockStatus: "Estado de inventario saludable",
    paySplitTitle: "Desglose de Canales de Pago",
    payCashUSD: "Efectivo USD",
    payZelle: "Zelle",
    payPagoMovil: "Pago Móvil",
    payTransfer: "Transferencia (Bs.)",
    payUsdt: "USDT",
    tableTitle: "Auditoría de Cierres de Caja",
    totalRecords: "Total",
    unitRecord: "registros",
    colTime: "Hora de Cierre",
    colOperator: "Cajero",
    colSystemCash: "Efectivo Esperado",
    colActualCash: "Efectivo Real (USD)",
    colZellePago: "ZELLE / PAGOMÓVIL",
    colDiff: "Diferencia",
    colNotes: "Notas",
    emptyRecords: "No hay registros de cierre de caja",
  };
});

const todayStr = new Date().toLocaleDateString("en-CA", {
  timeZone: "America/Caracas",
});
const selectedDate = ref(todayStr);

const shiftRecords = ref([]);
const summary = ref({
  selectedRevenue: 0,
  totalRevenue: 0,
  totalOrders: 0,
  totalQty: 0,
});
const paymentSplit = ref({
  cashUsd: 0,
  zelle: 0,
  pagoMovil: 0,
  transferBs: 0,
  usdt: 0,
});

// 安全数字格式化
const formatNum = (val) => {
  const num = Number(val) || 0;
  return num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

const fetchData = async () => {
  try {
    // 拉取交接班记录
    const res = await apiFetch("/api/pos/shift-records");
    if (res.ok) {
      shiftRecords.value = await res.json();
    }

    // 拉取销售订单并计算
    const posRes = await apiFetch("/api/pos/orders");
    if (posRes.ok) {
      const orders = await posRes.json();
      const activeOrders = orders.filter((o) => o.status !== "REFUNDED");

      let tRev = 0,
        tQty = 0,
        sRev = 0;
      let pSplit = {
        cashUsd: 0,
        zelle: 0,
        pagoMovil: 0,
        transferBs: 0,
        usdt: 0,
      };

      activeOrders.forEach((o) => {
        const isMatchDate = selectedDate.value
          ? o.time && o.time.startsWith(selectedDate.value)
          : true;
        const rev = Number(o.totalUsd) || 0;

        tRev += rev;
        if (o.items && Array.isArray(o.items)) {
          o.items.forEach((item) => (tQty += Number(item.quantity) || 0));
        }

        if (isMatchDate) {
          sRev += rev;

          // 拆分支付方式（只统计选中日期的）
          const method = String(o.paymentMethod).toUpperCase();
          if (method.includes("CASH_USD")) pSplit.cashUsd += rev;
          else if (method.includes("ZELLE")) pSplit.zelle += rev;
          else if (method.includes("MOVIL")) pSplit.pagoMovil += rev;
          else if (method.includes("TRANSFER")) pSplit.transferBs += rev;
          else if (method.includes("USDT")) pSplit.usdt += rev;
        }
      });

      // 修复：如果选的是“全部”，拆分和选中营业额都显示总计
      summary.value = {
        selectedRevenue: sRev,
        totalRevenue: tRev,
        totalOrders: activeOrders.length,
        totalQty: tQty,
      };
      paymentSplit.value = pSplit;
    }
  } catch (e) {
    console.error("获取收银数据失败:", e);
  }
};

watch(selectedDate, fetchData);
onMounted(fetchData);
</script>
