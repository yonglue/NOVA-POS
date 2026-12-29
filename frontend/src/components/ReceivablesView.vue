<!-- 应收流水查询：跨客户翻账，按客户/单号/日期/方式/经手人筛；点击行打开详情弹窗。 -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 工具条：搜索与筛选在左，导出操作在右（与商品页工具栏对齐；窄屏换行不溢出） -->
    <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:gap-3 md:p-4">
      <div class="flex w-full min-w-0 flex-wrap items-center gap-2 xl:w-auto xl:flex-1">
        <div class="w-full shrink-0 sm:w-[200px] xl:w-[280px]">
          <BaseSearchInput
            v-model="query"
            data-testid="search-movements"
            :placeholder="$tv('Buscar cliente, factura o recibo')"
          />
        </div>
        <BaseDateRange
          v-model:start-date="dateFrom"
          v-model:end-date="dateTo"
          mode="range"
          size="sm"
          test-id="movements-date-range"
          @change="load"
        />
        <div class="w-[calc(50%-0.25rem)] shrink-0 sm:w-[148px] xl:w-[168px]">
          <BaseSelect v-model="method" :options="methodOptions" />
        </div>
        <div class="w-[calc(50%-0.25rem)] shrink-0 sm:w-[148px] xl:w-[168px]">
          <BaseSelect v-model="operator" :options="operatorOptions" />
        </div>
      </div>
      <div class="ml-auto flex shrink-0 items-center gap-2">
        <AppButton
          variant="secondary"
          size="md"
          :icon="Download"
          data-testid="export-movements"
          @click="exportDialogVisible = true"
        >
          {{ $tv('Exportar') }}
        </AppButton>
      </div>
    </div>

    <!-- 当前筛选下的三项合计 -->
    <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
      <div
        v-for="card in summaryCards"
        :key="card.key"
        class="rounded-xl border px-4 py-3 shadow-xs"
        :class="card.cardClass"
      >
        <div class="text-[10px] font-semibold uppercase tracking-wide" :class="card.labelClass">
          {{ card.label }}
        </div>
        <div class="mt-1 font-mono text-xl font-bold leading-tight" :class="card.valueClass">
          {{ fmt(card.value) }}
        </div>
      </div>
    </div>

    <!-- 流水表：单元格允许换行，卡片内滚动时表头吸顶 -->
    <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
      <div v-if="loading && !movements.length" class="px-4 py-10 text-center text-xs text-muted">
        {{ $tv('Cargando...') }}
      </div>
      <BaseTable
        v-else
        embedded
        :columns="columns"
        :data="movements"
        :min-width="tableMinWidth"
        row-key="id"
        :max-height="tableMaxHeight"
        :row-attrs="movementRowAttrs"
        :is-row-active="(row) => detailRow?.id === row.id"
        :empty-text="$tv('Sin movimientos')"
        :empty-description="$tv('Prueba con otro cliente, factura o rango de fechas.')"
        @row-click="openDetail"
      >
        <template #cell-date="{ row }">
          <span class="block">{{ row.date }}</span>
        </template>

        <template #cell-client_name="{ row }">
          <span class="block">{{ row.client_name || '—' }}</span>
        </template>

        <template #cell-type="{ row }">
          <div class="flex flex-wrap items-center gap-1">
            <span
              class="inline-flex rounded-sm px-2 py-0.5 text-left text-[11px] font-bold leading-snug"
              :class="typeClass(row.type)"
            >{{ typeLabel(row.type) }}</span>
            <span
              v-if="row.voided"
              class="inline-flex whitespace-nowrap rounded-sm bg-danger/15 px-2 py-0.5 text-[11px] font-bold text-danger"
            >{{ $tv('Anulado') }}</span>
          </div>
        </template>

        <template #cell-reference="{ row }">
          <span class="block">
            {{ row.reference || '—' }}<template v-if="row.type === 'CLIENT_REPAYMENT' && row.allocations?.length"> · {{ row.allocations.length }}</template>
          </span>
        </template>

        <template #cell-amount="{ row }">
          <span
            :class="row.voided ? 'text-muted line-through' : rowAmount(row) > 0 ? 'text-danger' : 'text-success'"
          >{{ fmtSigned(rowAmount(row)) }}</span>
        </template>

        <template #cell-rate="{ row }">
          {{ row.bcv_rate ? fmtRate(row.bcv_rate) : '—' }}
        </template>

        <template #cell-method="{ row }">
          <span class="block">{{ methodLabel(row) }}</span>
        </template>

        <template #cell-operator="{ row }">
          <span class="block">{{ row.operator || '—' }}</span>
        </template>

        <template #cell-balance="{ row }">
          {{ row.balance_after_usd != null ? fmt(row.balance_after_usd) : '—' }}
        </template>
      </BaseTable>
      <div
        v-if="!loading && total > movements.length"
        class="border-t border-line px-4 py-2.5 text-center text-[11px] text-muted"
      >
        {{ $tv('Mostrando') }} {{ movements.length }} / {{ total }} ·
        {{ $tv('Acota con búsqueda o fechas') }}
      </div>
      <div
        v-else-if="!loading && total"
        class="border-t border-line px-4 py-2.5 text-center text-[11px] text-muted"
      >
        {{ total }} {{ total === 1 ? $tv('movimiento') : $tv('movimientos') }}
      </div>
    </div>

    <!-- 流水详情弹窗 -->
    <BaseModal
      :visible="Boolean(detailRow)"
      :title="$tv('Detalle del movimiento')"
      size="standard"
      @update:visible="handleDetailVisible"
      @close="closeDetail"
    >
      <div
        v-if="detailRow"
        class="space-y-4"
        :data-testid="`movement-detail-${detailRow.id}`"
      >
        <div class="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-line bg-surface-raised/60 px-4 py-3">
          <div class="min-w-0 space-y-1">
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="inline-flex rounded-sm px-2 py-0.5 text-[11px] font-bold leading-snug"
                :class="typeClass(detailRow.type)"
              >{{ typeLabel(detailRow.type) }}</span>
              <span
                v-if="detailRow.voided"
                class="inline-flex whitespace-nowrap rounded-sm bg-danger/15 px-2 py-0.5 text-[11px] font-bold text-danger"
              >{{ $tv('Anulado') }}</span>
            </div>
            <p class="break-words text-sm font-semibold leading-snug text-primary">
              {{ detailRow.client_name || '—' }}
            </p>
            <p class="break-all font-mono text-xs text-muted">
              {{ detailRow.reference || '—' }} · {{ detailRow.date }}
            </p>
          </div>
          <div class="shrink-0 text-right">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Monto') }} (USD)</p>
            <p
              class="font-mono text-xl font-bold leading-tight"
              :class="detailRow.voided ? 'text-muted line-through' : rowAmount(detailRow) > 0 ? 'text-danger' : 'text-success'"
            >{{ fmtSigned(rowAmount(detailRow)) }}</p>
          </div>
        </div>

        <dl class="grid grid-cols-2 gap-x-4 gap-y-3 rounded-xl border border-line px-4 py-3 text-xs">
          <div class="min-w-0">
            <dt class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Fecha') }}</dt>
            <dd class="mt-0.5 break-words font-mono text-secondary">{{ formatDateTime(detailRow.timestamp) }}</dd>
          </div>
          <div class="min-w-0">
            <dt class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Operador') }}</dt>
            <dd class="mt-0.5 break-words text-secondary">{{ detailRow.operator || '—' }}</dd>
          </div>
          <div class="min-w-0">
            <dt class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Método') }}</dt>
            <dd class="mt-0.5 break-words text-secondary">{{ methodLabel(detailRow) }}</dd>
          </div>
          <div class="min-w-0">
            <dt class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Tasa') }}</dt>
            <dd class="mt-0.5 break-words font-mono text-secondary">
              {{ detailRow.bcv_rate ? fmtRate(detailRow.bcv_rate) : '—' }}
            </dd>
          </div>
          <div v-if="hasClientScope" class="min-w-0">
            <dt class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Saldo') }}</dt>
            <dd class="mt-0.5 break-words font-mono text-secondary">
              {{ detailRow.balance_after_usd != null ? fmt(detailRow.balance_after_usd) : '—' }}
            </dd>
          </div>
        </dl>

        <div
          v-if="detailRow.type === 'ORDER_CHARGE'"
          class="rounded-xl border border-danger/20 bg-danger/5 px-4 py-3 text-xs leading-relaxed text-secondary"
        >
          {{ $tv('Factura') }} <span class="break-all font-mono font-bold text-primary">{{ detailRow.reference }}</span>
          · {{ $tv('Saldo pendiente') }}
          <span class="font-mono font-bold text-danger">{{ fmt(detailRow.unpaid_usd) }}</span>
        </div>

        <div v-if="detailRow.type === 'CLIENT_REPAYMENT'" class="space-y-3">
          <div
            v-if="detailRow.voided"
            class="rounded-xl border border-danger/25 bg-danger/5 px-4 py-3 text-xs text-danger"
          >
            <p class="font-bold">
              {{ $tv('Cobro anulado') }}
              <span v-if="detailRow.voided_by" class="font-normal"> · {{ detailRow.voided_by }}</span>
              <span v-if="detailRow.voided_at" class="font-normal"> · {{ formatDateTime(detailRow.voided_at) }}</span>
            </p>
            <p v-if="detailRow.void_reason" class="mt-1 break-words leading-snug">
              {{ $tv('Motivo de anulación') }}: {{ detailRow.void_reason }}
            </p>
          </div>
          <div>
            <p class="mb-2 text-xs font-bold text-secondary">{{ $tv('Aplicado a facturas') }}</p>
            <ul v-if="detailRow.allocations?.length" class="space-y-1.5">
              <li
                v-for="alloc in detailRow.allocations"
                :key="alloc.order_id"
                class="flex items-center justify-between gap-4 rounded-lg border border-line bg-surface px-3 py-2 text-xs"
              >
                <span class="break-all font-mono font-bold text-primary">{{ alloc.order_no }}</span>
                <span class="shrink-0 font-mono tabular-nums text-secondary">{{ fmt(alloc.amount_usd) }}</span>
              </li>
            </ul>
            <p v-else class="text-xs text-muted">{{ $tv('Sin facturas asociadas') }}</p>
          </div>
          <div class="flex flex-wrap gap-x-5 gap-y-1 text-xs">
            <p v-if="detailRow.original_currency" class="text-muted">
              {{ $tv('Recibido') }}:
              <span class="font-mono text-secondary">{{ fmtOriginal(detailRow) }}</span>
            </p>
            <p v-if="detailRow.change_usd > 0" class="text-accent">
              {{ $tv('Vuelto') }}:
              <span class="font-mono">−{{ fmt(detailRow.change_usd) }}</span>
              <span class="text-muted">
                ({{ detailRow.change_method === 'CASH_BS' ? $tv('Efectivo Bs.') : $tv('Efectivo $') }})
              </span>
            </p>
          </div>
        </div>

        <div
          v-if="detailRow.type === 'ORDER_REFUND'"
          class="grid grid-cols-2 gap-3 rounded-xl border border-warning/25 bg-warning/5 px-4 py-3 text-xs"
        >
          <div class="min-w-0">
            <p class="text-muted">{{ $tv('Devuelto en efectivo') }}</p>
            <p class="mt-0.5 break-words font-mono font-bold text-primary">{{ fmt(detailRow.returned_paid_usd) }}</p>
          </div>
          <div class="min-w-0">
            <p class="text-muted">{{ $tv('Deuda cancelada') }}</p>
            <p class="mt-0.5 break-words font-mono tabular-nums font-bold text-primary">{{ fmt(detailRow.reversed_debt_usd) }}</p>
          </div>
        </div>

        <div
          v-if="detailRow.notes"
          class="rounded-xl border border-line bg-surface-raised/50 px-4 py-3 text-xs"
        >
          <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Notas') }}</p>
          <p class="mt-1 whitespace-pre-wrap break-words leading-relaxed text-secondary">{{ detailRow.notes }}</p>
        </div>
      </div>

      <template #footer>
        <div class="flex w-full items-center justify-between gap-2">
          <AppButton
            v-if="detailRow?.client_id"
            variant="secondary"
            size="md"
            data-testid="movement-open-client"
            @click="openClientFromDetail"
          >
            {{ $tv('Ver cliente') }}
          </AppButton>
          <span v-else />
          <div class="flex items-center gap-2">
            <AppButton
              v-if="isAdmin && detailRow?.type === 'CLIENT_REPAYMENT' && detailRow?.payment_id && !detailRow?.voided"
              variant="danger-soft"
              size="md"
              :data-testid="`void-payment-${detailRow.payment_id}`"
              @click="openVoidModalFromDetail"
            >
              {{ $tv('Anular cobro') }}
            </AppButton>
            <AppButton
              variant="secondary"
              size="md"
              data-testid="movement-detail-close"
              @click="closeDetail"
            >
              {{ $tv('Cerrar') }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 导出选择：三语 + Excel / CSV / PDF，走后端导出全部筛选结果 -->
    <ExportDialog
      :visible="exportDialogVisible"
      :default-lang="exportLang"
      default-format="xlsx"
      @cancel="exportDialogVisible = false"
      @confirm="handleExportConfirm"
    />

    <BaseModal
      :visible="voidModalVisible"
      :title="$tv('Anular cobro')"
      size="standard"
      @update:visible="voidModalVisible = $event"
      @close="closeVoidModal"
    >
      <div class="space-y-4 p-6">
        <p class="text-xs leading-relaxed text-secondary">
          {{ $tv("El cobro no se borra: queda registrado como anulado. Se restaurará la deuda del cliente, se revertirán las facturas aplicadas y se recalcularán la caja y los reportes.") }}
        </p>
        <div v-if="voidTarget" class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs">
          <p class="font-semibold text-primary">{{ voidTarget.client_name || '—' }} · {{ voidTarget.reference || '—' }}</p>
          <p class="mt-1 font-mono tabular-nums text-secondary">{{ fmt(voidTarget.amount_usd) }}</p>
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv('Motivo de anulación') }} *</label>
          <BaseInput
            v-model="voidReason"
            data-testid="payment-void-reason"
            :placeholder="$tv('Ej.: cobro duplicado')"
            maxlength="255"
          />
        </div>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" :disabled="isVoiding" @click="closeVoidModal">
            {{ $tv('Cancelar') }}
          </AppButton>
          <AppButton
            variant="danger"
            size="md"
            data-testid="payment-void-confirm"
            :disabled="voidReason.trim().length < 3 || isVoiding"
            :loading="isVoiding"
            @click="executeVoid"
          >
            {{ isVoiding ? $tv('Anulando…') : $tv('Anular') }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { keepPreviousData, useQuery } from "@tanstack/vue-query";
import { Download } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatNumber, formatMoney, formatBsAmount } from "../utils/money";
import { localize, useI18n } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import AppButton from "./ui/AppButton.vue";

