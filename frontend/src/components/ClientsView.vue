<!-- src/components/ClientsView.vue -->
<!-- 客户中心：档案 / 催收 / 账龄三个页签，详情与操作全部走居中弹窗。 -->
<template>
  <div class="w-full min-w-0 space-y-6">
    <!-- 一级页签 + 全局操作 -->
    <div class="flex flex-wrap items-center justify-between gap-3 pb-2">
      <AppSegmented
        :model-value="activeSection"
        :items="sectionItems"
        size="md"
        :aria-label="$tv('Secciones de clientes')"
        @update:model-value="switchSection"
      />
      <div class="flex flex-wrap items-center gap-2">
        <AppButton
          v-if="activeSection === 'clients' && selectedIds.length > 0"
          variant="danger-soft"
          size="md"
          write-action
          :icon="Trash2"
          @click="batchDeleteModalVisible = true"
        >
          {{ tExt.batchDelete }} ({{ selectedIds.length }})
        </AppButton>
        <AppButton
          v-if="hasPermission('clients:pii')"
          variant="secondary"
          size="md"
          :icon="FileSpreadsheet"
          @click="exportDialogVisible = true"
        >{{ tExt.exportClients }}</AppButton>
        <AppButton
          v-if="hasPermission('clients:manage')"
          variant="secondary"
          size="md"
          :icon="Upload"
          write-action
          @click="bulkImportVisible = true"
        >{{ tExt.importClients }}</AppButton>
        <AppButton
          v-if="hasPermission('clients:manage')"
          variant="primary"
          size="md"
          write-action
          :icon="Plus"
          @click="openCreateForm"
        >{{ t.clients.addBtn }}</AppButton>
      </div>
    </div>

    <!-- 工具条：搜索 + 类型 -->
    <div
      v-if="activeSection !== 'cartera'"
      class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4"
    >
      <div class="flex w-full flex-wrap items-center gap-3 md:w-auto">
        <div class="w-full md:w-72">
          <BaseSearchInput
            data-testid="search-clients"
            :model-value="clientSearchQuery"
            :placeholder="tExt.searchPlaceholder"
            @update:model-value="$emit('update:clientSearchQuery', $event)"
          />
        </div>
        <AppSegmented
          v-model="clientTypeFilter"
          :items="[
            { value: 'ALL', label: $tv('Todos') },
            { value: 'Regular', label: tExt.regular },
            { value: 'Mayorista', label: tExt.mayorista },
          ]"
        />
      </div>
      <p v-if="activeSection === 'cobros'" class="text-xs font-medium text-muted">
        {{ $tv('Solo clientes con saldo pendiente') }}
      </p>
    </div>

    <!-- ==================== Clientes / Cobros 共用表格 ==================== -->
    <div
      v-if="activeSection !== 'cartera'"
      class="flex flex-col overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs"
    >
      <BaseTable
        class="flex-1 rounded-none border-0 shadow-none"
        :columns="activeSection === 'cobros' ? cobroColumns : clientColumns"
        :data="paginatedClients"
        :selectable="activeSection === 'clients'"
        sticky-first-column
        :selectedIds="selectedIds"
        @update:selectedIds="selectedIds = $event"
        row-key="id"
        :empty-text="activeSection === 'cobros' ? $tv('No hay saldos pendientes') : t.clients.empty"
        :sort-key="sortKey"
        :sort-order="sortOrder"
        :is-row-active="(c) => detailVisible && currentClient?.id === c.id"
        @row-click="openDetail"
        min-width="min-w-full table-fixed"
        @sort="({ key, order }) => { sortKey = key; sortOrder = order; }"
      >
        <template #cell-client_code="{ row: c }">{{ c.client_code || '-' }}</template>

        <template #cell-name="{ row: c }">
          <div class="flex min-w-0 items-center gap-2">
            <div class="truncate font-bold text-primary" :title="c.store_name || c.name">
              {{ c.store_name || c.name }}
            </div>
            <span
              class="inline-flex shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold"
              :class="c.client_type === 'Mayorista' ? 'bg-wholesale-soft text-wholesale' : 'bg-surface-muted text-secondary'"
            >{{ getClientTypeLabel(c.client_type) }}</span>
          </div>
          <div v-if="c.store_name" class="mt-0.5 truncate text-xs text-muted" :title="c.name">
            {{ c.name }}
          </div>
        </template>

        <template #cell-phone="{ row: c }">{{ c.phone || '-' }}</template>
        <template #cell-address="{ row: c }">{{ c.address || '-' }}</template>
        <template #cell-rif="{ row: c }">{{ c.rif_or_cedula || '-' }}</template>

        <template #cell-debt="{ row: c }">
          <span class="font-mono text-sm font-bold" :class="(c.debt || 0) > 0 ? 'text-danger' : 'text-muted'">
            {{ formatMoney(c.debt) }}
          </span>
        </template>

        <template #cell-action="{ row: c }">
          <div class="flex items-center justify-center gap-2" @click.stop>
            <AppButton
              v-if="hasPermission('fiado:pay')"
              variant="ghost"
              size="xs"
              icon-only
              class="text-success hover:bg-success/10"
              :icon="Banknote"
              tooltip="Cobrar"
              @click="openRepay(c)"
            />
            <AppButton
              v-if="canViewClientLedger"
              variant="ghost"
              size="xs"
              icon-only
              :icon="FileText"
              tooltip="Estado de cuenta"
              @click="openStatementFor(c)"
            />
            <AppButton
              v-if="hasPermission('clients:manage')"
              variant="ghost"
              size="xs"
              icon-only
              class="text-danger/80 hover:bg-danger/10 hover:text-danger"
              :icon="Trash2"
              tooltip="Eliminar"
              @click="$emit('delete-client', c)"
            />
          </div>
        </template>
      </BaseTable>

      <div v-if="totalPages > 1">
        <BasePagination
          :current-page="currentPage"
          :total-pages="totalPages"
          :total-items="sectionClients.length"
          :info-text="
            localizeTemplate('Mostrando {start} a {end} de {total}', {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, sectionClients.length),
              total: sectionClients.length,
            }) + ' ' + $tv('Clientes')
          "
          @change-page="currentPage = $event"
        />
      </div>
    </div>

    <!-- ==================== Cartera ==================== -->
    <template v-else>
      <div class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs md:p-5">
        <div class="mb-4 flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h3 class="erp-card-title">{{ tExt.portfolioTitle }}</h3>
            <p class="mt-0.5 text-[11px] text-muted">{{ tExt.portfolioHint }}</p>
          </div>
          <BaseDateRange
            v-model:start-date="agingAsOf"
            mode="single"
            size="sm"
            :clearable="false"
            test-id="client-aging-as-of"
            @change="loadPortfolioAging"
          />
        </div>
        <div class="grid grid-cols-2 gap-3 md:grid-cols-5">
          <div class="rounded-lg border border-line bg-surface-raised/60 p-3">
            <div class="text-[10px] font-medium text-primary">{{ tExt.portfolioTotal }}</div>
            <div class="mt-1 font-mono text-lg font-bold text-primary">{{ formatMoney(portfolioAging.total_debt) }}</div>
          </div>
          <div class="rounded-lg border border-success/20 bg-success/10 p-3">
            <div class="text-[10px] font-medium text-success">{{ tExt.portfolioCurrent }}</div>
            <div class="mt-1 font-mono text-lg font-bold text-success">{{ formatMoney(portfolioAging.current) }}</div>
          </div>
          <div class="rounded-lg border border-warning/20 bg-warning/10 p-3">
            <div class="text-[10px] font-medium text-warning">{{ tExt.portfolio1to30 }}</div>
            <div class="mt-1 font-mono text-lg font-bold text-warning">{{ formatMoney(portfolioAging.overdue_1_30) }}</div>
          </div>
          <div class="rounded-lg border border-danger/20 bg-danger/10 p-3">
            <div class="text-[10px] font-medium text-danger">{{ tExt.portfolio31to60 }}</div>
            <div class="mt-1 font-mono text-lg font-bold text-danger">{{ formatMoney(portfolioAging.overdue_31_60) }}</div>
          </div>
          <div class="rounded-lg border border-danger/30 bg-danger/15 p-3">
            <div class="text-[10px] font-medium text-danger">{{ tExt.portfolio60plus }}</div>
            <div class="mt-1 font-mono text-lg font-bold text-danger">{{ formatMoney(portfolioAging.overdue_60_plus) }}</div>
          </div>
        </div>
      </div>

      <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
        <BaseTable
          :columns="carteraColumns"
          :data="overdueClients"
          row-key="id"
          :empty-text="$tv('No hay saldos pendientes')"
          min-width="min-w-full table-fixed"
          @row-click="openDetail"
        >
          <template #cell-name="{ row: c }">
            <div class="truncate font-bold text-primary">{{ c.store_name || c.name }}</div>
            <div class="mt-0.5 truncate text-xs text-muted">{{ c.name }}</div>
          </template>
          <template #cell-phone="{ row: c }">{{ c.phone || '-' }}</template>
          <template #cell-debt="{ row: c }">
            <span class="font-mono text-sm font-bold text-danger">{{ formatMoney(c.debt) }}</span>
          </template>
          <template #cell-action="{ row: c }">
            <div class="flex items-center justify-center gap-2" @click.stop>
              <AppButton
                v-if="hasPermission('fiado:pay')"
                variant="ghost"
                size="xs"
                icon-only
                class="text-success hover:bg-success/10"
                :icon="Banknote"
                tooltip="Cobrar"
                @click="openRepay(c)"
              />
              <AppButton
                variant="ghost"
                size="xs"
                icon-only
                :icon="User"
                tooltip="Ver"
                @click="openDetail(c)"
              />
            </div>
          </template>
        </BaseTable>
      </div>
    </template>

    <!-- ==================== 弹窗 ==================== -->
    <ClientDetailModal
      :visible="detailVisible"
      :client="currentClient"
      :aging="currentAging"
      :aging-as-of="agingAsOf"
      :bcv-rate="bcvRate"
      :can-manage="hasPermission('clients:manage')"
      :can-pay="hasPermission('fiado:pay')"
      :can-view-ledger="canViewClientLedger"
      @close="detailVisible = false"
      @edit="openEditForm"
      @delete="onDeleteFromDetail"
      @repay="openRepay"
      @statement="openStatementFor"
      @whatsapp="sendWhatsApp"
      @update:aging-as-of="agingAsOf = $event"
      @refresh-aging="currentClient?.id && fetchAging(currentClient.id)"
    />

    <ClientFormModal
      :visible="formVisible"
      :mode="formMode"
      :initial="formInitial"
      :saving="isSavingEdit"
      @request-close="requestCloseForm"
      @close="formVisible = false"
      @save="saveClient"
    />

    <ClientRepayModal
      :visible="repayVisible"
      :client="currentClient"
      :bcv-rate="bcvRate"
      :bcv-rate-meta="bcvRateMeta"
      :submitting="isRepaying"
      @close="repayVisible = false"
      @submit="submitRepayment"
    />

    <ClientStatementModal
      v-model:visible="statementModalVisible"
      :client="currentClient"
      :statement-data="clientStatementData"
      :loading="statementLoading"
      :t-ext="tExt"
      @download-pdf="downloadStatementPdf"
      @print="printStatement"
    />

    <!-- 批量删除 -->
    <ConfirmDialog
      write-action
      :visible="batchDeleteModalVisible"
      :title="tExt.batchDeleteTitle"
      :message="tExt.batchDeleteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="batchDeleteModalVisible = false"
      @confirm="confirmBatchDelete"
    />

    <!-- 未保存确认 -->
    <ConfirmDialog
      :visible="unsavedModalVisible"
      :title="$tv('Cambios sin guardar')"
      :message="$tv('¿Está seguro de que desea salir? Los cambios que ha realizado se perderán.')"
      icon="⚠"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Salir sin guardar')"
      :is-danger="true"
      @cancel="unsavedModalVisible = false"
      @confirm="confirmDiscardForm"
    />

    <BulkImportDrawer
      :visible="bulkImportVisible"
      kind="clients"
      @close="bulkImportVisible = false"
      @imported="$emit('refresh-data'); loadPortfolioAging()"
    />

    <ExportDialog
      :visible="exportDialogVisible"
      :default-lang="exportLang"
      default-format="xlsx"
      @cancel="exportDialogVisible = false"
      @confirm="confirmExport"
    />
  </div>
