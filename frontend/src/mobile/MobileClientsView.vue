<template>
  <div class="min-h-full bg-surface-raised">
    <!-- 顶部固定区：仅标题栏固定；应收汇总随内容滚动，状态筛选 + 搜索吸顶 -->
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
      <MobilePageHeader :title="labels.title" :icon="Users">
        <template #right>
          <MobileIconButton
            v-if="canManageClients"
            tone="solid"
            :aria-label="$tv('Nuevo cliente')"
            :title="$tv('Nuevo cliente')"
            data-testid="btn-mobile-new-client"
            @click="openClientCreate"
          >
            <Plus :size="18" />
          </MobileIconButton>
          <MobileIconButton
        tone="outline"
            v-if="canExportClients"
            :aria-label="$tv('Exportar Clientes')"
            :title="$tv('Exportar Clientes')"
            data-testid="btn-mobile-export-clients"
            @click="exportSheetOpen = true"
          >
            <Download :size="18" />
          </MobileIconButton>
        </template>
      </MobilePageHeader>
      <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" />
    </header>
    </Teleport>

    <div class="px-3 pt-2.5">
      <MobileSummaryBanner tone="danger">
        <div class="min-w-0">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.totalReceivable }}</p>
          <p class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(totalDebt)">{{ formatMoney(totalDebt) }}</p>
        </div>
      </MobileSummaryBanner>
    </div>

    <div class="sticky top-0 z-10 flex flex-col gap-2 border-b border-line/60 bg-surface-raised px-3 pb-2 pt-2 shadow-xs">
      <MobileSegment
        :model-value="statusFilter"
        :options="statusOptions"
        @update:model-value="handleTabChange"
      />

      <MobileSearchInput
        v-model="searchQuery"
        :placeholder="labels.searchPlaceholder"
        :clear-label="$tv('Limpiar')"
        @input="handleSearchInput"
        @clear="clearSearch"
      />
    </div>

    <div v-if="isLoading && clients.length === 0" class="mt-2.5 space-y-2 px-3">
      <div v-for="i in 4" :key="i" class="animate-pulse rounded-xl border border-line bg-surface p-2.5 shadow-sm">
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

    <div v-else-if="listError && clients.length === 0" class="mx-3 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="fetchClients(true)">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <div
      v-else
      class="mt-2.5 space-y-2 px-3 transition-opacity duration-150"
      :class="isRefreshing ? 'opacity-60' : 'opacity-100'"
      :aria-busy="isRefreshing"
    >
      <MobileEmpty v-if="clients.length === 0" :text="hasActiveClientFilters ? $tv('No hay clientes en este filtro.') : labels.noClients" />

      <template v-else>
        <div
          v-for="client in clientsWithAging"
          :key="client.id"
          role="button"
          tabindex="0"
          @click="openDetail(client)"
          @keydown.enter.prevent="openDetail(client)"
          @keydown.space.prevent="openDetail(client)"
          data-testid="client-card"
          class="cursor-pointer rounded-xl border border-line bg-surface p-2.5 shadow-sm transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1">
                <h3 class="truncate text-[15px] font-bold" :class="Number(client.debt) > 0 ? 'text-primary' : 'text-secondary'" :title="clientDisplayName(client)">{{ clientDisplayName(client) }}</h3>
                <ChevronRight :size="15" class="shrink-0 text-muted" />
              </div>
              <p v-if="clientSecondaryName(client)" class="mt-0.5 truncate text-[10px] text-muted">{{ clientSecondaryName(client) }}</p>
              <div class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5">
                <span class="max-w-full truncate font-mono text-[11px] font-bold text-muted">
                  {{ client.client_code || 'S/N' }}
                </span>
                <span v-if="client.last_payment_date" class="truncate text-[10px] text-muted">
                  {{ labels.lastPayment }}:
                  <span class="font-mono font-bold text-secondary">{{ formatDateOnly(client.last_payment_date) }}</span>
                </span>
              </div>
              <div
                v-if="Number(client.overdue_usd || 0) > 0 || Number(client.overdue_days || 0) > 0"
                class="mt-1.5 flex flex-wrap items-center gap-1.5"
                data-testid="client-overdue-badges"
              >
                <MobileBadge v-if="Number(client.overdue_usd || 0) > 0" tone="danger">
                  {{ $tv("Vencido") }}: {{ formatMoney(client.overdue_usd) }}
                </MobileBadge>
                <MobileBadge v-if="Number(client.overdue_days || 0) > 0" tone="warning">
                  {{ client.overdue_days }} {{ $tv("Días vencidos") }}
                </MobileBadge>
              </div>
            </div>
            <div class="min-w-0 max-w-[54%] shrink-0 text-right">
              <p v-if="Number(client.debt) > 0" class="truncate text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ labels.debt }}</p>
              <p class="truncate font-mono font-black leading-none tabular-nums" :title="formatMoney(client.debt)" :class="Number(client.debt) > 0 ? 'text-lg text-danger' : 'text-base text-muted'">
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
      <MobileButton
        v-if="listError && clients.length > 0"
        variant="secondary"
        size="sm"
        block
        class="mb-2"
        :disabled="isLoadingMore || isRefreshing"
        data-testid="clients-load-retry"
        @click="retryClients"
      >
        {{ $tv("Reintentar") }}
      </MobileButton>
      <ListEndHint v-if="clients.length > 0" :has-data="true" :has-more="hasMore" :loading="isLoadingMore" />
    </div>

    <MobileClientDetailSheet
      :open="!!selectedClient"
      :client="selectedClient"
      :current-aging="currentAging"
      :client-orders="clientOrders"
      :orders-total="ordersTotal"
      :client-payments-count="clientPayments.length"
      :pending-payments="pendingPaymentsForClient"
      :is-detail-loading="isDetailLoading"
      :detail-error="detailError"
      :can-pay="canPay"
      :can-manage-clients="canManageClients"
      :can-view-ledger="canViewClientLedger"
      :can-view-orders="canViewClientOrders"
      :bcv-rate="bcvRate"
      :debt-drift="debtDrift"
      :delete-busy="deleteBusy"
      :client-credit-control-enabled="clientCreditControlEnabled"
      @close="closeDetail"
      @retry-detail="retryDetail"
      @open-payments="showHistoryModal = true"
      @open-statement="openStatementSheet"
      @open-payment="showPaymentSheet = true"
      @edit-client="openClientEdit"
      @delete-client="requestDeleteClient"
      @jump-to-order="openOrderDetail"
    />

    <MobileOrderDetailSheet
      v-if="selectedOrder"
      :order="selectedOrder"
      :detail-title="labels.detailTitle"
      :processing-label="labels.processing"
      @close="closeOrderDetail"
    />

    <MobileClientStatementSheet
      v-if="openedSheets.statement"
      :open="showStatementSheet"
      :client="selectedClient"
      @close="showStatementSheet = false"
    />

    <MobileClientPaymentHistorySheet
      v-if="openedSheets.paymentHistory"
      :open="showHistoryModal"
      :client="selectedClient"
      :payments="clientPayments"
      @close="showHistoryModal = false"
    />

    <MobilePaymentSheet
      v-if="openedSheets.payment"
      :open="showPaymentSheet"
      :client="selectedClient"
      @close="showPaymentSheet = false"
      @saved="handlePaymentSaved"
    />

    <MobileExportSheet
      v-if="openedSheets.export"
      :open="exportSheetOpen"
      :title="$tv('Exportar Clientes')"
      :default-lang="currentLang"
      :allowed-formats="['xlsx', 'csv', 'pdf']"
      @cancel="exportSheetOpen = false"
      @confirm="handleExportClientsConfirm"
    />

    <MobileClientEditSheet
      v-if="editSheetOpen"
      :open="editSheetOpen"
      :client-id="editClientId"
      @close="closeClientEdit"
      @saved="handleClientSaved"
    />

    <MobileConfirmDialog
      :visible="showDeleteConfirm"
      :title="$tv('Confirmar eliminación de cliente')"
      :message="$tv('¿Eliminar este cliente? Esta acción no se puede deshacer.')"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Eliminar')"
      danger
      @cancel="showDeleteConfirm = false"
      @confirm="confirmDeleteClient"
    />
  </div>
