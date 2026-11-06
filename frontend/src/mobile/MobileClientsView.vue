<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line">
      <h1 class="text-lg font-bold text-primary flex items-center gap-1.5 mb-3">
        <Users :size="18" class="text-accent shrink-0" />
        <span>{{ labels.title }}</span>
      </h1>

      <!-- 总欠款主卡 -->
      <div class="bg-gradient-to-r from-rose-500 to-rose-600 rounded-xl p-4 shadow-sm mb-4 flex items-center justify-between">
        <div>
          <p class="text-[11px] font-bold text-white/80 uppercase tracking-wider">{{ labels.totalReceivable }}</p>
          <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">$ {{ formatMoney(totalDebt) }}</h2>
          <p class="text-[10px] text-white/80 font-medium mt-1">{{ labels.debtOf }} {{ debtClientCount }} {{ labels.clients }}</p>
        </div>
        <div class="w-12 h-12 ml-2 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-md shrink-0 border border-white/10">
          <HandCoins :size="24" stroke-width="2.5" class="text-white" />
        </div>
      </div>
      
      <div class="flex flex-col gap-3">
        <!-- 搜索框 -->
        <div class="relative w-full">
          <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            v-model="searchQuery" @input="handleSearchInput"
            type="text"
            :placeholder="labels.searchPlaceholder"
            class="w-full bg-surface border border-line rounded-xl pl-10 pr-10 py-2.5 text-sm outline-none transition-colors shadow-sm"
          />
          <button
            v-if="searchQuery"
            @click="searchQuery = ''; fetchClients(true)"
            class="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-surface-muted rounded-full text-muted hover:text-primary active:scale-90 transition-transform"
          >
            <X :size="14" />
          </button>
        </div>
        
        <!-- 状态 Tab -->
        <div class="flex w-full bg-surface-muted p-1 rounded-xl">
          <button @click="handleTabChange('DEBT')" :class="statusFilter === 'DEBT' ? 'bg-surface shadow-sm text-danger' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabDebt }}</button>
          <button @click="handleTabChange('CLEAN')" :class="statusFilter === 'CLEAN' ? 'bg-surface shadow-sm text-success' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabClean }}</button>
          <button @click="handleTabChange('ALL')" :class="statusFilter === 'ALL' ? 'bg-surface shadow-sm text-primary' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabAll }}</button>
        </div>
      </div>
    </div>

    <!-- 客户列表 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
    </div>
    <div v-else class="px-5 mt-4 space-y-3">
      <div v-if="clients.length === 0" class="text-center py-20 text-xs text-muted">
        {{ labels.noClients }}
      </div>
      
      <div
        v-for="client in clients"
        :key="client.id"
        @click="openDetail(client)"
        data-testid="client-card"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex flex-col w-full">
          <div class="flex justify-between items-center w-full">
            <h3 class="font-bold text-[15px] text-primary truncate pr-2">{{ client.name }}</h3>
            <ChevronRight :size="18" class="text-muted shrink-0" />
          </div>
          <div class="flex justify-between items-end w-full mt-3">
            <span class="text-xs font-black font-mono text-primary bg-surface-muted px-2.5 py-1 rounded-md border border-line shadow-sm">
              {{ client.client_code || 'S/N' }}
            </span>
            <span class="text-xl font-black font-mono tabular-nums tracking-tight leading-none" :class="Number(client.debt) > 0 ? 'text-danger' : 'text-muted'">
              $ {{ formatMoney(client.debt) }}
            </span>
          </div>
        </div>
      </div>
      
      <!-- 加载更多圈 -->
      <div v-if="isLoadingMore" class="py-4 text-center">
        <div class="inline-block w-6 h-6 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
      </div>

      <div ref="loadMoreTrigger" data-testid="list-end-sentinel" class="h-10 w-full"></div>
      <ListEndHint :has-data="clients.length > 0" />
    </div>

    <!-- 悬浮新增按钮 -->
    <button
      @click="openCreateForm"
      data-testid="btn-add-client"
      class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform"
    >
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情全屏页 ==================== -->
    <Teleport to="body">
      <div
        v-if="drawerMode === 'read' && selectedClient"
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0 bg-surface">
          <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors"><ArrowLeft :size="20" class="text-primary" /></button>
          <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
          <div class="flex items-center gap-1">
            <button @click="openEditForm" data-testid="btn-edit-client" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors"><Edit3 :size="18" /></button>
            <button @click="confirmDelete" data-testid="btn-delete-client" class="p-2 rounded-full text-danger hover:bg-danger/10 transition-colors"><Trash2 :size="18" /></button>
          </div>
        </header>

        <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24 overscroll-contain">
          <!-- 基本信息 -->
          <div class="flex flex-col items-center justify-center pt-2">
            <div class="w-20 h-20 rounded-full bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-black text-3xl shadow-sm mb-3 shrink-0">
              {{ selectedClient.name.charAt(0).toUpperCase() }}
            </div>
            <h1 class="text-xl font-bold text-primary text-center px-4">{{ selectedClient.name }}</h1>
            <p class="text-sm text-muted mt-1">{{ selectedClient.store_name || labels.noStore }}</p>
            <div class="flex items-center justify-center gap-2 mt-2">
              <p class="text-xs font-mono text-accent bg-accent/10 px-2 py-0.5 rounded">{{ selectedClient.client_code || 'S/N' }}</p>
              <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-surface-muted text-secondary">{{ selectedClient.client_type || labels.regularClient }}</span>
            </div>
          </div>

          <!-- 当前欠款 -->
          <div class="bg-gradient-to-br from-rose-500 to-rose-600 rounded-xl p-5 shadow-sm">
            <p class="text-[11px] font-bold text-white/80 uppercase tracking-widest">{{ labels.currentDebt }}</p>
            <h2 class="text-4xl font-black text-white font-mono tabular-nums mt-1">$ {{ formatMoney(selectedClient.debt) }}</h2>
            <div class="mt-4 pt-4 border-t border-white/20 flex justify-between text-xs text-white/80">
              <span>{{ labels.creditLimit }}</span>
              <span class="font-bold font-mono">$ {{ formatMoney(selectedClient.credit_limit) }}</span>
            </div>
          </div>

          <!-- 客户信息卡 -->
          <div class="bg-surface p-4 rounded-xl border border-line space-y-3">
            <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ labels.clientData }}</h3>
            <div class="grid grid-cols-2 gap-x-3 gap-y-3 text-xs">
              <div @click="copyToClipboard(selectedClient.phone, 'phone')" class="cursor-pointer group active:bg-surface-muted p-1.5 rounded-lg -m-1.5 transition-colors">
                <p class="text-[10px] text-muted uppercase flex items-center gap-1">{{ labels.phone }} <span class="text-accent text-[9px] opacity-0 group-hover:opacity-100">{{ labels.copy }}</span></p>
                <p data-testid="client-phone-display" class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.phone || '-' }}</p>
              </div>
              <div @click="copyToClipboard(selectedClient.rif_or_cedula, 'rif')" class="cursor-pointer group active:bg-surface-muted p-1.5 rounded-lg -m-1.5 transition-colors">
                <p class="text-[10px] text-muted uppercase flex items-center gap-1">RIF <span class="text-accent text-[9px] opacity-0 group-hover:opacity-100">{{ labels.copy }}</span></p>
                <p class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.rif_or_cedula || '-' }}</p>
              </div>
              <div class="col-span-2">
                <p class="text-[10px] text-muted uppercase">{{ labels.address }}</p>
                <div class="flex items-start justify-between mt-0.5">
                  <p class="font-bold text-primary flex-1 pr-2">{{ selectedClient.address || '-' }}</p>
                  <button v-if="selectedClient.address" @click.stop="openMap(selectedClient.address)" class="shrink-0 px-2 py-1 bg-accent/10 text-accent rounded-lg text-[10px] font-bold flex items-center gap-1 active:scale-95 transition-transform"><MapPin :size="12" /> {{ labels.goBtn }}</button>
                </div>
              </div>
            </div>
          </div>

          <!-- 账龄卡 -->
          <div v-if="currentAging" class="bg-surface p-4 rounded-xl border border-line space-y-3">
            <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ labels.agingTitle }}</h3>
            <div class="grid grid-cols-4 gap-2 text-center text-xs">
              <div><p class="text-[10px] text-muted">{{ labels.agingCurrent }}</p><p class="font-bold text-primary font-mono mt-1">${{ currentAging.current.toFixed(2) }}</p></div>
              <div><p class="text-[10px] text-muted">{{ labels.aging1_30 }}</p><p class="font-bold text-warning font-mono mt-1">${{ currentAging.overdue_1_30.toFixed(2) }}</p></div>
              <div><p class="text-[10px] text-muted">{{ labels.aging31_60 }}</p><p class="font-bold text-danger font-mono mt-1">${{ currentAging.overdue_31_60.toFixed(2) }}</p></div>
              <div><p class="text-[10px] text-muted">{{ labels.aging60Plus }}</p><p class="font-bold text-danger font-mono mt-1">${{ currentAging.overdue_60_plus.toFixed(2) }}</p></div>
            </div>
          </div>

          <!-- 历史订单 -->
          <div class="space-y-2">
            <div class="flex justify-between items-center mb-1">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider ml-1">{{ labels.orderHistory }}</h3>
              <button
                @click="showHistoryModal = true; startDate = ''; endDate = ''; paymentSearch = ''"
                class="text-[10px] font-bold text-success bg-success/10 px-2 py-1 rounded-lg flex items-center gap-1 active:scale-95 transition-transform"
              >
                <Clock :size="12" />
                {{ labels.viewPayments }} ({{ clientPayments.length }})
              </button>
            </div>
            
            <div v-if="clientOrders.length === 0" class="text-center py-6 text-xs text-muted bg-surface rounded-xl border border-line">
              {{ labels.noOrders }}
            </div>
            
            <div
              v-else
              v-for="order in clientOrders"
              :key="order.orderId || order.id"
              @click="jumpToOrder(order.orderId)"
              class="bg-surface rounded-xl p-3 border border-line flex justify-between items-center active:scale-[0.98] transition-transform cursor-pointer"
            >
              <div class="flex-1 min-w-0 pr-3">
                <div class="flex items-center gap-2">
                  <span class="font-bold font-mono text-xs text-primary">{{ order.orderId }}</span>
                  <span
                    class="text-[9px] px-1.5 py-0.5 rounded font-bold uppercase"
                    :class="{
                      'bg-success/10 text-success': order.payment_status === 'PAID',
                      'bg-danger/10 text-danger': order.payment_status === 'UNPAID',
                      'bg-warning/10 text-warning': order.payment_status === 'PARTIAL',
                      'bg-surface-muted text-secondary': order.status === 'REFUNDED' || order.payment_status === 'REFUNDED'
                    }"
                  >
                    {{ translatePaymentStatus(order.payment_status) }}
                  </span>
                </div>
                <p class="text-[10px] text-muted mt-1 font-mono">{{ (order.time || '').substring(0, 10) }} · {{ order.paymentMethod }}</p>
              </div>
              <div class="text-right shrink-0">
                <p class="text-sm font-black text-primary font-mono tabular-nums">${{ Number(order.totalUsd || 0).toFixed(2) }}</p>
                <p class="text-[10px] text-muted" v-if="Number(order.paid_amount_usd || 0) > 0">{{ labels.paid }}: ${{ Number(order.paid_amount_usd || 0).toFixed(2) }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 底部操作栏 -->
        <div class="absolute bottom-0 inset-x-0 p-3 bg-surface border-t border-line flex items-center gap-2 pb-[calc(env(safe-area-inset-bottom)+12px)] z-20">
          <button @click="shareMobileStatement" class="flex-1 h-12 bg-info/10 text-info rounded-xl flex items-center justify-center"><FileText :size="22" /></button>
          <button v-if="selectedClient.phone" @click="sendMobileWhatsApp" class="flex-1 h-12 bg-[#25D366]/10 text-[#25D366] rounded-xl flex items-center justify-center"><MessageCircle :size="22" /></button>
          <a v-if="selectedClient.phone" :href="`tel:${selectedClient.phone}`" class="flex-1 h-12 bg-accent/10 text-accent rounded-xl flex items-center justify-center"><Phone :size="22" /></a>
          <button v-if="Number(selectedClient.debt) > 0" @click="showPayModal = true" class="flex-1 h-12 bg-success text-white rounded-xl flex items-center justify-center"><HandCoins :size="22" /></button>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 编辑/新建全屏页 ==================== -->
    <Teleport to="body">
      <div
        v-if="drawerMode === 'create' || drawerMode === 'edit'"
        class="fixed inset-0 z-[150] flex flex-col bg-surface"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">{{ labels.cancel }}</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? labels.newClient : labels.editClient }}</h2>
          <button @click="saveClient" data-testid="btn-save-client" class="text-accent font-bold text-sm">{{ labels.save }}</button>
        </header>
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24">
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.clientCode }}</label><input v-model="formData.client_code" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.name }} *</label><input v-model="formData.name" data-testid="input-client-name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.store }}</label><input v-model="formData.store_name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.phone }}</label><input v-model="formData.phone" data-testid="input-client-phone" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.rifCedula }}</label><input v-model="formData.rif_or_cedula" data-testid="input-client-rif" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{ labels.clientType }}</label>
            <select v-model="formData.client_type" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none">
              <option value="Regular">{{ labels.typeRegular }}</option>
              <option value="Taller">{{ labels.typeTaller }}</option>
              <option value="Mayorista">{{ labels.typeMayor }}</option>
            </select>
          </div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.address }}</label><input v-model="formData.address" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.creditLimit }} ($)</label><input v-model.number="formData.credit_limit" data-testid="input-client-limit" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.paymentTerms }} ({{ labels.days }})</label><input v-model.number="formData.payment_terms" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 还款记录弹窗 ==================== -->
    <Teleport to="body">
      <Transition name="slide-up">
        <div v-if="showHistoryModal" class="fixed inset-0 z-[9999] bg-black/50 flex flex-col justify-end" @click.self="showHistoryModal = false">
          <div class="bg-surface w-full h-[85vh] rounded-t-3xl flex flex-col shadow-2xl overflow-hidden">
            <div class="shrink-0 bg-surface z-20">
              <div class="px-4 py-3 border-b border-line flex justify-between items-center">
                <div>
                  <h2 class="font-bold text-lg text-primary">{{ labels.paymentHistory }}</h2>
                  <p class="text-[10px] text-muted mt-0.5">{{ selectedClient?.name }}</p>
                </div>
                <button @click="showHistoryModal = false" class="p-2 bg-surface-raised rounded-full text-muted active:scale-90 transition-transform">
                  <X :size="20" />
                </button>
              </div>
            </div>
            <div class="flex-1 overflow-y-auto px-4 py-3 space-y-3 bg-surface">
              <div v-for="pay in clientPayments" :key="pay.id" class="bg-success/10 rounded-xl p-4 border border-success/30 flex justify-between items-center">
                <div>
                  <p class="font-bold text-success text-lg font-mono tabular-nums">+ ${{ Number(pay.amount_usd).toFixed(2) }}</p>
                  <p class="text-[11px] text-muted font-mono mt-1">{{ pay.timestamp }}</p>
                  <p v-if="pay.notes" class="text-[10px] text-muted mt-1 opacity-70">{{ pay.notes }}</p>
                </div>
                <span class="text-[11px] font-bold text-success bg-success/20 px-2.5 py-1 rounded">{{ pay.payment_method }}</span>
              </div>
              <ListEndHint :has-data="clientPayments.length > 0" />
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- 收款弹窗 -->
    <Teleport to="body">
      <div v-if="showPayModal" class="fixed inset-0 z-[200] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60" @click="showPayModal = false"></div>
        <div class="relative w-full bg-surface rounded-t-3xl p-5 z-[210] pb-[calc(env(safe-area-inset-bottom)+20px)]">
          <h2 class="font-bold text-sm text-primary mb-4">{{ labels.collectDebt }}</h2>
          <input type="number" v-model="payAmount" :placeholder="labels.amount" class="w-full bg-surface-raised border border-line rounded-xl p-3 mb-4" />
          <button @click="submitRepay" class="w-full py-3 bg-success text-white rounded-xl font-bold">{{ labels.confirm }}</button>
        </div>
      </div>
    </Teleport>

  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import { Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Plus, Edit3, Trash2, FileText, MapPin, CheckCircle2, Clock, X, Calendar, ChevronDown, Users } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";

