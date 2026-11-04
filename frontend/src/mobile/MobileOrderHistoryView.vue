<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-4 pt-6 pb-3 border-b border-line flex flex-col gap-3">
      <h1 class="text-lg font-bold text-primary flex items-center gap-1.5">
        <FileText :size="18" class="text-accent shrink-0" />
        <span>{{ lang === 'zh' ? '订单查询' : (lang === 'en' ? 'Order History' : 'Pedidos') }}</span>
      </h1>

      <!-- 搜索框 -->
      <div class="relative">
        <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          v-model="searchQuery"
          type="text"
          :placeholder="lang === 'zh' ? '搜索单号或客户名...' : 'Buscar pedido o cliente...'"
          class="w-full pl-9 pr-4 py-2 bg-surface border border-line rounded-xl text-sm focus:outline-none focus:border-accent"
        />
      </div>

      <!-- 状态过滤 -->
      <div class="flex bg-surface-muted p-1 rounded-xl">
        <button @click="statusFilter = 'ALL'" :class="statusFilter === 'ALL' ? 'bg-surface text-accent shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">Todos</button>
        <button @click="statusFilter = 'UNPAID'" :class="statusFilter === 'UNPAID' ? 'bg-surface text-rose-500 shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">Por Cobrar</button>
        <button @click="statusFilter = 'PAID'" :class="statusFilter === 'PAID' ? 'bg-surface text-emerald-500 shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">Pagados</button>
      </div>

      <!-- 日期过滤 -->
      <div class="flex items-center gap-2">
        <div class="relative flex-1 bg-surface border border-line rounded-lg flex items-center px-3 h-[38px] overflow-hidden">
          <Calendar :size="14" class="text-muted mr-2 shrink-0" />
          <span v-if="!startDate" class="text-muted text-[11px]">Desde</span>
          <span v-else class="text-primary text-[11px] font-bold">{{ startDate }}</span>
          <input type="date" v-model="startDate" class="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
        </div>
        <span class="text-muted text-xs">-</span>
        <div class="relative flex-1 bg-surface border border-line rounded-lg flex items-center px-3 h-[38px] overflow-hidden">
          <Calendar :size="14" class="text-muted mr-2 shrink-0" />
          <span v-if="!endDate" class="text-muted text-[11px]">Hasta</span>
          <span v-else class="text-primary text-[11px] font-bold">{{ endDate }}</span>
          <input type="date" v-model="endDate" class="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
        </div>
      </div>
    </div>

    <!-- 加载状态 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
    </div>

    <!-- 空状态 -->
    <div v-else-if="filteredOrders.length === 0" class="px-5 py-20 text-center flex flex-col items-center">
      <FileX :size="48" class="text-muted mb-4 opacity-50" />
      <p class="text-muted text-sm">{{ lang === 'zh' ? '没有找到相关订单' : 'No se encontraron pedidos' }}</p>
    </div>

    <!-- 订单列表 -->
    <div v-else class="px-4 mt-4 space-y-3">
      <div
        v-for="order in filteredOrders"
        :key="order.orderId"
        @click="openDetail(order)"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex justify-between items-start mb-2">
          <div class="flex-1 min-w-0 pr-3">
            <h3 class="font-bold text-sm text-primary truncate">
              {{ order.clientName || 'Cliente General' }}
            </h3>
            <div class="flex items-center gap-2 mt-0.5">
              <p class="text-[10px] text-muted font-mono">{{ order.time }}</p>
              <span 
                class="text-[9px] px-1.5 py-0.5 rounded font-bold uppercase"
                :class="{
                  'bg-emerald-100 text-emerald-700': (order.payment_status || order.paymentStatus) === 'PAID',
                  'bg-rose-100 text-rose-700': (order.payment_status || order.paymentStatus) === 'UNPAID',
                  'bg-amber-100 text-amber-700': (order.payment_status || order.paymentStatus) === 'PARTIAL',
                }"
              >
                {{ order.payment_status || order.paymentStatus || 'UNPAID' }}
              </span>
            </div>
          </div>
          <div class="text-right shrink-0">
            <p class="font-black text-base text-accent">${{ Number(order.totalUsd).toFixed(2) }}</p>
            <p v-if="(order.payment_status || order.paymentStatus) !== 'PAID'" class="text-[10px] text-rose-500 font-bold mt-0.5">
              Debe: ${{ (order.totalUsd - (order.paid_amount_usd || order.paidAmountUsd || 0)).toFixed(2) }}
            </p>
            <span class="text-[10px] text-muted mt-1 inline-block">{{ order.paymentMethod }}</span>
          </div>
        </div>
        <div class="flex items-center gap-2 pt-2 border-t border-line/50 mt-2">
          <span class="text-[10px] text-muted font-mono bg-surface-raised px-2 py-0.5 rounded">{{ order.orderId }}</span>
          <span class="text-[10px] text-muted">{{ order.items.length }} artículos</span>
        </div>
      </div>
    </div>

    <!-- 详情弹窗 (底部抽屉) -->
    <Transition name="slide-up">
      <div v-if="selectedOrder" class="fixed inset-0 z-50 flex flex-col justify-end bg-black/60" @click.self="selectedOrder = null">
        <div class="bg-surface w-full h-[85vh] rounded-t-3xl flex flex-col overflow-hidden">
          
          <!-- 弹窗头部 (固定不动) -->
          <div class="px-5 py-4 border-b border-line flex justify-between items-center bg-surface shrink-0">
            <div>
              <h2 class="font-bold text-lg text-primary">Detalle del Pedido</h2>
              <p class="text-xs text-muted font-mono">{{ selectedOrder.orderId }}</p>
            </div>
            <div class="flex items-center gap-2">
              <!-- 电话与 WhatsApp -->
              <template v-if="selectedOrder.clientId && clientsMap[selectedOrder.clientId]?.phone">
                <a :href="`tel:${clientsMap[selectedOrder.clientId].phone}`" class="p-2 bg-accent/10 text-accent rounded-full active:scale-90 transition-transform">
                  <Phone :size="18" />
                </a>
                <a :href="`https://wa.me/${clientsMap[selectedOrder.clientId].phone.replace(/\D/g, '')}`" target="_blank" class="p-2 bg-emerald-500/10 text-emerald-600 rounded-full active:scale-90 transition-transform">
                  <MessageCircle :size="18" />
                </a>
              </template>
              <!-- 下载按钮 -->
              <button @click="downloadReceipt" :disabled="isDownloading" class="p-2 bg-accent text-white rounded-full active:scale-90 transition-transform disabled:opacity-50">
                <Download :size="18" />
              </button>
              <!-- 关闭按钮 -->
              <button @click="selectedOrder = null" class="p-2 bg-surface-raised rounded-full text-muted active:scale-90 transition-transform">
                <X :size="20" />
              </button>
            </div>
          </div>

          <!-- 滚动内容区 -->
          <div class="flex-1 overflow-y-auto bg-surface-raised p-4">
            <!-- 截图核心区域 (纯白背景收据) -->
            <div ref="receiptRef" class="bg-white p-6 rounded-xl border border-line mx-auto w-full max-w-[400px] text-black shadow-sm">
              
              <!-- 公司抬头 -->
              <div class="text-center border-b-2 border-gray-800 pb-4 mb-4">
                <h1 class="text-xl font-black uppercase tracking-tight">TOS ERP</h1>
                <p class="text-xs font-bold text-gray-700">AUTOPARTES VENEZUELA</p>
                <p class="text-[10px] text-gray-500 mt-1">Valera, Trujillo - Venezuela</p>
                <p class="text-[10px] text-gray-500">Fecha: {{ selectedOrder.time }}</p>
                <p class="text-[10px] text-gray-500 font-mono mt-1">Pedido: {{ selectedOrder.orderId }}</p>
              </div>

              <!-- 客户信息 -->
              <div class="mb-4">
                <p class="text-[10px] font-bold text-gray-500 uppercase tracking-wider">Datos del Cliente</p>
                <p class="font-black text-sm mt-0.5">{{ selectedOrder.clientName }}</p>
                <p class="text-xs text-gray-700">Teléfono: {{ clientsMap[selectedOrder.clientId]?.phone || 'N/A' }}</p>
              </div>

              <!-- 商品明细表格 -->
              <table class="w-full text-left mb-4">
                <thead>
                  <tr class="border-b border-gray-300 text-[10px] text-gray-500 uppercase">
                    <th class="py-1">Descripción</th>
                    <th class="py-1 text-center">Cant</th>
                    <th class="py-1 text-right">Subtotal</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in selectedOrder.items" :key="item.oem" class="border-b border-gray-100 text-xs">
                    <td class="py-2 pr-2">
                      <p class="font-bold text-gray-800">{{ item.name }}</p>
                      <p class="text-[9px] text-gray-500 font-mono">{{ item.oem }}</p>
                    </td>
                    <td class="py-2 text-center text-gray-600">{{ item.quantity }}</td>
                    <td class="py-2 text-right font-bold text-gray-800">${{ Number(item.price * item.quantity).toFixed(2) }}</td>
                  </tr>
                </tbody>
              </table>

              <!-- 汇总区 -->
              <div class="border-t border-gray-300 pt-2 text-xs space-y-1">
                <div class="flex justify-between text-gray-600"><span>Base:</span> <span>${{ Number(selectedOrder.baseAmountUsd).toFixed(2) }}</span></div>
                <div class="flex justify-between text-gray-600" v-if="selectedOrder.taxAmountUsd > 0"><span>IVA:</span> <span>${{ Number(selectedOrder.taxAmountUsd).toFixed(2) }}</span></div>
                <div class="flex justify-between font-black text-base mt-2 pt-2 border-t border-gray-800"><span>Total USD:</span> <span>${{ Number(selectedOrder.totalUsd).toFixed(2) }}</span></div>
                <div class="flex justify-between text-gray-500"><span>Total Bs:</span> <span>{{ (selectedOrder.totalUsd * selectedOrder.bcvRate).toFixed(2) }} Bs.</span></div>
                
                <div class="flex justify-between font-bold mt-2 text-emerald-600"><span>Pagado:</span> <span>${{ Number(selectedOrder.paid_amount_usd || selectedOrder.paidAmountUsd || 0).toFixed(2) }}</span></div>
                <div class="flex justify-between font-bold text-rose-600" v-if="(selectedOrder.payment_status || selectedOrder.paymentStatus) !== 'PAID'">
                  <span>Deuda pendiente:</span> 
                  <span>${{ (selectedOrder.totalUsd - (selectedOrder.paid_amount_usd || selectedOrder.paidAmountUsd || 0)).toFixed(2) }}</span>
                </div>
              </div>

              <!-- 底部水印 -->
              <div class="mt-8 text-center text-[9px] text-gray-400">
                Generado por TOS ERP
              </div>

            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { FileText, Search, FileX, X, Phone, MessageCircle, Calendar, Download } from "lucide-vue-next";