</template>

<script setup>
import { useClientCreditControl } from "../composables/useClientCreditControl";
import { computed, reactive, ref, onMounted, onUnmounted, onActivated, onDeactivated, watch } from "vue";
import { keepPreviousData, useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/vue-query";
import { ChevronRight, Users, Download, Plus } from "lucide-vue-next";
import {
  isMobileOnline,
  fetchMobileCached,
  getPendingMobilePaymentsForClient,
  MOBILE_QUEUE_CHANGED_EVENT,
} from "./offline";
import { mergeRefreshedFirstPage } from "./refreshInfinite";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { clientDisplayName, clientSecondaryName } from "../utils/clientDisplay";
import { localize, localizeReactive, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { useExports } from "../composables/useExports";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobileClientDetailSheet from "./MobileClientDetailSheet.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileButton from "./ui/MobileButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import { resetMobileScrollTop } from "./ui/mobileScroll";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";
import { formatMobileDateOnly } from "./dateFormat";
import { veDateKey } from "../utils/veDate";
import { notifyClientsChanged, useClientsChanged } from "../composables/useClientsSync";

const MobileClientEditSheet = defineMobileAsyncSheet(() => import("./MobileClientEditSheet.vue"));
const MobileOrderDetailSheet = defineMobileAsyncSheet(() => import("./MobileOrderDetailSheet.vue"));
const MobileClientPaymentHistorySheet = defineMobileAsyncSheet(() => import("./MobileClientPaymentHistorySheet.vue"));
const MobilePaymentSheet = defineMobileAsyncSheet(() => import("./MobilePaymentSheet.vue"));
const MobileClientStatementSheet = defineMobileAsyncSheet(() => import("./MobileClientStatementSheet.vue"));
const MobileExportSheet = defineMobileAsyncSheet(() => import("./ui/MobileExportSheet.vue"));

const labels = localizeReactive({
  title: "Clientes",
  totalReceivable: "Total por cobrar",
  searchPlaceholder: "Buscar cliente, teléfono...",
  lastPayment: "Último pago",
  tabDebt: "Con Deuda",
  tabClean: "Sin Deuda",
  tabAll: "Todos",
  noClients: "No hay clientes registrados.",
  debt: "Deuda",
  detailTitle: "Detalle del Pedido",
  processing: "Procesando...",
});

const queryClient = useQueryClient();
const { showToast } = useNotifications();
const { currentLang } = useI18n();
const { hasPermission } = usePermissions();
const { exportClientsExcel } = useExports();
const canExportClients = computed(() => hasPermission("clients:pii"));
const canManageClients = computed(() => hasPermission("clients:manage"));
const canViewClientLedger = computed(
  () =>
    hasPermission("sales:history_all") ||
    hasPermission("financial:view") ||
    hasPermission("clients:manage"),
);
const canViewClientOrders = computed(() => hasPermission("pos:access"));
const exportSheetOpen = ref(false);

const handleExportClientsConfirm = async ({ lang, format }) => {
  exportSheetOpen.value = false;
  try {
    const ok = await exportClientsExcel({ lang, format });
    if (ok) showToast(localize("Lista descargada"), "success");
    else showToast(localize("Error de descarga"), "error");
  } catch (error) {
    showToast(localize("Error de descarga"), "error");
  }
};

const searchQuery = ref("");
const debouncedSearchQuery = ref("");
const isViewActive = ref(true);
const statusFilter = ref("ALL");
const pageSize = 20;
let searchTimeout = null;

const selectedClient = ref(null);
const selectedOrder = ref(null);
const localPendingPayments = ref([]);
const showHistoryModal = ref(false);
const showPaymentSheet = ref(false);
const showStatementSheet = ref(false);
const editClientId = ref(null);
const editSheetOpen = ref(false);
const showDeleteConfirm = ref(false);
const deleteBusy = ref(false);

const openedSheets = reactive({});
const lazySheetMap = [
  ["statement", showStatementSheet],
  ["paymentHistory", showHistoryModal],
  ["payment", showPaymentSheet],
  ["export", exportSheetOpen],
];
for (const [key, stateRef] of lazySheetMap) {
  watch(stateRef, (isOpen) => {
    if (isOpen && !openedSheets[key]) openedSheets[key] = true;
  });
}

// ====== 客户列表 (vue-query) ======
const clientsQueryKey = computed(() => [
  "mobile",
  "clients",
  debouncedSearchQuery.value.trim(),
  statusFilter.value,
]);

const fetchClientsPage = async (pageParam) => {
  const q = encodeURIComponent(debouncedSearchQuery.value.trim());
  const res = await fetchMobileCached(
    `/api/clients/paginated?page=${pageParam}&page_size=${pageSize}&q=${q}&status=${statusFilter.value}`,
  );
  if (!res.ok) throw new Error("clients_load_failed");
  const data = res.data || {};
  return {
    items: Array.isArray(data.items) ? data.items : [],
    total: Number(data.total || 0),
    totalDebt: Number(data.total_debt || 0),
    totalClients: Number(data.client_count || 0),
    debtClients: Number(data.debt_client_count || 0),
    cleanClients: Number(data.clean_client_count || 0),
  };
};

const clientsQuery = useInfiniteQuery({
  queryKey: clientsQueryKey,
  initialPageParam: 1,
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: ({ pageParam }) => fetchClientsPage(pageParam),
  getNextPageParam: (lastPage, allPages) => {
    const seen = new Set();
    for (const page of allPages) {
      for (const item of page.items) seen.add(item.id);
    }
    return seen.size < lastPage.total ? allPages.length + 1 : undefined;
  },
});

const clients = computed(() => {
  const pages = clientsQuery.data.value?.pages || [];
  const seen = new Set();
  const list = [];
  for (const page of pages) {
    for (const item of page.items) {
      if (seen.has(item.id)) continue;
      seen.add(item.id);
      list.push(item);
    }
  }
  return list;
});
const latestClientsMeta = computed(() => {
  const pages = clientsQuery.data.value?.pages || [];
  return pages.length ? pages[0] : null;
});
const totalDebt = computed(() => latestClientsMeta.value?.totalDebt ?? 0);
const totalClients = computed(() => latestClientsMeta.value?.totalClients ?? 0);
const debtClients = computed(() => latestClientsMeta.value?.debtClients ?? 0);
const cleanClients = computed(() => latestClientsMeta.value?.cleanClients ?? 0);

// 客户列表接口不返回逾期字段；与 PC 端一样按委内瑞拉业务日拉应收账龄后按 client_id 合并。
const clientsAgingAsOf = ref(veDateKey());
const clientsAgingQuery = useQuery({
  queryKey: computed(() => ["mobile", "clients-aging-summary", clientsAgingAsOf.value]),
  staleTime: 30_000,
  queryFn: async () => {
    const params = new URLSearchParams({ side: "ar", as_of: clientsAgingAsOf.value });
    const res = await fetchMobileCached(`/api/finance/aging-summary?${params.toString()}`);
    if (!res.ok) return [];
    const entities = Array.isArray(res.data?.entities) ? res.data.entities : [];
    return entities;
  },
});

const agingByClient = computed(() => {
  const map = new Map();
  for (const item of clientsAgingQuery.data.value || []) {
    if (item?.client_id == null) continue;
    map.set(String(item.client_id), {
      overdue_usd: Number(item.total_overdue || 0),
      overdue_days: Number(item.max_overdue_days || 0),
    });
  }
  return map;
});

const clientsWithAging = computed(() =>
  clients.value.map((client) => {
    const aging = agingByClient.value.get(String(client.id));
    return aging ? { ...client, ...aging } : client;
  }),
);

const isLoading = computed(() => clientsQuery.isPending.value);
const isLoadingMore = computed(() => clientsQuery.isFetchingNextPage.value);
const isRefreshing = computed(
  () => clientsQuery.isFetching.value && !clientsQuery.isPending.value && !clientsQuery.isFetchingNextPage.value,
);
const listError = computed(() => clientsQuery.isError.value);
const hasMore = computed(() => Boolean(clientsQuery.hasNextPage.value));

const fetchClients = async (reset = false) => {
  if (reset) {
    await clientsQuery.refetch();
  } else if (hasMore.value && !isLoadingMore.value && !isLoading.value && !isRefreshing.value) {
    await clientsQuery.fetchNextPage();
  }
};

const retryClients = () => fetchClients(!clientsQuery.isFetchNextPageError?.value);

watch(
  () => clientsQuery.error.value,
  (err) => {
    if (!err) return;
    if (clients.value.length > 0) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  },
);

// ====== 收款权限 (vue-query) ======
const paymentAccessQuery = useQuery({
  queryKey: ["mobile", "payments-access"],
  staleTime: 5 * 60_000,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/mobile/payments/access");
    if (!res.ok) return false;
    return Boolean(res.data?.can_write);
  },
});
const canPay = computed(() => Boolean(paymentAccessQuery.data.value));

const bcvRateQuery = useQuery({
  queryKey: ["mobile", "bcv-rate"],
  staleTime: 5 * 60_000,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/settings/bcv-rate", { timeoutMs: 6000 });
    if (!res.ok) return 0;
    return Number(res.data?.rate) || 0;
  },
});
const bcvRate = computed(() => Number(bcvRateQuery.data.value || 0));