const emit = defineEmits(["open-client"]);
const { currentLang } = useI18n();
const { currentUserObj } = useAuth();
const { showToast } = useNotifications();
const { exportClientMovements } = useExports();
const isAdmin = computed(() =>
  ["admin", "super_admin"].includes(String(currentUserObj.value?.role || "").toLowerCase())
);

const query = ref("");
const debouncedQuery = ref("");
const dateFrom = ref("");
const dateTo = ref("");
const method = ref("");
const operator = ref("");
const detailRow = ref(null);

const exportDialogVisible = ref(false);
const exportLang = computed(() => {
  const lang = String(currentLang.value || "es").toLowerCase().slice(0, 2);
  return ["es", "zh", "en"].includes(lang) ? lang : "es";
});

const tableMaxHeight = "max(280px, calc(100dvh - 445px))";
const tableMinWidth = computed(() =>
  hasClientScope.value
    ? "min-w-[1120px] erp-table-2line"
    : "min-w-[1020px] erp-table-2line"
);

const columns = computed(() => {
  const cols = [
    {
      key: "date",
      label: localize("Fecha"),
      headerClass: "w-[112px] whitespace-normal px-3",
      cellClass: "whitespace-normal break-words px-3 font-mono text-xs leading-snug text-muted",
    },
    {
      key: "client_name",
      label: localize("Cliente"),
      headerClass: "min-w-[180px] whitespace-normal px-3",
      cellClass: "whitespace-normal break-words px-3 text-xs font-semibold leading-snug text-primary",
    },
    {
      key: "type",
      label: localize("Tipo"),
      headerClass: "w-[152px] whitespace-normal px-3",
      cellClass: "whitespace-normal px-3",
    },
    {
      key: "reference",
      label: localize("Documento"),
      headerClass: "w-[140px] whitespace-normal px-3",
      cellClass: "whitespace-normal break-all px-3 font-mono text-xs leading-snug text-secondary",
    },
    {
      key: "amount",
      label: localize("Monto"),
      align: "right",
      headerClass: "w-[124px] whitespace-normal px-3",
      cellClass: "whitespace-nowrap px-3 text-right font-mono tabular-nums font-semibold",
    },
    {
      key: "rate",
      label: localize("Tasa"),
      align: "right",
      headerClass: "w-[96px] whitespace-normal px-3",
      cellClass: "whitespace-nowrap px-3 text-right font-mono tabular-nums text-xs text-muted",
    },
    {
      key: "method",
      label: localize("Método"),
      headerClass: "w-[116px] whitespace-normal px-3",
      cellClass: "whitespace-normal break-words px-3 text-xs leading-snug text-secondary",
    },
    {
      key: "operator",
      label: localize("Operador"),
      headerClass: "w-[112px] whitespace-normal px-3",
      cellClass: "whitespace-normal break-words px-3 text-xs leading-snug text-secondary",
    },
  ];
  if (hasClientScope.value) {
    cols.push({
      key: "balance",
      label: localize("Saldo"),
      align: "right",
      headerClass: "w-[124px] whitespace-normal px-3",
      cellClass: "whitespace-nowrap px-3 text-right font-mono tabular-nums text-xs text-muted",
    });
  }
  return cols;
});

