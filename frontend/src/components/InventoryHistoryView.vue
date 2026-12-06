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
          <div class="w-56 shrink-0">
            <BaseSearchInput
              v-model="searchQuery"
              :placeholder="$tv('Buscar producto u operación')"
              @enter="onFilterChange"
            />
          </div>
        </div>

        <div class="flex items-center gap-2 text-[11px] text-muted">
          <ArrowDownLeft :size="13" class="text-success" />
          <span>{{ $tv("Entrada") }}</span>
          <span class="mx-1 text-muted/50">·</span>
          <ArrowUpRight :size="13" class="text-danger" />
          <span>{{ $tv("Salida") }}</span>
        </div>
      </div>

      <p v-if="errorMessage" role="alert" class="rounded-lg bg-danger/15 px-4 py-3 text-sm text-danger">
        {{ errorMessage }}
      </p>

      <BaseTable
        :columns="historyColumns"
        :data="rows"
        embedded
        min-width="min-w-[1100px]"
        :empty-text="loading ? 'Cargando movimientos...' : $tv('No hay movimientos en este período')"
        :empty-icon="History"
        :is-row-active="(row) => detailVisible && currentRow?.id === row.id"
        @row-click="openDetail"
      >
        <template #cell-timestamp="{ row }">
          <span class="font-mono text-xs text-secondary whitespace-nowrap">{{ formatStamp(row.timestamp) }}</span>
        </template>

        <template #cell-product="{ row }">
          <div class="min-w-0">
            <p class="truncate font-semibold text-primary" :title="row.name">{{ row.name || "—" }}</p>
            <p class="font-mono text-[11px] text-muted">{{ row.oem || "—" }}</p>
          </div>
        </template>

        <template #cell-kind="{ row }">
          <StatusBadge :type="kindTone(row.kind)">{{ kindLabel(row.kind) }}</StatusBadge>
        </template>

        <template #cell-quantity="{ row }">
          <span class="inline-flex items-center gap-0.5 font-mono font-bold" :class="isEntry(row) ? 'text-success' : 'text-danger'">
            <component :is="isEntry(row) ? ArrowDownLeft : ArrowUpRight" :size="13" />
            {{ row.quantity }}
          </span>
        </template>

        <template #cell-balance_after="{ row }">
          <span class="font-mono text-secondary">{{ row.balance_after ?? "—" }}</span>
        </template>

        <template #cell-unit_price="{ row }">
          <span class="font-mono text-secondary">{{ row.unit_price != null ? formatMoney(row.unit_price) : "—" }}</span>
        </template>

        <template #cell-total_amount="{ row }">
          <span class="font-mono font-semibold text-primary">{{ row.total_amount != null ? formatMoney(row.total_amount) : "—" }}</span>
        </template>

        <template #cell-counterparty="{ row }">
          <span class="block max-w-[180px] truncate text-xs text-secondary" :title="row.counterparty">{{ row.counterparty || "—" }}</span>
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
          <p><span class="text-muted">{{ $tv("Fecha") }}:</span> <strong class="font-mono text-primary">{{ currentRow.timestamp || "—" }}</strong></p>
          <p><span class="text-muted">{{ $tv("Operador") }}:</span> <strong class="text-primary">{{ currentRow.operator || "—" }}</strong></p>
          <p>
            <span class="text-muted">{{ $tv("Cantidad") }}:</span>
            <strong class="font-mono" :class="isEntry(currentRow) ? 'text-success' : 'text-danger'">
              {{ isEntry(currentRow) ? "+" : "−" }}{{ currentRow.quantity }}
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
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { ArrowDownLeft, ArrowUpRight, History } from "lucide-vue-next";

import { localizeTemplate } from "../composables/useI18n";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseModal from "./ui/BaseModal.vue";
import BasePagination from "./ui/BasePagination.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import StatusBadge from "./ui/StatusBadge.vue";

const rows = ref([]);
const total = ref(0);
const canViewCost = ref(true);
const loading = ref(false);
const errorMessage = ref("");
const selectedKind = ref("all");
const searchQuery = ref("");
const historyStart = ref("");
const historyEnd = ref("");
const currentPage = ref(1);
const pageSize = 50;
const detailVisible = ref(false);
const currentRow = ref(null);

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
  const cols = [
    { key: "timestamp", label: localizeTemplate("Fecha") },
    { key: "product", label: localizeTemplate("Producto") },
    { key: "kind", label: localizeTemplate("Movimiento") },
    { key: "quantity", label: localizeTemplate("Cantidad"), align: "right" },
    { key: "balance_after", label: localizeTemplate("Saldo"), align: "right" },
  ];
  if (canViewCost.value) {
    cols.push(
      { key: "unit_price", label: localizeTemplate("Costo unit."), align: "right" },
      { key: "total_amount", label: localizeTemplate("Total"), align: "right" },
    );
  }
  cols.push(
    { key: "counterparty", label: localizeTemplate("Contraparte") },
    { key: "operator", label: localizeTemplate("Operador") },
    { key: "detail", label: "", align: "right" },
  );
  return cols;
});

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)) || 1);

const formatStamp = (value) => {
  if (!value) return "—";
  // 后端给的是 YYYY-MM-DD HH:MM:SS（UTC 落库）；只展示到分钟，避免误读秒级差异
  return value.slice(0, 16);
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
  currentPage.value = page;
  fetchRows();
};

const openDetail = (row) => {
  currentRow.value = row;
  detailVisible.value = true;
};

watch(selectedKind, onFilterChange);
onMounted(fetchRows);
</script>
