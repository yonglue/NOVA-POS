<template>
  <BaseModal
    :visible="visible"
    :title="detailTitle"
    size="lg"
    :z-index="300"
    body-class="p-0"
    @update:visible="(v) => emit('update:visible', v)"
    @close="close"
  >
    <div v-if="data" class="max-h-[68vh] space-y-3 overflow-y-auto p-4 text-xs sm:p-5">
      <!-- 类型 / 来源 / 状态 -->
      <div class="flex flex-wrap items-center gap-1.5">
        <span
          class="rounded px-1.5 py-0.5 text-[10px] font-medium"
          :class="typeBadgeClass"
        >
          {{ typeLabel }}
        </span>
        <span
          v-if="data.source_scope"
          class="rounded px-1.5 py-0.5 text-[10px] font-medium"
          :class="scopeBadgeClass(data.source_scope)"
        >
          {{ scopeLabel(data.source_scope) }}
        </span>
        <span
          v-if="statusLabel"
          class="rounded px-1.5 py-0.5 text-[10px] font-medium"
          :class="statusBadgeClass"
        >
          {{ statusLabel }}
        </span>
        <span
          v-if="kind === 'quote' && data.converted_order_no"
          class="rounded bg-success/10 px-1.5 py-0.5 text-[10px] font-medium text-success"
        >
          → {{ data.converted_order_no }}
        </span>
      </div>

      <!-- 基础信息 -->
      <div
        v-if="metaItems.length"
        class="grid grid-cols-2 gap-x-3 gap-y-2 rounded-xl border border-line bg-surface-raised p-3 sm:grid-cols-3"
      >
        <div v-for="item in metaItems" :key="item.label" class="min-w-0">
          <div class="text-[10px] text-muted">{{ item.label }}</div>
          <div class="mt-0.5 truncate text-[11px] font-medium text-primary" :title="item.value">
            {{ item.value }}
          </div>
        </div>
      </div>

      <!-- 金额摘要 -->
      <div v-if="amountItems.length" class="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div
          v-for="item in amountItems"
          :key="item.label"
          class="rounded-xl border border-line bg-surface-raised px-3 py-2"
        >
          <div class="truncate text-[10px] text-muted">{{ item.label }}</div>
          <div
            class="mt-0.5 truncate font-mono text-sm font-bold tabular-nums"
            :class="item.className || 'text-primary'"
            :title="item.value"
          >
            {{ item.value }}
          </div>
        </div>
      </div>

      <!-- 商品明细（销售单 / 报价单） -->
      <div v-if="kind === 'order' || kind === 'quote'">
        <div class="mb-1.5 flex items-center justify-between">
          <span class="text-[11px] font-semibold text-secondary">{{ localize("Productos") }}</span>
          <span class="rounded bg-surface-muted px-1.5 py-0.5 text-[10px] tabular-nums text-muted">
            {{ items.length }}
          </span>
        </div>
        <div v-if="items.length" class="overflow-hidden rounded-xl border border-line">
          <BaseTable
            embedded
            :columns="itemColumns"
            :data="itemRows"
            row-key="__key"
            min-width="min-w-[460px]"
            :sticky-first-column="false"
            :empty-text="localize('Sin líneas')"
          >
            <template #cell-product="{ row: it }">
              <div class="font-mono text-[10px] text-muted">{{ it.code || "-" }}</div>
              <div class="mt-0.5 text-primary">{{ it.name || "-" }}</div>
            </template>
            <template #cell-quantity="{ row: it }">
              {{ fmtQty(it.quantity) }} {{ it.unit_code || "u" }}
            </template>
            <template #cell-price_usd="{ row: it }">
              {{ fmtUsd(it.price_usd) }}
            </template>
            <template #cell-subtotal_usd="{ row: it }">
              {{ fmtUsd(it.subtotal_usd) }}
            </template>
          </BaseTable>
        </div>
        <div v-else class="rounded-xl border border-line px-3 py-6 text-center text-[11px] text-muted">
          {{ localize("Sin líneas") }}
        </div>
      </div>

      <!-- 客户回款冲抵的单据 -->
      <div v-if="kind === 'repayment'" class="rounded-xl border border-line bg-surface-raised p-3">
        <div class="mb-2 text-[11px] font-semibold text-secondary">{{ localize("Facturas") }}</div>
        <div v-if="invoiceList.length" class="flex flex-wrap gap-1.5">
          <span
            v-for="no in invoiceList"
            :key="no"
            class="rounded-lg border border-line bg-surface px-2 py-1 font-mono text-[11px] text-primary"
          >
            {{ no }}
          </span>
        </div>
        <div v-else class="text-[11px] text-muted">-</div>
      </div>
    </div>

    <template #footer>
      <button
        type="button"
        class="rounded-lg border border-line-strong bg-surface px-3 py-1.5 text-xs font-medium text-secondary hover:bg-surface-muted hover:text-primary"
        @click="close"
      >
        {{ localize("Cerrar") }}
      </button>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import { formatBsAmount, formatMoney, formatNumber } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  detail: { type: Object, default: null },
});
const emit = defineEmits(["update:visible"]);