const movementRowAttrs = (row) => ({
  "data-testid": `movement-${row.id}`,
  class: row.voided ? "opacity-70" : "",
});

let debounceTimer = null;

const fmt = (value) => formatMoney(value);
const fmtSigned = (value) => {
  const num = Number(value || 0);
  const sign = num > 0 ? "+" : num < 0 ? "−" : "";
  return `${sign}${formatMoney(Math.abs(num))}`;
};
// 作废回款保留原金额展示（划线），但不再影响余额。
const rowAmount = (row) => {
  if (row.type === "CLIENT_REPAYMENT" && row.voided) {
    return -(Number(row.amount_usd || 0) - Number(row.change_usd || 0));
  }
  return Number(row.balance_change_usd || 0);
};
const formatDateTime = (iso) => {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("es-VE", {
    timeZone: "America/Caracas",
    dateStyle: "short",
    timeStyle: "short",
  });
};
const fmtRate = (value) => formatNumber(value, 4);
const fmtOriginal = (row) => {
  const amount = Number(row.original_amount || 0);
  if (!amount) return "—";
  return row.original_currency === "BS" ? formatBsAmount(amount) : formatMoney(amount);
};

const typeLabel = (type) => {
  const map = {
    ORDER_CHARGE: "Factura fiada",
    POS_PAYMENT: "Pago al vender",
    CLIENT_REPAYMENT: "Cobro",
    ORDER_REFUND: "Devolución",
  };
  return localize(map[type] || type);
};

