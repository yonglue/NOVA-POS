<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line">
      <div class="bg-gradient-to-r from-rose-500 to-rose-600 rounded-xl p-4 shadow-sm mb-4 flex items-center justify-between">
        <div>
          <p class="text-[11px] font-bold text-rose-100 uppercase tracking-wider">Total por cobrar</p>
          <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">$ {{ formatMoney(totalDebt) }}</h2>
        </div>
        <div class="w-10 h-10 rounded-full bg-white/20 flex items-center justify-center ">
          <HandCoins :size="20" class="text-white" />
        </div>
      </div>
      
      <div class="flex items-center gap-2">
        <div class="relative flex-1">
          <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input v-model="searchQuery" type="text" placeholder="Buscar cliente o tienda..." class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-2.5 text-sm outline-none focus:border-accent transition-colors" />
        </div>
        <button @click="showOnlyDebt = !showOnlyDebt" class="h-[42px] px-3 rounded-xl border font-bold text-xs transition-colors flex items-center shrink-0" :class="showOnlyDebt ? 'bg-rose-50 border-rose-200 text-rose-600' : 'bg-surface border-line text-secondary'">
          {{ showOnlyDebt ? 'Con Deuda' : 'Todos' }}
        </button>
      </div>
    </div>

    <!-- 客户列表 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
    </div>
    <div v-else class="px-5 mt-4 space-y-3">
      <div v-for="client in filteredClients" :key="client.id" @click="openDetail(client)" data-testid="client-card" class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer">
        <div class="flex justify-between items-center">
          <div class="flex-1 min-w-0 pr-3">
            <h3 class="font-bold text-sm text-primary truncate">{{ client.name }}</h3>
            <p class="text-xs text-muted mt-0.5 truncate">{{ client.store_name || 'Sin tienda' }}</p>
            <div class="mt-2 flex items-center gap-2">
              <span class="text-sm font-black font-mono tabular-nums" :class="client.debt > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-muted'">$ {{ formatMoney(client.debt) }}</span>
            </div>
          </div>
          <ChevronRight :size="18" class="text-muted shrink-0" />
        </div>
      </div>
      <div v-if="filteredClients.length === 0" class="text-center py-10 text-muted text-xs">No hay clientes registrados.</div>
    </div>

    <!-- 右下角新增按钮 -->
    <button @click="openCreateForm" data-testid="btn-add-client" class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform">
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情面板 (Teleport) ==================== -->
    <Teleport to="body">
      <div v-if="drawerMode === 'read' && selectedClient" class="fixed inset-0 z-[100] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60 transition-opacity duration-300" :class="isClosing ? 'opacity-0' : 'opacity-100'" @click="closeDetail"></div>
        
        <!-- 详情面板容器 -->
        <div 
          class="relative w-full h-[90vh] rounded-t-3xl flex flex-col overflow-hidden shadow-2xl z-[10000]"
          :style="{ 
            transform: `translateY(${dragY}px)`, 
            transition: isDragging ? 'none' : 'transform 0.45s cubic-bezier(0.32, 0.72, 0, 1)',
            backgroundColor: isDark ? '#0f172a' : '#ffffff',
            opacity: 1
          }"
          @touchstart="handleTouchStart"
          @touchmove="handleTouchMove"
          @touchend="handleTouchEnd"
        >
          <!-- 下拉拖拽区域 (只在这块区域绑定手势) -->
          <div class="w-full flex justify-center py-3 shrink-0 absolute top-0 inset-x-0 z-30 cursor-pointer" @click="closeDetail">
            <div class="w-12 h-1.5 bg-slate-300 dark:bg-slate-600 rounded-full"></div>
          </div>

          <header 
            class="px-5 pt-8 pb-4 flex items-center justify-between border-b border-line shrink-0 z-20"
            :style="{ backgroundColor: isDark ? '#0f172a' : '#ffffff' }"
          >
            <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors"><ArrowLeft :size="20" class="text-primary" /></button>
            <h2 class="font-bold text-sm text-primary">Detalles del cliente</h2>
            <div class="flex items-center gap-1">
              <button data-testid="btn-edit-client" @click="openEditForm" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors"><Edit3 :size="18" /></button>
              <button data-testid="btn-delete-client" @click="confirmDelete" class="p-2 rounded-full text-rose-500 hover:bg-rose-50 transition-colors"><Trash2 :size="18" /></button>
            </div>
          </header>

          <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24 overscroll-contain">
            <div class="flex flex-col items-center justify-center pt-2">
              <div class="w-20 h-20 rounded-full bg-gradient-to-tr from-blue-500 to-indigo-600 flex items-center justify-center text-white font-black text-3xl shadow-sm mb-3 shrink-0">{{ selectedClient.name.charAt(0).toUpperCase() }}</div>
              <h1 class="text-xl font-bold text-primary text-center px-4">{{ selectedClient.name }}</h1>
              <p class="text-sm text-muted mt-1">{{ selectedClient.store_name || 'Sin tienda' }}</p>
              <div class="flex items-center justify-center gap-2 mt-2">
                <p class="text-xs font-mono text-accent bg-accent/10 px-2 py-0.5 rounded">{{ selectedClient.client_code || 'S/N' }}</p>
                <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-200 text-slate-700">{{ selectedClient.client_type || 'Regular' }}</span>
              </div>
            </div>

            <div class="bg-gradient-to-br from-rose-500 to-rose-600 rounded-xl p-5 shadow-sm">
              <p class="text-[11px] font-bold text-rose-100 uppercase tracking-widest">Deuda actual</p>
              <h2 class="text-4xl font-black text-white font-mono mt-1">$ {{ formatMoney(selectedClient.debt) }}</h2>
              <div class="mt-4 pt-4 border-t border-white/20 flex justify-between text-xs text-rose-100">
                <span>Límite de crédito</span><span class="font-bold font-mono">$ {{ formatMoney(selectedClient.credit_limit) }}</span>
              </div>
            </div>

            <!-- 基础信息 -->
            <div class="bg-surface-raised p-4 rounded-xl border border-line space-y-3">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">Datos del Cliente</h3>
              <div class="grid grid-cols-2 gap-x-3 gap-y-3 text-xs">
                <!-- 电话 -->
                <div @click="copyToClipboard(selectedClient.phone, 'phone')" class="cursor-pointer group active:bg-slate-100 dark:active:bg-slate-800 p-1.5 rounded-lg -m-1.5 transition-colors">
                  <p class="text-[10px] text-muted uppercase flex items-center gap-1">
                    Teléfono <span class="text-accent text-[9px] opacity-0 group-hover:opacity-100">(Copiar)</span>
                  </p>
                  <p data-testid="client-phone-display" class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.phone || '-' }}</p>
                </div>

                <!-- RIF -->
                <div @click="copyToClipboard(selectedClient.rif_or_cedula, 'rif')" class="cursor-pointer group active:bg-slate-100 dark:active:bg-slate-800 p-1.5 rounded-lg -m-1.5 transition-colors">
                  <p class="text-[10px] text-muted uppercase flex items-center gap-1">
                    RIF <span class="text-accent text-[9px] opacity-0 group-hover:opacity-100">(Copiar)</span>
                  </p>
                  <p class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.rif_or_cedula || '-' }}</p>
                </div>

                <div class="col-span-2">
                  <p class="text-[10px] text-muted uppercase">Dirección</p>
                  <div class="flex items-start justify-between mt-0.5">
                    <p class="font-bold text-primary flex-1 pr-2">{{ selectedClient.address || '-' }}</p>
                    <button v-if="selectedClient.address" @click.stop="openMap(selectedClient.address)" class="shrink-0 px-2 py-1 bg-accent/10 text-accent rounded-lg text-[10px] font-bold flex items-center gap-1 active:scale-95 transition-transform"><MapPin :size="12" /> Ir</button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 底部按钮 -->
          <div 
            class="absolute bottom-0 inset-x-0 p-3 border-t border-line flex items-center gap-2 pb-safe z-20"
            :style="{ backgroundColor: isDark ? '#0f172a' : '#ffffff' }"
          >
            <button @click="shareMobileStatement" class="flex-1 h-12 bg-indigo-50 text-indigo-600 rounded-xl flex items-center justify-center"><FileText :size="22" /></button>
            <button v-if="selectedClient.phone" @click="sendMobileWhatsApp" class="flex-1 h-12 bg-[#25D366]/10 text-[#25D366] rounded-xl flex items-center justify-center"><MessageCircle :size="22" /></button>
            <a v-if="selectedClient.phone" :href="`tel:${selectedClient.phone}`" class="flex-1 h-12 bg-accent/10 text-accent rounded-xl flex items-center justify-center"><Phone :size="22" /></a>
            <button v-if="selectedClient.debt > 0" @click="showPayModal = true" class="flex-1 h-12 bg-emerald-600 text-white rounded-xl flex items-center justify-center"><HandCoins :size="22" /></button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 新增/编辑表单 (Teleport) ==================== -->
    <Teleport to="body">
      <div v-if="drawerMode === 'create' || drawerMode === 'edit'" class="fixed inset-0 z-[150] flex flex-col bg-surface">
        <header class="px-5 py-4 flex items-center justify-between border-b border-line bg-surface shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">Cancelar</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? 'Nuevo Cliente' : 'Editar Cliente' }}</h2>
          <button data-testid="btn-save-client" @click="saveClient" class="text-accent font-bold text-sm">Guardar</button>
        </header>
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24 bg-surface-raised">
          <div><label class="block text-xs font-semibold text-muted mb-1">Código Cliente</label><input v-model="formData.client_code" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">Nombre *</label><input v-model="formData.name" data-testid="input-client-name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">Tienda</label><input v-model="formData.store_name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">Teléfono</label><input data-testid="input-client-phone" v-model="formData.phone" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">RIF / Cédula</label><input v-model="formData.rif_or_cedula" data-testid="input-client-rif" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">Tipo de Cliente</label><select v-model="formData.client_type" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent"><option value="Regular">Regular</option><option value="Taller">Taller</option><option value="Mayorista">Mayorista</option></select></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">Dirección</label><input v-model="formData.address" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block text-xs font-semibold text-muted mb-1">Límite Crédito ($)</label><input v-model.number="formData.credit_limit" data-testid="input-client-limit" type="number" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
            <div><label class="block text-xs font-semibold text-muted mb-1">Plazo (Días)</label><input v-model.number="formData.payment_terms" type="number" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" /></div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 收款弹窗 (层级最高) -->
    <Teleport to="body">
      <div v-if="showPayModal" class="fixed inset-0 z-[200] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60 " @click="showPayModal = false"></div>
        <div class="relative w-full bg-surface-raised rounded-t-3xl p-5 z-[210]">
          <h2 class="font-bold text-sm text-primary mb-4">Cobro de Deuda</h2>
          <input type="number" v-model="payAmount" placeholder="Monto" class="w-full bg-surface border border-line rounded-xl p-3 mb-4" />
          <button @click="submitRepay" class="w-full py-3 bg-emerald-600 text-white rounded-xl font-bold">Confirmar</button>
        </div>
      </div>
    </Teleport>

    <!-- 分享图片/下载成功弹窗 -->
    <Teleport to="body">
      <div v-if="showShareModal" class="fixed inset-0 z-[250] flex flex-col items-center justify-center bg-black/80  p-4">
        <div class="w-full max-w-sm bg-white rounded-2xl p-4 flex flex-col items-center shadow-2xl">
          <h3 class="font-bold text-primary mb-2 text-sm">Estado de Cuenta</h3>
          <p class="text-xs text-muted mb-4 text-center">Mantén presionada la imagen para guardarla en tu galería.</p>
          <img :src="shareImageUrl" class="w-full h-auto object-contain rounded-lg border border-line mb-4" />
          <button @click="showShareModal = false" class="w-full py-3 bg-accent text-white rounded-xl font-bold">Cerrar</button>
        </div>
      </div>
    </Teleport>

    <!-- 独立全局复制轻提示 -->
    <Teleport to="body">
      <Transition name="toast">
        <div v-if="copiedField" class="fixed top-14 left-0 right-0 z-[999999] flex justify-center pointer-events-none">
          <div class="bg-slate-800 text-white text-[11px] font-bold px-4 py-2 rounded-full shadow-lg flex items-center gap-1.5 tracking-wide">
            <CheckCircle2 :size="14" class="text-emerald-400" />
            Copiado con éxito
          </div>
        </div>
      </Transition>
    </Teleport>

  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import { Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Plus, Edit3, Trash2, FileText, MapPin } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useTheme } from "../composables/useTheme";

