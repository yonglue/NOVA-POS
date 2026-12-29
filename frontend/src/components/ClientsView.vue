<!-- src/components/ClientsView.vue -->
<!-- 客户中心：档案 / 催收 / 账龄三个页签，详情与操作全部走居中弹窗。 -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 一级页签 + 全局操作 -->
    <div
      class="flex flex-wrap items-center justify-between gap-3"
      :class="activeSection === 'movements' ? '' : 'pb-2'"
    >
      <AppSegmented
        :model-value="activeSection"
        :items="sectionItems"
        size="md"
        :aria-label="$tv('Secciones de clientes')"
        @update:model-value="switchSection"
      />
      <div v-if="activeSection !== 'movements'" class="flex flex-wrap items-center gap-2">
        <BaseDateRange
          v-model:start-date="agingAsOf"
          mode="single"
          size="sm"
          :clearable="false"
          test-id="client-aging-as-of"
          @change="loadPortfolioAging"
        />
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
        <div v-if="hasPermission('clients:manage')" class="w-px h-6 bg-line mx-0.5 shrink-0"></div>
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

    <!-- 工具条：搜索 + 类型（与 Inventario / Reportes 同位置：搜索固定在左上） -->
    <div
      v-if="activeSection !== 'movements'"
      class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4"
    >
      <div class="flex w-full flex-wrap items-center gap-2 md:w-auto">
        <div class="w-[204px] shrink-0">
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
            { value: 'Normal', label: tExt.regular },
            { value: 'Mayor 1', label: tExt.mayor1 },
            { value: 'Mayor 2', label: tExt.mayor2 },
            { value: 'Mayor 3', label: tExt.mayor3 },
          ]"
        />
      </div>
      <div v-if="activeSection === 'cobros'" class="flex flex-wrap items-center justify-end gap-2">
        <AppSegmented
          v-model="overdueFilter"
          :items="[
            { value: 'ALL', label: $tv('Todos') },
            { value: 'D30', label: $tv('Más de 30 días') },
            { value: 'D60', label: $tv('Más de 60 días') },
          ]"
          size="sm"
        />
      </div>
    </div>

    <!-- 账龄：横向五张卡片，一眼看清欠款落在哪一档 -->
    <div v-if="activeSection !== 'movements'" class="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
      <div
        v-for="m in portfolioMetrics"
        :key="m.key"
        class="min-w-0 rounded-xl border px-4 py-3 shadow-xs"
        :class="m.cardClass"
      >
        <div class="truncate text-[10px] font-semibold uppercase tracking-wide" :class="m.labelClass" :title="m.label">
          {{ m.label }}
        </div>
        <div
          class="mt-1 truncate font-mono text-lg font-bold leading-tight tabular-nums 2xl:text-xl"
          :class="m.valueClass"
          :title="formatMoney(m.value)"
        >
          {{ formatMoney(m.value) }}
        </div>
      </div>
    </div>

    <!-- ==================== Clientes / Saldos 共用表格 ==================== -->
    <div
      v-if="activeSection !== 'movements'"
      class="flex flex-col overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs"
    >
      <div
        v-if="activeSection === 'clients' && selectedIds.length"
        class="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-surface-raised/60 px-4 py-2"
        data-testid="clients-selection-bar"
      >
        <span class="text-xs font-semibold text-secondary">
          {{ $tv('Seleccionados') }}: <span class="font-mono font-black text-primary">{{ selectedIds.length }}</span>
        </span>
        <div class="flex items-center gap-2">
          <AppButton variant="ghost" size="sm" :icon="X" @click="selectedIds = []">
            {{ $tv('Deseleccionar') }}
          </AppButton>
          <AppButton
            v-if="hasPermission('clients:manage')"
            variant="danger-soft"
            size="sm"
            write-action
            :icon="Trash2"
            @click="batchDeleteModalVisible = true"
          >
            {{ tExt.batchDelete }} ({{ selectedIds.length }})
          </AppButton>
        </div>
      </div>
      <BaseTable
        embedded
        fixed
        :max-height="activeSection === 'clients' && selectedIds.length ? 'max(280px, calc(100dvh - 490px))' : 'max(280px, calc(100dvh - 445px))'"
        :columns="activeSection === 'cobros' ? cobroColumns : clientColumns"
        :data="paginatedClients"
        :selectable="activeSection === 'clients'"
        sticky-first-column
        :selectedIds="selectedIds"
        @update:selectedIds="selectedIds = $event"
        row-key="id"
        :empty-text="activeSection === 'cobros' ? $tv('No hay saldos pendientes') : t.clients.empty"
        :empty-description="activeSection === 'cobros' ? $tv('Todas las facturas están cobradas') : $tv('Registra el primer cliente para empezar a facturar')"
        :empty-icon="Users"
        :sort-key="sortKey"
        :sort-order="sortOrder"
        :is-row-active="(c) => detailVisible && currentClient?.id === c.id"
        @row-click="openDetail"
        min-width="min-w-[960px]"
        @sort="({ key, order }) => { sortKey = key; sortOrder = order; }"
      >
        <template #empty-action>
          <AppButton
            v-if="activeSection !== 'cobros'"
            size="sm"
            :icon="Plus"
            @click="openCreateForm"
          >{{ $tv("Nuevo cliente") }}</AppButton>
        </template>
        <template #cell-client_code="{ row: c }">{{ c.client_code || '-' }}</template>

        <template #cell-name="{ row: c }">
          <div class="min-w-0">
            <div class="truncate font-bold text-primary" :title="clientDisplayName(c)">
              {{ clientDisplayName(c) }}
            </div>
            <div class="mt-1 flex min-w-0 items-center gap-1.5">
              <span
                class="inline-flex shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold"
                :class="normalizeTier(c.client_type) !== 'Normal' ? 'bg-wholesale-soft text-wholesale' : 'bg-surface-muted text-secondary'"
              >{{ getClientTypeLabel(c.client_type) }}</span>
              <span
                v-if="taxAgentKey(c)"
                class="inline-flex shrink-0 rounded border border-warning/30 bg-warning/10 px-1.5 py-0.5 text-[10px] font-bold text-warning"
              >{{ $tv(taxAgentKey(c)) }}</span>
              <span
                v-if="clientSecondaryName(c)"
                class="min-w-0 truncate text-[11px] text-muted"
                :title="clientSecondaryName(c)"
              >{{ clientSecondaryName(c) }}</span>
            </div>
          </div>
        </template>

        <template #cell-phone="{ row: c }"><span class="block truncate" :title="c.phone || ''">{{ c.phone || '-' }}</span></template>
        <template #cell-address="{ row: c }"><span class="block truncate" :title="c.address || ''">{{ c.address || '-' }}</span></template>
        <template #cell-rif="{ row: c }"><span class="block truncate" :title="c.rif_or_cedula || ''">{{ c.rif_or_cedula || '-' }}</span></template>

        <template #cell-debt="{ row: c }">
          <span class="font-mono tabular-nums text-sm font-bold" :class="(c.debt || 0) > 0 ? 'text-danger' : 'text-muted'">
            {{ formatMoney(c.debt) }}
          </span>
        </template>

        <template #cell-overdue_usd="{ row: c }">
          <span v-if="Number(c.overdue_usd || 0) > 0" class="font-mono text-sm font-bold text-danger">
            {{ formatMoney(c.overdue_usd) }}
          </span>
          <span v-else class="text-xs text-muted">—</span>
        </template>

        <template #cell-overdue_days="{ row: c }">
          <span
            v-if="Number(c.overdue_days || 0) > 0"
            class="inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-bold"
            :class="overdueBadgeClass(c.overdue_days)"
          >{{ c.overdue_days }} d</span>
          <span v-else class="text-xs text-muted">—</span>
        </template>

        <template #cell-action="{ row: c }">
          <div class="flex items-center justify-center gap-2" @click.stop>
            <ActionButton
              v-if="hasPermission('fiado:pay')"
              icon="Banknote"
              color="emerald"
              :tooltip="$tv('Cobrar')"
              @click="openRepay(c)"
            />
            <ActionButton
              v-if="canViewClientLedger"
              icon="FileText"
              color="blue"
              :tooltip="$tv('Estado de cuenta')"
              @click="openStatementFor(c)"
            />
            <ActionButton
              v-if="hasPermission('clients:manage')"
              icon="Trash2"
              color="rose"
              :tooltip="$tv('Eliminar')"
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

    <!-- ==================== 收款流水（原应收流水页，并入本页第三页签） ==================== -->
    <ReceivablesView v-if="activeSection === 'movements'" @open-client="openClientFromMovement" />

    <!-- ==================== 弹窗 ==================== -->
    <ClientWorkspace
      v-if="detailVisible"
      :client="currentClient"
      :aging="currentAging"
      :bcv-rate="bcvRate"
      :can-manage="hasPermission('clients:manage')"
      :can-pay="hasPermission('fiado:pay')"
      :open-orders="openOrders"
      :open-orders-loading="openOrdersLoading"
      :statement="clientStatementData"
      :statement-loading="statementLoading"
      @back="detailVisible = false"
      @edit="openEditForm"
      @delete="onDeleteFromDetail"
      @repay="openRepay"
      @repay-order="openRepayForOrder"
      @statement="openStatementFor"
      @whatsapp="sendWhatsApp"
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
      :target-order="targetOrder"
      :open-orders="openOrders"
      :open-orders-loading="openOrdersLoading"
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

    <BulkImportModal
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
import { computed, getCurrentInstance, onBeforeUnmount, ref, toRefs, watch } from "vue";
import { keepPreviousData, useQuery } from "@tanstack/vue-query";
import { normalizeTier } from "../utils/pricing";
import {
  FileSpreadsheet,
  Plus,
  Trash2,
  Upload,
  Users,
  X,
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import ActionButton from "./ui/ActionButton.vue";
import BulkImportModal from "./BulkImportModal.vue";
import ClientWorkspace from "./clients/ClientWorkspace.vue";
import ClientFormModal from "./clients/ClientFormModal.vue";
import ClientRepayModal from "./clients/ClientRepayModal.vue";
import ClientStatementModal from "./ClientStatementModal.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import { useI18n, localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import { usePagedList } from "../composables/usePagedList";
import ReceivablesView from "./ReceivablesView.vue";
import { apiFetch, readApiError } from "../utils/api";
import { filterByFuzzySearch } from "../utils/searchUtils";
import { printStatement as printStatementDoc } from "../utils/print/statement";
import { formatMoney } from "../utils/money";
import { clientDisplayName, clientSecondaryName } from "../utils/clientDisplay";
import { useInventory } from "../composables/useInventory";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";

const props = defineProps({
  clientsList: Array,
  clientSearchQuery: String,
  initialSection: { type: String, default: "clients" },
});
const { clientSearchQuery } = toRefs(props);

const emit = defineEmits([
  "update:clientSearchQuery",
  "export-clients",
  "delete-client",
  "refresh-data",
]);

const { t } = useI18n();
const { proxy } = getCurrentInstance();
const { showToast } = useNotifications();
const { bcvRate, bcvRateMeta, fetchBcvRate } = useInventory();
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
    mayor1: "Mayor 1",
    mayor2: "Mayor 2",
    mayor3: "Mayor 3",
    searchPlaceholder: "Buscar cliente / teléfono...",
    portfolioTitle: "Antigüedad de Cartera",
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
const canViewMovements = computed(
  () =>
    hasPermission("sales:history_all") ||
    hasPermission("financial:view") ||
    hasPermission("clients:manage"),
);
const sectionItems = computed(() => {
  const items = [
    { value: "clients", label: localize("Clientes") },
    { value: "cobros", label: localize("Saldos") },
  ];
  // 「Cobros」读 /api/clients/movements，需要上面三项之一；只给 clients:view 时隐藏，避免 403 红字。
  if (canViewMovements.value) {
    items.push({ value: "movements", label: localize("Cobros") });
  }
  return items;
});
const activeSection = ref(props.initialSection || "clients");
watch(
  sectionItems,
  (items) => {
    if (!items.some((item) => item.value === activeSection.value)) {
      activeSection.value = items[0]?.value || "clients";
    }
  },
  { immediate: true },
);
watch(
  () => props.initialSection,
  (value) => {
    if (value && value !== activeSection.value) {
      activeSection.value = value;
      currentPage.value = 1;
    }
  },
);
const overdueFilter = ref("ALL");
watch(activeSection, () => {
  selectedIds.value = [];
  overdueFilter.value = "ALL";
});
watch(overdueFilter, () => {
  currentPage.value = 1;
});
const switchSection = (value) => {
  activeSection.value = value;
  currentPage.value = 1;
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

const clientTypeFilter = ref("ALL");
const debouncedRemoteQuery = ref("");
let remoteSearchTimer = null;

const remoteLookupQuery = useQuery({
  queryKey: computed(() => ["desktop", "clients-lookup", debouncedRemoteQuery.value.trim()]),
  enabled: computed(() => Boolean(debouncedRemoteQuery.value.trim()) && !canViewClientPii.value),
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const res = await apiFetch(`/api/clients/lookup?q=${encodeURIComponent(debouncedRemoteQuery.value.trim())}&limit=100`);
    if (!res.ok) return [];
    const data = await res.json();
    return data.items || [];
  },
});

const remoteClients = computed(() =>
  debouncedRemoteQuery.value.trim() && !canViewClientPii.value
    ? remoteLookupQuery.data.value || []
    : [],
);

watch(
  () => remoteLookupQuery.error.value,
  (e) => {
    if (e) console.error("搜索客户失败", e);
  },
);

const byClientType = (list) => {
  if (clientTypeFilter.value === "ALL") return list;
  const tier = normalizeTier(clientTypeFilter.value);
  return list.filter((c) => normalizeTier(c.client_type) === tier);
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
    let rows = base
      .filter((c) => Number(c.debt || 0) > 0.009)
      .map(withAging);
    if (overdueFilter.value === "D30") {
      rows = rows.filter((c) => Number(c.overdue_days || 0) > 30);
    } else if (overdueFilter.value === "D60") {
      rows = rows.filter((c) => Number(c.overdue_days || 0) > 60);
    }
    // 催收队列：先看最老的逾期，再看逾期金额，最后才看总欠款。
    return rows.sort(
      (a, b) =>
        Number(b.overdue_days || 0) - Number(a.overdue_days || 0) ||
        Number(b.overdue_usd || 0) - Number(a.overdue_usd || 0) ||
        Number(b.debt || 0) - Number(a.debt || 0),
    );
  }
  return base;
});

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

