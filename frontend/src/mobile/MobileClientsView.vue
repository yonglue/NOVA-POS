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
        data-testid="client-card"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex justify-between items-center">
          <div class="flex-1 min-w-0 pr-3">
            <h3 class="font-bold text-sm text-primary truncate">{{ client.name }}</h3>
            <p class="text-xs text-muted mt-0.5 truncate">
              {{ client.store_name || 'Sin tienda' }}
            </p>
            <div class="mt-2 flex items-center gap-2">
              <span class="text-sm font-black font-mono tabular-nums" :class="client.debt > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-muted'">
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

    <!-- 右下角新增按钮 -->
    <button
      @click="openCreateForm"
      data-testid="btn-add-client"
      class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform"
    >
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情面板 ==================== -->
    <Teleport to="body">
      <div v-if="drawerMode === 'read' && selectedClient" class="fixed inset-0 z-[100] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" @click="closeDetail"></div>
        <div class="relative w-full h-[90vh] bg-surface-raised rounded-t-3xl flex flex-col overflow-hidden shadow-2xl z-[10000]">
          <header class="px-5 pt-6 pb-4 flex items-center justify-between border-b border-line bg-surface shrink-0">
            <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors">
              <ArrowLeft :size="20" class="text-primary" />
            </button>
            <h2 class="font-bold text-sm text-primary">Detalles del cliente</h2>
            <div class="flex items-center gap-1">
              <button @click="openEditForm" data-testid="btn-edit-client" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors">
                <Edit3 :size="18" />
              </button>
              <button @click="confirmDelete" data-testid="btn-delete-client" class="p-2 rounded-full text-rose-500 hover:bg-rose-50 transition-colors">
                <Trash2 :size="18" />
              </button>
            </div>
          </header>

          <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24">
            <div class="flex flex-col items-center justify-center pt-2">
              <div class="w-20 h-20 rounded-full bg-gradient-to-tr from-blue-500 to-indigo-600 flex items-center justify-center text-white font-black text-3xl shadow-sm mb-3 shrink-0">
                {{ selectedClient.name.charAt(0).toUpperCase() }}
              </div>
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
                <span>Límite de crédito</span>
                <span class="font-bold font-mono">$ {{ formatMoney(selectedClient.credit_limit) }}</span>
              </div>
            </div>

            <div class="bg-surface p-4 rounded-xl border border-line space-y-3">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">Datos del Cliente</h3>
              <div class="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                <div>
                  <p class="text-[10px] text-muted uppercase">Teléfono</p>
                  <p data-testid="client-phone-display" class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.phone || '-' }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted uppercase">RIF / Cédula</p>
                  <p class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.rif_or_cedula || '-' }}</p>
                </div>
                <div class="col-span-2">
                  <p class="text-[10px] text-muted uppercase">Dirección</p>
                  <p class="font-bold text-primary mt-0.5">{{ selectedClient.address || '-' }}</p>
                </div>
              </div>
            </div>
          </div>

          <div class="absolute bottom-0 inset-x-0 p-3 bg-surface border-t border-line flex items-center gap-2 pb-safe z-10">
            <button @click="shareMobileStatement" data-testid="btn-share" class="flex-1 h-12 bg-indigo-50 text-indigo-600 rounded-xl flex items-center justify-center"><FileText :size="22" /></button>
            <button v-if="selectedClient.phone" @click="sendMobileWhatsApp" data-testid="btn-whatsapp" class="flex-1 h-12 bg-[#25D366]/10 text-[#25D366] rounded-xl flex items-center justify-center"><MessageCircle :size="22" /></button>
            <a v-if="selectedClient.phone" :href="`tel:${selectedClient.phone}`" class="flex-1 h-12 bg-accent/10 text-accent rounded-xl flex items-center justify-center"><Phone :size="22" /></a>
            <button v-if="selectedClient.debt > 0" @click="showPayModal = true" data-testid="btn-pay" class="flex-1 h-12 bg-emerald-600 text-white rounded-xl flex items-center justify-center"><HandCoins :size="22" /></button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 新增/编辑表单 ==================== -->
    <Teleport to="body">
      <div v-if="drawerMode === 'create' || drawerMode === 'edit'" class="fixed inset-0 z-[100] flex flex-col bg-surface">
        <header class="px-5 py-4 flex items-center justify-between border-b border-line bg-surface shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">Cancelar</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? 'Nuevo Cliente' : 'Editar Cliente' }}</h2>
          <button @click="saveClient" data-testid="btn-save-client" class="text-accent font-bold text-sm">Guardar</button>
        </header>
        
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24 bg-surface-raised">
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Código Cliente</label>
            <input v-model="formData.client_code" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Nombre *</label>
            <input v-model="formData.name" data-testid="input-client-name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Tienda</label>
            <input v-model="formData.store_name" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Teléfono</label>
            <input v-model="formData.phone" data-testid="input-client-phone" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">RIF / Cédula</label>
            <input v-model="formData.rif_or_cedula" data-testid="input-client-rif" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Tipo de Cliente</label>
            <select v-model="formData.client_type" data-testid="select-client-type" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent">
              <option value="Regular">Regular (Detalle)</option>
              <option value="Taller">Taller (Mecánico)</option>
              <option value="Mayorista">Mayorista (Mayor)</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">Dirección</label>
            <input v-model="formData.address" type="text" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">Límite Crédito ($)</label>
              <input v-model.number="formData.credit_limit" data-testid="input-client-limit" type="number" class="w-full bg-surface border border-line rounded-xl px-3 py-2.5 text-sm outline-none focus:border-accent" />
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
import { ref, computed, onMounted } from "vue";
import { Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Plus, Edit3, Trash2, FileText } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import MobilePaymentModal from "./MobilePaymentModal.vue";

