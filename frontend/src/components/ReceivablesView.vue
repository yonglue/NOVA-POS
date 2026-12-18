<!-- 应收流水查询：跨客户翻账，按客户/单号/日期/方式/经手人筛，展开看冲抵明细。 -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 工具条：搜索在前，筛选在后 -->
    <div class="space-y-3 rounded-xl border border-line/80 bg-surface p-3 shadow-xs md:p-4">
      <div class="flex flex-wrap items-center gap-2">
        <div class="w-full md:w-80">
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
        <div class="w-44">
          <BaseSelect v-model="method" :options="methodOptions" />
        </div>
        <div class="w-44">
          <BaseSelect v-model="operator" :options="operatorOptions" />
        </div>
        <AppButton
          variant="secondary"
          size="sm"
          :icon="FileSpreadsheet"
          :disabled="!movements.length"
          @click="exportCsv"
        >{{ $tv('Exportar') }}</AppButton>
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

    <!-- 流水表 -->
    <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
      <div v-if="loading" class="px-4 py-10 text-center text-xs text-muted">
        {{ $tv('Cargando...') }}
      </div>
      <div v-else-if="!movements.length" class="px-4 py-12 text-center">
        <p class="text-sm font-semibold text-secondary">{{ $tv('Sin movimientos') }}</p>
        <p class="mt-1 text-xs text-muted">{{ $tv('Prueba con otro cliente, factura o rango de fechas.') }}</p>
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full min-w-[1080px] border-collapse text-left text-sm">
          <thead>
            <tr class="border-b border-line bg-surface-raised text-[11px] font-bold uppercase tracking-wider text-muted">
              <th class="px-3 py-2.5">{{ $tv('Fecha') }}</th>
              <th class="px-3 py-2.5">{{ $tv('Cliente') }}</th>
              <th class="px-3 py-2.5">{{ $tv('Tipo') }}</th>
              <th class="px-3 py-2.5">{{ $tv('Documento') }}</th>
              <th class="px-3 py-2.5 text-right">{{ $tv('Monto') }}</th>
              <th class="px-3 py-2.5 text-right">{{ $tv('Tasa') }}</th>
              <th class="px-3 py-2.5">{{ $tv('Método') }}</th>
              <th class="px-3 py-2.5">{{ $tv('Operador') }}</th>
              <th v-if="hasClientScope" class="px-3 py-2.5 text-right">{{ $tv('Saldo') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <template v-for="row in movements" :key="row.id">
              <tr
                class="cursor-pointer transition-colors hover:bg-surface-raised/70"
                :class="row.voided ? 'opacity-70' : ''"
                :data-testid="`movement-${row.id}`"
                @click="toggle(row)"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono text-xs text-muted">
                  {{ row.date }}
                </td>
                <td class="max-w-[220px] truncate px-3 py-2 text-xs font-semibold text-primary">
                  {{ row.client_name || '—' }}
                </td>
                <td class="px-3 py-2">
                  <div class="flex flex-wrap items-center gap-1">
                    <span
                      class="inline-flex whitespace-nowrap rounded-sm px-2 py-0.5 text-[11px] font-bold"
                      :class="typeClass(row.type)"
                    >{{ typeLabel(row.type) }}</span>
                    <span
                      v-if="row.voided"
                      class="inline-flex whitespace-nowrap rounded-sm bg-danger/15 px-2 py-0.5 text-[11px] font-bold text-danger"
                    >{{ $tv('Anulado') }}</span>
                  </div>
                </td>
                <td class="whitespace-nowrap px-3 py-2 font-mono text-xs text-secondary">
                  {{ row.reference || '—' }}
                  <span v-if="row.type === 'CLIENT_REPAYMENT' && row.allocations?.length" class="ml-1 text-[10px] text-muted">
                    · {{ row.allocations.length }}
                  </span>
                </td>
                <td
                  class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold"
                  :class="row.voided ? 'text-muted line-through' : rowAmount(row) > 0 ? 'text-danger' : 'text-success'"
                >
                  {{ fmtSigned(rowAmount(row)) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-xs text-muted">
                  {{ row.bcv_rate ? fmtRate(row.bcv_rate) : '—' }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-xs text-secondary">
                  {{ methodLabel(row) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-xs text-secondary">
                  {{ row.operator || '—' }}
                </td>
                <td v-if="hasClientScope" class="whitespace-nowrap px-3 py-2 text-right font-mono text-xs text-muted">
                  {{ row.balance_after_usd != null ? fmt(row.balance_after_usd) : '—' }}
                </td>
              </tr>
              <tr v-if="expandedId === row.id" :data-testid="`movement-detail-${row.id}`">
                <td :colspan="hasClientScope ? 9 : 8" class="bg-surface-raised/70 px-4 py-3">
                  <div class="space-y-2 text-xs">
                    <div v-if="row.type === 'ORDER_CHARGE'" class="text-secondary">
                      {{ $tv('Factura') }} {{ row.reference }}
                      · {{ $tv('Saldo pendiente') }}
                      <span class="font-mono font-bold text-danger">{{ fmt(row.unpaid_usd) }}</span>
                    </div>
                    <div v-if="row.type === 'CLIENT_REPAYMENT'">
                      <div
                        v-if="row.voided"
                        class="mb-2 rounded-lg border border-danger/25 bg-danger/5 px-3 py-2 text-danger"
                      >
                        <p class="font-bold">
                          {{ $tv('Cobro anulado') }}
                          <span v-if="row.voided_by" class="font-normal"> · {{ row.voided_by }}</span>
                          <span v-if="row.voided_at" class="font-normal"> · {{ formatDateTime(row.voided_at) }}</span>
                        </p>
                        <p v-if="row.void_reason" class="mt-0.5">
                          {{ $tv('Motivo de anulación') }}: {{ row.void_reason }}
                        </p>
                      </div>
                      <p class="mb-1.5 font-semibold text-secondary">{{ $tv('Aplicado a facturas') }}</p>
                      <ul v-if="row.allocations?.length" class="space-y-1">
                        <li
                          v-for="alloc in row.allocations"
                          :key="alloc.order_id"
                          class="flex items-center justify-between gap-4 rounded-lg border border-line bg-surface px-3 py-1.5"
                        >
                          <span class="font-mono font-bold text-primary">{{ alloc.order_no }}</span>
                          <span class="font-mono text-secondary">{{ fmt(alloc.amount_usd) }}</span>
                        </li>
                      </ul>
                      <p v-else class="text-muted">{{ $tv('Sin facturas asociadas') }}</p>
                      <p v-if="row.original_currency" class="mt-2 text-muted">
                        {{ $tv('Recibido') }}:
                        <span class="font-mono text-secondary">
                          {{ fmtOriginal(row) }}
                        </span>
                      </p>
                      <p v-if="row.change_usd > 0" class="mt-1 text-accent">
                        {{ $tv('Vuelto') }}:
                        <span class="font-mono">−{{ fmt(row.change_usd) }}</span>
                        <span class="text-muted">
                          ({{ row.change_method === 'CASH_BS' ? $tv('Efectivo Bs.') : $tv('Efectivo $') }})
                        </span>
                      </p>
                    </div>
                    <div v-if="row.type === 'ORDER_REFUND'" class="text-secondary">
                      {{ $tv('Devuelto en efectivo') }}:
                      <span class="font-mono">{{ fmt(row.returned_paid_usd) }}</span>
                      · {{ $tv('Deuda cancelada') }}:
                      <span class="font-mono">{{ fmt(row.reversed_debt_usd) }}</span>
                    </div>
                    <div v-if="row.notes" class="text-muted">Notas: {{ row.notes }}</div>
                    <div class="flex flex-wrap gap-2 pt-1">
                      <AppButton
                        v-if="row.client_id"
                        variant="ghost"
                        size="sm"
                        @click.stop="openClient(row)"
                      >{{ $tv('Ver cliente') }}</AppButton>
                      <AppButton
                        v-if="isAdmin && row.type === 'CLIENT_REPAYMENT' && row.payment_id && !row.voided"
                        variant="danger-soft"
                        size="sm"
                        :data-testid="`void-payment-${row.payment_id}`"
                        @click.stop="openVoidModal(row)"
                      >{{ $tv('Anular cobro') }}</AppButton>
                    </div>
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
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
          <p class="mt-1 font-mono text-secondary">{{ fmt(voidTarget.amount_usd) }}</p>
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
import { computed, onMounted, ref, watch } from "vue";
import { FileSpreadsheet } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { formatNumber, formatPlainNumber, formatMoney, formatBsAmount } from "../utils/money";
import { localize, useI18n } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";

const emit = defineEmits(["open-client"]);
const { currentLang } = useI18n();
const { currentUserObj } = useAuth();
const { showToast } = useNotifications();
const isAdmin = computed(() =>
  ["admin", "super_admin"].includes(String(currentUserObj.value?.role || "").toLowerCase())
);

const query = ref("");
const dateFrom = ref("");
const dateTo = ref("");
const method = ref("");
const operator = ref("");
const loading = ref(false);
const movements = ref([]);
const total = ref(0);
const totals = ref({ charges_usd: 0, payments_usd: 0, refunds_usd: 0 });
const expandedId = ref("");
const hasClientScope = ref(false);
const methods = ref([]);
const operators = ref([]);

let debounceTimer = null;
let requestSeq = 0;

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

const params = () => {
  const search = new URLSearchParams();
  if (query.value.trim()) search.set("q", query.value.trim());
  if (dateFrom.value) search.set("date_from", dateFrom.value);
  if (dateTo.value) search.set("date_to", dateTo.value);
  if (method.value) search.set("method", method.value);
  if (operator.value) search.set("operator", operator.value);
  search.set("limit", "200");
  return search;
};

const load = async () => {
  const seq = ++requestSeq;
  loading.value = true;
  try {
    const res = await apiFetch(`/api/clients/movements?${params().toString()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const body = await res.json();
    if (seq !== requestSeq) return; // 只认最后一次请求
    movements.value = body.items || [];
    total.value = body.total || 0;
    totals.value = body.totals || { charges_usd: 0, payments_usd: 0, refunds_usd: 0 };
    methods.value = body.filters?.methods || [];
    operators.value = body.filters?.operators || [];
    hasClientScope.value = (body.items || []).some(
      (item) => item.balance_after_usd != null
    );
  } catch (error) {
    if (seq === requestSeq) {
      movements.value = [];
      total.value = 0;
      console.error("[movements]", error);
    }
  } finally {
    if (seq === requestSeq) loading.value = false;
  }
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

const toggle = (row) => {
  expandedId.value = expandedId.value === row.id ? "" : row.id;
};

const openClient = (row) => emit("open-client", { id: row.client_id, name: row.client_name });

const exportCsv = () => {
  const header = [
    "Fecha", "Cliente", "Tipo", "Estado", "Documento", "Monto USD", "Tasa", "Método", "Operador", "Notas",
  ];
  const rows = movements.value.map((row) => [
    row.date,
    row.client_name || "",
    typeLabel(row.type),
    row.voided ? "Anulado" : "Activo",
    row.reference || "",
    formatPlainNumber(rowAmount(row)),
    row.bcv_rate ? formatPlainNumber(row.bcv_rate, 4) : "",
    row.method || "",
    row.operator || "",
    row.notes || "",
  ]);
  const csv = [header, ...rows]
    .map((line) => line.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","))
    .join("\n");
  const blob = new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `movimientos_${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(url);
};

watch([method, operator], () => load());
watch(dateFrom, () => load());
watch(dateTo, () => load());
watch(query, () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(load, 280);
});
watch(currentLang, () => load());

onMounted(load);

defineExpose({ reload: load });
</script>
