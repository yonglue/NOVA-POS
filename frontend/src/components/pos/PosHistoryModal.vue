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
        class="p-6 border-b border-line/60 bg-surface/40 shrink-0 flex flex-wrap gap-4 items-center"
      >
        <div class="relative flex-1 min-w-[200px]">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            ref="searchInputRef"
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

      <!-- 列表区 -->
      <div
        ref="listRef"
        class="min-h-0 flex-1 overflow-y-auto p-6 bg-surface/20 space-y-3"
      >
        <div
          v-for="(order, index) in filteredOrders"
          :key="order.dbId"
          :data-active="activeIndex === index"
          :data-testid="`pos-history-order-${order.dbId}`"
          :class="[
            'p-4 rounded-xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-2xs',
            order.status === 'REFUNDED'
              ? 'bg-surface-raised/50 border-line opacity-60'
              : 'bg-surface/90 border-line/80 hover:bg-surface',
            activeIndex === index ? 'border-accent bg-accent/5 ring-1 ring-accent/40' : '',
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
                Devolución
              </span>
            </div>
            
            <div class="text-[11px] text-muted font-mono flex items-center gap-2">
              <span>{{ order.time }}</span>
              <span class="w-1 h-1 rounded-full bg-line-strong"></span>
              <span>{{ $tv("Operador") }}: <span class="font-bold text-secondary">{{ order.operator || 'Admin' }}</span></span>
            </div>

            <div
              v-if="order.paymentReference || order.pagoMovilReference"
              class="text-[11px] text-muted font-mono flex flex-wrap items-center gap-2"
            >
              <span>
                {{ $tv("Nro. Referencia") }}:
                <span class="font-bold text-secondary">{{ order.paymentReference || order.pagoMovilReference }}</span>
              </span>
              <span
                v-if="order.pagoMovilVerified"
                class="rounded border border-success/40 bg-success/10 px-2 py-0.5 text-[10px] font-black text-success"
              >
                {{ $tv("Verificado por caja") }}<template v-if="order.pagoMovilVerifiedBy"> · {{ order.pagoMovilVerifiedBy }}</template>
              </span>
              <span
                v-else-if="orderHasPagoMovil(order)"
                class="rounded border border-warning/40 bg-warning/10 px-2 py-0.5 text-[10px] font-black text-warning"
              >
                {{ $tv("Verificación pendiente") }}
              </span>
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
          <div class="flex flex-row md:flex-col items-center md:items-end justify-between md:justify-center gap-3 shrink-0 md:w-[400px]">
            <div class="flex flex-col items-start md:items-end">
              <div v-if="orderDiscount(order) > 0.005" class="text-[11px] font-mono text-muted">
                <template v-if="orderGross(order) > 0">
                  {{ $tv("Bruto") }} {{ formatMoney(orderGross(order)) }} ·
                </template>
                {{ $tv("Descuento") }}<template v-if="orderDiscountPercent(order) > 0"> ({{ formatNumber(orderDiscountPercent(order), 2) }}%)</template>
                <span class="font-bold text-warning">-{{ formatMoney(orderDiscount(order)) }}</span>
              </div>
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
              <template v-if="fiscalCheckout || isFiscalOrder(order)">
                <span
                  data-testid="pos-fiscal-reprint-hint"
                  class="inline-flex min-h-9 items-center rounded-md border border-line bg-surface-muted px-3 text-[11px] font-bold text-muted"
                >
                  {{ $tv("Factura fiscal: reimprima desde Facturas emitidas") }}
                </span>
              </template>
              <template v-else>
                <!-- A4 只属于 Mayor（批发）历史；Detal 历史只留 80mm 小票入口。 -->
                <template v-if="isWholesale">
                  <AppButton
                    variant="secondary"
                    size="lg"
                    data-testid="pos-preview-a4-btn"
                    :icon="FileText"
                    :loading="printingA4"
                    :disabled="printingA4"
                    @click.stop="$emit('preview', order)"
                  >
                    {{ $tv("Ver A4") }}
                  </AppButton>
                  <AppButton
                    variant="secondary"
                    size="lg"
                    data-testid="pos-reprint-a4-btn"
                    :icon="Printer"
                    :loading="printingA4"
                    :disabled="printingA4"
                    @click.stop="$emit('reprint', order)"
                  >
                    {{ $tv("Imprimir A4") }}
                  </AppButton>
                </template>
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
                  {{ $tv("Reimprimir ticket") }}
                </AppButton>
              </template>
              <AppButton
                v-if="order.status !== 'REFUNDED'"
                variant="secondary"
                size="lg"
                data-testid="pos-reorder-btn"
                :icon="RotateCcw"
                @click.stop="$emit('reorder', order)"
              >
                {{ $tv("Agregar al carrito") }}
              </AppButton>
              <AppButton
                v-if="canRefund && order.status !== 'REFUNDED'"
                variant="danger-soft"
                size="lg"
                write-action
                data-testid="pos-refund-btn"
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
        <span class="flex items-center gap-3 text-xs text-muted font-bold">
          <span>
            {{ $tv("Encontrados") }}
            <strong class="text-primary">{{ filteredOrders.length }}</strong>
            {{ $tv("pedidos") }}
          </span>
          <span class="hidden sm:inline-flex items-center gap-1 rounded-md border border-line bg-surface-raised px-2 py-0.5 text-[10px] font-semibold text-muted">
            {{ $tv("↑↓ elegir · Enter abrir · F2 buscar") }}
          </span>
        </span>
      </template>

      <template #footer>
        <div class="flex w-full items-center justify-between gap-3">
          <span class="text-[11px] text-muted">
            {{ (orders || []).length }} / {{ total || (orders || []).length }} {{ $tv("pedidos") }}
          </span>
          <div class="flex items-center gap-2">
            <AppButton
              v-if="hasMoreOrders"
              variant="secondary"
              size="lg"
              data-testid="pos-history-load-more"
              :disabled="loadingMore"
              @click="$emit('load-more')"
            >
              {{ loadingMore ? $tv("Cargando…") : $tv("Cargar más") }}
            </AppButton>
            <AppButton variant="secondary" size="lg" @click="$emit('close')">{{ $tv('Cerrar') }}</AppButton>
          </div>
        </div>
      </template>
    </BaseModal>