const labels = {
  title: "Clientes", totalReceivable: "Total por cobrar", debtOf: "Deuda de",
  clients: "clientes", searchPlaceholder: "Buscar cliente, teléfono...",
  tabDebt: "Con Deuda", tabClean: "Sin Deuda", tabAll: "Todos",
  noClients: "No hay clientes registrados.",
  detailTitle: "Detalles del cliente", noStore: "Sin tienda", regularClient: "Regular",
  currentDebt: "Deuda actual", creditLimit: "Límite de crédito",
  clientData: "Datos del Cliente", phone: "Teléfono", copy: "(Copiar)", address: "Dirección", goBtn: "Ir",
  agingTitle: "Resumen de Antigüedad", agingCurrent: "Por Vencer", aging1_30: "1-30 Días", aging31_60: "31-60 Días", aging60Plus: "60+ Días",
  orderHistory: "Historial de Pedidos", viewPayments: "Ver Pagos", noOrders: "Sin pedidos registrados.", paid: "Pagado",
  paymentHistory: "Historial de Pagos", searchPayment: "Buscar pago...", from: "Desde", to: "Hasta", noPayments: "Sin pagos registrados.",
  collectDebt: "Cobro de Deuda", amount: "Monto", confirm: "Confirmar",
  cancel: "Cancelar", newClient: "Nuevo Cliente", editClient: "Editar Cliente", save: "Guardar",
  clientCode: "Código Cliente", name: "Nombre", store: "Tienda", rifCedula: "RIF / Cédula",
  clientType: "Tipo de Cliente", typeRegular: "Regular", typeTaller: "Taller", typeMayor: "Mayorista",
  paymentTerms: "Plazo", days: "Días",
};