// ====== 客户详情 (vue-query) ======
const detailQuery = useQuery({
  queryKey: computed(() => [
    "mobile",
    "client-detail",
    selectedClient.value?.id ?? null,
    canPay.value,
    canViewClientLedger.value,
    canViewClientOrders.value,
  ]),
  enabled: computed(() => Boolean(selectedClient.value?.id)),
  // 从订单详情返回时避免 30s 过期立刻并发请求抢主线程；写入与变更事件仍会主动 invalidate/refetch
  staleTime: 120_000,
  queryFn: async () => {
    const clientId = selectedClient.value.id;
    const withLedger = canViewClientLedger.value;
    const withOrders = canViewClientOrders.value;
    const [agingRes, ordersRes, paymentsRes, pendingRes, statementRes] = await Promise.all([
      withLedger
        ? fetchMobileCached(`/api/clients/${clientId}/aging`)
        : Promise.resolve(null),
      withOrders
        ? fetchMobileCached(`/api/pos/orders/paginated?client_id=${clientId}&page=1&page_size=100`)
        : Promise.resolve(null),
      fetchMobileCached(`/api/clients/${clientId}/payments`),
      canPay.value
        ? fetchMobileCached(`/api/mobile/payments?client_id=${clientId}&status=PENDING&limit=20`)
        : Promise.resolve(null),
      withLedger
        ? fetchMobileCached(`/api/clients/${clientId}/statement-data`)
        : Promise.resolve(null),
    ]);
    const failed =
      Boolean(agingRes && !agingRes.ok) ||
      Boolean(ordersRes && !ordersRes.ok) ||
      !paymentsRes.ok ||
      Boolean(pendingRes && !pendingRes.ok) ||
      Boolean(statementRes && !statementRes.ok);
    return {
      aging: agingRes?.ok ? agingRes.data : null,
      orders: ordersRes?.ok ? ordersRes.data?.items || [] : [],
      ordersTotal: ordersRes?.ok ? Number(ordersRes.data?.total || 0) : 0,
      payments: paymentsRes.ok ? paymentsRes.data || [] : [],
      pendingPayments: pendingRes?.ok ? pendingRes.data?.items || [] : [],
      debtDrift: statementRes?.ok ? Number(statementRes.data?.balance_difference_usd || 0) : 0,
      failed: Boolean(failed),
    };
  },
});

