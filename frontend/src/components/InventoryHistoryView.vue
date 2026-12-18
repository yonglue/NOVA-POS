<!-- src/components/InventoryHistoryView.vue -->
<!--
  库存流水（Kardex）。数据源是 inventorytransaction，不是审计日志：
  审计日志回答"谁点了什么"，这里回答"数量怎么变的"。
  操作人由流水自带，需要看完整操作链路时再到 Auditoría 页查。
-->
<template>
  <div class="w-full min-w-0 space-y-5">
    <section class="bg-surface p-6 rounded-xl border border-line shadow-xs space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div class="flex flex-wrap items-center gap-2">
          <AppSegmented v-model="selectedKind" :items="kindOptions" />
          <BaseDateRange
            v-model:start-date="historyStart"
            v-model:end-date="historyEnd"
            test-id="inventory-history-date"
            @change="onFilterChange"
          />
          <div class="w-72 shrink-0">
            <BaseSearchInput
              v-model="searchQuery"
              :placeholder="$tv('Buscar producto u operación')"
              @enter="onFilterChange"
            />
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-end gap-3 text-[11px] text-muted">
          <div class="flex items-center gap-2">
            <ArrowDownLeft :size="13" class="text-success" />
            <span>{{ $tv("Entrada") }}</span>
            <span class="mx-1 text-muted/50">·</span>
            <ArrowUpRight :size="13" class="text-danger" />
            <span>{{ $tv("Salida") }}</span>
          </div>
          <AppButton v-if="canViewCost" variant="secondary" size="sm" :icon="Download" @click="exportDialogVisible = true">
            {{ $tv("Exportar Excel") }}
          </AppButton>
        </div>
      </div>

      <p v-if="errorMessage" role="alert" class="rounded-lg bg-danger/15 px-4 py-3 text-sm text-danger">
        {{ errorMessage }}
      </p>

      <BaseTable
        :columns="historyColumns"
        :data="rows"
        embedded
        min-width="min-w-[980px]"
        max-height="calc(100vh - 400px)"
        fixed
        :empty-text="loading ? 'Cargando movimientos...' : $tv('No hay movimientos en este período')"
        :empty-icon="History"
        :is-row-active="(row) => detailVisible && currentRow?.id === row.id"
        @row-click="openDetail"
      >
        <template #cell-timestamp="{ row }">
          <span class="font-mono text-xs text-secondary whitespace-nowrap">{{ formatStamp(row.timestamp) }}</span>
        </template>

        <template #cell-product="{ row }">
          <span class="block truncate font-semibold text-primary" :title="(row.name || '—') + ' · ' + (row.oem || '')">
            {{ row.name || "—" }}
          </span>
        </template>

        <template #cell-kind="{ row }">
          <StatusBadge :type="kindTone(row.kind)">{{ kindLabel(row.kind) }}</StatusBadge>
        </template>

        <template #cell-quantity="{ row }">
          <span class="inline-flex items-center gap-0.5 font-mono font-bold" :class="isEntry(row) ? 'text-success' : 'text-danger'">
            <component :is="isEntry(row) ? ArrowDownLeft : ArrowUpRight" :size="13" />
            {{ formatQty(row.quantity) }}
          </span>
        </template>

        <template #cell-balance_after="{ row }">
          <span class="font-mono text-secondary">{{ row.balance_after ?? "—" }}</span>
        </template>

        <template #cell-batch_no="{ row }">
          <span class="font-mono text-[11px] text-secondary">{{ row.batch_no || "—" }}</span>
        </template>

        <template #cell-unit_price="{ row }">
          <span class="font-mono text-secondary">{{ row.unit_price != null ? formatMoney(row.unit_price) : "—" }}</span>
        </template>

        <template #cell-total_amount="{ row }">
          <span class="font-mono font-semibold text-primary">{{ row.total_amount != null ? formatMoney(row.total_amount) : "—" }}</span>
        </template>

        <template #cell-counterparty="{ row }">
          <span class="block max-w-[124px] truncate text-xs text-secondary" :title="row.counterparty">{{ row.counterparty || "—" }}</span>
        </template>

        <template #cell-operator="{ row }">
          <span class="text-xs text-secondary">{{ row.operator || "—" }}</span>
        </template>

        <template #cell-detail="{ row }">
          <AppButton size="xs" variant="ghost" @click.stop="openDetail(row)">{{ $tv("Ver") }}</AppButton>
        </template>
      </BaseTable>

      <div v-if="total > pageSize">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="total"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total} registros', {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, total),
              total,
            })
          "
          @change-page="onPageChange"
        />
      </div>
    </section>

    <BaseModal
      :visible="detailVisible"
      :title="$tv('Detalle del movimiento')"
      size="lg"
      @close="detailVisible = false"
    >
      <div v-if="currentRow" class="space-y-4 p-6">
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <p class="truncate text-sm font-bold text-primary">{{ currentRow.name }}</p>
            <p class="font-mono text-xs text-muted">{{ currentRow.oem }}</p>
          </div>
          <StatusBadge :type="kindTone(currentRow.kind)">{{ kindLabel(currentRow.kind) }}</StatusBadge>
        </div>

        <div class="grid gap-3 text-sm sm:grid-cols-2">
          <p><span class="text-muted">{{ $tv("Fecha") }}:</span> <strong class="font-mono text-primary">{{ formatStamp(currentRow.timestamp) }}</strong></p>
          <p><span class="text-muted">{{ $tv("Operador") }}:</span> <strong class="text-primary">{{ currentRow.operator || "—" }}</strong></p>
          <p>
            <span class="text-muted">{{ $tv("Cantidad") }}:</span>
            <strong class="font-mono" :class="isEntry(currentRow) ? 'text-success' : 'text-danger'">
              {{ isEntry(currentRow) ? "+" : "−" }}{{ formatQty(currentRow.quantity) }}
            </strong>
          </p>
          <p><span class="text-muted">{{ $tv("Saldo después") }}:</span> <strong class="font-mono text-primary">{{ currentRow.balance_after ?? "—" }}</strong></p>
          <p v-if="currentRow.unit_price != null"><span class="text-muted">{{ $tv("Costo unitario") }}:</span> <strong class="font-mono text-primary">{{ formatMoney(currentRow.unit_price) }}</strong></p>
          <p v-if="currentRow.total_amount != null"><span class="text-muted">{{ $tv("Total") }}:</span> <strong class="font-mono text-primary">{{ formatMoney(currentRow.total_amount) }}</strong></p>
          <p class="sm:col-span-2"><span class="text-muted">{{ $tv("Contraparte") }}:</span> <strong class="text-primary">{{ currentRow.counterparty || "—" }}</strong></p>
          <p v-if="currentRow.batch_no" class="sm:col-span-2"><span class="text-muted">{{ $tv("Lote") }}:</span> <strong class="font-mono text-xs text-primary">{{ currentRow.batch_no }}</strong></p>
          <p v-if="currentRow.reason" class="sm:col-span-2"><span class="text-muted">{{ $tv("Motivo") }}:</span> <strong class="text-primary">{{ currentRow.reason }}</strong></p>
        </div>

        <p v-if="!canViewCost" class="rounded-lg bg-surface-raised px-3 py-2 text-[11px] text-muted">
          {{ $tv("Los costos no están visibles para tu usuario.") }}
        </p>
      </div>

      <template #footer>
        <div class="flex w-full justify-end">
          <AppButton
            v-if="canVoid"
            variant="danger"
            size="sm"
            :icon="Trash2"
            :loading="voiding"
            @click="askVoid"
          >
            {{ $tv("Anular") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <ConfirmDialog
      write-action
      :visible="voidDialogVisible"
      :title="$tv('Anular')"
      :message="$tv('¿Anular este movimiento? El stock se revertirá y quedará una contrapartida en el historial.')"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Anular')"
      :is-danger="true"
      @cancel="voidDialogVisible = false"
      @confirm="confirmVoid"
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
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ArrowDownLeft, ArrowUpRight, Download, History, Trash2 } from "lucide-vue-next";

import { getLanguage, localizeTemplate } from "../composables/useI18n";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { formatQty } from "../utils/quantity";
import { useExports } from "../composables/useExports";
import { usePagedList } from "../composables/usePagedList";
import { usePermissions } from "../composables/usePermissions";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseModal from "./ui/BaseModal.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import StatusBadge from "./ui/StatusBadge.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import ExportDialog from "./ui/ExportDialog.vue";

const { hasPermission } = usePermissions();
const { exportTransactionsExcel } = useExports();
const canAdjustStock = computed(() => hasPermission("parts:stock_adjust"));

const rows = ref([]);
const total = ref(0);
const canViewCost = ref(true);
const loading = ref(false);
const errorMessage = ref("");
const selectedKind = ref("all");
const searchQuery = ref("");
const historyStart = ref("");
const historyEnd = ref("");

const detailVisible = ref(false);
const currentRow = ref(null);
const exportDialogVisible = ref(false);
const exportLang = computed(() => getLanguage());
const voidDialogVisible = ref(false);
const voiding = ref(false);

const canVoid = computed(() => {
  const row = currentRow.value;
  if (!row || !canAdjustStock.value) return false;
  if (!["in", "out"].includes(row.kind)) return false;
  // 只允许手工流水；批量、盘点、导入、商品编辑和反向流水都走各自单据流程。
  // D1 起手工流水也带 MANUAL- 批次号，仍可 Anular。
  if (row.batch_no && !String(row.batch_no).startsWith("MANUAL-")) return false;
  const counterparty = String(row.counterparty || "").trim();
  const systemPrefixes = [
    "Ajuste de inventario",
    "Edición de producto",
    "Importación",
    "Carga inicial",
    "REVERSAL",
    "Ingreso rápido móvil",
  ];
  return !systemPrefixes.some((prefix) => counterparty.startsWith(prefix));
});

const kindOptions = computed(() => [
  { value: "all", label: localizeTemplate("Todos") },
  { value: "in", label: localizeTemplate("Entradas") },
  { value: "out", label: localizeTemplate("Salidas") },
  { value: "adjust", label: localizeTemplate("Ajustes") },
  { value: "refund", label: localizeTemplate("Devoluciones") },
]);

const ENTRY_KINDS = new Set(["in", "purchase", "mobile_in", "refund"]);
const isEntry = (row) => ENTRY_KINDS.has(row?.kind);

const kindLabel = (kind) => {
  // 用字面量而不是查表，词库校验才能扫到这些 key；
  // 动态 key 在中文/英文界面会回退成西语原文。
  if (kind === "purchase") return localizeTemplate("Compra");
  if (kind === "mobile_in") return localizeTemplate("Ingreso rápido");
  if (kind === "sale") return localizeTemplate("Venta");
  if (kind === "adjust") return localizeTemplate("Ajuste de conteo");
  if (kind === "refund") return localizeTemplate("Devolución");
  if (kind === "in") return localizeTemplate("Entrada manual");
  if (kind === "out") return localizeTemplate("Salida manual");
  return localizeTemplate("Otro");
};

const kindTone = (kind) => {
  if (kind === "adjust") return "warning";
  if (kind === "refund") return "danger";
  if (ENTRY_KINDS.has(kind)) return "success";
  return "gray";
};

const historyColumns = computed(() => {
  // 列多，内边距压到 px-2：1440 宽下 11 列能一次排开，不用横向拖。
  const pad = "px-2";
  const cols = [
    { key: "timestamp", label: localizeTemplate("Fecha"), headerClass: pad + " w-[150px]", cellClass: pad + " whitespace-nowrap" },
    { key: "product", label: localizeTemplate("Producto"), headerClass: pad, cellClass: pad + " min-w-0" },
    { key: "kind", label: localizeTemplate("Movimiento"), headerClass: pad + " w-[104px]", cellClass: pad },
    { key: "quantity", label: localizeTemplate("Cantidad"), align: "right", headerClass: pad + " text-right w-[74px]", cellClass: pad },
    { key: "balance_after", label: localizeTemplate("Saldo"), align: "right", headerClass: pad + " text-right w-[66px]", cellClass: pad },
  ];
  if (canViewCost.value) {
    cols.push(
      { key: "unit_price", label: localizeTemplate("Costo unit."), align: "right", headerClass: pad + " text-right w-[86px]", cellClass: pad },
      { key: "total_amount", label: localizeTemplate("Total"), align: "right", headerClass: pad + " text-right w-[84px]", cellClass: pad },
    );
  }
  cols.push(
    { key: "batch_no", label: localizeTemplate("Lote"), headerClass: pad + " w-[44px]", cellClass: pad },
    { key: "counterparty", label: localizeTemplate("Contraparte"), headerClass: pad + " w-[120px]", cellClass: pad },
    { key: "operator", label: localizeTemplate("Operador"), headerClass: pad + " w-[76px]", cellClass: pad },
    { key: "detail", label: "", align: "right", headerClass: pad + " text-right w-[44px]", cellClass: pad },
  );
  return cols;
});

const {
  currentPage,
  pageSize,
  totalPages,
  goToPage,
} = usePagedList(rows, { pageSize: 50, total });

const VE_TIME_ZONE = "America/Caracas";
const formatStamp = (value) => {
  if (!value) return "—";
  // 后端给的是 UTC naive 时间；委内瑞拉营业日按 America/Caracas 展示。
  const raw = String(value).trim();
  const iso = raw.includes("T") ? raw : raw.replace(" ", "T");
  const hasZone = /Z$|[+-]\d{2}:?\d{2}$/.test(iso);
  const parsed = new Date(hasZone ? iso : `${iso}Z`);
  if (Number.isNaN(parsed.getTime())) return raw.slice(0, 16);
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: VE_TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(parsed);
  const pick = (type) => parts.find((part) => part.type === type)?.value || "";
  return `${pick("year")}-${pick("month")}-${pick("day")} ${pick("hour")}:${pick("minute")}`;
};

const fetchRows = async () => {
  loading.value = true;
  errorMessage.value = "";
  try {
    const params = new URLSearchParams({
      limit: String(pageSize),
      offset: String((currentPage.value - 1) * pageSize),
      kind: selectedKind.value,
    });
    if (historyStart.value) params.set("start_date", historyStart.value);
    if (historyEnd.value) params.set("end_date", historyEnd.value);
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());

    const response = await apiFetch(`/api/inventory/transactions?${params.toString()}`);
    if (!response.ok) throw new Error(await readApiError(response));
    const result = await response.json();
    rows.value = result.items || [];
    total.value = result.total || 0;
    canViewCost.value = result.can_view_cost !== false;
  } catch (error) {
    errorMessage.value = `${localizeTemplate("No se pudo cargar el historial")}: ${error.message}`;
    rows.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
};

const onFilterChange = () => {
  currentPage.value = 1;
  fetchRows();
};

const onPageChange = (page) => {
  goToPage(page);
  fetchRows();
};

const openDetail = (row) => {
  currentRow.value = row;
  detailVisible.value = true;
};

const askVoid = () => {
  if (canVoid.value) voidDialogVisible.value = true;
};

const confirmVoid = async () => {
  const row = currentRow.value;
  if (!row) return;
  voiding.value = true;
  errorMessage.value = "";
  try {
    const response = await apiFetch(`/api/transactions/${row.id}`, {
      method: "DELETE",
    });
    if (!response.ok) throw new Error(await readApiError(response));
    voidDialogVisible.value = false;
    detailVisible.value = false;
    await fetchRows();
  } catch (error) {
    voidDialogVisible.value = false;
    errorMessage.value = `${localizeTemplate("No se pudo anular el movimiento")}: ${error.message}`;
  } finally {
    voiding.value = false;
  }
};

const confirmExport = async ({ lang, format }) => {
  exportDialogVisible.value = false;
  await exportTransactionsExcel({
    lang,
    format,
    q: searchQuery.value.trim() || undefined,
    kind: selectedKind.value !== "all" ? selectedKind.value : undefined,
    startDate: historyStart.value || undefined,
    endDate: historyEnd.value || undefined,
  });
};

watch(selectedKind, onFilterChange);
onMounted(() => {
  fetchRows();
  window.addEventListener("erp:inventory-changed", fetchRows);
});
onBeforeUnmount(() => {
  window.removeEventListener("erp:inventory-changed", fetchRows);
});
</script>
