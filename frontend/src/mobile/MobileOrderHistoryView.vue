<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-4 pt-6 pb-3 border-b border-line flex flex-col gap-3">
      <h1 class="text-lg font-bold text-primary flex items-center gap-1.5 mb-3">
        <FileText :size="18" class="text-accent shrink-0" />
        <span>{{ lang === 'zh' ? '订单查询' : (lang === 'en' ? 'Order History' : 'Pedidos') }}</span>
      </h1>

      <!-- 销售业绩看板 -->
      <div class="bg-gradient-to-r from-blue-500 to-indigo-600 rounded-xl p-4 shadow-sm mb-3 flex items-center justify-between">
        <div>
          <p class="text-[11px] font-bold text-blue-100 uppercase tracking-wider">Ventas de Hoy</p>
          <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">$ {{ todayStats.sales.toFixed(2) }}</h2>
          <p class="text-[10px] text-blue-100 font-medium mt-1">{{ todayStats.count }} pedidos hoy · {{ todayStats.pending }} por cobrar</p>
        </div>
        <div class="w-12 h-12 ml-2 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-md shrink-0 border border-white/10"><TrendingUp :size="24" stroke-width="2.5" class="text-white" /></div>
      </div>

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
                {{ translatePaymentStatus(order.payment_status || order.paymentStatus) }}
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
              
    <!-- 轻提示 -->
    <Teleport to="body">
      <Transition name="slide-down">
        <div v-if="toastMsg" class="fixed top-12 left-1/2 -translate-x-1/2 z-[99999] bg-emerald-500 text-white text-sm font-bold px-6 py-2.5 rounded-full shadow-lg flex items-center gap-2">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path></svg>
          {{ toastMsg }}
        </div>
      </Transition>
    </Teleport>
    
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
          
          <!-- 底部固定操作栏 (不参与小票截图) -->
          <div v-if="(selectedOrder.payment_status || selectedOrder.paymentStatus) !== 'PAID'" class="p-4 bg-surface border-t border-line shrink-0 pb-safe">
            <button 
              @click="openPayModal"
              class="w-full py-3.5 bg-emerald-600 text-white rounded-xl font-bold text-sm flex justify-center items-center gap-2 active:scale-95 transition-transform shadow-lg"
            >
              <Wallet :size="20" />
              {{ lang === 'zh' ? '立即收款' : 'Cobrar Pedido' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>

    <!-- 收款弹窗 -->
    <Teleport to="body">
      <Transition name="slide-down">
        <div v-if="showPayModal" class="fixed inset-0 z-[10000] flex items-center justify-center bg-black/60 px-4" @click.self="showPayModal = false">
          <div class="bg-surface w-full max-w-sm rounded-3xl shadow-2xl overflow-hidden flex flex-col">
            <div class="px-5 py-4 border-b border-line flex justify-between items-center">
              <h2 class="font-bold text-lg text-primary">Registrar Cobro</h2>
              <button @click="showPayModal = false" class="p-2 bg-surface-raised rounded-full text-muted"><X :size="20"/></button>
            </div>
            <div class="p-5 flex flex-col gap-4">
              <div class="bg-surface-raised p-3 rounded-xl border border-line">
                <p class="text-xs text-muted mb-1">Deuda pendiente:</p>
                <p class="text-2xl font-black text-rose-500">${{ (selectedOrder.totalUsd - (selectedOrder.paid_amount_usd || 0)).toFixed(2) }}</p>
              </div>
              <div>
                <label class="text-xs font-bold text-muted mb-1 block">Monto a cobrar (USD)</label>
                <input v-model="payAmount" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-3 text-lg font-black outline-none focus:border-emerald-500" />
              </div>
              <div>
                <label class="text-xs font-bold text-muted mb-1 block">Método de Pago</label>
                <select v-model="payMethod" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-3 text-sm font-bold outline-none focus:border-emerald-500">
                  <option value="Cash_USD">Efectivo USD</option>
                  <option value="Cash_BS">Efectivo Bs.</option>
                  <option value="Pago_Movil">Pago Móvil</option>
                  <option value="Transfer">Transferencia</option>
                </select>
              </div>
            </div>
            <div class="px-5 py-4 border-t border-line bg-surface flex justify-end gap-2">
              <button @click="showPayModal = false" class="px-4 py-2 text-sm font-bold text-muted">Cancelar</button>
              <button @click="submitOrderPayment" :disabled="isPaying" class="px-6 py-2 bg-emerald-600 text-white rounded-xl text-sm font-bold shadow-md disabled:opacity-50">
                {{ isPaying ? 'Procesando...' : 'Confirmar' }}
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
    
    <!-- 轻提示 -->
    <Teleport to="body">
      <Transition name="slide-down">
        <div v-if="toastMsg" class="fixed top-12 left-1/2 -translate-x-1/2 z-[99999] bg-emerald-500 text-white text-sm font-bold px-6 py-2.5 rounded-full shadow-lg flex items-center gap-2">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path></svg>
          {{ toastMsg }}
        </div>
      </Transition>
    </Teleport>
    
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import { FileText, Search, FileX, X, Phone, MessageCircle, Calendar, Download, Wallet, TrendingUp } from "lucide-vue-next";
import { toPng } from "html-to-image";
import { apiFetch } from "../utils/api";
import { useI18n } from "../composables/useI18n";

const props = defineProps({
  initialOrderId: { type: String, default: null }
});

const { lang } = useI18n();
const orders = ref([]);

const translatePaymentStatus = (status) => {
  if (status === 'PAID') return 'PAGADO';
  if (status === 'PARTIAL') return 'ABONADO';
  if (status === 'UNPAID') return 'PENDIENTE';
  return status || 'PENDIENTE';
};
const clientsMap = ref({});
const isLoading = ref(true);

const searchQuery = ref("");
const statusFilter = ref("ALL");
const startDate = ref("");
const endDate = ref("");
const selectedOrder = ref(null);

const receiptRef = ref(null);
const isDownloading = ref(false);

const todayStats = computed(() => {
  const today = new Date().toLocaleDateString('en-CA'); // 使用本地时区 YYYY-MM-DD
  const todayOrders = orders.value.filter(o => (o.time || o.created_at || '').startsWith(today));
  
  const todaySales = todayOrders.reduce((sum, o) => sum + (Number(o.total_usd || o.totalUsd) || 0), 0);
  const pendingCount = orders.value.filter(o => (o.payment_status || o.paymentStatus) !== 'PAID').length;
  
  return {
    sales: todaySales,
    count: todayOrders.length,
    pending: pendingCount
  };
});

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

const showPayModal = ref(false);
const payAmount = ref(0);
const payMethod = ref("Cash_USD");
const isPaying = ref(false);
const toastMsg = ref("");
let toastTimer = null;
const showToast = (msg) => {
  toastMsg.value = msg;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastMsg.value = ""; }, 500);
};