const currentAging = computed(() => detailQuery.data.value?.aging || null);
const clientOrders = computed(() => detailQuery.data.value?.orders || []);
const ordersTotal = computed(() => Number(detailQuery.data.value?.ordersTotal || 0));
const clientPayments = computed(() => detailQuery.data.value?.payments || []);
const clientPendingPayments = computed(() => detailQuery.data.value?.pendingPayments || []);
const debtDrift = computed(() => Number(detailQuery.data.value?.debtDrift || 0));
const detailError = computed(
  () => Boolean(detailQuery.isError.value || detailQuery.data.value?.failed),
);
const isDetailLoading = computed(() => detailQuery.isPending.value && Boolean(selectedClient.value?.id));

const pendingPaymentsForClient = computed(() => {
  const seen = new Set();
  const rows = [];
  for (const item of localPendingPayments.value) {
    if (!item?.request_id || seen.has(item.request_id)) continue;
    seen.add(item.request_id);
    rows.push({
      request_id: item.request_id,
      amount: item.payload?.amount,
      currency: item.payload?.currency,
      payment_method: item.payload?.payment_method,
      local_pending: true,
      sync_error: item.sync_error || "",
    });
  }
  for (const pay of clientPendingPayments.value) {
    if (!pay?.request_id || seen.has(pay.request_id)) continue;
    seen.add(pay.request_id);
    rows.push(pay);
  }
  return rows;
});