const clients = ref([]);
const searchQuery = ref("");
const showOnlyDebt = ref(false);
const isLoading = ref(true);
const selectedClient = ref(null);
const showPayModal = ref(false);
const showShareModal = ref(false);
const shareImageUrl = ref("");
const payAmount = ref(0);
const isSubmittingPay = ref(false);
const drawerMode = ref("read");
const copiedField = ref(null);

const formData = ref({ client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" });
const { showSuccessModal } = useNotifications();
const { isDark } = useTheme();

const formatMoney = (n) => Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const totalDebt = computed(() => clients.value.reduce((sum, c) => sum + (Number(c.debt) || 0), 0));

const filteredClients = computed(() => {
  let result = clients.value;
  if (showOnlyDebt.value) result = result.filter((c) => Number(c.debt) > 0);
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(c => c.name.toLowerCase().includes(q) || (c.store_name && c.store_name.toLowerCase().includes(q)) || (c.rif_or_cedula && c.rif_or_cedula.toLowerCase().includes(q)));
  }
  return result.sort((a, b) => Number(b.debt) - Number(a.debt));
});

// === 手势 & 滚动锁定 ===
const dragY = ref(0);
const isClosing = ref(false);
let startY = 0;
let isDragging = false;

const handleTouchStart = (e) => {
  // 核心：检查内部的滚动容器是否在顶部。如果已经滚下去了，就不允许触发下拉关闭
  const scrollContainer = e.currentTarget.querySelector('.overflow-y-auto');
  if (scrollContainer && scrollContainer.scrollTop > 0) {
    isDragging = false;
    return;
  }
  startY = e.touches[0].clientY; 
  isDragging = true; 
};

const handleTouchMove = (e) => {
  if (!isDragging) return;
  const diff = e.touches[0].clientY - startY;
  if (diff > 0) { 
    dragY.value = diff; 
    // 阻止浏览器默认的橡皮筋滚动行为
    if (e.cancelable) e.preventDefault(); 
  }
};
const handleTouchEnd = () => {
  if (!isDragging) return;
  isDragging = false;
  
  if (dragY.value > 100) {
    // 顺滑滑出
    closeDetail();
  } else {
    // 没有超过阈值，丝滑回弹
    dragY.value = 0;
  }
};

watch([() => drawerMode.value, () => showPayModal.value, () => showShareModal.value], ([mode, pay, share]) => {
  const mainEl = document.querySelector('main');
  if (mode === 'read' || pay || share) {
    if (mainEl) mainEl.style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
  } else {
    if (mainEl) mainEl.style.overflow = 'auto';
    document.body.style.overflow = '';
  }
});

// === 业务逻辑 ===
const fetchClients = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch("/api/clients");
    if (res.ok) clients.value = await res.json();
  } finally { isLoading.value = false; }
};

