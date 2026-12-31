<template>
  <!-- 客户回款：先选客户 -->
  <MobileDetailSheet
    :open="open"
    :title="$tv('Registrar cobro')"
    body-class="space-y-3 p-4"
    @close="closePicker"
  >
    <MobileSearchInput
      v-model="clientQuery"
      :placeholder="$tv('Buscar cliente con deuda...')"
      :clear-label="$tv('Limpiar')"
      @input="onClientSearchInput"
      @clear="clearClientSearch"
    />

    <div v-if="clientsLoading && clients.length === 0" class="space-y-2">
      <div v-for="i in 4" :key="i" class="h-16 animate-pulse rounded-xl border border-line bg-surface"></div>
    </div>

    <div v-else-if="clientsError && clients.length === 0" class="rounded-xl border border-line bg-surface px-4 py-8 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadClients()">{{ $tv("Reintentar") }}</MobileButton>
    </div>

    <MobileEmpty v-else-if="clients.length === 0" :text="$tv('No hay clientes con deuda.')" />

    <div
      v-else
      class="space-y-2 transition-opacity duration-150"
      :class="clientsRefreshing ? 'opacity-60' : 'opacity-100'"
    >
      <button
        v-for="client in clients"
        :key="client.id"
        type="button"
        class="flex w-full items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3 text-left transition-transform active:scale-[0.98]"
        @click="chooseClient(client)"
      >
        <span class="min-w-0 flex-1">
          <span class="block truncate text-sm font-bold text-primary">{{ clientDisplayName(client) }}</span>
          <span class="mt-0.5 block truncate text-[10px] text-muted">
            {{ client.client_code || "S/N" }}<template v-if="client.rif_or_cedula"> · {{ client.rif_or_cedula }}</template>
          </span>
        </span>
        <span class="shrink-0 text-right">
          <span class="block text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ $tv("Deuda") }}</span>
          <span class="mt-0.5 block font-mono text-sm font-black tabular-nums text-danger">{{ formatMoney(client.debt) }}</span>
        </span>
        <ChevronRight :size="16" class="shrink-0 text-muted" />
      </button>
      <MobileButton
        v-if="hasMoreClients"
        variant="secondary"
        block
        :disabled="clientsLoadingMore"
        data-testid="quick-actions-clients-load-more"
        @click="loadMoreClients"
      >
        <Loader2 v-if="clientsLoadingMore" :size="16" class="animate-spin" />
        {{ $tv("Cargar más") }}
      </MobileButton>
    </div>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from "vue";
import { keepPreviousData, useInfiniteQuery } from "@tanstack/vue-query";
import { ChevronRight, Loader2 } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { formatMoney } from "../utils/money";
import { clientDisplayName } from "../utils/clientDisplay";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import MobileButton from "./ui/MobileButton.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
});

const emit = defineEmits(["close", "select"]);

const { showToast } = useNotifications();

const clientQuery = ref("");
const debouncedClientQuery = ref("");
let clientSearchTimer = null;

function cancelTimer() {
  if (clientSearchTimer) {
    clearTimeout(clientSearchTimer);
    clientSearchTimer = null;
  }
}

const CLIENTS_PAGE_SIZE = 20;
const clientsQuery = useInfiniteQuery({
  queryKey: computed(() => [
    "mobile",
    "quick-action-debt-clients",
    debouncedClientQuery.value.trim(),
  ]),
  enabled: computed(() => props.open),
  placeholderData: keepPreviousData,
  initialPageParam: 1,
  queryFn: async ({ pageParam }) => {
    const page = Number(pageParam) || 1;
    const q = encodeURIComponent(debouncedClientQuery.value.trim());
    const res = await fetchMobileCached(
      `/api/clients/paginated?page=${page}&page_size=${CLIENTS_PAGE_SIZE}&q=${q}&status=DEBT`,
    );
    if (!res.ok) throw new Error("clients_load_failed");
    const data = res.data || {};
    const rawItems = Array.isArray(data.items) ? data.items : [];
    return {
      page,
      loadedCount: rawItems.length,
      total: Number(data.total || 0),
      items: rawItems.filter((client) => Number(client.debt) > 0),
    };
  },
  getNextPageParam: (lastPage, pages) => {
    const loaded = pages.reduce((sum, page) => sum + (Number(page.loadedCount) || 0), 0);
    if (!lastPage.total || loaded >= lastPage.total) return undefined;
    return (Number(lastPage.page) || pages.length) + 1;
  },
});

const clients = computed(() =>
  (clientsQuery.data.value?.pages || []).flatMap((page) => page.items || []),
);
const hasLoadedClients = computed(() => clientsQuery.data.value !== undefined);
const clientsLoading = computed(() => clientsQuery.isPending.value && !hasLoadedClients.value);
const clientsRefreshing = computed(
  () => clientsQuery.isFetching.value && hasLoadedClients.value && !clientsQuery.isFetchingNextPage.value,
);
const clientsLoadingMore = computed(() => clientsQuery.isFetchingNextPage.value);
const hasMoreClients = computed(() => Boolean(clientsQuery.hasNextPage.value));
const clientsError = computed(() => clientsQuery.isError.value && !hasLoadedClients.value);

watch(
  () => clientsQuery.isError.value,
  (isError) => {
    if (isError && hasLoadedClients.value) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  },
);

function reset() {
  cancelTimer();
  clientQuery.value = "";
  debouncedClientQuery.value = "";
}

function closePicker() {
  cancelTimer();
  emit("close");
}

function onClientSearchInput() {
  cancelTimer();
  clientSearchTimer = setTimeout(() => {
    clientSearchTimer = null;
    debouncedClientQuery.value = clientQuery.value;
  }, 350);
}

function clearClientSearch() {
  cancelTimer();
  debouncedClientQuery.value = "";
}

function loadClients() {
  return clientsQuery.refetch();
}

function ensureLoaded() {
  if (clients.value.length === 0 && !clientsLoading.value && !clientsError.value) {
    loadClients();
  }
}

async function loadMoreClients() {
  if (!hasMoreClients.value || clientsLoadingMore.value) return;
  try {
    await clientsQuery.fetchNextPage();
  } catch {
    /* 错误状态由 watch(clientsQuery.isError) 统一提示 */
  }
}

function chooseClient(client) {
  if (!client?.id) return;
  emit("select", client);
}

onUnmounted(() => {
  cancelTimer();
});

defineExpose({ reset, cancelTimer, ensureLoaded });
</script>
