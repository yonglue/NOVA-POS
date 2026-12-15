<template>
  <div class="min-h-full bg-surface-raised pb-8">
    <div class="sticky top-0 z-10 flex flex-col gap-3 border-b border-line bg-surface-raised/90 px-5 pb-3 pt-6 backdrop-blur-xl">
      <div class="flex items-center justify-between gap-3">
        <h1 class="flex items-center gap-1.5 text-lg font-bold text-primary">
          <Users :size="18" class="shrink-0 text-accent" />
          <span>{{ labels.title }}</span>
        </h1>
      </div>

      <div class="rounded-xl bg-gradient-to-r from-danger to-danger/80 p-4 shadow-sm">
        <div class="flex items-center justify-between gap-3">
          <div>
            <p class="text-[11px] font-bold uppercase tracking-wider text-white/80">{{ labels.totalReceivable }}</p>
            <h2 class="mt-1 font-mono text-2xl font-black tabular-nums text-white">{{ formatMoney(totalDebt) }}</h2>
            <p class="mt-1 text-[10px] font-medium text-white/80">{{ labels.debtOf }} {{ debtClientCount }} {{ debtClientCount === 1 ? labels.clientSingular : labels.clientsPlural }}</p>
          </div>
          <div class="ml-2 flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/20 backdrop-blur-md">
            <HandCoins :size="22" stroke-width="2.5" class="text-white" />
          </div>
        </div>
        <div class="mt-3 grid grid-cols-4 gap-2 border-t border-white/15 pt-3">
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.agingCurrent }}</p>
            <p class="mt-0.5 font-mono text-[11px] font-black text-white/90">{{ formatMoney(agingSummary.current || 0) }}</p>
          </div>
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.aging1_30 }}</p>
            <p class="mt-0.5 font-mono text-[11px] font-black text-white/90">{{ formatMoney(agingSummary.overdue_1_30 || 0) }}</p>
          </div>
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.aging31_60 }}</p>
            <p class="mt-0.5 font-mono text-[11px] font-black text-white/90">{{ formatMoney(agingSummary.overdue_31_60 || 0) }}</p>
          </div>
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.aging60Plus }}</p>
            <p class="mt-0.5 font-mono text-[11px] font-black" :class="Number(agingSummary.overdue_60_plus) > 0 ? 'text-warning' : 'text-white/90'">{{ formatMoney(agingSummary.overdue_60_plus || 0) }}</p>
          </div>
        </div>
      </div>

      <div class="flex w-full rounded-xl bg-surface-muted p-1">
        <button @click="handleTabChange('ALL')" :class="statusFilter === 'ALL' ? 'bg-surface shadow-sm text-primary' : 'text-muted'" class="flex-1 rounded-lg py-1.5 text-xs font-bold transition-all active:scale-95">{{ labels.tabAll }}</button>
        <button @click="handleTabChange('DEBT')" :class="statusFilter === 'DEBT' ? 'bg-surface shadow-sm text-danger' : 'text-muted'" class="flex-1 rounded-lg py-1.5 text-xs font-bold transition-all active:scale-95">{{ labels.tabDebt }}</button>
        <button @click="handleTabChange('CLEAN')" :class="statusFilter === 'CLEAN' ? 'bg-surface shadow-sm text-success' : 'text-muted'" class="flex-1 rounded-lg py-1.5 text-xs font-bold transition-all active:scale-95">{{ labels.tabClean }}</button>
      </div>

      <div class="relative w-full">
        <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          v-model="searchQuery"
          @input="handleSearchInput"
          type="text"
          :placeholder="labels.searchPlaceholder"
          class="w-full rounded-xl border border-line bg-surface py-3 pl-10 pr-10 text-sm shadow-sm outline-none"
        />
        <button
          v-if="searchQuery"
          @click="searchQuery = ''; fetchClients(true)"
          class="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-surface-muted p-1.5 text-muted active:scale-90"
        >
          <X :size="14" />
        </button>
      </div>
    </div>

    <div v-if="isLoading" class="mt-4 space-y-3 px-5">
      <div v-for="i in 4" :key="i" class="animate-pulse rounded-xl border border-line bg-surface p-4 shadow-sm">
        <div class="mb-3 flex items-center justify-between">
          <div class="h-5 w-1/2 rounded bg-surface-muted"></div>
          <div class="h-6 w-6 rounded-full bg-surface-muted"></div>
        </div>
        <div class="flex items-end justify-between">
          <div class="h-6 w-16 rounded bg-surface-muted"></div>
          <div class="h-6 w-24 rounded bg-surface-muted"></div>
        </div>
      </div>
    </div>

    <div v-else class="mt-4 space-y-3 px-5">
      <div v-if="clients.length === 0" class="py-20 text-center text-xs text-muted">
        {{ searchQuery ? $tv('Aquí no hay nada :(') : labels.noClients }}
      </div>

      <template v-else>
        <div
          v-for="client in clients"
          :key="client.id"
          @click="openDetail(client)"
          data-testid="client-card"
          class="cursor-pointer rounded-xl border border-line bg-surface p-4 shadow-sm transition-transform active:scale-[0.98]"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1">
                <h3 class="truncate text-[15px] font-bold" :class="Number(client.debt) > 0 ? 'text-primary' : 'text-secondary'">{{ client.name }}</h3>
                <ChevronRight :size="15" class="shrink-0 text-muted" />
              </div>
              <div class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5">
                <span class="rounded-md border border-line bg-surface-muted px-2 py-0.5 font-mono text-[11px] font-black text-primary">
                  {{ client.client_code || 'S/N' }}
                </span>
                <span class="truncate text-[10px] text-muted">
                  {{ labels.lastPayment }}:
                  <span class="font-mono font-bold" :class="client.last_payment_date ? 'text-secondary' : 'text-muted'">
                    {{ client.last_payment_date || labels.noPayment }}
                  </span>
                </span>
              </div>
            </div>
            <div class="shrink-0 text-right">
              <p v-if="Number(client.debt) > 0" class="text-[9px] font-bold uppercase tracking-wider text-danger/80">{{ labels.debt }}</p>
              <p class="font-mono font-black leading-none tabular-nums" :class="Number(client.debt) > 0 ? 'text-2xl text-danger' : 'text-base text-muted'">
                {{ formatMoney(client.debt) }}
              </p>
            </div>
          </div>
        </div>
      </template>

      <div v-if="isLoadingMore" class="py-4 text-center">
        <div class="inline-block h-6 w-6 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></div>
      </div>

      <div v-if="clients.length > 0" ref="loadMoreTrigger" data-testid="list-end-sentinel" class="h-10 w-full"></div>
      <ListEndHint v-if="clients.length > 0" :has-data="true" />
    </div>

    <Teleport to="body">
      <div
        v-if="selectedClient"
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{
          transform: `translateX(${swipeX}px)`,
          transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)'
        }"
      >
        <header class="relative flex shrink-0 items-center justify-center border-b border-line bg-surface px-5 py-4">
          <button @click="closeDetail" class="absolute left-4 top-1/2 -translate-y-1/2 rounded-full p-2 active:scale-90" :aria-label="$tv('Volver')">
            <ArrowLeft :size="20" class="text-primary" />
          </button>
          <h2 class="text-sm font-bold text-primary">{{ labels.detailTitle }}</h2>
        </header>

        <div class="flex-1 space-y-4 overflow-y-auto p-4 pb-10">
          <div class="flex items-start gap-3">
            <div class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-gradient-to-tr from-accent to-accent-hover text-2xl font-black text-white shadow-sm">
              {{ (selectedClient?.name || '?').charAt(0).toUpperCase() }}
            </div>
            <div class="min-w-0 flex-1 pt-0.5">
              <div class="flex flex-wrap items-center gap-2">
                <h1 class="truncate font-mono text-lg font-bold text-primary">{{ selectedClient.client_code || 'S/N' }}</h1>
                <span class="max-w-[120px] truncate rounded bg-surface-muted px-1.5 py-0.5 text-[10px] font-bold text-secondary">{{ selectedClient.client_type === 'Mayorista' ? localize('Mayorista') : labels.regularClient }}</span>
              </div>
              <p class="mt-0.5 truncate text-sm font-bold text-primary">{{ selectedClient.name }}</p>
              <p class="mt-0.5 truncate text-[11px] text-muted">{{ selectedClient.store_name || labels.noStore }}</p>
            </div>
          </div>

          <div class="flex items-center justify-between rounded-xl bg-gradient-to-br from-danger to-danger/80 p-4 shadow-sm">
            <div>
              <p class="text-[10px] font-bold uppercase tracking-widest text-white/80">{{ labels.currentDebt }}</p>
              <h2 class="mt-0.5 font-mono text-2xl font-black tabular-nums text-white">{{ formatMoney(selectedClient.debt) }}</h2>
            </div>
            <div class="border-l border-white/20 pl-4 text-right">
              <p class="text-[10px] font-bold uppercase tracking-widest text-white/80">{{ localize("Descuento") }}</p>
              <p class="mt-0.5 font-mono text-base font-bold text-white">{{ formatNumber(Number(selectedClient.discount_percent || 0), 2) }}%</p>
            </div>
          </div>

          <div v-if="clientPendingPayments.length" class="rounded-xl border border-warning/30 bg-warning/10 p-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-warning">{{ labels.paymentPending }}</p>
            <div v-for="pay in clientPendingPayments" :key="pay.request_id" class="mt-2 flex items-center justify-between gap-2 border-t border-warning/20 pt-2 first:border-0 first:pt-0">
              <div class="min-w-0">
                <p class="font-mono text-sm font-black text-primary">
                  {{ pay.currency === 'BS' ? 'Bs ' : '$' }}{{ formatNumber(pay.amount, 2) }}
                </p>
                <p class="text-[10px] text-muted">{{ paymentMethodLabel(pay.payment_method) }}</p>
              </div>
              <span class="shrink-0 rounded bg-warning/20 px-2 py-1 text-[10px] font-bold text-warning">{{ labels.paymentPending }}</span>
            </div>
          </div>

          <div v-if="isDetailLoading" class="space-y-3 animate-pulse">
            <div class="h-24 rounded-xl border border-line bg-surface"></div>
            <div class="h-32 rounded-xl border border-line bg-surface"></div>
          </div>

          <template v-else>
            <div v-if="currentAging" class="rounded-xl border border-line bg-surface p-3">
              <h3 class="mb-2 text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.agingTitle }}</h3>
              <div class="grid grid-cols-4 gap-1 text-center text-xs">
                <div><p class="text-[10px] text-muted">{{ labels.agingCurrent }}</p><p class="mt-0.5 font-mono font-bold text-primary">{{ formatMoney(currentAging.current) }}</p></div>
                <div><p class="text-[10px] text-muted">{{ labels.aging1_30 }}</p><p class="mt-0.5 font-mono font-bold text-warning">{{ formatMoney(currentAging.overdue_1_30) }}</p></div>
                <div><p class="text-[10px] text-muted">{{ labels.aging31_60 }}</p><p class="mt-0.5 font-mono font-bold text-danger">{{ formatMoney(currentAging.overdue_31_60) }}</p></div>
                <div><p class="text-[10px] text-muted">{{ labels.aging60Plus }}</p><p class="mt-0.5 font-mono font-bold text-danger">{{ formatMoney(currentAging.overdue_60_plus) }}</p></div>
              </div>
            </div>

            <div
              v-if="currentAging && currentAging.unpaid_order_count > 0"
              class="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3"
            >
              <div class="min-w-0">
                <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nearestDue }}</p>
                <p class="mt-0.5 font-mono text-sm font-black" :class="currentAging.nearest_due_date ? 'text-primary' : 'text-muted'">
                  {{ currentAging.nearest_due_date || labels.noDueDate }}
                </p>
                <p v-if="Number(currentAging.nearest_due_amount || 0) > 0" class="mt-0.5 font-mono text-[10px] text-muted">
                  {{ formatMoney(currentAging.nearest_due_amount) }}
                </p>
              </div>
              <div class="shrink-0 text-right">
                <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.overdueStatus }}</p>
                <p v-if="Number(currentAging.max_overdue_days || 0) > 0" class="mt-0.5 font-mono text-sm font-black text-danger">
                  {{ currentAging.max_overdue_days }} {{ labels.overdueDays }}
                </p>
                <p v-else class="mt-0.5 text-xs font-bold text-success">{{ labels.upToDate }}</p>
              </div>
            </div>

            <div class="space-y-2">
              <div class="mb-1 flex items-center justify-between">
                <h3 class="ml-1 text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.orderHistory }}</h3>
                <button @click="showHistoryModal = true" class="flex items-center gap-1 rounded-lg bg-success/10 px-2 py-1 text-[10px] font-bold text-success active:scale-95">
                  <Clock :size="12" />
                  {{ labels.viewPayments }} ({{ clientPayments.length }})
                </button>
              </div>

              <div v-if="clientOrders.length === 0" class="rounded-xl border border-line bg-surface py-6 text-center text-xs text-muted">
                {{ labels.noOrders }}
              </div>

              <div
                v-else
                v-for="order in sortedClientOrders"
                :key="order.orderId || order.id"
                @click="jumpToOrder(order.orderId)"
                class="flex cursor-pointer items-center justify-between rounded-xl border border-line bg-surface p-3 transition-transform active:scale-[0.98]"
              >
                <div class="min-w-0 flex-1 pr-3">
                  <div class="flex items-center gap-2">
                    <span class="font-mono text-xs font-bold text-primary">{{ order.orderId }}</span>
                    <span class="rounded px-1.5 py-0.5 text-[10px] font-bold uppercase" :class="statusClass(order.payment_status)">{{ translatePaymentStatus(order.payment_status) }}</span>
                  </div>
                  <p class="mt-1 font-mono text-[10px] text-muted">{{ (order.time || '').substring(0, 10) }} · {{ order.paymentMethod || '—' }}</p>
                  <p
                    v-if="order.due_date"
                    class="mt-0.5 font-mono text-[10px]"
                    :class="Number(order.overdue_days || 0) > 0 ? 'text-danger font-bold' : 'text-muted'"
                  >
                    {{ labels.dueDate }}: {{ order.due_date }}
                    <span v-if="Number(order.overdue_days || 0) > 0"> · {{ order.overdue_days }} {{ labels.overdueDays }}</span>
                  </p>
                </div>
                <div class="shrink-0 text-right">
                  <p class="font-mono text-sm font-black tabular-nums text-primary">{{ formatMoney(order.totalUsd) }}</p>
                  <p v-if="Number(order.paid_amount_usd || 0) > 0" class="text-[10px] text-muted">{{ labels.paid }}: {{ formatMoney(order.paid_amount_usd) }}</p>
                  <p v-if="Number(order.unpaid_usd || 0) > 0" class="text-[10px] font-bold text-danger">{{ labels.balance }}: {{ formatMoney(order.unpaid_usd) }}</p>
                </div>
              </div>
            </div>

            <div class="space-y-3 rounded-xl border border-line bg-surface p-3">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.clientData }}</h3>
              <div v-if="selectedClient.phone" class="grid grid-cols-2 gap-2">
                <a :href="`tel:${selectedClient.phone}`" class="flex flex-col items-center justify-center gap-1 rounded-xl border border-line bg-surface-raised py-2.5 text-accent active:scale-95">
                  <Phone :size="17" />
                  <span class="text-[10px] font-bold">{{ labels.call }}</span>
                </a>
                <button @click="sendMobileWhatsApp" class="flex flex-col items-center justify-center gap-1 rounded-xl border border-[#25D366]/30 bg-[#25D366]/10 py-2.5 text-[#25D366] active:scale-95">
                  <MessageCircle :size="17" />
                  <span class="text-[10px] font-bold">WhatsApp</span>
                </button>
              </div>
              <div class="grid grid-cols-2 gap-2 text-xs">
                <div @click="copyToClipboard(selectedClient.phone)" class="cursor-pointer rounded-lg p-1.5 transition-colors active:bg-surface-muted">
                  <p class="text-[10px] uppercase text-muted">{{ labels.phone }}</p>
                  <p data-testid="client-phone-display" class="mt-0.5 font-mono font-bold text-primary">{{ selectedClient.phone || '-' }}</p>
                </div>
                <div @click="copyToClipboard(selectedClient.rif_or_cedula)" class="cursor-pointer rounded-lg p-1.5 transition-colors active:bg-surface-muted">
                  <p class="text-[10px] uppercase text-muted">RIF</p>
                  <p class="mt-0.5 font-mono font-bold text-primary">{{ selectedClient.rif_or_cedula || '-' }}</p>
                </div>
                <div class="col-span-2">
                  <p class="text-[10px] uppercase text-muted">{{ labels.address }}</p>
                  <p class="mt-0.5 flex-1 pr-2 text-[11px] font-bold text-primary">{{ selectedClient.address || '-' }}</p>
                </div>
              </div>
            </div>
          </template>
        </div>

        <!-- 底部固定收款按钮：滚动到订单历史也能随时登记回款 -->
        <div
          v-if="canPay && Number(selectedClient.debt) > 0"
          class="shrink-0 border-t border-line bg-surface px-4 pt-3 pb-[calc(12px+env(safe-area-inset-bottom))]"
        >
          <button
            @click="showPaymentSheet = true"
            class="flex w-full items-center justify-center gap-2 rounded-xl bg-accent py-3 text-sm font-black text-white shadow-sm transition-transform active:scale-[0.98]"
          >
            <HandCoins :size="17" />
            {{ labels.registerPayment }}
          </button>
        </div>
      </div>
    </Teleport>

    <Teleport to="body">
      <Transition name="slide-up">
        <div v-if="showHistoryModal" class="fixed inset-0 z-[9999] flex flex-col justify-end bg-black/50" @click.self="showHistoryModal = false">
          <div class="flex h-[85vh] w-full flex-col overflow-hidden rounded-t-3xl bg-surface shadow-2xl">
            <div class="flex shrink-0 items-center justify-between border-b border-line px-4 py-3">
              <div>
                <h2 class="text-lg font-bold text-primary">{{ labels.paymentHistory }}</h2>
                <p class="mt-0.5 text-[10px] text-muted">{{ selectedClient?.name }}</p>
              </div>
              <button @click="showHistoryModal = false" class="rounded-full bg-surface-raised p-2 text-muted active:scale-90">
                <X :size="20" />
              </button>
            </div>
            <div class="flex-1 space-y-3 overflow-y-auto bg-surface px-4 py-3">
              <div v-if="clientPayments.length === 0" class="py-10 text-center text-xs text-muted">{{ labels.noPayments }}</div>
              <div v-else v-for="pay in clientPayments" :key="pay.id" class="flex items-center justify-between rounded-xl border border-success/30 bg-success/10 p-4">
                <div>
                  <p class="font-mono text-lg font-bold tabular-nums text-success">+ {{ formatMoney(pay.amount_usd) }}</p>
                  <p v-if="pay.original_currency && pay.original_currency !== 'USD'" class="mt-0.5 font-mono text-[10px] font-bold text-muted">
                    {{ formatNumber(Number(pay.original_amount || 0), 2) }} {{ pay.original_currency }}
                  </p>
                  <p class="mt-1 font-mono text-[11px] text-muted">{{ pay.timestamp }}</p>
                  <p v-if="pay.notes" class="mt-1 text-[10px] text-muted opacity-70">{{ pay.notes }}</p>
                </div>
                <span class="rounded bg-success/20 px-2.5 py-1 text-[11px] font-bold text-success">{{ paymentMethodLabel(pay.payment_method) }}</span>
              </div>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <MobilePaymentSheet
      :open="showPaymentSheet"
      :client="selectedClient"
      @close="showPaymentSheet = false"
      @saved="handlePaymentSaved"
    />
  </div>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted, watch } from "vue";
import { Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Clock, X, Users } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { formatMoney, formatNumber } from "../utils/money";
import { localize, localizeReactive } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobilePaymentSheet from "./MobilePaymentSheet.vue";

const labels = localizeReactive({
  title: "Clientes",
  totalReceivable: "Total por cobrar",
  debtOf: "Deuda de",
  clients: "clientes",
  clientSingular: "cliente",
  clientsPlural: "clientes",
  searchPlaceholder: "Buscar cliente, teléfono...",
  lastPayment: "Último pago",
  noPayment: "sin registro",
  tabDebt: "Con Deuda",
  tabClean: "Sin Deuda",
  tabAll: "Todos",
  noClients: "No hay clientes registrados.",
  detailTitle: "Detalles del cliente",
  noStore: "Sin tienda",
  regularClient: "Normal",
  currentDebt: "Deuda actual",
  debt: "Deuda",
  creditLimit: "Límite de crédito",
  clientData: "Datos del Cliente",
  phone: "Teléfono",
  address: "Dirección",
  call: "Llamar",
  agingTitle: "Resumen de Antigüedad",
  agingCurrent: "Por Vencer",
  aging1_30: "1-30 Días",
  aging31_60: "31-60 Días",
  aging60Plus: "60+ Días",
  orderHistory: "Historial de facturas",
  nearestDue: "Vencimiento más próximo",
  noDueDate: "Sin fecha de vencimiento",
  overdueStatus: "Estado de vencimiento",
  overdueDays: "días vencido(s)",
  upToDate: "Al día",
  dueDate: "Vence",
  viewPayments: "Ver Pagos",
  noOrders: "Sin pedidos registrados.",
  paid: "Pagado",
  balance: "Saldo",
  paymentHistory: "Historial de Pagos",
  noPayments: "Sin pagos registrados.",
  registerPayment: "Registrar cobro",
  paymentPending: "Pendiente de sincronizar"
});

