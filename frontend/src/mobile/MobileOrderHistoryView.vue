<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-4 pt-6 pb-3 border-b border-line flex flex-col gap-3">
      <h1 class="text-lg font-bold text-primary flex items-center gap-1.5 mb-3">
        <FileText :size="18" class="text-accent shrink-0" />
        <span>{{ labels.title }}</span>
      </h1>

      <!-- 销售业绩看板（固有色主卡，保留渐变） -->
      <div class="bg-gradient-to-r from-blue-500 to-indigo-600 rounded-xl p-4 shadow-sm mb-3 flex items-center justify-between">
        <div>
          <p class="text-[11px] font-bold text-white/80 uppercase tracking-wider">{{ labels.todaySales }}</p>
          <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">$ {{ todayStats.sales.toFixed(2) }}</h2>
          <p class="text-[10px] text-white/80 font-medium mt-1">{{ todayStats.count }} {{ labels.ordersToday }} · {{ todayStats.pending }} {{ labels.pending }}</p>
        </div>
        <div class="w-12 h-12 ml-2 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-md shrink-0 border border-white/10"><TrendingUp :size="24" stroke-width="2.5" class="text-white" /></div>
      </div>

      <!-- 搜索框 -->
      <div class="relative">
        <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          v-model="searchQuery"
          type="text"
          :placeholder="labels.searchPlaceholder"
          class="w-full pl-9 pr-4 py-2 bg-surface border border-line rounded-xl text-sm shadow-sm"
        />
      </div>

      <!-- 状态过滤 -->
      <div class="flex bg-surface-muted p-1 rounded-xl">
        <button @click="statusFilter = 'ALL'" :class="statusFilter === 'ALL' ? 'bg-surface text-accent shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabAll }}</button>
        <button @click="statusFilter = 'UNPAID'" :class="statusFilter === 'UNPAID' ? 'bg-surface text-danger shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabUnpaid }}</button>
        <button @click="statusFilter = 'PAID'" :class="statusFilter === 'PAID' ? 'bg-surface text-success shadow-sm' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabPaid }}</button>
      </div>

      <!-- 日期过滤 -->
      <div class="flex items-center gap-2">
        <div class="relative flex-1 bg-surface border border-line rounded-lg flex items-center px-3 h-[38px] overflow-hidden">
          <Calendar :size="14" class="text-muted mr-2 shrink-0" />
          <span v-if="!startDate" class="text-muted text-[11px]">{{ labels.from }}</span>
          <span v-else class="text-primary text-[11px] font-bold">{{ startDate }}</span>
          <input type="date" v-model="startDate" class="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
        </div>
        <span class="text-muted text-xs">-</span>
        <div class="relative flex-1 bg-surface border border-line rounded-lg flex items-center px-3 h-[38px] overflow-hidden">
          <Calendar :size="14" class="text-muted mr-2 shrink-0" />
          <span v-if="!endDate" class="text-muted text-[11px]">{{ labels.to }}</span>
          <span v-else class="text-primary text-[11px] font-bold">{{ endDate }}</span>
          <input type="date" v-model="endDate" class="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
        </div>
      </div>
    </div>

    <!-- 加载状态 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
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
              {{ order.clientName || labels.generalClient }}
            </h3>
            <div class="flex items-center gap-2 mt-0.5">
              <p class="text-[10px] text-muted font-mono">{{ order.time }}</p>
              <span
                class="text-[9px] px-1.5 py-0.5 rounded font-bold uppercase"
                :class="{
                  'bg-success/10 text-success': (order.payment_status || order.paymentStatus) === 'PAID',
                  'bg-danger/10 text-danger': (order.payment_status || order.paymentStatus) === 'UNPAID',
                  'bg-warning/10 text-warning': (order.payment_status || order.paymentStatus) === 'PARTIAL',
                }"
              >
                {{ translatePaymentStatus(order.payment_status || order.paymentStatus) }}
              </span>
            </div>
          </div>
          <div class="text-right shrink-0">
            <p class="font-black text-base text-accent font-mono tabular-nums">${{ Number(order.totalUsd).toFixed(2) }}</p>
            <p v-if="(order.payment_status || order.paymentStatus) !== 'PAID'" class="text-[10px] text-danger font-bold mt-0.5">
              {{ labels.owed }}: ${{ (order.totalUsd - (order.paid_amount_usd || order.paidAmountUsd || 0)).toFixed(2) }}
            </p>
            <span class="text-[10px] text-muted mt-1 inline-block">{{ order.paymentMethod }}</span>
          </div>
        </div>
        <div class="flex items-center gap-2 pt-2 border-t border-line/50 mt-2">
          <span class="text-[10px] text-muted font-mono bg-surface-raised px-2 py-0.5 rounded">{{ order.orderId }}</span>
          <span class="text-[10px] text-muted">{{ order.items.length }} {{ labels.items }}</span>
        </div>
      </div>
      <ListEndHint :has-data="filteredOrders.length > 0" />
    </div>

    <!-- 详情弹窗 (底部抽屉) -->
    <Transition name="slide-up">
      <div v-if="selectedOrder" class="fixed inset-0 z-50 flex flex-col justify-end bg-black/60" @click.self="selectedOrder = null">
        <div class="bg-surface w-full h-[85vh] rounded-t-3xl flex flex-col overflow-hidden">

          <!-- 弹窗头部 -->
          <div class="px-5 py-4 border-b border-line flex justify-between items-center bg-surface shrink-0">
            <div>
              <h2 class="font-bold text-lg text-primary">{{ labels.detailTitle }}</h2>
              <p class="text-xs text-muted font-mono">{{ selectedOrder.orderId }}</p>
            </div>
            <div class="flex items-center gap-2">
              <!-- 电话与 WhatsApp -->
              <template v-if="selectedOrder.clientId && clientsMap[selectedOrder.clientId]?.phone">
                <a :href="`tel:${clientsMap[selectedOrder.clientId].phone}`" class="p-2 bg-accent/10 text-accent rounded-full active:scale-90 transition-transform">
                  <Phone :size="18" />
                </a>
                <a :href="`https://wa.me/${clientsMap[selectedOrder.clientId].phone.replace(/\D/g, '')}`" target="_blank" class="p-2 bg-success/10 text-success rounded-full active:scale-90 transition-transform">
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
            <!-- 收据区：保持纯白印刷视觉，不接 Token（toPng 导出需要真实白底黑字） -->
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

              <!-- 汇总区（印刷视觉保留） -->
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
          <div v-if="(selectedOrder.payment_status || selectedOrder.paymentStatus) !== 'PAID'" class="p-4 bg-surface border-t border-line shrink-0 pb-[calc(env(safe-area-inset-bottom)+16px)]">
            <button
              @click="openPayModal"
              class="w-full py-3.5 bg-success text-white rounded-xl font-bold text-sm flex justify-center items-center gap-2 active:scale-95 transition-transform shadow-lg"
            >
              <Wallet :size="20" />
              {{ labels.collectBtn }}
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
            <h2 class="font-bold text-lg text-primary">{{ labels.payTitle }}</h2>
            <button @click="showPayModal = false" class="p-2 bg-surface-raised rounded-full text-muted"><X :size="20"/></button>
          </div>
          <div class="p-5 flex flex-col gap-4">
            <div class="bg-surface-raised p-3 rounded-xl border border-line">
              <p class="text-xs text-muted mb-1">{{ labels.pendingDebt }}:</p>
              <p class="text-2xl font-black text-danger font-mono tabular-nums">${{ (selectedOrder.totalUsd - (selectedOrder.paid_amount_usd || 0)).toFixed(2) }}</p>
            </div>
            <div>
              <label class="text-xs font-bold text-muted mb-1 block">{{ labels.amountLabel }}</label>
              <input v-model="payAmount" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-3 text-lg font-black outline-none focus:border-success" />
            </div>
            <div>
              <label class="text-xs font-bold text-muted mb-1 block">{{ labels.payMethod }}</label>
              <select v-model="payMethod" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-3 text-sm font-bold outline-none focus:border-success">
                <option value="Cash_USD">Efectivo USD</option>
                <option value="Cash_BS">Efectivo Bs.</option>
                <option value="Pago_Movil">Pago Móvil</option>
                <option value="Transfer">Transferencia</option>
              </select>
            </div>
          </div>
          <div class="px-5 py-4 border-t border-line bg-surface flex justify-end gap-2">
            <button @click="showPayModal = false" class="px-4 py-2 text-sm font-bold text-muted">{{ labels.cancel }}</button>
            <button @click="submitOrderPayment" :disabled="isPaying" class="px-6 py-2 bg-success text-white rounded-xl text-sm font-bold shadow-md disabled:opacity-50">
              {{ isPaying ? labels.processing : labels.confirm }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>

  <!-- 轻提示 -->
  <Teleport to="body">
    <Transition name="slide-down">
      <div v-if="toastMsg" class="fixed top-12 left-1/2 -translate-x-1/2 z-[99999] bg-success text-white text-sm font-bold px-6 py-2.5 rounded-full shadow-lg flex items-center gap-2">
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
import ListEndHint from "../components/ui/ListEndHint.vue";

// 临时硬编码文案（下一步接入 useI18n 后统一替换为 t.xxx）
const labels = {
  title: "Pedidos",
  todaySales: "Ventas de Hoy",
  ordersToday: "pedidos hoy",
  pending: "por cobrar",
  searchPlaceholder: "Buscar pedido o cliente...",
  tabAll: "Todos",
  tabUnpaid: "Por Cobrar",
  tabPaid: "Pagados",
  from: "Desde",
  to: "Hasta",
  empty: "No se encontraron pedidos",
  generalClient: "Cliente General",
  owed: "Debe",
  items: "artículos",
  detailTitle: "Detalle del Pedido",
  collectBtn: "Cobrar Pedido",
  payTitle: "Registrar Cobro",
  pendingDebt: "Deuda pendiente",
  amountLabel: "Monto a cobrar (USD)",
  payMethod: "Método de Pago",
  cancel: "Cancelar",
  confirm: "Confirmar",
  processing: "Procesando...",
};

const props = defineProps({
  initialOrderId: { type: String, default: null }
});

const { lang } = useI18n(); // 保留引用，为后续完整 i18n 化预留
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
  const today = new Date().toLocaleDateString('en-CA');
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

  if (searchQuery.value.trim()) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(
      (o) =>
        (o.orderId && o.orderId.toLowerCase().includes(q)) ||
        (o.clientName && o.clientName.toLowerCase().includes(q))
    );
  }

  if (statusFilter.value === "UNPAID") {
    result = result.filter(o => (o.payment_status || o.paymentStatus) !== 'PAID');
  } else if (statusFilter.value === "PAID") {
    result = result.filter(o => (o.payment_status || o.paymentStatus) === 'PAID');
  }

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
  toastTimer = setTimeout(() => { toastMsg.value = ""; }, 2000);
};

const openPayModal = () => {
  if (!selectedOrder.value.clientId && !selectedOrder.value.clientName) {
    return alert("No se puede cobrar: Pedido sin cliente asociado.");
  }
  const orderDebt = selectedOrder.value.totalUsd - (selectedOrder.value.paid_amount_usd || selectedOrder.value.paidAmountUsd || 0);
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
        target_order_id: selectedOrder.value.dbId,
      }),
    });

    if (res.ok) {
      showPayModal.value = false;
      selectedOrder.value = null;
      showToast('Cobro registrado');
      await fetchOrders();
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