import { toPng } from "html-to-image";
import { apiFetch } from "../utils/api";
import { useI18n } from "../composables/useI18n";

const { lang } = useI18n();
const orders = ref([]);
const clientsMap = ref({});
const isLoading = ref(true);

const searchQuery = ref("");
const statusFilter = ref("ALL");
const startDate = ref("");
const endDate = ref("");
const selectedOrder = ref(null);

const receiptRef = ref(null);
const isDownloading = ref(false);

const filteredOrders = computed(() => {
  let result = orders.value;

  // 1. 搜索词
  if (searchQuery.value.trim()) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(
      (o) =>
        (o.orderId && o.orderId.toLowerCase().includes(q)) ||
        (o.clientName && o.clientName.toLowerCase().includes(q))
    );
  }

  // 2. 状态过滤
  if (statusFilter.value === "UNPAID") {
    result = result.filter(o => (o.payment_status || o.paymentStatus) !== 'PAID');
  } else if (statusFilter.value === "PAID") {
    result = result.filter(o => (o.payment_status || o.paymentStatus) === 'PAID');
  }

  // 3. 日期过滤 (兼容 iOS Safari)
  if (startDate.value || endDate.value) {
    result = result.filter(o => {
      const d = (o.time || o.created_at || "").substring(0, 10);
      if (startDate.value && d < startDate.value) return false;
      if (endDate.value && d > endDate.value) return false;
      return true;
    });
  }

  return result;
});