const { showToast } = useNotifications();

const clients = ref([]);
const searchQuery = ref("");
const statusFilter = ref("ALL");
const page = ref(1);
const pageSize = 20;
const hasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const totalDebt = ref(0);
const debtClientCount = ref(0);
const agingSummary = ref({ current: 0, overdue_1_30: 0, overdue_31_60: 0, overdue_60_plus: 0 });
let searchTimeout = null;

const selectedClient = ref(null);
const currentAging = ref(null);
const clientOrders = ref([]);
const clientPayments = ref([]);
const clientPendingPayments = ref([]);
// 客户详情里的订单：未付/部分付款的排前面，已付清的排后面，同组按时间倒序
const sortedClientOrders = computed(() => {
  const hasBalance = (order) => (Number(order.unpaid_usd || 0) > 0 ? 1 : 0);
  return [...clientOrders.value].sort((a, b) => {
    if (hasBalance(a) !== hasBalance(b)) return hasBalance(b) - hasBalance(a);
    return String(b.time || "").localeCompare(String(a.time || ""));
  });
});
const showHistoryModal = ref(false);
const showPaymentSheet = ref(false);
const canPay = ref(false);
const isDetailLoading = ref(false);
const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0;
let touchStartY = 0;

const translatePaymentStatus = (status) => {
  if (status === 'PAID') return 'PAGADO';
  if (status === 'PARTIAL') return 'ABONADO';
  if (status === 'UNPAID') return 'PENDIENTE';
  return status || 'PENDIENTE';
};

