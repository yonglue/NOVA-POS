<!-- src/components/pos/PosHistoryModal.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="tExt.title"
    size="standard"
    panel-class="!h-[720px] !w-[95vw] !max-w-[1280px] !max-h-[90vh]"
    body-class="p-0 overflow-hidden"
    data-testid="pos-history-modal"
    @update:visible="$emit('update:visible', $event)"
    @close="$emit('close')"
  >
    <div class="flex h-full min-h-0 flex-col">
      <!-- 工具栏 (搜索与日期) -->
      <div
        data-testid="pos-history-modal"
        class="p-6 border-b border-line/60 bg-surface/40 shrink-0 flex flex-wrap gap-4 items-center"
      >
        <div class="relative flex-1 min-w-[200px]">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="$tv('Buscar Nro. / Cliente...')"
            class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-2.5 text-xs outline-none focus:border-accent font-bold text-primary transition-colors"
          />
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <BaseDateRange
            v-model:start-date="startDate"
            v-model:end-date="endDate"
          />
          <button type="button" class="h-9 rounded-lg border border-line bg-surface px-3 text-xs font-bold text-secondary transition-colors hover:border-accent hover:text-accent" @click="setDateToday">{{ $tv("Hoy") }}</button>
          <button type="button" class="h-9 rounded-lg border border-line bg-surface px-3 text-xs font-bold text-secondary transition-colors hover:border-accent hover:text-accent" @click="setDateAll">{{ $tv("Todo") }}</button>
        </div>
      </div>

      <!-- 状态 Tabs -->
      <div
        class="px-6 py-3 border-b border-line/60 bg-surface/30 flex items-center gap-2 shrink-0"
      >
        <AppSegmented v-model="statusFilter" :items="statusSegments" size="lg" />
      </div>

      <!-- 汇总：用四个信息块展示，扫一眼就能判断当天经营情况 -->
      <div
        class="grid shrink-0 grid-cols-2 gap-3 border-b border-line/60 bg-surface/40 px-6 py-3 xl:grid-cols-4"
        data-testid="pos-history-summary"
      >
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Ventas netas") }}</p>
          <p class="mt-1 font-mono text-xl font-black text-success">{{ formatMoney(orderSummary.netAmount) }}</p>
          <p class="mt-0.5 text-[10px] font-bold text-muted">{{ orderSummary.total }} {{ $tv("pedidos") }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Ticket promedio") }}</p>
          <p class="mt-1 font-mono text-xl font-black text-primary">{{ formatMoney(orderSummary.averageTicket) }}</p>
          <p class="mt-0.5 text-[10px] font-bold text-muted">{{ orderSummary.units }} {{ $tv("unidades") }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Devuelto") }}</p>
          <p class="mt-1 font-mono text-xl font-black" :class="orderSummary.refundedAmount > 0 ? 'text-warning' : 'text-muted'">{{ formatMoney(orderSummary.refundedAmount) }}</p>
          <p class="mt-0.5 text-[10px] font-bold text-muted">{{ orderSummary.refundedCount }} {{ $tv("devoluciones") }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface p-3">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ fiscalModeEnabled ? $tv("Facturación") : $tv("Estado") }}</p>
          <p class="mt-1 text-sm font-black" :class="fiscalModeEnabled ? 'text-accent' : 'text-primary'">
            {{ fiscalModeEnabled ? `${orderSummary.fiscal} / ${orderSummary.internal}` : $tv("Historial activo") }}
          </p>
          <p class="mt-0.5 text-[10px] font-bold text-muted">{{ fiscalModeEnabled ? $tv("Fiscales / internas") : $tv("Consulta y reimpresión") }}</p>
        </div>
      </div>
      <!-- 列表区 -->
      <div
        class="min-h-0 flex-1 overflow-y-auto p-6 bg-surface/20 space-y-3"
      >
        <div
          v-for="order in filteredOrders"
          :key="order.dbId"
          :class="[
            'p-4 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-2xs',
            order.status === 'REFUNDED'
              ? 'bg-surface-raised/50 border-line opacity-60'
              : 'bg-surface/90 border-line/80 hover:bg-surface',
          ]"
        >
          <!-- 左侧：订单基础信息 -->
          <div class="flex-1 min-w-0 flex flex-col gap-1.5">
            <div class="flex items-center gap-2 flex-wrap">
              <span
                :class="[
                  'font-mono font-bold text-sm',
                  order.status === 'REFUNDED' ? 'text-muted line-through' : 'text-accent'
                ]"
              >
                {{ order.orderId }}
              </span>
              <span
                v-if="payBadge(order)"
                :class="['px-2 py-0.5 text-[10px] font-black rounded border', payBadge(order).cls]"
              >
                {{ payBadge(order).label }}
              </span>
              <span class="text-sm font-bold text-primary truncate">
                {{ ["Cliente general", "Cliente General", "Consumidor final"].includes(order.clientName) ? $tv("Cliente general") : order.clientName }}
              </span>
              <span
                v-if="fiscalModeEnabled && order.billing_status === 'PENDING'"
                class="rounded border border-warning/40 bg-warning/10 px-2 py-0.5 text-[10px] font-black text-warning"
              >
                {{ $tv("Factura pendiente") }}
              </span>
              <span
                v-else-if="fiscalModeEnabled && order.billing_status === 'INVOICED_LATER'"
                class="rounded border border-success/40 bg-success/10 px-2 py-0.5 text-[10px] font-black text-success"
              >
                {{ $tv("Factura emitida") }}
              </span>
              <span
                v-if="order.status === 'REFUNDED'"
                class="px-2 py-0.5 bg-danger/15 text-danger text-[10px] font-black rounded border border-danger"
              >
                {{ $tv("Descargado") }}
              </span>
            </div>
            
            <div class="text-[11px] text-muted font-mono flex items-center gap-2">
              <span>{{ order.time }}</span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>{{ $tv("Operador") }}: <span class="font-bold text-secondary">{{ order.operator || 'Admin' }}</span></span>
            </div>

            <div
              v-if="order.payment_status && order.payment_status !== 'PAID'"
              class="text-[11px] font-mono flex items-center gap-2 text-muted"
            >
              <span>{{ $tv("Abonado") }}: <span class="font-bold text-secondary">{{ formatMoney(order.paid_amount_usd || 0) }}</span></span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>
                {{ $tv("Saldo") }}: <span class="font-bold text-warning">{{ formatMoney(Math.max(0, (order.totalUsd || 0) - (order.paid_amount_usd || 0) - refundedAmount(order))) }}</span>
              </span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>
                {{ $tv("Vence") }}: <span class="font-bold text-secondary">{{ order.due_date || "-" }}</span>
              </span>
            </div>
            
            <div class="flex min-w-0 items-center gap-2 text-xs text-secondary">
              <span class="shrink-0 rounded-md bg-surface-muted px-2 py-0.5 text-[10px] font-black text-muted">
                {{ order.items?.length || 0 }} {{ $tv("líneas") }} · {{ orderItemUnits(order) }} {{ $tv("uds.") }}
              </span>
              <span class="min-w-0 truncate" :title="order.items.map(i => `${i.name} (x${i.quantity})`).join(' · ')">
                {{ order.items?.map((item) => `${item.name} (x${item.quantity})`).join(" · ") || $tv("Sin detalles") }}
              </span>
            </div>
          </div>

          <!-- 右侧：金额与操作 -->
          <div class="flex flex-row md:flex-col items-center md:items-end justify-between md:justify-center gap-3 shrink-0 md:w-[360px]">
            <div class="flex flex-col items-start md:items-end">
              <div
                :class="[
                  'text-base font-black font-mono',
                  order.status === 'REFUNDED' ? 'text-muted line-through' : 'text-success'
                ]"
              >
                {{ formatMoney(order.status === 'REFUNDED' ? order.totalUsd : netOrderTotal(order)) }}
              </div>
              <div v-if="refundedAmount(order) > 0" class="text-[11px] font-mono text-muted">
                <span v-if="order.status !== 'REFUNDED'">{{ $tv("Bruto") }} {{ formatMoney(order.totalUsd) }} · </span>
                {{ $tv("Devuelto") }} <span class="font-bold text-warning">{{ formatMoney(refundedAmount(order)) }}</span>
              </div>
              <div class="text-[10px] text-muted font-bold uppercase">
                {{ getPaymentMethodLabel(order.paymentMethod) }}
              </div>
            </div>
            
            <div class="flex flex-wrap items-center justify-end gap-2">
              <template v-if="isWholesale">
                <AppButton
                  variant="secondary"
                  size="lg"
                  data-testid="pos-preview-a4-btn"
                  :icon="FileText"
                  @click.stop="$emit('preview', order)"
                >
                  {{ $tv("Ver A4") }}
                </AppButton>
                <AppButton
                  variant="secondary"
                  size="lg"
                  data-testid="pos-reprint-a4-btn"
                  :icon="Printer"
                  @click.stop="$emit('reprint', order)"
                >
                  {{ $tv("Imprimir A4") }}
                </AppButton>
              </template>
              <template v-else>
                <AppButton
                  variant="secondary"
                  size="lg"
                  data-testid="pos-preview-thermal-btn"
                  :icon="Eye"
                  @click.stop="$emit('thermal-preview', order)"
                >
                  {{ $tv("Ver ticket") }}
                </AppButton>
                <AppButton
                  variant="secondary"
                  size="lg"
                  data-testid="pos-reprint-thermal-btn"
                  :icon="Receipt"
                  @click.stop="$emit('thermal', order)"
                >
                  {{ $tv("Reimprimir") }}
                </AppButton>
              </template>
              <AppButton
                v-if="canRefund && order.status !== 'REFUNDED'"
                variant="danger-soft"
                size="lg"
                write-action
                :icon="Undo2"
                @click.stop="$emit('return', order)"
              >
                {{ $tv("Devolver") }}
              </AppButton>
              <span
                v-else-if="order.status === 'REFUNDED'"
                class="inline-flex h-10 items-center gap-2 rounded-md border border-line bg-surface-muted px-3 text-xs font-bold text-muted"
                :title="$tv('Ya descargado')"
              >
                <CheckCircle2 :size="16" /> {{ $tv("Devuelto") }}
              </span>
            </div>
          </div>
        </div>
        <AppEmptyState
          v-if="filteredOrders.length === 0"
          :icon="History"
          :title="
            startDate
              ? `${startDate} ~ ${endDate} · ${tExt.emptyDateMsg}`
              : tExt.emptyAllMsg
          "
          :description="tExt.emptyHint"
        />
      </div>
    </div>

      <template #footer-meta>
        <span class="text-xs text-muted font-bold"
          >{{ $tv("Encontrados") }}
          <strong class="text-primary">{{ filteredOrders.length }}</strong>
          {{ $tv("pedidos") }}</span
        >
      </template>

      <template #footer>
        <AppButton variant="secondary" size="lg" @click="$emit('close')">{{ $tv('Cerrar') }}</AppButton>
      </template>
    </BaseModal>