const downloadReceipt = async () => {
  if (!receiptRef.value || isDownloading.value) return;
  isDownloading.value = true;
  try {
    await new Promise(r => setTimeout(r, 100));
    const dataUrl = await toPng(receiptRef.value, {
      pixelRatio: 2,
      backgroundColor: "#ffffff",
    });
    const link = document.createElement("a");
    link.download = `Pedido_${selectedOrder.value.orderId}.png`;
    link.href = dataUrl;
    link.click();
  } catch (e) {
    console.error("生成图片失败", e);
    alert("Error al generar imagen");
  } finally {
    isDownloading.value = false;
  }
};

const fetchOrders = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch("/api/pos/orders");
    if (res.ok) {
      orders.value = await res.json();
    }
    const resC = await apiFetch("/api/clients");
    if (resC.ok) {
      const clients = await resC.json();
      const map = {};
      clients.forEach(c => map[c.id] = c);
      clientsMap.value = map;
    }
  } catch (e) {
    console.error(e);
  } finally {
    isLoading.value = false;
  }
};

const openDetail = (order) => {
  selectedOrder.value = order;
};

onMounted(() => {
  fetchOrders();
});
</script>

<style scoped>
.slide-up-enter-active,
.slide-up-leave-active {
  transition: opacity 0.3s ease;
}
.slide-up-enter-active .bg-surface,
.slide-up-leave-active .bg-surface {
  transition: transform 0.3s cubic-bezier(0.25, 1, 0.5, 1);
}
.slide-up-enter-from,
.slide-up-leave-to {
  opacity: 0;
}
.slide-up-enter-from .bg-surface,
.slide-up-leave-to .bg-surface {
  transform: translateY(100%);
}
</style>