const statusClass = (status) => {
  if (status === 'PAID') return 'bg-success/10 text-success';
  if (status === 'UNPAID') return 'bg-danger/10 text-danger';
  if (status === 'PARTIAL') return 'bg-warning/10 text-warning';
  return 'bg-surface-muted text-secondary';
};

const fetchClients = async (reset = false, silent = false) => {
  if (reset) {
    page.value = 1;
    hasMore.value = true;
    clients.value = [];
    if (!silent) isLoading.value = true;
  } else {
    if (!hasMore.value || isLoadingMore.value) return;
    isLoadingMore.value = true;
  }

  try {
    const q = encodeURIComponent(searchQuery.value.trim());
    const res = await apiFetch(`/api/clients/paginated?page=${page.value}&page_size=${pageSize}&q=${q}&status=${statusFilter.value}`);
    if (!res.ok) throw new Error("clients_load_failed");
    const data = await res.json();
    const items = Array.isArray(data.items) ? data.items : [];
    clients.value = reset ? items : [...clients.value, ...items];
    totalDebt.value = Number(data.total_debt || 0);
    debtClientCount.value = Number(data.debt_client_count || 0);
    if (clients.value.length >= Number(data.total || 0)) {
      hasMore.value = false;
    } else {
      hasMore.value = true;
      page.value += 1;
    }
  } catch (error) {
    console.error(error);
    showToast(labels.noClients, "error");
  } finally {
    isLoading.value = false;
    isLoadingMore.value = false;
  }
};