const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedClients,
} = usePagedList(sortedClients, { pageSize: 20 });

const clientColumns = computed(() => [
  { key: "name", label: proxy.$tv("Cliente"), headerClass: "px-3 w-[25%]", cellClass: "px-3", sortable: true },
  { key: "client_code", label: proxy.$tv("Código"), headerClass: "px-3 w-[8%]", cellClass: "px-3 font-mono text-xs text-secondary truncate", sortable: true },
  { key: "address", label: proxy.$tv("Dirección"), headerClass: "px-3 w-[19%]", cellClass: "px-3 text-xs text-secondary truncate", sortable: true },
  { key: "rif", label: "RIF", headerClass: "px-3 w-[10%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "phone", label: proxy.$tv("Teléfono"), headerClass: "px-3 w-[9%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "debt", label: proxy.$tv("Deuda"), headerClass: "px-3 w-[11%] text-right", cellClass: "px-3 text-right tabular-nums whitespace-nowrap", sortable: true },
  { key: "action", label: proxy.$tv("Acción"), headerClass: "px-3 w-[12%] text-center", cellClass: "px-2 text-center whitespace-nowrap" },
]);

const cobroColumns = computed(() => [
  { key: "name", label: proxy.$tv("Cliente"), headerClass: "px-3 w-[30%]", cellClass: "px-3", sortable: true },
  { key: "phone", label: proxy.$tv("Teléfono"), headerClass: "px-3 w-[14%]", cellClass: "px-3 font-mono text-xs text-secondary truncate" },
  { key: "debt", label: proxy.$tv("Deuda"), headerClass: "px-3 w-[18%] text-right", cellClass: "px-3 text-right tabular-nums whitespace-nowrap", sortable: true },
  { key: "overdue_usd", label: proxy.$tv("Vencido"), headerClass: "px-3 w-[15%] text-right", cellClass: "px-3 text-right tabular-nums whitespace-nowrap", sortable: true },
  { key: "overdue_days", label: proxy.$tv("Días vencidos"), headerClass: "px-3 w-[12%] text-center", cellClass: "px-3 text-center whitespace-nowrap", sortable: true },
  { key: "action", label: proxy.$tv("Acción"), headerClass: "px-3 w-[11%] text-center", cellClass: "px-2 text-center whitespace-nowrap" },
]);


const getClientTypeLabel = (type) => proxy.$tv(normalizeTier(type));

const taxAgentKey = (client) => {
  const type = String(client?.tax_agent_type || "NONE").toUpperCase();
  if (type === "SPE") return "Contribuyente Especial";
  if (type === "STATE") return "Ente público";
  if (type === "PRECIOUS_METALS") return "Metales preciosos";
  // 旧接口只回布尔值时仍能显示 SPE 徽章。
  return client?.is_special_taxpayer ? "Contribuyente Especial" : "";
};

watch(clientTypeFilter, () => {
  currentPage.value = 1;
});

watch(
  () => props.clientSearchQuery,
  (query) => {
    currentPage.value = 1;
    if (remoteSearchTimer) {
      clearTimeout(remoteSearchTimer);
      remoteSearchTimer = null;
    }
    if (!query?.trim() || canViewClientPii.value) {
      debouncedRemoteQuery.value = "";
      return;
    }
    remoteSearchTimer = setTimeout(() => {
      remoteSearchTimer = null;
      debouncedRemoteQuery.value = query;
    }, 300);
  },
  { immediate: true },
);

/* ==================== 账龄 ==================== */
const agingAsOf = ref(new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }));
const DEFAULT_PORTFOLIO_AGING = {
  total_debt: 0,
  current: 0,
  overdue_1_30: 0,
  overdue_31_60: 0,
  overdue_60_plus: 0,
};