</template>

<script setup>
import { ref, computed } from "vue";
import { History, Search, FileText, Printer, Receipt, Eye, Undo2, CheckCircle2 } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import AppEmptyState from "../ui/AppEmptyState.vue";
import AppSegmented from "../ui/AppSegmented.vue";

import { useI18n, localize } from "../../composables/useI18n";
import { formatMoney } from "../../utils/money";
import ConfirmDialog from "../ConfirmDialog.vue";

const statusSegments = computed(() => [
  { value: "ALL", label: localize("Todo") },
  { value: "COMPLETED", label: localize("Ventas Normales") },
  { value: "REFUNDED", label: localize("Devuelta al inventario") },
]);

const props = defineProps({
  visible: Boolean,
  orders: Array,
  canRefund: { type: Boolean, default: true },
  mode: { type: String, default: "detal" },
  fiscalModeEnabled: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "reprint", "return", "preview", "thermal", "thermal-preview"]);

const isWholesale = computed(() => props.mode === "wholesale");

const { t } = useI18n();

const tExt = computed(() => {
  return localize({
    title: props.fiscalModeEnabled ? "Historial de facturas" : "Historial de ventas",
    searchPlaceholder: "Buscar por N° de factura o cliente…",
    todayBtn: "Hoy",
    allBtn: "Todo el Historial",
    btnReprint: "Reimprimir",
    btnReturn: "Devolver al inventario",
    emptyDateMsg: "No hay facturas en esta fecha",
    emptyAllMsg: "Aún no hay facturas",
    emptyHint: "Las facturas del período aparecerán aquí.",
    found: "Encontradas",
    orders: "facturas",
    btnClose: "Cerrar",
    confirmReturnMsg:
      "¿Devolver estos productos al inventario? El stock se actualizará de inmediato.",
  });
});