const { showSuccessModal, showToast } = useNotifications();

// ============ 分页与搜索状态 ============
const clients = ref([]);
const searchQuery = ref("");
const statusFilter = ref("DEBT");
const page = ref(1);
const pageSize = 20;
const hasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const totalDebt = ref(0);
const debtClientCount = ref(0);
let searchTimeout = null;

// ============ 详情弹窗状态 ============
const selectedClient = ref(null);
const drawerMode = ref("read");
const currentAging = ref(null);
const clientOrders = ref([]);
const clientPayments = ref([]);
const showHistoryModal = ref(false);

const translatePaymentStatus = (status) => {
  if (status === 'PAID') return 'PAGADO';
  if (status === 'PARTIAL') return 'ABONADO';
  if (status === 'UNPAID') return 'PENDIENTE';
  return status || 'PENDIENTE';
};

const formatMoney = (n) => Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

// ============ 无限滚动与加载逻辑 ============
const fetchClients = async (reset = false) => {
  if (reset) {
    page.value = 1;
    hasMore.value = true;
    clients.value = [];
    isLoading.value = true;
  } else {
    if (!hasMore.value || isLoadingMore.value) return;
    isLoadingMore.value = true;
  }

  try {
    const q = encodeURIComponent(searchQuery.value.trim());
    const res = await apiFetch(`/api/clients/paginated?page=${page.value}&page_size=${pageSize}&q=${q}&status=${statusFilter.value}`);
    if (res.ok) {
      const data = await res.json();
      clients.value = reset ? data.items : [...clients.value, ...data.items];
      totalDebt.value = data.total_debt;
      debtClientCount.value = data.debt_client_count;
      
      if (clients.value.length >= data.total) {
        hasMore.value = false;
      } else {
        hasMore.value = true;
        page.value++;
      }
    }
  } finally {
    isLoading.value = false;
    isLoadingMore.value = false;
  }
};

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchClients(true), 500);
};