</template>

<script setup>
import { computed, getCurrentInstance, onMounted, ref, toRefs, watch } from "vue";
import {
  Banknote,
  FileSpreadsheet,
  FileText,
  Plus,
  Trash2,
  Upload,
  User,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import BulkImportDrawer from "./BulkImportDrawer.vue";
import ClientDetailModal from "./clients/ClientDetailModal.vue";
import ClientFormModal from "./clients/ClientFormModal.vue";
import ClientRepayModal from "./clients/ClientRepayModal.vue";
import ClientStatementModal from "./ClientStatementModal.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import { useI18n, localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import { apiFetch, readApiError } from "../utils/api";
import { filterByFuzzySearch } from "../utils/searchUtils";
import { formatMoney } from "../utils/money";
import { useInventory } from "../composables/useInventory";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";

const props = defineProps({
  clientsList: Array,
  clientSearchQuery: String,
});
const { clientSearchQuery } = toRefs(props);

const emit = defineEmits([
  "update:clientSearchQuery",
  "open-add-client",
  "export-clients",
  "delete-client",
  "refresh-data",
]);

const { t } = useI18n();
const { proxy } = getCurrentInstance();
const { showToast } = useNotifications();
const { bcvRate, bcvRateMeta } = useInventory();
const { hasPermission } = usePermissions();

const canViewClientLedger = computed(
  () =>
    hasPermission("sales:history_all") ||
    hasPermission("financial:view") ||
    hasPermission("clients:manage"),
);
const canViewClientPii = computed(() => hasPermission("clients:pii"));

const selectedIds = ref([]);

const tExt = computed(() =>
  localize({
    exportClients: "Exportar Clientes",
    importClients: "Importar Clientes",
    batchDelete: "Eliminar Lote",
    batchDeleteTitle: "Confirmar Eliminación de Clientes",
    batchDeleteMsg: localizeTemplate("¿Eliminar {n} clientes seleccionados? No se puede deshacer.", {
      n: selectedIds.value.length,
    }),
    regular: "Normal",
    mayorista: "Mayorista",
    searchPlaceholder: "Buscar cliente / teléfono...",
    portfolioTitle: "Antigüedad de Cartera",
    portfolioHint: "Saldos pendientes a la fecha de corte",
    portfolioTotal: "Total Pendiente",
    portfolioCurrent: "Por Vencer",
    portfolio1to30: "1-30 Días",
    portfolio31to60: "31-60 Días",
    portfolio60plus: "60+ Días",
    nameRequired: "El nombre no puede estar vacío",
    updateSuccess: "Cliente actualizado",
    updateFailed: "Error al modificar",
    createSuccess: "Cliente creado con éxito",
    historyFetchFailed: "Error al obtener historial",
  }),
);

/* ==================== 页签 ==================== */
const sectionItems = [
  { value: "clients", label: "Clientes" },
  { value: "cobros", label: "Cobros" },
  { value: "cartera", label: "Cartera" },
];
const activeSection = ref("clients");
const switchSection = (value) => {
  activeSection.value = value;
  currentPage.value = 1;
  if (value === "cartera") loadPortfolioAging();
};

/* ==================== 列表状态 ==================== */
const bulkImportVisible = ref(false);
const batchDeleteModalVisible = ref(false);
const exportDialogVisible = ref(false);
const exportLang = computed(() => getLanguage());
const confirmExport = ({ lang, format }) => {
  exportDialogVisible.value = false;
  emit("export-clients", { lang, format });
};

const sortKey = ref("");
const sortOrder = ref(null);
const currentPage = ref(1);
const pageSize = 20;

const clientTypeFilter = ref("ALL");
const remoteClients = ref([]);
let remoteSearchTimer = null;
let remoteSearchSeq = 0;

const byClientType = (list) => {
  if (clientTypeFilter.value === "ALL") return list;
  if (clientTypeFilter.value === "Mayorista") return list.filter((c) => c.client_type === "Mayorista");
  return list.filter((c) => c.client_type !== "Mayorista");
};

const filteredClients = computed(() => {
  const query = props.clientSearchQuery?.trim();
  if (!query) return byClientType(props.clientsList || []);
  if (!canViewClientPii.value) return byClientType(remoteClients.value);
  return byClientType(
    filterByFuzzySearch(props.clientsList || [], query, [
      "name",
      "store_name",
      "rif_or_cedula",
      "phone",
      "client_code",
      "address",
    ]),
  );
});

/** 当前页签的数据源：Cobros 只留欠款客户，按欠款倒序。 */
const sectionClients = computed(() => {
  const base = filteredClients.value;
  if (activeSection.value === "cobros") {
    return [...base]
      .filter((c) => Number(c.debt || 0) > 0.009)
      .sort((a, b) => Number(b.debt) - Number(a.debt));
  }
  return base;
});

/** 账龄页签：所有有欠款的客户，按欠款倒序。 */
const overdueClients = computed(() =>
  [...(props.clientsList || [])]
    .filter((c) => Number(c.debt || 0) > 0.009)
    .sort((a, b) => Number(b.debt) - Number(a.debt)),
);

const sortedClients = computed(() => {
  const arr = [...sectionClients.value];
  if (!sortKey.value || !sortOrder.value) return arr;
  return arr.sort((a, b) => {
    let valA = a[sortKey.value];
    let valB = b[sortKey.value];
    if (valA == null) valA = "";
    if (valB == null) valB = "";
    if (typeof valA === "number" && typeof valB === "number") {
      return sortOrder.value === "asc" ? valA - valB : valB - valA;
    }
    const strA = String(valA).toLowerCase();
    const strB = String(valB).toLowerCase();
    return sortOrder.value === "asc"
      ? strA.localeCompare(strB, "es")
      : strB.localeCompare(strA, "es");
  });
});

const totalPages = computed(() => Math.ceil(sortedClients.value.length / pageSize) || 1);
const paginatedClients = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return sortedClients.value.slice(start, start + pageSize);
});