const kind = computed(() => props.detail?.type || "");
const data = computed(() => props.detail?.data || null);

const detailTitle = computed(() => {
  const d = data.value;
  if (!d) return "";
  if (kind.value === "order") return d.order_no || localize("Venta");
  if (kind.value === "quote") return d.quotation_no || localize("Cotización");
  if (kind.value === "refund") return `${localize("Devolución")} · ${d.order_no || ""}`;
  if (kind.value === "repayment") return `${localize("Abono")} · ${d.reference_no || `AB-${d.id}`}`;
  return "";
});

const typeLabel = computed(() => {
  if (kind.value === "order") return localize("Venta");
  if (kind.value === "quote") return localize("Cotización");
  if (kind.value === "refund") return localize("Devolución");
  if (kind.value === "repayment") return localize("Abono");
  return "";
});

const typeBadgeClass = computed(() => {
  if (kind.value === "order") return "bg-success/10 text-success";
  if (kind.value === "quote") return "bg-info/10 text-info";
  if (kind.value === "refund") return "bg-danger/10 text-danger";
  return "bg-info/10 text-info";
});

const statusLabel = computed(() => {
  const d = data.value;
  if (!d) return "";
  if (kind.value === "order") {
    return [d.status, d.payment_status].filter(Boolean).join(" · ");
  }
  if (kind.value === "quote") {
    return d.status === "CONVERTED" ? localize("Convertida") : localize("Cotización");
  }
  return "";
});

const statusBadgeClass = computed(() => {
  const d = data.value;
  if (kind.value === "quote") {
    return d?.status === "CONVERTED" ? "bg-success/10 text-success" : "bg-info/10 text-info";
  }
  if (kind.value === "order") {
    return d?.status === "REFUNDED" ? "bg-danger/10 text-danger" : "bg-success/10 text-success";
  }
  return "bg-surface-muted text-secondary";
});

function scopeLabel(key) {
  if (key === "fiscal") return localize("Facturación");
  if (key === "mayor") return localize("Mayor");
  if (key === "detal") return localize("Detal");
  return localize("Tienda");
}
function scopeBadgeClass(key) {
  if (key === "fiscal") return "bg-accent/10 text-accent";
  if (key === "mayor") return "bg-wholesale/10 text-wholesale";
  if (key === "detal") return "bg-info/10 text-info";
  return "bg-surface-muted text-secondary";
}

function fmtNum(val) {
  return formatNumber(Number(val || 0), 2);
}
function fmtUsd(val) {
  const n = Number(val || 0);
  return n < 0 ? `-${formatMoney(Math.abs(n))}` : formatMoney(n);
}
function fmtRate(val) {
  return formatNumber(Number(val || 0), 4);
}
function fmtQty(val) {
  const n = Number(val || 0);
  return Number.isInteger(n) ? String(n) : formatNumber(n, 3);
}

const metaItems = computed(() => {
  const d = data.value;
  if (!d) return [];
  let rows = [];
  if (kind.value === "order") {
    rows = [
      { label: localize("Fecha"), value: d.created_at || "" },
      { label: localize("Cliente"), value: d.client_name || "" },
      { label: localize("Operador"), value: d.operator || "" },
      { label: localize("Origen"), value: scopeLabel(d.source_scope) },
      { label: localize("Método"), value: d.payment_method || "" },
      { label: localize("Tasa BCV"), value: d.bcv_rate ? fmtRate(d.bcv_rate) : "" },
    ];
  } else if (kind.value === "quote") {
    rows = [
      { label: localize("Fecha"), value: d.created_at || "" },
      { label: localize("Cliente"), value: d.client_name || "" },
      { label: localize("Operador"), value: d.operator || "" },
      { label: localize("Estado"), value: d.status === "CONVERTED" ? localize("Convertida") : localize("Cotización") },
      { label: localize("Tasa BCV"), value: d.bcv_rate ? fmtRate(d.bcv_rate) : "" },
      ...(d.converted_order_no
        ? [{ label: localize("Orden"), value: d.converted_order_no }]
        : []),
    ];
  } else if (kind.value === "refund") {
    rows = [
      { label: localize("Fecha"), value: d.created_at || "" },
      { label: localize("Orden"), value: d.order_no || "" },
      { label: localize("Cliente"), value: d.client_name || "" },
      { label: localize("Origen"), value: scopeLabel(d.source_scope) },
      { label: localize("Canal"), value: d.refund_method || "" },
      { label: localize("Operador"), value: d.created_by || "" },
      { label: localize("Referencia"), value: d.refund_reference || "" },
    ];
  } else if (kind.value === "repayment") {
    rows = [
      { label: localize("Fecha"), value: d.created_at || "" },
      { label: localize("Cliente"), value: d.client_name || "" },
      { label: localize("Método"), value: d.payment_method || "" },
      { label: localize("Referencia"), value: d.reference_no || "" },
      { label: localize("Operador"), value: d.operator || "" },
      {
        label: localize("Moneda orig."),
        value: `${d.original_currency || "USD"} ${fmtNum(d.original_amount)}`,
      },
      { label: localize("Tasa BCV"), value: d.bcv_rate ? fmtRate(d.bcv_rate) : "" },
      { label: localize("Notas"), value: d.notes || "" },
    ];
  }
  return rows.filter((r) => r.value && r.value !== "-");
});