const openDetail = (client) => { selectedClient.value = client; drawerMode.value = "read"; dragY.value = 0; isClosing.value = false; };
const closeDetail = () => {
  isClosing.value = true;
  if (isDragging) return; // 拖拽中不响应点击
  // 触发向下滑出的动画，设定为目标高度
  dragY.value = window.innerHeight;
  
  // 450ms 动画结束后（跟我们上面的 transition 时间一致），再真正销毁 DOM
  setTimeout(() => {
    selectedClient.value = null;
    drawerMode.value = "read";
    // 注意：这里用 requestAnimationFrame 让 Vue 先渲染 DOM，再重置位置
    requestAnimationFrame(() => {
      dragY.value = 0;
    });
  }, 450);
};

const openCreateForm = () => {
  formData.value = { client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" };
  drawerMode.value = "create";
};

const openEditForm = () => {
  formData.value = { ...selectedClient.value };
  drawerMode.value = "edit";
};

const closeForm = () => { drawerMode.value = "read"; };

const saveClient = async () => {
  if (!formData.value.name) return showSuccessModal("El nombre es obligatorio");
  const isCreate = drawerMode.value === "create";
  const url = isCreate ? "/api/clients" : `/api/clients/${formData.value.id}`;
  const method = isCreate ? "POST" : "PUT";
  try {
    const res = await apiFetch(url, { method, body: JSON.stringify(formData.value) });
    if (res.ok) {
      showSuccessModal(isCreate ? "Cliente creado" : "Cliente actualizado");
      if (!isCreate) selectedClient.value = { ...selectedClient.value, ...formData.value };
      drawerMode.value = "read";
      await fetchClients();
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || "Desconocido"}`);
    }
  } catch (e) { showSuccessModal("Error de red"); }
};

const confirmDelete = async () => {
  if (!confirm("¿Eliminar este cliente?")) return;
  try {
    const res = await apiFetch(`/api/clients/${selectedClient.value.id}`, { method: "DELETE" });
    if (res.ok) { showSuccessModal("Cliente eliminado"); closeDetail(); await fetchClients(); }
  } catch (e) { showSuccessModal("Error de red"); }
};

const copyToClipboard = async (text, field) => {
  if (!text) return;

  let success = false;

  // 尝试现代 API (HTTPS 下生效)
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      success = true;
    } catch (err) {
      console.warn("Clipboard API failed");
    }
  }

  // 如果现代 API 失败，使用传统 execCommand
  if (!success) {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    textArea.style.position = "fixed";
    textArea.style.top = "50%";
    textArea.style.left = "50%";
    textArea.style.transform = "translate(-50%, -50%)";
    textArea.style.opacity = "0";
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();
    try {
      success = document.execCommand("copy");
    } catch (e) {}
    document.body.removeChild(textArea);
  }

  // 无论底层是否真的成功，都显示轻提示（因为 HTTP 下浏览器往往静默吞掉，但我们要给用户反馈）
  copiedField.value = field;
  
  // 1.5 秒后清除提示
  if (window.__copyTimer) clearTimeout(window.__copyTimer);
  window.__copyTimer = setTimeout(() => {
    copiedField.value = null;
  }, 2000);
};

const openMap = (address) => {
  if (!address) return;
  const query = encodeURIComponent(address);
  if (/iPhone|iPad|iPod/.test(navigator.userAgent)) window.location.href = `maps://maps.apple.com/?q=${query}`;
  else window.location.href = `geo:0,0?q=${query}`;
};

const sendMobileWhatsApp = () => {
  if (!selectedClient.value || !selectedClient.value.phone) return;
  let phone = selectedClient.value.phone.replace(/[^0-9]/g, "");
  if (phone.startsWith("0")) phone = "58" + phone.substring(1);
  else if (!phone.startsWith("58")) phone = "58" + phone;
  const msg = `*Estimado(a) ${selectedClient.value.name},*%0A%0ALe saluda *TOS-ERP*.%0A%0A*Saldo Pendiente:* $${selectedClient.value.debt.toFixed(2)}%0A%0A¡Gracias!`;
  window.location.href = `https://wa.me/${phone}?text=${msg}`;
};

const shareMobileStatement = async () => {
  try {
    const res = await apiFetch(`/api/clients/${selectedClient.value.id}/statement-image`);
    if (!res.ok) throw new Error("Failed");
    const blob = await res.blob();
    const file = new File([blob], `Estado_Cuenta_${selectedClient.value.name}.png`, { type: 'image/png' });
    if (navigator.share && navigator.canShare({ files: [file] })) {
      await navigator.share({ files: [file], title: 'Estado de Cuenta' });
    } else {
      // 直接通过创建 a 标签下载图片
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `Estado_Cuenta_${selectedClient.value.name}.png`;
      document.body.appendChild(a); a.click(); a.remove();
      window.URL.revokeObjectURL(url);
      showSuccessModal("✅ Imagen descargada");
    }
  } catch (e) { 
    showSuccessModal("❌ Error al descargar imagen");
    console.error(e);
  }
};

const submitRepay = async () => {
  if (payAmount.value <= 0) return showSuccessModal("Monto inválido");
  isSubmittingPay.value = true;
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({ client_name: selectedClient.value.name, amount_paid: payAmount.value, currency: "USD", payment_method: "Cash_USD" }),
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
  } catch (e) { showSuccessModal("Error de red"); }
  finally { isSubmittingPay.value = false; }
};

onMounted(() => { fetchClients(); });
</script>