const portfolioAgingQuery = useQuery({
  queryKey: computed(() => ["desktop", "clients-portfolio-aging", agingAsOf.value]),
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const params = new URLSearchParams({ side: "ar", as_of: agingAsOf.value });
    const res = await apiFetch(`/api/finance/aging-summary?${params.toString()}`);
    if (!res?.ok) throw new Error(`HTTP ${res?.status}`);
    const data = await res.json();
    return {
      summary: {
        total_debt: data.total_debt || 0,
        current: data.current || 0,
        overdue_1_30: data.overdue_1_30 || 0,
        overdue_31_60: data.overdue_31_60 || 0,
        overdue_60_plus: data.overdue_60_plus || 0,
      },
      entities: Array.isArray(data.entities) ? data.entities : [],
    };
  },
});

const portfolioAging = computed(
  () => portfolioAgingQuery.data.value?.summary || DEFAULT_PORTFOLIO_AGING,
);
const portfolioEntities = computed(
  () => portfolioAgingQuery.data.value?.entities || [],
);
watch(
  () => portfolioAgingQuery.error.value,
  (e) => {
    if (e) console.error("获取应收账龄失败", e);
  },
);

const agingByClient = computed(() => {
  const map = new Map();
  for (const item of portfolioEntities.value) {
    if (item?.client_id == null) continue;
    map.set(String(item.client_id), {
      overdue_usd: Number(item.total_overdue || 0),
      overdue_days: Number(item.max_overdue_days || 0),
    });
  }
  return map;
});
const withAging = (client) => {
  const aging = agingByClient.value.get(String(client.id));
  return aging ? { ...client, ...aging } : client;
};
const overdueBadgeClass = (days) => {
  const value = Number(days || 0);
  if (value > 60) return "border-danger/40 bg-danger/10 text-danger";
  if (value > 30) return "border-danger/30 bg-danger/10 text-danger";
  if (value > 0) return "border-warning/30 bg-warning/10 text-warning";
  return "border-line/60 bg-surface-muted text-muted";
};