const fetchAgingSummary = async () => {
  try {
    const res = await apiFetch("/api/finance/aging-summary?side=ar");
    if (!res.ok) return;
    agingSummary.value = { ...agingSummary.value, ...(await res.json()) };
  } catch (error) {
    console.error(error);
  }
};

const refresh = async () => {
  await Promise.all([fetchClients(true, true), fetchAgingSummary()]);
};
defineExpose({ refresh });

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchClients(true), 500);
};

const handleTabChange = (tab) => {
  statusFilter.value = tab;
  fetchClients(true);
};

const openDetail = async (client) => {
  selectedClient.value = client;
  currentAging.value = null;
  clientOrders.value = [];
  clientPayments.value = [];
  clientPendingPayments.value = [];
  isDetailLoading.value = true;
  swipeX.value = 0;
  await loadDetailData(client);
  isDetailLoading.value = false;
};

const loadDetailData = async (client) => {
  if (!client?.id) return;
  await Promise.allSettled([
    (async () => {
      const res = await apiFetch(`/api/clients/${client.id}/aging`);
      if (res.ok) currentAging.value = await res.json();
    })(),
    (async () => {
      const res = await apiFetch(`/api/pos/orders/paginated?client_id=${client.id}&page=1&page_size=100`);
      if (res.ok) clientOrders.value = (await res.json()).items || [];
    })(),
    (async () => {
      const res = await apiFetch(`/api/clients/${encodeURIComponent(client.name)}/payments`);
      if (res.ok) clientPayments.value = await res.json();
    })(),
    (async () => {
      if (!canPay.value) return;
      const res = await apiFetch(`/api/mobile/payments?client_id=${client.id}&status=PENDING&limit=20`, { silent: true });
      if (res.ok) clientPendingPayments.value = (await res.json()).items || [];
    })()
  ]);
};