const clientColumns = [
  { key: "client_code", label: proxy.$tv("Código"), headerClass: "px-3 w-[10%]", cellClass: "px-3 font-mono text-xs text-secondary truncate", sortable: true },
  { key: "name", label: proxy.$tv("Cliente"), headerClass: "px-3 w-[20%]", cellClass: "px-3", sortable: true },
  { key: "address", label: proxy.$tv("Dirección"), headerClass: "px-3 w-[28%]", cellClass: "px-3 text-xs text-secondary truncate", sortable: true },
  { key: "rif", label: "RIF", headerClass: "px-3 w-[13%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "phone", label: proxy.$tv("Teléfono"), headerClass: "px-3 w-[13%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "debt", label: proxy.$tv("Deuda"), headerClass: "px-3 w-[8%] text-right", cellClass: "px-3 text-right whitespace-nowrap", sortable: true },
  { key: "action", label: proxy.$tv("Acción"), headerClass: "px-3 w-[8%] text-center", cellClass: "px-3 text-center whitespace-nowrap" },
];

const cobroColumns = [
  { key: "name", label: proxy.$tv("Cliente"), headerClass: "px-3 w-[38%]", cellClass: "px-3", sortable: true },
  { key: "phone", label: proxy.$tv("Teléfono"), headerClass: "px-3 w-[20%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "debt", label: proxy.$tv("Deuda"), headerClass: "px-3 w-[22%] text-right", cellClass: "px-3 text-right whitespace-nowrap", sortable: true },
  { key: "action", label: proxy.$tv("Acción"), headerClass: "px-3 w-[20%] text-center", cellClass: "px-3 text-center whitespace-nowrap" },
];

const carteraColumns = [
  { key: "name", label: proxy.$tv("Cliente"), headerClass: "px-3 w-[45%]", cellClass: "px-3" },
  { key: "phone", label: proxy.$tv("Teléfono"), headerClass: "px-3 w-[25%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "debt", label: proxy.$tv("Deuda"), headerClass: "px-3 w-[18%] text-right", cellClass: "px-3 text-right whitespace-nowrap" },
  { key: "action", label: proxy.$tv("Acción"), headerClass: "px-3 w-[12%] text-center", cellClass: "px-3 text-center whitespace-nowrap" },
];

const getClientTypeLabel = (type) =>
  type === "Mayorista" ? tExt.value.mayorista : tExt.value.regular;

watch(clientTypeFilter, () => {
  currentPage.value = 1;
});

watch(
  () => props.clientSearchQuery,
  (query) => {
    currentPage.value = 1;
    if (remoteSearchTimer) clearTimeout(remoteSearchTimer);
    if (!query?.trim() || canViewClientPii.value) {
      remoteClients.value = [];
      return;
    }
    const seq = ++remoteSearchSeq;
    remoteSearchTimer = setTimeout(async () => {
      try {
        const res = await apiFetch(`/api/clients/lookup?q=${encodeURIComponent(query.trim())}&limit=100`);
        if (!res.ok) {
          if (seq === remoteSearchSeq) remoteClients.value = [];
          return;
        }
        const data = await res.json();
        if (seq === remoteSearchSeq) remoteClients.value = data.items || [];
      } catch (e) {
        console.error("搜索客户失败", e);
        if (seq === remoteSearchSeq) remoteClients.value = [];
      }
    }, 300);
  },
  { immediate: true },
);

/* ==================== 账龄 ==================== */
const agingAsOf = ref(new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }));
const portfolioAging = ref({
  total_debt: 0,
  current: 0,
  overdue_1_30: 0,
  overdue_31_60: 0,
  overdue_60_plus: 0,
});
const currentAging = ref(null);

const loadPortfolioAging = async () => {
  try {
    const params = new URLSearchParams({ side: "ar", as_of: agingAsOf.value });
    const res = await apiFetch(`/api/finance/aging-summary?${params.toString()}`);
    if (!res?.ok) return;
    const data = await res.json();
    portfolioAging.value = {
      total_debt: data.total_debt || 0,
      current: data.current || 0,
      overdue_1_30: data.overdue_1_30 || 0,
      overdue_31_60: data.overdue_31_60 || 0,
      overdue_60_plus: data.overdue_60_plus || 0,
    };
  } catch (e) {
    console.error("获取应收账龄失败", e);
  }
};

const fetchAging = async (clientId) => {
  try {
    const params = new URLSearchParams({ as_of: agingAsOf.value });
    const res = await apiFetch(`/api/clients/${clientId}/aging?${params.toString()}`);
    if (res?.ok) currentAging.value = await res.json();
  } catch (e) {
    console.error("获取账龄失败", e);
  }
};

/* ==================== 详情 ==================== */
const detailVisible = ref(false);
const currentClient = ref(null);

const openDetail = (client) => {
  currentClient.value = { ...client };
  detailVisible.value = true;
  currentAging.value = null;
  if (canViewClientLedger.value && client?.id) fetchAging(client.id);
};

const onDeleteFromDetail = (client) => {
  detailVisible.value = false;
  emit("delete-client", client);
};

/* ==================== 新建 / 编辑 ==================== */
const formVisible = ref(false);
const formMode = ref("create");
const formInitial = ref({});
const isSavingEdit = ref(false);
const unsavedModalVisible = ref(false);

const openCreateForm = () => {
  formMode.value = "create";
  formInitial.value = { id: null };
  formVisible.value = true;
};

const openEditForm = (client) => {
  detailVisible.value = false;
  formMode.value = "edit";
  formInitial.value = { ...client };
  formVisible.value = true;
};

const requestCloseForm = (dirty) => {
  if (dirty) {
    unsavedModalVisible.value = true;
    return;
  }
  formVisible.value = false;
};

const confirmDiscardForm = () => {
  unsavedModalVisible.value = false;
  formVisible.value = false;
};

const saveClient = async (form) => {
  if (!form.name) {
    showToast(tExt.value.nameRequired);
    return;
  }
  isSavingEdit.value = true;
  try {
    const isCreate = formMode.value === "create";
    const url = isCreate ? "/api/clients" : `/api/clients/${currentClient.value?.id}`;
    const res = await apiFetch(url, {
      method: isCreate ? "POST" : "PUT",
      body: JSON.stringify(form),
    });
    if (!res.ok) {
      showToast(`${tExt.value.updateFailed}: ${await readApiError(res)}`);
      return;
    }
    const updated = await res.json();
    formVisible.value = false;
    if (isCreate) {
      showToast(tExt.value.createSuccess);
      currentClient.value = null;
    } else {
      currentClient.value = { ...updated };
      showToast(tExt.value.updateSuccess);
    }
    emit("refresh-data");
  } catch (e) {
    console.error(e);
    showToast(t.value.common.error);
  } finally {
    isSavingEdit.value = false;
  }
};

/* ==================== 收款 ==================== */
const repayVisible = ref(false);
const isRepaying = ref(false);

const openRepay = (client) => {
  currentClient.value = { ...client };
  detailVisible.value = false;
  repayVisible.value = true;
};

const submitRepayment = async (payload) => {
  isRepaying.value = true;
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        request_id:
          globalThis.crypto?.randomUUID?.() ||
          `repay-${Date.now()}-${Math.random().toString(16).slice(2)}`,
      }),
    });
    if (!res.ok) {
      showToast(`${localize("Cobro fallido")}: ${await readApiError(res)}`);
      return;
    }
    const data = await res.json();
    showToast(
      `${localize("¡Cobro exitoso!")} Equivalente ${formatMoney(data.amount_usd_equivalent)}, saldo pendiente ${formatMoney(data.remaining_debt)}`,
      "success",
    );
    if (currentClient.value) currentClient.value.debt = data.remaining_debt;
    repayVisible.value = false;
    emit("refresh-data");
  } catch (e) {
    console.error(e);
    showToast(localize("Error de conexión"));
  } finally {
    isRepaying.value = false;
  }
};