const statusOptions = computed(() => [
  { key: "ALL", label: labels.tabAll, tone: "primary", count: totalClients.value },
  { key: "DEBT", label: labels.tabDebt, tone: "danger", count: debtClients.value },
  { key: "CLEAN", label: labels.tabClean, tone: "primary", count: cleanClients.value },
]);

const hasActiveClientFilters = computed(
  () => Boolean(searchQuery.value.trim()) || statusFilter.value !== "ALL",
);

const refresh = async () => {
  if (!clientsQuery.data.value?.pages?.length) {
    await clientsQuery.refetch();
    return;
  }
  try {
    const firstPage = await fetchClientsPage(1);
    queryClient.setQueryData(clientsQueryKey.value, (old) => mergeRefreshedFirstPage(old, firstPage));
    queryClient.invalidateQueries({ queryKey: ["mobile", "clients-aging-summary"] });
  } catch (error) {
    if (clients.value.length > 0) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  }
};
defineExpose({ refresh });

const loadLocalPendingPayments = async (clientId = selectedClient.value?.id) => {
  if (!clientId) {
    localPendingPayments.value = [];
    return;
  }
  localPendingPayments.value = await getPendingMobilePaymentsForClient(clientId).catch(() => []);
};

useClientsChanged(() => {
  if (selectedClient.value) {
    detailQuery.refetch();
    loadLocalPendingPayments(selectedClient.value.id);
  }
  refresh();
});

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    debouncedSearchQuery.value = searchQuery.value;
  }, 500);
};