// 支付方式翻译
const getPaymentMethodLabel = (method) => {
  if (!method) return "-";
  const m = String(method).toUpperCase();
  if (m.includes("CASH_USD")) return "Efectivo USD";
  if (m.includes("CASH_BS")) return "Efectivo Bs.";
  if (m.includes("PAGO_MOVIL")) return localize("Pago Móvil");
  if (m.includes("CARD_POS")) return localize("Punto de Venta");
  if (m.includes("MIXTO") || m.includes("MIX")) return "Pago Mixto";
  if (m.includes("ZELLE")) return "Zelle";
  if (m.includes("TRANSFER")) return "Transferencia";
  return method;
};

// 后端订单 time 字段用委内瑞拉时区，前端默认日期必须同源，
// 否则在 UTC 00:00-04:00（委内瑞拉 20:00-24:00）期间，刚下的单会被默认筛选过滤掉。
const _VE_DATE = { timeZone: "America/Caracas" };
const _todayVE = () => new Date().toLocaleDateString("en-CA", _VE_DATE);
const todayStr = _todayVE();
const searchQuery = ref("");

// 退货确认状态

const startDate = ref(_todayVE());
const endDate = ref(_todayVE());
const statusFilter = ref("ALL");

const setDateToday = () => {
  const today = _todayVE();
  startDate.value = today;
  endDate.value = today;
};
const setDateAll = () => {
  startDate.value = "";
  endDate.value = "";
};