const clients = ref([]);
const searchQuery = ref("");
const showOnlyDebt = ref(false); // 默认显示所有客户
const isLoading = ref(true);
const selectedClient = ref(null);
const showPayModal = ref(false);
const isSubmittingPay = ref(false);
const drawerMode = ref("read");
const currentAging = ref(null);
const clientHistory = ref([]);
const unpaidOrders = ref([]);

const formData = ref({
  client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular"
});

const { showSuccessModal } = useNotifications();

const formatMoney = (n) => Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const totalDebt = computed(() => clients.value.reduce((sum, c) => sum + (Number(c.debt) || 0), 0));

const filteredClients = computed(() => {
  let result = clients.value;
  if (showOnlyDebt.value) result = result.filter((c) => Number(c.debt) > 0);
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase();
    result = result.filter(
      (c) => c.name.toLowerCase().includes(q) || 
             (c.store_name && c.store_name.toLowerCase().includes(q)) ||
             (c.rif_or_cedula && c.rif_or_cedula.toLowerCase().includes(q)) ||
             (c.client_code && c.client_code.toLowerCase().includes(q))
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
  drawerMode.value = "read";
  try {
    const res = await apiFetch(`/api/clients/${client.id}/aging`);
    if (res.ok) currentAging.value = await res.json();
  } catch (e) {}
};

const closeDetail = () => {
  selectedClient.value = null;
  drawerMode.value = "read";
};

const openCreateForm = () => {
  formData.value = { client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" };
  drawerMode.value = "create";
};

const openEditForm = () => {
  formData.value = { ...selectedClient.value };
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
      const updated = await res.json();
      showSuccessModal(isCreate ? "Cliente creado" : "Cliente actualizado");
      
      if (isCreate) {
        selectedClient.value = null;
        await fetchClients();
      } else {
        // 编辑成功：不信任后端返回（防止返回残缺），直接用本地表单数据合并
        selectedClient.value = { ...selectedClient.value, ...formData.value };
        await fetchClients();
      }
      drawerMode.value = "read";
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

const sendMobileWhatsApp = () => {
  if (!selectedClient.value || !selectedClient.value.phone) return;
  let phone = selectedClient.value.phone.replace(/[^0-9]/g, "");
  if (phone.startsWith("0")) phone = "58" + phone.substring(1);
  else if (!phone.startsWith("58")) phone = "58" + phone;
  const msg = `*Estimado(a) ${selectedClient.value.name},*%0A%0ALe saluda *TOS-ERP*.%0A%0A*Saldo Pendiente:* $${selectedClient.value.debt.toFixed(2)}%0A%0A¡Gracias!`;
  window.open(`https://wa.me/${phone}?text=${msg}`, "_blank");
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
      // 降级：下载
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `Estado_Cuenta_${selectedClient.value.name}.png`;
      document.body.appendChild(a); a.click(); a.remove();
      window.URL.revokeObjectURL(url);
    }
  } catch (e) { showSuccessModal("Error al compartir imagen"); }
};

const handleRepay = async (amount) => {
  if (!selectedClient.value) return;
  isSubmittingPay.value = true;
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({ client_name: selectedClient.value.name, amount_paid: amount, currency: "USD", payment_method: "Cash_USD" }),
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