const handleTabChange = (tab) => {
  statusFilter.value = tab;
  fetchClients(true);
};

// ============ 详情页数据获取 ============
const openDetail = async (client) => {
  selectedClient.value = client;
  drawerMode.value = "read";
  currentAging.value = null;
  clientOrders.value = [];
  clientPayments.value = [];
  
  // 1. 获取账龄
  try {
    const res = await apiFetch(`/api/clients/${client.id}/aging`);
    if (res.ok) currentAging.value = await res.json();
  } catch (e) {}

  // 2. 获取历史订单（按 client_id 精准查）
  try {
    const res = await apiFetch(`/api/pos/orders/paginated?client_id=${client.id}&page=1&page_size=50`);
    if (res.ok) {
      const data = await res.json();
      clientOrders.value = data.items;
    }
  } catch (e) {}

  // 3. 获取还款记录
  try {
    const res = await apiFetch(`/api/clients/${encodeURIComponent(client.name)}/payments`);
    if (res.ok) {
      clientPayments.value = await res.json();
    }
  } catch (e) {}
};

const jumpToOrder = (orderId) => {
  selectedClient.value = null;
  setTimeout(() => {
    window.dispatchEvent(new CustomEvent('navigate-to-order', { detail: orderId }));
  }, 300);
};

const closeDetail = () => { selectedClient.value = null; };