const refundedAmount = (order) =>
  Math.max(0, Number(order.refundedAmountUsd ?? order.refunded_amount_usd ?? 0));
const netOrderTotal = (order) =>
  Math.max(0, Number(order.totalUsd || order.total_usd || 0) - refundedAmount(order));

/** 付款状态徽章：现结/部分/全赊/逾期，全站统一四色。 */
const payBadge = (order) => {
  if (order.status === "REFUNDED") return null;
  if (order.refund_status === "PARTIAL") {
    return { label: localize("Parcialmente devuelto"), cls: "bg-warning/15 text-warning border-warning/40" };
  }
  const status = String(order.payment_status || "").toUpperCase();
  const due = order.due_date || "";
  const owed = Number(order.totalUsd || order.total_usd || 0) -
    Number(order.paid_amount_usd || 0);
  const overdueDays = due && owed > 0.009 ? daysBetween(due, todayStr) : 0;
  if (overdueDays > 0) {
    return { label: `${localize("Vencido")} ${overdueDays}d`, cls: "bg-danger/15 text-danger border-danger/40" };
  }
  if (status === "UNPAID") return { label: localize("Sin pago"), cls: "bg-sky-500/10 text-sky-600 border-sky-500/30" };
  if (status === "PARTIAL") return { label: localize("Parcial"), cls: "bg-warning/15 text-warning border-warning/40" };
  if (status === "PAID") return { label: localize("Pagado"), cls: "bg-success/12 text-success border-success/35" };
  return null;
};

const daysBetween = (fromDate, toDate) => {
  const a = new Date(`${fromDate}T12:00:00`);
  const b = new Date(`${toDate}T12:00:00`);
  return Math.round((b - a) / 86400000);
};

const isFiscalOrder = (order) =>
  order.document_kind === "FISCAL_INVOICE" ||
  order.document_kind === "FISCAL" ||
  ["INVOICED", "INVOICED_LATER"].includes(order.billing_status);

const orderItemUnits = (order) =>
  (order.items || []).reduce((sum, item) => sum + Number(item.quantity || 0), 0);

const orderSummary = computed(() => {
  const rows = filteredOrders.value;
  const activeRows = rows.filter((order) => order.status !== "REFUNDED");
  const fiscalRows = rows.filter(isFiscalOrder);
  const refundedRows = rows.filter((order) => order.status === "REFUNDED");
  const fiscalAmount = fiscalRows
    .filter((order) => order.status !== "REFUNDED")
    .reduce((sum, order) => sum + netOrderTotal(order), 0);
  const netAmount = activeRows.reduce((sum, order) => sum + netOrderTotal(order), 0);
  const refundedTotal = rows.reduce((sum, order) => sum + refundedAmount(order), 0);
  const units = activeRows.reduce((sum, order) => sum + orderItemUnits(order), 0);
  return {
    total: rows.length,
    active: activeRows.length,
    fiscal: fiscalRows.length,
    internal: rows.length - fiscalRows.length,
    fiscalAmount,
    netAmount,
    refundedAmount: refundedTotal,
    refundedCount: refundedRows.length,
    units,
    averageTicket: activeRows.length ? netAmount / activeRows.length : 0,
  };
});

const filteredOrders = computed(() => {
  let result = props.orders || [];

  if (searchQuery.value) {
    const q = searchQuery.value.toUpperCase();
    result = result.filter(
      (o) =>
        (o.orderId && o.orderId.toUpperCase().includes(q)) ||
        (o.clientName && o.clientName.toUpperCase().includes(q)),
    );
  }

  if (startDate.value) {
    result = result.filter(
      (o) => o.time && o.time.slice(0, 10) >= startDate.value,
    );
  }
  if (endDate.value) {
    result = result.filter(
      (o) => o.time && o.time.slice(0, 10) <= endDate.value,
    );
  }

  if (statusFilter.value === "COMPLETED") {
    result = result.filter((o) => o.status !== "REFUNDED");
  } else if (statusFilter.value === "REFUNDED") {
    result = result.filter((o) => o.status === "REFUNDED");
  }

  return result;
});


import ActionButton from "../ui/ActionButton.vue";
import BaseDateRange from "../ui/BaseDateRange.vue";
</script>