const clearSearch = () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  debouncedSearchQuery.value = "";
};

const handleTabChange = (tab) => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  statusFilter.value = tab;
  debouncedSearchQuery.value = searchQuery.value;
};

watch(statusFilter, () => {
  if (isViewActive.value) resetMobileScrollTop();
});
watch(debouncedSearchQuery, () => {
  if (isViewActive.value) resetMobileScrollTop();
});

const openDetail = (client) => {
  selectedClient.value = client;
  loadLocalPendingPayments(client.id);
};

const closeDetail = () => {
  selectedClient.value = null;
};

const retryDetail = () => {
  if (!selectedClient.value) return;
  detailQuery.refetch();
};

const handlePaymentSaved = async () => {
  showPaymentSheet.value = false;
  if (!selectedClient.value) return;
  try {
    const res = await fetchMobileCached(`/api/clients/${selectedClient.value.id}`);
    if (res.ok) {
      selectedClient.value = { ...selectedClient.value, ...(res.data || {}) };
    }
  } catch (error) {
    /* 详情刷新失败时由详情接口错误态提示 */
  }
  if (selectedClient.value) {
    await queryClient.invalidateQueries({ queryKey: ["mobile", "client-detail", selectedClient.value.id] });
    await loadLocalPendingPayments(selectedClient.value.id);
  }
  await refresh();
};

const openClientCreate = () => {
  if (!canManageClients.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: crear clientes requiere conexión."), "error");
    return;
  }
  editClientId.value = null;
  editSheetOpen.value = true;
};

const openClientEdit = () => {
  if (!selectedClient.value?.id || !canManageClients.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: la edición de clientes requiere conexión."), "error");
    return;
  }
  editClientId.value = selectedClient.value.id;
  editSheetOpen.value = true;
};

const closeClientEdit = () => {
  editSheetOpen.value = false;
  editClientId.value = null;
};

const handleClientSaved = async (updated) => {
  const wasCreate = editClientId.value == null;
  const clientId = wasCreate
    ? updated?.id ?? null
    : selectedClient.value?.id ?? editClientId.value ?? null;
  editSheetOpen.value = false;
  editClientId.value = null;
  if (wasCreate) {
    try {
      await clientsQuery.refetch();
    } catch (error) {
      /* 列表错误态由 query 监听统一提示 */
    }
    if (clientId != null) {
      const createdFromList = clients.value.find((item) => item.id === clientId);
      const created =
        createdFromList ||
        (updated && typeof updated === "object" ? updated : null);
      if (created) {
        selectedClient.value = created;
        await loadLocalPendingPayments(clientId);
      }
      notifyClientsChanged({ source: "mobile-client-create", clientIds: [clientId] });
    }
    return;
  }
  if (clientId == null) return;
  if (updated && typeof updated === "object") {
    selectedClient.value = { ...(selectedClient.value || {}), ...updated };
  }
  await queryClient.invalidateQueries({ queryKey: ["mobile", "client-detail", clientId] });
  await loadLocalPendingPayments(clientId);
  try {
    await clientsQuery.refetch();
  } catch (error) {
    /* 列表错误态由 query 监听统一提示 */
  }
  notifyClientsChanged({ source: "mobile-client-edit", clientIds: [clientId] });
};