/** 账龄汇总：与客户列表同屏显示的一行指标。 */
const portfolioMetrics = computed(() => [
  { key: "total", label: tExt.value.portfolioTotal, value: portfolioAging.value.total_debt, cardClass: "border-line/80 bg-surface", labelClass: "text-muted", valueClass: "text-primary" },
  { key: "current", label: tExt.value.portfolioCurrent, value: portfolioAging.value.current, cardClass: "border-success/30 bg-success/10", labelClass: "text-success", valueClass: "text-success" },
  { key: "d1_30", label: tExt.value.portfolio1to30, value: portfolioAging.value.overdue_1_30, cardClass: "border-warning/30 bg-warning/10", labelClass: "text-warning", valueClass: "text-warning" },
  { key: "d31_60", label: tExt.value.portfolio31to60, value: portfolioAging.value.overdue_31_60, cardClass: "border-danger/30 bg-danger/10", labelClass: "text-danger", valueClass: "text-danger" },
  { key: "d60", label: tExt.value.portfolio60plus, value: portfolioAging.value.overdue_60_plus, cardClass: "border-danger/40 bg-danger/10", labelClass: "text-danger", valueClass: "text-danger" },
]);

const loadPortfolioAging = () => portfolioAgingQuery.refetch();

/* ==================== 详情 ==================== */
const detailVisible = ref(false);
const currentClient = ref(null);
const currentClientId = computed(() => currentClient.value?.id ?? null);