</template>

<script setup>
import { ref, computed } from "vue";
import { History, Search, FileText, Printer, Receipt, Eye, Undo2, CheckCircle2, RotateCcw } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import AppEmptyState from "../ui/AppEmptyState.vue";
import AppSegmented from "../ui/AppSegmented.vue";

import { localize } from "../../composables/useI18n";
import { formatMoney, formatNumber } from "../../utils/money";
import { isFiscalOrder } from "../../utils/print/orderReceipt";

import { useListKeyboardNav } from "../../composables/useListKeyboardNav";

const statusSegments = computed(() => [
  { value: "ALL", label: localize("Todo") },
  { value: "COMPLETED", label: "Venta" },
  { value: "REFUNDED", label: "Devolución" },
]);

const props = defineProps({
  visible: Boolean,
  orders: Array,
  // 服务端分页：列表里只有已加载的那一页，total 是后端 X-Total-Count。
  total: { type: Number, default: 0 },
  loadingMore: { type: Boolean, default: false },
  canRefund: { type: Boolean, default: true },
  mode: { type: String, default: "detal" },
  fiscalModeEnabled: { type: Boolean, default: false },
  fiscalCheckout: { type: Boolean, default: false },
  onlyFiscalDocuments: { type: Boolean, default: false },
  printingA4: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "reprint", "return", "reorder", "preview", "thermal", "thermal-preview", "load-more"]);

const hasMoreOrders = computed(
  () => props.total > 0 && (props.orders?.length || 0) < props.total,
);

const isWholesale = computed(() => props.mode === "wholesale");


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
const searchInputRef = ref(null);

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
const orderHasPagoMovil = (order) => {
  const method = String(order?.paymentMethod || "").toUpperCase();
  const splits = order?.paymentSplits || order?.payment_splits || {};
  return (
    Number(splits?.pagoMovil || 0) > 0.005 ||
    method.includes("PAGO_MOVIL") ||
    Boolean(order?.pagoMovilReference)
  );
};
// 折扣三件套：历史接口返回 grossAmountUsd / discountAmountUsd / clientDiscountPercent。
const orderGross = (order) =>
  Number(order.grossAmountUsd ?? order.gross_amount_usd ?? 0);
const orderDiscount = (order) =>
  Number(order.discountAmountUsd ?? order.discount_amount_usd ?? 0);
const orderDiscountPercent = (order) =>
  Number(order.clientDiscountPercent ?? order.client_discount_percent ?? 0);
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
    Number(order.paid_amount_usd || 0) -
    refundedAmount(order);
  const overdueDays = due && owed > 0.009 ? daysBetween(due, todayStr) : 0;
  if (overdueDays > 0) {
    return { label: `${localize("Vencido")} ${overdueDays}d`, cls: "bg-danger/15 text-danger border-danger/40" };
  }
  if (status === "UNPAID") return { label: localize("Sin pago"), cls: "bg-info/10 text-info border-info/30" };
  if (status === "PARTIAL") return { label: localize("Parcial"), cls: "bg-warning/15 text-warning border-warning/40" };
  if (status === "PAID") return { label: localize("Pagado"), cls: "bg-success/12 text-success border-success/35" };
  return null;
};

const daysBetween = (fromDate, toDate) => {
  const a = new Date(`${fromDate}T12:00:00`);
  const b = new Date(`${toDate}T12:00:00`);
  return Math.round((b - a) / 86400000);
};

const orderItemUnits = (order) =>
  (order.items || []).reduce((sum, item) => sum + Number(item.quantity || 0), 0);

const filteredOrders = computed(() => {
  let result = props.orders || [];

  // 税控开票台的历史只留税控正单；POS 收银历史（含内部单）仍全部可见，
  // 否则 Detal 补打热敏票会整屏空列表。
  if (props.fiscalModeEnabled && props.onlyFiscalDocuments) {
    result = result.filter(isFiscalOrder);
  }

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

// 弹窗键盘口径与 Pendientes 一致：↑↓ 选行、Enter 预览、F2 回搜索框。
const previewOrder = (order) => {
  if (!order) return;
  if (props.fiscalCheckout || isFiscalOrder(order)) return;
  if (isWholesale.value) emit("preview", order);
  else emit("thermal-preview", order);
};
const { activeIndex, listRef } = useListKeyboardNav({
  isOpen: computed(() => props.visible),
  rows: filteredOrders,
  onEnter: previewOrder,
  searchRef: searchInputRef,
});



import BaseDateRange from "../ui/BaseDateRange.vue";
</script>