const fetchPaymentAccess = async () => {
  try {
    const res = await apiFetch("/api/mobile/payments/access", { silent: true });
    if (!res.ok) {
      canPay.value = false;
      return;
    }
    canPay.value = Boolean((await res.json()).can_write);
  } catch (error) {
    canPay.value = false;
  }
};

const handlePaymentSaved = async () => {
  showPaymentSheet.value = false;
  if (!selectedClient.value) return;
  const res = await apiFetch(`/api/clients/${selectedClient.value.id}`);
  if (res.ok) {
    selectedClient.value = { ...selectedClient.value, ...(await res.json()) };
  }
  await loadDetailData(selectedClient.value);
  fetchClients(true, true);
  fetchAgingSummary();
};

const paymentMethodLabel = (method) => {
  const map = {
    CASH_OWNER_USD: "Efectivo USD · propietario",
    CASH_OWNER_BS: "Efectivo Bs · propietario",
    PAGO_MOVIL: "Pago Móvil",
    TRANSFER_BS: "Transferencia Bs",
    CARD_BS: "Tarjeta Bs",
    ZELLE: "Zelle",
    USDT: "USDT",
  };
  return localize(map[method] || method || "");
};

const jumpToOrder = (orderId) => {
  selectedClient.value = null;
  setTimeout(() => {
    window.dispatchEvent(new CustomEvent('navigate-to-order', { detail: orderId }));
  }, 250);
};

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedClient.value = null;
    swipeX.value = 0;
  }, 250);
};