const amountItems = computed(() => {
  const d = data.value;
  if (!d) return [];
  if (kind.value === "order") {
    // 已整单退款的赊销单，欠款已冲回，不应再显示“Crédito”。
    const credit =
      d.status === "REFUNDED"
        ? 0
        : Math.max(0, Number(d.total_usd || 0) - Number(d.paid_at_sale_usd || 0));
    const gross = Number(d.gross_amount_usd || 0);
    const discount = Number(d.discount_amount_usd || 0);
    const discountPct = Number(d.client_discount_percent || 0);
    const discountRows =
      discount > 0.005
        ? [
            ...(gross > 0 ? [{ label: localize("Bruto"), value: fmtUsd(gross) }] : []),
            {
              label: `${localize("Descuento")}${discountPct > 0 ? ` (${formatNumber(discountPct, 2)}%)` : ""}`,
              value: `-${fmtUsd(discount)}`,
              className: "text-warning",
            },
          ]
        : [];
    return [
      ...discountRows,
      { label: localize("Base"), value: fmtUsd(d.base_amount_usd) },
      { label: localize("IVA"), value: fmtUsd(d.tax_amount_usd) },
      { label: localize("IGTF"), value: fmtUsd(d.igtf_amount_usd) },
      { label: localize("Total"), value: fmtUsd(d.total_usd), className: "text-primary" },
      { label: localize("Cobrado"), value: fmtUsd(d.paid_at_sale_usd), className: "text-info" },
      ...(credit > 0
        ? [{ label: localize("Crédito"), value: fmtUsd(credit), className: "text-warning" }]
        : []),
    ];
  }
  if (kind.value === "quote") {
    return [
      { label: localize("Total USD"), value: fmtUsd(d.total_usd) },
      { label: localize("Total Bs"), value: formatBsAmount(d.total_bs) },
    ];
  }
  if (kind.value === "refund") {
    return [
      { label: localize("Devolución"), value: fmtUsd(d.refund_amount_usd), className: "text-danger" },
      { label: localize("Base"), value: fmtUsd(d.refund_base_usd) },
      { label: localize("Efectivo dev."), value: fmtUsd(d.returned_paid_usd), className: "text-secondary" },
      ...(Number(d.reversed_debt_usd || 0) > 0
        ? [{ label: localize("Crédito"), value: fmtUsd(d.reversed_debt_usd), className: "text-warning" }]
        : []),
    ];
  }
  if (kind.value === "repayment") {
    return [
      { label: localize("Equiv. USD"), value: fmtUsd(d.amount_usd), className: "text-info" },
      {
        label: localize("Original"),
        value: `${d.original_currency || "USD"} ${fmtNum(d.original_amount)}`,
      },
    ];
  }
  return [];
});

const items = computed(() => {
  if (kind.value !== "order" && kind.value !== "quote") return [];
  return Array.isArray(data.value?.items) ? data.value.items : [];
});

const invoiceList = computed(() =>
  Array.isArray(data.value?.orders) ? data.value.orders : []
);

const itemColumns = computed(() => [
  { key: "product", label: localize("Productos"), headerClass: "px-3", cellClass: "px-3" },
  {
    key: "quantity",
    label: localize("Cant."),
    align: "right",
    headerClass: "px-3",
    cellClass: "px-3 whitespace-nowrap font-mono tabular-nums text-secondary",
  },
  {
    key: "price_usd",
    label: localize("Precio"),
    align: "right",
    headerClass: "px-3",
    cellClass: "px-3 whitespace-nowrap font-mono tabular-nums text-secondary",
  },
  {
    key: "subtotal_usd",
    label: localize("Subtotal"),
    align: "right",
    headerClass: "px-3",
    cellClass: "px-3 whitespace-nowrap font-mono font-semibold tabular-nums text-primary",
  },
]);

const itemRows = computed(() =>
  items.value.map((it, idx) => ({ ...it, __key: it.id ?? `line-${idx}` })),
);

function close() {
  emit("update:visible", false);
}
</script>