const typeClass = (type) => {
  if (type === "CLIENT_REPAYMENT") return "bg-success/15 text-success";
  if (type === "ORDER_REFUND") return "bg-warning/15 text-warning";
  if (type === "POS_PAYMENT") return "bg-accent/15 text-accent";
  return "bg-danger/15 text-danger";
};

const methodLabel = (row) => {
  if (row.type !== "CLIENT_REPAYMENT") return "—";
  return localize(row.method || "—");
};

const methodOptions = computed(() => [
  { value: "", label: localize("Todos los métodos") },
  ...methods.value.map((item) => ({ value: item, label: localize(item) })),
]);

const operatorOptions = computed(() => [
  { value: "", label: localize("Todos los operadores") },
  ...operators.value.map((item) => ({ value: item, label: item })),
]);

const summaryCards = computed(() => [
  {
    key: "charges",
    label: localize("Cargos a crédito"),
    value: totals.value.charges_usd,
    cardClass: "border-danger/30 bg-danger/5",
    labelClass: "text-danger",
    valueClass: "text-danger",
  },
  {
    key: "payments",
    label: localize("Cobros recibidos"),
    value: totals.value.payments_usd,
    cardClass: "border-success/30 bg-success/5",
    labelClass: "text-success",
    valueClass: "text-success",
  },
  {
    key: "refunds",
    label: localize("Devoluciones"),
    value: totals.value.refunds_usd,
    cardClass: "border-warning/30 bg-warning/5",
    labelClass: "text-warning",
    valueClass: "text-warning",
  },
]);