const copyToClipboard = (text) => {
  if (!text) return;
  const textArea = document.createElement("textarea");
  textArea.value = text;
  textArea.style.position = "fixed";
  textArea.style.opacity = "0";
  document.body.appendChild(textArea);
  textArea.select();
  try { document.execCommand('copy'); } catch (error) { /* clipboard unavailable */ }
  textArea.remove();
  showToast(localize("Copiado con éxito"), "success");
};

const sendMobileWhatsApp = () => {
  if (!selectedClient.value?.phone) return;
  const phone = selectedClient.value.phone.replace(/\D/g, '');
  const text = encodeURIComponent(`Hola ${selectedClient.value.name}, le saludamos de NOVA POS.`);
  window.open(`https://wa.me/${phone}?text=${text}`, '_blank');
};

const loadMoreTrigger = ref(null);
let observer = null;

const onGlobalTouchStart = (event) => {
  if (!selectedClient.value) return;
  touchStartX = event.touches[0].clientX;
  touchStartY = event.touches[0].clientY;
  isSwiping.value = true;
};

const onGlobalTouchMove = (event) => {
  if (!isSwiping.value) return;
  const deltaX = event.touches[0].clientX - touchStartX;
  const deltaY = event.touches[0].clientY - touchStartY;
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY) && touchStartX < 50) {
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};

const onGlobalTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) closeDetail();
  else swipeX.value = 0;
};

onMounted(() => {
  window.addEventListener('touchstart', onGlobalTouchStart, { passive: true });
  window.addEventListener('touchmove', onGlobalTouchMove, { passive: false });
  window.addEventListener('touchend', onGlobalTouchEnd, { passive: true });
  fetchClients(true);
  fetchAgingSummary();
  fetchPaymentAccess();
  observer = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && hasMore.value && !isLoading.value && !isLoadingMore.value) {
      fetchClients(false);
    }
  }, { rootMargin: "200px" });
});

onUnmounted(() => {
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd);
  if (observer) observer.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

watch(loadMoreTrigger, (element) => {
  if (!observer) return;
  observer.disconnect();
  if (element) observer.observe(element);
});
</script>

<style scoped>
.slide-up-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-up-leave-active { transition: all 0.25s cubic-bezier(0.4, 0, 1, 1); }
.slide-up-enter-from { opacity: 0; transform: translateY(100%); }
.slide-up-leave-to { opacity: 0; transform: translateY(100%); }
</style>