const currentAgingQuery = useQuery({
  queryKey: computed(() => ["desktop", "client-aging", currentClientId.value, agingAsOf.value]),
  enabled: computed(() => detailVisible.value && canViewClientLedger.value && Boolean(currentClientId.value)),
  staleTime: 30_000,
  queryFn: async () => {
    const params = new URLSearchParams({ as_of: agingAsOf.value });
    const res = await apiFetch(`/api/clients/${currentClientId.value}/aging?${params.toString()}`);
    if (!res?.ok) throw new Error(`HTTP ${res?.status}`);
    return res.json();
  },
});
const currentAging = computed(() => currentAgingQuery.data.value ?? null);
watch(
  () => currentAgingQuery.error.value,
  (e) => {
    if (e) console.error("获取账龄失败", e);
  },
);

const openDetail = (client) => {
  currentClient.value = { ...client };
  detailVisible.value = true;
};

const onDeleteFromDetail = (client) => {
  detailVisible.value = false;
  emit("delete-client", client);
};

// 收款流水「Ver cliente」：优先用已加载的客户列表对象，不在当前页/筛选下时再回查完整档案。
const openClientFromMovement = async ({ id, name } = {}) => {
  if (!id) return;
  const known = (props.clientsList || []).find((c) => c.id === id);
  if (known) {
    openDetail(known);
    return;
  }
  let client = { id, name: name || "" };
  try {
    const res = await apiFetch(`/api/clients/${id}`);
    if (res.ok) client = await res.json();
  } catch (e) {
    console.error("No se pudo cargar el cliente", e);
  }
  openDetail(client);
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

const openEditForm = async (client) => {
  detailVisible.value = false;
  const clientId = client?.id ?? currentClient.value?.id;
  if (!clientId) return;
  try {
    // 列表/详情可能已脱敏；编辑必须取完整档案，避免保存时把
    // 电话、地址、RIF、税务身份和备注清空。
    const res = await apiFetch(`/api/clients/${clientId}/edit-profile`);
    if (!res.ok) {
      showToast(`${tExt.value.updateFailed}: ${await readApiError(res)}`);
      return;
    }
    formInitial.value = await res.json();
    formMode.value = "edit";
    formVisible.value = true;
  } catch (e) {
    console.error(e);
    showToast(t.value.common.error);
  }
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
    const clientId = form.id || currentClient.value?.id || formInitial.value?.id;
    const url = isCreate ? "/api/clients" : `/api/clients/${clientId}`;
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
// 一次收款表单（从打开到成功）只生成一次 request_id：
// 网络超时后用户重点提交必须复用同一个键，服务端才有机会幂等回放。
const repayRequestId = ref("");
const createRepayRequestId = () =>
  globalThis.crypto?.randomUUID?.() ||
  `repay-${Date.now()}-${Math.random().toString(16).slice(2)}`;
const resetRepayRequestId = () => {
  repayRequestId.value = createRepayRequestId();
};
// 从哪张欠单发起收款；null 表示按客户整笔收（默认今日 BCV）。
const targetOrder = ref(null);

// 收款前刷新当日锁定汇率，页面开着不动也要拿到最新值。
const refreshRates = () => {
  fetchBcvRate();
};

const openRepay = (client) => {
  currentClient.value = { ...client };
  targetOrder.value = null;
  resetRepayRequestId();
  repayVisible.value = true;
  refreshRates();
};

const openRepayForOrder = (order) => {
  if (!order) return;
  targetOrder.value = { ...order };
  resetRepayRequestId();
  repayVisible.value = true;
  refreshRates();
};

const submitRepayment = async (payload) => {
  isRepaying.value = true;
  try {
    if (!repayRequestId.value) resetRepayRequestId();
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      // 头与 body 用同一个键：并发失败后服务端还能按旧记录回放成功结果。
      requestId: repayRequestId.value,
      body: JSON.stringify({
        ...payload,
        request_id: repayRequestId.value,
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
    repayRequestId.value = "";
    repayVisible.value = false;
    targetOrder.value = null;
    // 工作台开着就地刷新，不要求用户退出去再进来
    if (detailVisible.value && currentClient.value?.id) {
      statementQuery.refetch();
      openOrdersQuery.refetch();
    }
    emit("refresh-data");
  } catch (e) {
    console.error(e);
    showToast(localize("Error de conexión"));
  } finally {
    isRepaying.value = false;
  }
};

/* ==================== 未付单据 & 对账单 / WhatsApp ==================== */
const statementModalVisible = ref(false);

const openOrdersQuery = useQuery({
  queryKey: computed(() => ["desktop", "client-open-orders", currentClientId.value]),
  enabled: computed(() => (detailVisible.value || repayVisible.value) && Boolean(currentClientId.value)),
  staleTime: 30_000,
  queryFn: async () => {
    const res = await apiFetch(`/api/clients/${currentClientId.value}/open-orders`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return Array.isArray(data?.orders) ? data.orders : [];
  },
});
const openOrders = computed(() => openOrdersQuery.data.value || []);
const openOrdersLoading = computed(() => openOrdersQuery.isFetching.value);
watch(
  () => openOrdersQuery.error.value,
  (e) => {
    if (e) console.error("获取未付单据失败", e);
  },
);

const statementQuery = useQuery({
  queryKey: computed(() => ["desktop", "client-statement", currentClientId.value]),
  enabled: computed(() => (detailVisible.value || statementModalVisible.value) && Boolean(currentClientId.value)),
  staleTime: 30_000,
  queryFn: async () => {
    const res = await apiFetch(`/api/clients/${currentClientId.value}/statement-data`);
    if (!res.ok) throw new Error(await readApiError(res));
    return res.json();
  },
});
const clientStatementData = computed(() => statementQuery.data.value ?? null);
const statementLoading = computed(() => statementQuery.isFetching.value);
watch(
  () => statementQuery.error.value,
  (e) => {
    if (!e) return;
    console.error(e);
    if (statementModalVisible.value) showToast(tExt.value.historyFetchFailed);
  },
);

const openStatementFor = (client) => {
  if (!client?.id) return;
  currentClient.value = { ...client };
  statementModalVisible.value = true;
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

const printStatement = () => printStatementDoc();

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
    `Le saluda *NOVA POS*.%0A` +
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

onBeforeUnmount(() => {
  if (remoteSearchTimer) clearTimeout(remoteSearchTimer);
});

// 收款或新增客户后父级会刷新 clientsList，账龄队列要同步刷新。
watch(() => props.clientsList, () => loadPortfolioAging());
</script>
