<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line">
      <h1 class="text-lg font-bold text-primary mb-3 flex items-center gap-1.5">
        <ArrowRightLeft :size="18" class="text-accent shrink-0" />
        <span>{{ "Movimientos y Cuentas" }}</span>
      </h1>

      <!-- 筛选 Tab -->
      <div class="flex bg-surface-muted p-1 rounded-xl">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          @click="switchTab(tab.value)"
          :class="currentTab === tab.value ? 'bg-surface text-accent shadow-sm' : 'text-muted'"
          class="flex-1 py-1.5 rounded-lg text-xs font-bold transition-all"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <!-- 加载状态 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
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
                :class="tx.type === 'IN' ? 'bg-emerald-100 text-emerald-700' : tx.type === 'REFUND' ? 'bg-rose-100 text-rose-700' : 'bg-amber-100 text-amber-700'"
              >
                {{ tx.type }}
              </span>
              <span class="text-[10px] text-muted font-mono">{{ tx.timestamp }}</span>
            </div>
            <h3 class="font-bold text-sm text-primary truncate">{{ tx.part_name }}</h3>
            <p class="text-xs text-muted font-mono mt-0.5">{{ tx.part_oem }}</p>
          </div>
          <div class="text-right shrink-0">
            <p class="text-sm font-black font-mono tabular-nums" :class="tx.type === 'IN' ? 'text-emerald-600 dark:text-emerald-400' : 'text-primary'">
              {{ tx.type === "IN" ? "+" : "-" }}{{ tx.quantity }}
            </p>
            <p class="text-[10px] text-muted font-mono mt-1">${{ Number(tx.total_amount || 0).toFixed(2) }}</p>
          </div>
        </div>
      </div>
      <div v-if="transactions.length === 0" class="text-center py-10 text-muted text-xs">No hay movimientos.</div>
    </div>

    <!-- 详情全屏页 -->
    <Teleport to="body">
      <div 
        v-if="drawerMode === 'read' && selectedTx" 
        class="fixed inset-0 z-[100] flex flex-col bg-slate-50 dark:bg-slate-900"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line bg-white dark:bg-slate-900 shrink-0">
          <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors">
            <ArrowLeft :size="20" class="text-primary" />
          </button>
          <h2 class="font-bold text-sm text-primary">Detalles del documento</h2>
          <div class="w-8"></div>
        </header>

        <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24">
          <!-- 类型与时间 -->
          <div class="flex justify-between items-center border-b border-line pb-4">
            <div>
              <p class="text-[11px] font-bold text-muted uppercase">{{ $tv('Hora') }}</p>
              <p class="text-sm font-mono font-bold text-primary mt-1">{{ selectedTx.timestamp }}</p>
            </div>
            <span
              class="px-3 py-1.5 rounded-lg text-sm font-bold border"
              :class="selectedTx.type === 'IN' ? 'bg-emerald-50 text-emerald-600 border-emerald-200' : selectedTx.type === 'REFUND' ? 'bg-rose-50 text-rose-600 border-rose-200' : 'bg-amber-50 text-amber-600 border-amber-200'"
            >
              {{ selectedTx.type }}
            </span>
          </div>

          <!-- 商品信息 -->
          <div class="bg-white dark:bg-slate-800/50 p-4 rounded-xl border border-line space-y-3">
            <div class="flex justify-between items-center">
              <span class="text-xs font-semibold text-muted">{{ $tv('OEM') }}</span>
              <span class="font-mono font-bold text-accent">{{ selectedTx.part_oem }}</span>
            </div>
            <div class="flex justify-between items-center">
              <span class="text-xs font-semibold text-muted">{{ $tv("Nombre") }}</span>
              <span class="font-bold text-primary text-right">{{ selectedTx.part_name }}</span>
            </div>
            <div class="flex justify-between items-center">
              <span class="text-xs font-semibold text-muted">{{ $tv("Cliente/Proveedor") }}</span>
              <span class="font-bold text-primary text-right">{{ selectedTx.customer_or_supplier || "-" }}</span>
            </div>
          </div>

          <!-- 金额明细 -->
          <div class="bg-white dark:bg-slate-800/50 p-4 rounded-xl border border-line space-y-4">
            <div class="flex justify-between items-center text-sm">
              <span class="text-muted">{{ t.common.mobileQtyXPrice }}</span>
              <span class="font-mono text-primary">{{ selectedTx.quantity }} × ${{ Number(selectedTx.unit_price || 0).toFixed(2) }}</span>
            </div>
            <div class="h-px w-full bg-surface-muted"></div>
            <div class="flex justify-between items-center">
              <span class="text-sm font-bold text-primary">{{ $tv('Monto total') }}</span>
              <span class="text-xl font-black font-mono" :class="selectedTx.type === 'IN' ? 'text-emerald-600 dark:text-emerald-400' : 'text-primary'">
                ${{ Number(selectedTx.total_amount || 0).toFixed(2) }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
const { t } = useI18n();

import { ref, computed, onMounted, onUnmounted } from "vue";
import { ArrowLeft, ArrowRightLeft } from "lucide-vue-next";
import { apiFetch } from "../utils/api";

const transactions = ref([]);
const isLoading = ref(true);
const selectedTx = ref(null);
const drawerMode = ref("read");

const tabs = [
  { label: "Todos", value: "all" },
  { label: "Cargas de inventario", value: "IN" },
  { label: "Salidas", value: "OUT" }
];
const currentTab = ref("all");

// === 右滑手势 ===
const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0;
let touchStartY = 0;

const fetchTransactions = async () => {
  isLoading.value = true;
  try {
    const url = currentTab.value === "all" 
      ? "/api/transactions?page=1&page_size=50"
      : `/api/transactions?page=1&page_size=50&type=${currentTab.value}`;
      
    const res = await apiFetch(url);
    if (res.ok) {
      const data = await res.json();
      transactions.value = data.items || data;
    }
  } catch (e) {
    console.error(e);
  } finally {
    isLoading.value = false;
  }
};

const switchTab = (val) => {
  currentTab.value = val;
  fetchTransactions();
};

const openDetail = (tx) => {
  selectedTx.value = tx;
  drawerMode.value = "read";
  swipeX.value = 0;
};

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedTx.value = null;
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

// 全局手势
const onGlobalTouchStart = (e) => {
  if (drawerMode.value === "read" && selectedTx.value) {
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
    isSwiping.value = true;
  }
};

const onGlobalTouchMove = (e) => {
  if (!isSwiping.value) return;
  const deltaX = e.touches[0].clientX - touchStartX;
  const deltaY = e.touches[0].clientY - touchStartY;
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY)) {
    if (touchStartX < 50) {
      swipeX.value = Math.pow(deltaX, 1.05);
    }
  }
};

const onGlobalTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) closeDetail();
  else swipeX.value = 0;
};

onMounted(() => {
  fetchTransactions();
  window.addEventListener("touchstart", onGlobalTouchStart, { passive: true });
  window.addEventListener("touchmove", onGlobalTouchMove, { passive: false });
  window.addEventListener("touchend", onGlobalTouchEnd, { passive: true });
});

onUnmounted(() => {
  window.removeEventListener("touchstart", onGlobalTouchStart);
  window.removeEventListener("touchmove", onGlobalTouchMove);
  window.removeEventListener("touchend", onGlobalTouchEnd);
});
</script>