const openPayModal = () => {
  if (!selectedOrder.value.clientId && !selectedOrder.value.clientName) {
    return alert("No se puede cobrar: Pedido sin cliente asociado.");
  }
  const orderDebt = selectedOrder.value.totalUsd - (selectedOrder.value.paid_amount_usd || selectedOrder.value.paidAmountUsd || 0);
  // 兼容性处理：如果订单欠款大于客户总欠款，默认填入客户总欠款
  const clientDebt = clientsMap.value[selectedOrder.value.clientId]?.debt || orderDebt;
  const maxPay = Math.min(orderDebt, clientDebt);
  payAmount.value = Number(maxPay.toFixed(2));
  showPayModal.value = true;
};

const submitOrderPayment = async () => {
  if (payAmount.value <= 0) return alert("Monto inválido");
  isPaying.value = true;
  try {
    const clientName = clientsMap.value[selectedOrder.value.clientId]?.name || selectedOrder.value.clientName;
    if (!clientName) throw new Error("Cliente no encontrado");

    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({
        client_name: clientName,
        amount_paid: payAmount.value,
        currency: "USD",
        payment_method: payMethod.value,
        target_order_id: selectedOrder.value.dbId, // 传入当前订单的 DB ID
      }),
    });

    if (res.ok) {
      // 1. 关闭所有弹窗
      showPayModal.value = false;
      selectedOrder.value = null; 
      
      // 2. 显示轻提示
      showToast('exitoso');
      
      // 3. 重新拉取最新列表
      await fetchOrders();
      
      // 4. 通知客户页刷新
      window.dispatchEvent(new Event('refresh-app-data'));
    } else {
      const err = await res.json();
      showToast(`Error: ${err.detail || 'Desconocido'}`);
      showPayModal.value = false;
    }
  } catch (e) {
    console.error(e);
    showToast("Error de red");
    showPayModal.value = false;
  } finally {
    isPaying.value = false;
  }
};

const openDetail = (order) => {
  selectedOrder.value = order;
};

watch(() => props.initialOrderId, async (newId) => {
  if (newId) {
    isLoading.value = true;
    try {
      const res = await apiFetch(`/api/pos/orders?q=${encodeURIComponent(newId)}`);
      if (res.ok) {
        const data = await res.json();
        if (data.length > 0) {
           orders.value = data;
        }
        const target = data.find(o => o.orderId === newId);
        if (target) {
          openDetail(target);
        } else {
          showToast("Pedido no encontrado");
        }
      }
    } catch(e) {
      console.error(e);
    } finally {
      isLoading.value = false;
    }
  } else {
    // 🌟 核心修复：没有传 ID 的时候，直接调用 fetchOrders 拉取全部数据，并关掉转圈
    if (isLoading.value) {
      fetchOrders();
    }
  }
}, { immediate: true });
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

<style scoped>


.slide-down-enter-active {
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}
.slide-down-leave-active {
  transition: all 0.2s ease-in;
}
.slide-down-enter-from,
.slide-down-leave-to {
  opacity: 0;
  transform: translate(-50%, -30px);
}
</style>