/* ==================== 对账单 / WhatsApp ==================== */
const statementModalVisible = ref(false);
const clientStatementData = ref(null);
const statementLoading = ref(false);

const openStatementFor = (client) => {
  if (!client?.id) return;
  currentClient.value = { ...client };
  statementModalVisible.value = true;
  clientStatementData.value = null;
  statementLoading.value = true;
  (async () => {
    try {
      const res = await apiFetch(`/api/clients/${client.id}/statement-data`);
      if (!res.ok) throw new Error(await readApiError(res));
      clientStatementData.value = await res.json();
    } catch (e) {
      console.error(e);
      showToast(tExt.value.historyFetchFailed);
    } finally {
      statementLoading.value = false;
    }
  })();
};

const downloadStatementPdf = async () => {
  if (!currentClient.value?.id) return;
  try {
    const res = await apiFetch(`/api/clients/${currentClient.value.id}/statement`);
    if (!res.ok) throw new Error("Error al descargar PDF");
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `client_statement_${currentClient.value.id}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    console.error(e);
  }
};

const printStatement = () => window.print();

const sendWhatsApp = (client) => {
  if (!client) return;
  let phone = (client.phone || "").replace(/[^0-9]/g, "");
  if (!phone) {
    showToast(t.clients_extra.noPhone);
    return;
  }
  if (phone.startsWith("0")) phone = "58" + phone.substring(1);
  else if (!phone.startsWith("58")) phone = "58" + phone;

  const storeName = client.store_name || client.name;
  const debtStr = formatMoney(client.debt, { withSymbol: false });
  const message =
    `*Estimado(a) ${client.name},*%0A%0A` +
    `Le saluda *TOS-ERP*.%0A` +
    `Le escribimos para recordarle su estado de cuenta actual.%0A%0A` +
    `*Cliente:* ${storeName}%0A` +
    `*Saldo Pendiente:* $ ${debtStr}%0A%0A` +
    `Si ya realizó el pago, por favor ignore este mensaje.%0A%0A` +
    `¡Muchas gracias por su preferencia!`;
  window.open(`https://wa.me/${phone}?text=${message}`, "_blank");
};

/* ==================== 批量删除 ==================== */
const confirmBatchDelete = async () => {
  try {
    for (const id of selectedIds.value) {
      await apiFetch(`/api/clients/${id}`, { method: "DELETE" });
    }
    batchDeleteModalVisible.value = false;
    selectedIds.value = [];
    showToast("" + t.value.common.success);
    emit("refresh-data");
  } catch (e) {
    batchDeleteModalVisible.value = false;
    showToast("" + t.value.common.error);
  }
};

onMounted(() => {
  loadPortfolioAging();
});
</script>