const movementsQuery = useQuery({
  queryKey: computed(() => [
    "desktop",
    "receivables-movements",
    debouncedQuery.value.trim(),
    dateFrom.value,
    dateTo.value,
    method.value,
    operator.value,
    currentLang.value,
  ]),
  staleTime: 30_000,
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const search = new URLSearchParams();
    const q = debouncedQuery.value.trim();
    if (q) search.set("q", q);
    if (dateFrom.value) search.set("date_from", dateFrom.value);
    if (dateTo.value) search.set("date_to", dateTo.value);
    if (method.value) search.set("method", method.value);
    if (operator.value) search.set("operator", operator.value);
    search.set("limit", "200");
    const res = await apiFetch(`/api/clients/movements?${search.toString()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const body = await res.json();
    const items = body.items || [];
    return {
      items,
      total: body.total || 0,
      totals: body.totals || { charges_usd: 0, payments_usd: 0, refunds_usd: 0 },
      methods: body.filters?.methods || [],
      operators: body.filters?.operators || [],
      hasClientScope: items.some((item) => item.balance_after_usd != null),
    };
  },
});

const loading = computed(() => movementsQuery.isPending.value);
const movements = computed(() => movementsQuery.data.value?.items || []);
const total = computed(() => movementsQuery.data.value?.total || 0);
const totals = computed(
  () =>
    movementsQuery.data.value?.totals || {
      charges_usd: 0,
      payments_usd: 0,
      refunds_usd: 0,
    },
);
const methods = computed(() => movementsQuery.data.value?.methods || []);
const operators = computed(() => movementsQuery.data.value?.operators || []);
const hasClientScope = computed(() => Boolean(movementsQuery.data.value?.hasClientScope));

watch(
  () => movements.value,
  (list) => {
    if (detailRow.value && !list.some((item) => item.id === detailRow.value.id)) {
      detailRow.value = null;
    }
  },
);

watch(
  () => movementsQuery.error.value,
  (error) => {
    if (!error) return;
    detailRow.value = null;
    console.error("[movements]", error);
  },
);

const load = () => movementsQuery.refetch();

const openDetail = (row) => {
  detailRow.value = row;
};

const closeDetail = () => {
  detailRow.value = null;
};

const handleDetailVisible = (visible) => {
  if (!visible) closeDetail();
};

const openClientFromDetail = () => {
  const row = detailRow.value;
  if (!row?.client_id) return;
  const payload = { id: row.client_id, name: row.client_name };
  detailRow.value = null;
  nextTick(() => emit("open-client", payload));
};

const handleExportConfirm = ({ lang, format }) => {
  exportDialogVisible.value = false;
  exportClientMovements({
    lang,
    format,
    q: query.value.trim(),
    dateFrom: dateFrom.value,
    dateTo: dateTo.value,
    method: method.value,
    operator: operator.value,
  });
};

const voidModalVisible = ref(false);
const voidTarget = ref(null);
const voidReason = ref("");
const isVoiding = ref(false);

const openVoidModal = (row) => {
  voidTarget.value = row;
  voidReason.value = "";
  voidModalVisible.value = true;
};

const openVoidModalFromDetail = () => {
  const row = detailRow.value;
  if (!row) return;
  detailRow.value = null;
  nextTick(() => openVoidModal(row));
};

const closeVoidModal = () => {
  if (isVoiding.value) return;
  voidModalVisible.value = false;
  voidTarget.value = null;
  voidReason.value = "";
};

const executeVoid = async () => {
  const target = voidTarget.value;
  const reason = voidReason.value.trim();
  if (!target?.payment_id || reason.length < 3 || isVoiding.value) return;
  isVoiding.value = true;
  try {
    const res = await apiFetch(`/api/clients/payments/${target.payment_id}/void`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const payload = await res.json();
    showToast(
      payload.shift_open
        ? localize("Cobro anulado; la caja del turno se actualizó")
        : localize("Cobro anulado; el cierre histórico no se modifica"),
      "success",
    );
    voidModalVisible.value = false;
    voidTarget.value = null;
    voidReason.value = "";
    await load();
  } catch (error) {
    console.error("[void-payment]", error);
    showToast(localize("No se pudo anular el cobro."), "error");
  } finally {
    isVoiding.value = false;
  }
};

watch(query, (val) => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    debounceTimer = null;
    debouncedQuery.value = val;
  }, 280);
});

onBeforeUnmount(() => {
  if (debounceTimer) clearTimeout(debounceTimer);
});

defineExpose({ reload: load });
</script>