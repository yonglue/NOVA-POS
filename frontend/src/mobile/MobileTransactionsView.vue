<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div
      class="sticky top-0 z-10 bg-surface-raised/90 /90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line /60"
    >
      <h1 class="text-lg font-bold text-primary mb-3 flex items-center gap-1.5">
        <ArrowRightLeft :size="18" class="text-accent dark:text-accent shrink-0" />
        <span>{{ "Movimientos y Cuentas" }}</span>
      </h1>

      <!-- 筛选 Tab -->
      <div class="flex bg-slate-200/60 /80 p-1 rounded-xl">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          @click="switchTab(tab.value)"
          :class="
            currentTab === tab.value
              ? 'bg-surface  text-accent dark:text-accent dark:text-accent shadow-sm'
              : 'text-muted '
          "
          class="flex-1 py-1.5 rounded-lg text-xs font-bold transition-all"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <!-- 加载状态 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div
        class="inline-block w-8 h-8 rounded-full border-2 border-blue-500/30 border-t-blue-500 animate-spin"
      ></div>
    </div>

    <!-- 流水列表 -->
    <div v-else class="px-5 mt-4 space-y-3">
      <div
        v-for="tx in transactions"
        :key="tx.id"
        @click="openDetail(tx)"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex justify-between items-center">
          <div class="flex-1 min-w-0 pr-3">
            <div class="flex items-center gap-2 mb-1">
              <span
                class="text-[10px] font-bold px-2 py-0.5 rounded"
                :class="
                  tx.type === 'IN'
                    ? 'bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
                    : tx.type === 'REFUND'
                      ? 'bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 dark:text-rose-400'
                      : 'bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 text-amber-600 dark:text-amber-500 dark:text-amber-500'
                "
              >
                {{ tx.type }}
              </span>
              <span class="text-[10px] text-muted font-mono">{{
                tx.timestamp
              }}</span>
            </div>
            <h3 class="font-bold text-sm text-primary truncate">
              {{ tx.part_name }}
            </h3>
            <p class="text-xs text-muted font-mono mt-0.5">{{ tx.part_oem }}</p>
          </div>
          <div class="text-right shrink-0">
            <p
              class="text-sm font-black font-mono tabular-nums"
              :class="tx.type === 'IN' ? 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400' : 'text-primary '"
            >
              {{ tx.type === "IN" ? "+" : "-" }}{{ tx.quantity }}
            </p>
            <p class="text-[10px] text-muted font-mono mt-1">
              ${{ Number(tx.total_amount || 0).toFixed(2) }}
            </p>
          </div>
        </div>
      </div>

      <div v-if="transactions.length === 0" class="text-center py-20">
        <p class="text-sm text-muted">{{ "Sin transacciones" }}</p>
      </div>
    </div>

    <!-- 详情面板：绑定 panelRef 和 style -->
    <div
      v-if="selectedTx"
      ref="panelRef"
      :style="swipeStyle"
      class="fixed inset-0 z-50 bg-surface-raised flex flex-col"
    >
      <header
        class="px-5 py-4 flex items-center justify-between border-b border-line bg-surface shrink-0"
      >
        <button
          @click="selectedTx = null"
          class="p-2 -ml-2 rounded-full hover:bg-surface-muted hover:bg-surface-raised"
        ></button>
        <h2 class="font-bold text-sm text-primary">
          {{ "Detalles del documento" }}
        </h2>
        <div class="w-8"></div>
      </header>

      <div class="flex-1 overflow-y-auto p-5 space-y-6">
        <!-- 类型与时间 -->
        <div
          class="flex justify-between items-center border-b border-line pb-4"
        >
          <div>
            <p class="text-[11px] font-bold text-muted uppercase">
              {{ "Hora" }}
            </p>
            <p class="text-sm font-mono font-bold text-primary mt-1">
              {{ selectedTx.timestamp }}
            </p>
          </div>
          <span
            class="px-3 py-1.5 rounded-lg text-sm font-bold border"
            :class="
              selectedTx.type === 'IN'
                ? 'bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
                : selectedTx.type === 'REFUND'
                  ? 'bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 dark:text-rose-400'
                  : 'bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 text-amber-600 dark:text-amber-500 dark:text-amber-500'
            "
          >
            {{ selectedTx.type }}
          </span>
        </div>

        <!-- 商品信息 -->
        <div class="bg-surface p-4 rounded-xl border border-line space-y-3">
          <div class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">OEM</span>
            <span class="font-mono font-bold text-accent dark:text-accent dark:text-accent">{{
              selectedTx.part_oem
            }}</span>
          </div>
          <div class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">{{ "Nombre" }}</span>
            <span class="font-bold text-primary">{{
              selectedTx.part_name
            }}</span>
          </div>
          <div class="flex justify-between items-center">
            <span class="text-xs font-semibold text-muted">{{
              "Cliente/Proveedor"
            }}</span>
            <span class="font-bold text-primary">{{
              selectedTx.customer_or_supplier || "-"
            }}</span>
          </div>
        </div>

        <!-- 金额明细 -->
        <div class="bg-surface p-4 rounded-xl border border-line space-y-4">
          <div class="flex justify-between items-center text-sm">
            <span class="text-muted">{{ t.common.mobileQtyXPrice }}</span>
            <span class="font-mono text-primary"
              >{{ selectedTx.quantity }} × ${{
                Number(selectedTx.unit_price || 0).toFixed(2)
              }}</span
            >
          </div>
          <div class="h-px w-full bg-surface-muted"></div>
          <div class="flex justify-between items-center">
            <span class="text-sm font-bold text-primary">{{
              "Monto total"
            }}</span>
            <span
              class="text-xl font-black font-mono"
              :class="
                selectedTx.type === 'IN' ? 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400' : 'text-primary '
              "
            >
              ${{ Number(selectedTx.total_amount || 0).toFixed(2) }}
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";

const { t } = useI18n();

import { ref, computed, onMounted } from "vue";
import { ArrowLeft, ArrowRightLeft } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useSwipeBack } from "../composables/useSwipeBack";

const tabs = computed(() => [
  { label: t.value.common.mobileTabAll, value: "ALL" },
  { label: t.value.common.mobileTabOut, value: "OUT" },
  { label: t.value.common.mobileTabIn, value: "IN" },
]);

const currentTab = ref("ALL");
const transactions = ref([]);
const isLoading = ref(true);
const selectedTx = ref(null);

// 挂载手势逻辑
const { panelRef, style: swipeStyle } = useSwipeBack(() => {
  selectedTx.value = null;
});

const openDetail = (tx) => {
  selectedTx.value = tx;
};

const fetchTransactions = async (type) => {
  isLoading.value = true;
  try {
    const url =
      type === "ALL"
        ? "/api/transactions?page=1&page_size=50"
        : `/api/transactions?page=1&page_size=50&tx_type=${type}`;
    const res = await apiFetch(url);
    if (res.ok) {
      const data = await res.json();
      transactions.value = data.items || [];
    }
  } finally {
    isLoading.value = false;
  }
};

const switchTab = (type) => {
  currentTab.value = type;
  fetchTransactions(type);
};

onMounted(() => {
  fetchTransactions(currentTab.value);
});
</script>