// ============ 表单与逻辑 ============
const formData = ref({ client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" });
const showPayModal = ref(false);
const payAmount = ref(0);
const swipeX = ref(0);
const isSwiping = ref(false);

const openCreateForm = () => {
  formData.value = { client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" };
  drawerMode.value = "create";
  selectedClient.value = {};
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
      await fetchClients(true);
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
    if (res.ok) { showSuccessModal("Cliente eliminado"); selectedClient.value = null; await fetchClients(true); }
  } catch (e) { showSuccessModal("Error de red"); }
};

const submitRepay = async () => {
  if (payAmount.value <= 0) return showToast("Monto inválido", "error");
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({
        client_name: selectedClient.value.name,
        amount_paid: payAmount.value,
        currency: "USD",
        payment_method: "Cash_USD"
      })
    });
    if (res.ok) {
      showSuccessModal("Pago registrado");
      showPayModal.value = false;
      selectedClient.value.debt -= payAmount.value;
      fetchClients(true);
    } else {
      const err = await res.json();
      showToast(err.detail || 'Error', 'error');
    }
  } catch (e) {
    showToast("Error de red", "error");
  }
};

const shareMobileStatement = () => showToast("Generando PDF...");
const sendMobileWhatsApp = () => showToast("Abriendo WhatsApp...");

// ============ 触底加载监听 ============
const loadMoreTrigger = ref(null);
let observer = null;

onMounted(() => {
  fetchClients(true);
  observer = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && hasMore.value && !isLoading.value && !isLoadingMore.value) {
      fetchClients(false);
    }
  }, { rootMargin: "200px" });
});

onUnmounted(() => {
  if (observer) observer.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

// DOM 重建时重新挂载
watch(loadMoreTrigger, (el) => {
  if (!observer) return;
  observer.disconnect();
  if (el) observer.observe(el);
});
</script>

<style scoped>
.slide-up-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-up-leave-active { transition: all 0.25s cubic-bezier(0.4, 0, 1, 1); }
.slide-up-enter-from { opacity: 0; transform: translateY(100%); }
.slide-up-leave-to { opacity: 0; transform: translateY(100%); }
</style>