const requestDeleteClient = () => {
  if (!selectedClient.value?.id || !canManageClients.value || deleteBusy.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: eliminar clientes requiere conexión."), "error");
    return;
  }
  showDeleteConfirm.value = true;
};

const confirmDeleteClient = async () => {
  if (!selectedClient.value?.id || deleteBusy.value) return;
  const clientId = selectedClient.value.id;
  deleteBusy.value = true;
  try {
    const res = await apiFetch(`/api/clients/${clientId}`, { method: "DELETE" });
    if (!res.ok) {
      showDeleteConfirm.value = false;
      showToast(`${localize("No se pudo eliminar el cliente")}: ${await readApiError(res)}`, "error");
      return;
    }
    showDeleteConfirm.value = false;
    selectedClient.value = null;
    showToast(localize("¡Cliente eliminado con éxito!"), "success");
    await queryClient.invalidateQueries({ queryKey: ["mobile", "client-detail", clientId] });
    try {
      await clientsQuery.refetch();
    } catch (error) {
      /* 列表错误态由 query 监听统一提示 */
    }
    notifyClientsChanged({ source: "mobile-client-delete", clientIds: [clientId] });
  } catch (error) {
    showDeleteConfirm.value = false;
    showToast(localize("No se pudo eliminar el cliente"), "error");
  } finally {
    deleteBusy.value = false;
  }
};

const handleOfflineQueueChanged = () => {
  if (selectedClient.value) loadLocalPendingPayments(selectedClient.value.id);
};

const formatDateOnly = (value) => formatMobileDateOnly(value, currentLang.value);

const openOrderDetail = (order) => {
  if (!order?.orderId) return;
  selectedOrder.value = order;
};

const openStatementSheet = () => {
  if (!canViewClientLedger.value) return;
  showStatementSheet.value = true;
};

const closeOrderDetail = () => {
  selectedOrder.value = null;
};

const loadMoreTrigger = ref(null);
let observer = null;

const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();

onMounted(() => {
  loadClientCreditControl();
  window.addEventListener(MOBILE_QUEUE_CHANGED_EVENT, handleOfflineQueueChanged);
  observer = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && hasMore.value && !isLoading.value && !isLoadingMore.value && !isRefreshing.value) {
      fetchClients(false);
    }
  }, { rootMargin: "200px" });
});

let hasActivated = false;
let activateRefreshTimer = null;
const ACTIVATE_REFRESH_DELAY_MS = 200;
const scheduleActivatedRefresh = () => {
  if (activateRefreshTimer) clearTimeout(activateRefreshTimer);
  activateRefreshTimer = setTimeout(() => {
    activateRefreshTimer = null;
    if (clientsQuery.isStale.value) refresh();
  }, ACTIVATE_REFRESH_DELAY_MS);
};
onActivated(() => {
  isViewActive.value = true;
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (clientsQuery.isStale.value) {
    // 切回客户 Tab 时先让首帧挂载完成，再静默刷新客户列表。
    scheduleActivatedRefresh();
  }
});

onUnmounted(() => {
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
  if (observer) observer.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
  window.removeEventListener(MOBILE_QUEUE_CHANGED_EVENT, handleOfflineQueueChanged);
});

onDeactivated(() => {
  isViewActive.value = false;
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
  selectedOrder.value = null;
  showHistoryModal.value = false;
  showPaymentSheet.value = false;
  showStatementSheet.value = false;
  editSheetOpen.value = false;
  editClientId.value = null;
  showDeleteConfirm.value = false;
  selectedClient.value = null;
});

watch(loadMoreTrigger, (element) => {
  if (!observer) return;
  observer.disconnect();
  if (element) observer.observe(element);
});

watch(selectedClient, (client) => {
  if (client) return;
  selectedOrder.value = null;
  showHistoryModal.value = false;
  showPaymentSheet.value = false;
  showStatementSheet.value = false;
  editSheetOpen.value = false;
  editClientId.value = null;
  showDeleteConfirm.value = false;
  localPendingPayments.value = [];
});
</script>
