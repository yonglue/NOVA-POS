<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line">
      <div class="bg-gradient-to-r from-rose-500 to-rose-600 rounded-xl p-4 shadow-sm mb-4 flex items-center justify-between">
        <div>
          <p class="text-[11px] font-bold text-rose-100 uppercase tracking-wider">Total por cobrar</p>
          <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">
            $ {{ formatMoney(totalDebt) }}
          </h2>
        </div>
        <div class="w-10 h-10 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-sm">
          <HandCoins :size="20" class="text-white" />
        </div>
      </div>
      
      <!-- 搜索与过滤 -->
      <div class="flex items-center gap-2">
        <div class="relative flex-1">
          <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Buscar cliente o tienda..."
            class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-2.5 text-sm outline-none focus:border-accent transition-colors"
          />
        </div>
        <button
          @click="showOnlyDebt = !showOnlyDebt"
          class="h-[42px] px-3 rounded-xl border font-bold text-xs transition-colors flex items-center shrink-0"
          :class="showOnlyDebt ? 'bg-rose-50 border-rose-200 text-rose-600' : 'bg-surface border-line text-secondary'"
        >
          {{ showOnlyDebt ? 'Con Deuda' : 'Todos' }}
        </button>
      </div>
    </div>

    <!-- 客户列表 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
    </div>

    <div v-else class="px-5 mt-4 space-y-3">
      <div
        v-for="client in filteredClients"
        :key="client.id"
        @click="openDetail(client)"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex justify-between items-center">
          <div class="flex-1 min-w-0 pr-3">
            <h3 class="font-bold text-sm text-primary truncate">{{ client.name }}</h3>
            <p class="text-xs text-muted mt-0.5 truncate">
              {{ client.store_name || t.common.mobileNoStoreName }}
            </p>
            <div class="mt-2 flex items-center gap-2">
              <span
                class="text-sm font-black font-mono tabular-nums"
                :class="client.debt > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-muted'"
              >
                $ {{ formatMoney(client.debt) }}
              </span>
            </div>
          </div>
          <ChevronRight :size="18" class="text-muted shrink-0" />
        </div>
      </div>
      <div v-if="filteredClients.length === 0" class="text-center py-10 text-muted text-xs">
        No hay clientes registrados.
      </div>
    </div>

    <!-- 右下角悬浮新增按钮 -->
    <button
      @click="openCreateForm"
      class="fixed bottom-[80px] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-lg flex items-center justify-center z-20 active:scale-95 transition-transform"
    >
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情面板 (Teleport) ==================== -->
    <Teleport to="body">
      <div v-if="selectedClient && drawerMode === 'read'" class="fixed inset-0 z-[100] flex flex-col justify-end">
        <!-- 黑色遮罩 -->
        <div class="absolute inset-0 bg-black/60 backdrop-blur-sm transition-opacity" @click="selectedClient = null"></div>
        
        <!-- 滑动容器：添加 touch-action: none 防止浏览器原生滚动干扰 -->
        <div 
          class="relative w-full h-[90vh] bg-surface-raised rounded-t-3xl flex flex-col overflow-hidden shadow-2xl z-[10000]"
          :style="{ transform: `translateY(${dragY}px)`, transition: isDragging ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', touchAction: 'none' }"
          @pointerdown="onPointerDown"
          @pointermove="onPointerMove"
          @pointerup="onPointerUp"
          @pointercancel="onPointerUp"
        >
          <!-- 顶部拖拽条 (触摸/点击可直接关闭) -->
          <div class="w-full flex justify-center py-2 shrink-0 absolute top-0 inset-x-0 z-20 cursor-pointer" @click="selectedClient = null">
            <div class="w-12 h-1.5 bg-slate-300 dark:bg-slate-600 rounded-full"></div>
          </div>

          <!-- 详情 Header -->
          <header class="px-5 pt-6 pb-4 flex items-center justify-between border-b border-line bg-surface shrink-0 z-10">
            <button @click="selectedClient = null" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors">
              <ArrowLeft :size="20" class="text-primary" />
            </button>
            <h2 class="font-bold text-sm text-primary">Detalles del cliente</h2>
            <div class="flex items-center gap-1">
              <button @click="openEditForm(selectedClient)" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors">
                <Edit3 :size="18" />
              </button>
              <button @click="confirmDelete" class="p-2 rounded-full text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 transition-colors">
                <Trash2 :size="18" />
              </button>
            </div>
          </header>

          <!-- 详情内容区 -->
          <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24">
            <div class="flex flex-col items-center justify-center pt-2">
              <div class="w-20 h-20 rounded-full bg-gradient-to-tr from-blue-500 to-indigo-600 flex items-center justify-center text-white font-black text-3xl shadow-sm mb-3 shrink-0">
                {{ selectedClient.name.charAt(0).toUpperCase() }}
              </div>
              <h1 class="text-xl font-bold text-primary text-center px-4">{{ selectedClient.name }}</h1>
              <p class="text-sm text-muted mt-1">{{ selectedClient.store_name || t.common.mobileNoStoreName }}</p>
              <p class="text-xs font-mono text-accent mt-1 bg-accent/10 px-2 py-0.5 rounded">{{ selectedClient.client_code || 'S/N' }}</p>
            </div>

            <!-- 欠款卡片 -->
            <div class="bg-gradient-to-br from-rose-500 to-rose-600 rounded-xl p-5 shadow-sm">
              <p class="text-[11px] font-bold text-rose-100 uppercase tracking-widest">Deuda actual</p>
              <h2 class="text-4xl font-black text-white font-mono mt-1">$ {{ formatMoney(selectedClient.debt) }}</h2>
              <div class="mt-4 pt-4 border-t border-white/20 flex justify-between text-xs text-rose-100">
                <span>Límite de crédito</span>
                <span class="font-bold font-mono">$ {{ formatMoney(selectedClient.credit_limit) }}</span>
              </div>
            </div>

            <!-- 账龄看板 -->
            <div v-if="currentAging" class="bg-surface p-4 rounded-xl border border-line">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider mb-3">Resumen de Antigüedad</h3>
              <div class="grid grid-cols-4 gap-1 text-center">
                <div>
                  <p class="text-[10px] text-muted mb-1">Por Vencer</p>
                  <p class="text-xs font-bold text-primary">${{ currentAging.current.toFixed(2) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">1-30 Días</p>
                  <p class="text-xs font-bold text-amber-500">${{ currentAging.overdue_1_30.toFixed(2) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">31-60 Días</p>
                  <p class="text-xs font-bold text-rose-500">${{ currentAging.overdue_31_60.toFixed(2) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">60+ Días</p>
                  <p class="text-xs font-bold text-red-600">${{ currentAging.overdue_60_plus.toFixed(2) }}</p>
                </div>
              </div>
            </div>

            <!-- 空状态提示 (当没有账龄和历史时) -->
            <div v-if="!currentAging && clientHistory.length === 0" class="text-center py-10 text-muted text-xs">
              No hay registros de cuenta detallados.
            </div>

            <!-- 历史记录 -->
            <div class="space-y-3">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider ml-1">Historial de transacciones</h3>
              <div v-if="clientHistory.length === 0" class="text-center py-6 text-xs text-muted bg-surface rounded-xl border border-line">
                Sin historial
              </div>
              <div
                v-for="record in clientHistory"
                :key="record.id"
                class="bg-surface rounded-xl p-3 border border-line flex justify-between items-center"
              >
                <div>
                  <p class="text-xs font-bold text-primary">{{ record.payment_method === "Fiado" ? "Fiado" : "Pago/Venta" }}</p>
                  <p class="text-[10px] text-muted font-mono mt-0.5">{{ record.timestamp }}</p>
                </div>
                <p class="text-sm font-black font-mono text-rose-500 dark:text-rose-400">+${{ formatMoney(record.total_amount || record.amount_usd) }}</p>
              </div>
            </div>
          </div>

          <!-- 详情底部操作栏 -->
          <div class="absolute bottom-0 inset-x-0 p-3 bg-surface border-t border-line flex items-center gap-2 pb-safe z-10">
            <button @click="downloadMobileStatement(selectedClient)" class="flex-1 h-11 bg-indigo-50 dark:bg-indigo-950/30 text-indigo-600 dark:text-indigo-400 rounded-xl font-bold text-xs">Cuenta</button>
            <button v-if="selectedClient.phone" @click="sendMobileWhatsApp(selectedClient)" class="flex-1 h-11 bg-[#25D366]/10 text-[#25D366] rounded-xl font-bold text-xs flex items-center justify-center gap-1">
              <MessageCircle :size="16" /> WhatsApp
            </button>
            <a v-if="selectedClient.phone" :href="`tel:${selectedClient.phone}`" class="w-11 h-11 bg-accent/10 text-accent rounded-xl flex items-center justify-center shrink-0"><Phone :size="18" /></a>
            <button v-if="selectedClient.debt > 0" @click="showPayModal = true" class="flex-[1.2] h-11 bg-emerald-600 text-white rounded-xl font-black text-xs shadow-sm flex items-center justify-center gap-1">
              <HandCoins :size="16" /> Cobrar
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 新增/编辑表单 (Teleport) ==================== -->
    <Teleport to="body">
      <div v-if="drawerMode === 'create' || drawerMode === 'edit'" class="fixed inset-0 z-[100] flex flex-col bg-surface">
        <header class="px-5 py-4 flex items-center justify-between border-b border-line bg-surface shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">Cancelar</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? 'Nuevo Cliente' : 'Editar Cliente' }}</h2>
          <button @click="saveClient" class="text-accent font-bold text-sm">Guardar</button>
        </header>
        
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24 bg-surface-raised">
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Código Cliente</label>
            <input v-model="formData.client_code" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Nombre *</label>
            <input v-model="formData.name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Tienda</label>
            <input v-model="formData.store_name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Teléfono</label>
            <input v-model="formData.phone" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">RIF / Cédula</label>
            <input v-model="formData.rif_or_cedula" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Dirección</label>
            <input v-model="formData.address" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Límite Crédito ($)</label>
              <input v-model.number="formData.credit_limit" type="number" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Plazo (Días)</label>
              <input v-model.number="formData.payment_terms" type="number" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 收款弹窗 -->
    <MobilePaymentModal
      :visible="showPayModal"
      :client-debt="selectedClient ? selectedClient.debt : 0"
      :is-submitting="isSubmittingPay"
      @close="showPayModal = false"
      @submit="handleRepay"
    />
  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
const { t } = useI18n();

import { ref, computed, onMounted } from "vue";
import {
  Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Plus, Edit3, Trash2
} from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import MobilePaymentModal from "./MobilePaymentModal.vue";

const clients = ref([]);
const searchQuery = ref("");
const showOnlyDebt = ref(true);
const isLoading = ref(true);
const selectedClient = ref(null);
const showPayModal = ref(false);
const isSubmittingPay = ref(false);
const currentAging = ref(null);
const clientHistory = ref([]);

const drawerMode = ref("read"); // read | create | edit
const formData = ref({
  client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30
});

// === 指针手势拖拽逻辑 ===
const dragY = ref(0);
const isDragging = ref(false);
let startY = 0;
let startScrollTop = 0;

const onPointerDown = (e) => {
  // 只在鼠标左键或触摸时触发
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  
  // 检查内部滚动容器的 scrollTop，只有在顶部时才能下拉
  const scrollContainer = e.currentTarget.querySelector('.overflow-y-auto');
  if (scrollContainer) {
    startScrollTop = scrollContainer.scrollTop;
    if (scrollContainer.scrollTop > 0) return;
  }
  
  startY = e.clientY;
  isDragging.value = true;
};

const onPointerMove = (e) => {
  if (!isDragging.value) return;
  
  const currentY = e.clientY;
  const diff = currentY - startY;
  
  // 如果是向下拖拽，且内容已经在最顶部
  if (diff > 0) {
    dragY.value = diff;
    // 阻止浏览器默认的页面橡皮筋滚动
    if (e.cancelable) e.preventDefault();
  }
};

const onPointerUp = () => {
  if (!isDragging.value) return;
  isDragging.value = false;
  
  // 超过 100px 直接关闭，否则回弹
  if (dragY.value > 100) {
    selectedClient.value = null;
  }
  dragY.value = 0;
};

// === 数据请求与功能逻辑 ===

const { showSuccessModal } = useNotifications();

const formatMoney = (n) =>
  Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const totalDebt = computed(() =>
  clients.value.reduce((sum, c) => sum + (Number(c.debt) || 0), 0)
);

const filteredClients = computed(() => {
  let result = clients.value;
  if (showOnlyDebt.value) result = result.filter((c) => Number(c.debt) > 0);
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(
      (c) => c.name.toLowerCase().includes(q) || (c.store_name && c.store_name.toLowerCase().includes(q))
    );
  }
  return result.sort((a, b) => Number(b.debt) - Number(a.debt));
});

const fetchClients = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch("/api/clients");
    if (res.ok) clients.value = await res.json();
  } finally {
    isLoading.value = false;
  }
};

const openDetail = async (client) => {
  selectedClient.value = client;
  dragY.value = 0;
  drawerMode.value = "read";
  clientHistory.value = [];
  currentAging.value = null;

  try {
    const resAging = await apiFetch(`/api/clients/${client.id}/aging`);
    if (resAging.ok) currentAging.value = await resAging.json();
  } catch (e) {}

  try {
    const resTx = await apiFetch("/api/transactions?page=1&page_size=20");
    if (resTx.ok) {
      const data = await resTx.json();
      clientHistory.value = (data.items || []).filter(
        (tx) => tx.customer_or_supplier === client.name || tx.customer_or_supplier === client.store_name
      );
    }
  } catch (e) {}
};

const openCreateForm = () => {
  formData.value = { client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30 };
  drawerMode.value = "create";
};

const openEditForm = (client) => {
  formData.value = { ...client };
  drawerMode.value = "edit";
};

const closeForm = () => {
  drawerMode.value = "read";
};

const saveClient = async () => {
  if (!formData.value.name) return showSuccessModal("El nombre es obligatorio");
  
  const isCreate = drawerMode.value === "create";
  const url = isCreate ? "/api/clients" : `/api/clients/${formData.value.id}`;
  const method = isCreate ? "POST" : "PUT";

  try {
    const res = await apiFetch(url, { method, body: JSON.stringify(formData.value) });
    if (res.ok) {
      showSuccessModal(isCreate ? "Cliente creado" : "Cliente actualizado");
      drawerMode.value = "read";
      if (selectedClient.value) selectedClient.value = null; // 关闭详情
      await fetchClients();
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || "Desconocido"}`);
    }
  } catch (e) {
    showSuccessModal("Error de red");
  }
};

const confirmDelete = async () => {
  if (!confirm("¿Está seguro de eliminar este cliente?")) return;
  try {
    const res = await apiFetch(`/api/clients/${selectedClient.value.id}`, { method: "DELETE" });
    if (res.ok) {
      showSuccessModal("Cliente eliminado");
      selectedClient.value = null;
      await fetchClients();
    } else {
      showSuccessModal("Error al eliminar");
    }
  } catch (e) {
    showSuccessModal("Error de red");
  }
};

const sendMobileWhatsApp = (client) => {
  if (!client || !client.phone) return;
  let phone = client.phone.replace(/[^0-9]/g, "");
  if (phone.startsWith("0")) phone = "58" + phone.substring(1);
  else if (!phone.startsWith("58")) phone = "58" + phone;

  const debtStr = (client.debt || 0).toFixed(2);
  const message = `*Estimado(a) ${client.name},*%0A%0A` +
    `Le saluda *TOS-ERP*.%0A` +
    `Le recordamos su saldo pendiente.%0A%0A` +
    `*Saldo Pendiente:* $${debtStr}%0A%0A` +
    `¡Gracias por su preferencia!`;
    
  window.open(`https://wa.me/${phone}?text=${message}`, "_blank");
};

const downloadMobileStatement = async (client) => {
  try {
    const res = await apiFetch(`/api/clients/${client.id}/statement-image`);
    if (!res.ok) throw new Error("Failed");
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Estado_Cuenta_${client.name}.png`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    console.error(e);
    showSuccessModal("Error al generar imagen");
  }
};

const handleRepay = async (amount) => {
  if (!selectedClient.value) return;
  isSubmittingPay.value = true;
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({
        client_name: selectedClient.value.name,
        amount_paid: amount,
        currency: "USD",
        payment_method: "Cash_USD",
      }),
    });

    if (res.ok) {
      const data = await res.json();
      selectedClient.value.debt = data.remaining_debt;
      showPayModal.value = false;
      showSuccessModal(`¡Cobro exitoso! Saldo: $${data.remaining_debt.toFixed(2)}`);
      await fetchClients();
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || 'Desconocido'}`);
    }
  } catch (e) {
    showSuccessModal("Error de red");
  } finally {
    isSubmittingPay.value = false;
  }
};

onMounted(() => {
  fetchClients();
});
</script>
