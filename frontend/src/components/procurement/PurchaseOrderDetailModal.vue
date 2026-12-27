<template>
<!-- 订单详情弹窗 -->
<BaseModal
  :visible="isOrderModalVisible"
  :title="currentOrderDetail?.po_no || tExt.orderDetailTitle"
  size="2xl"
  body-class="p-3 sm:p-4"
  panel-class="max-h-[96vh]"
  @close="visible = false"
>
  <template v-if="currentOrderDetail" #header-actions>
    <StatusBadge :type="orderStatusTone(currentOrderDetail)">
      {{ orderStatusLabel(currentOrderDetail) }}
    </StatusBadge>
  </template>
  <div v-if="currentOrderDetail" class="space-y-4">
    <section class="rounded-xl border border-line bg-surface-raised/50 p-4">
      <div class="grid grid-cols-2 gap-x-6 gap-y-3 text-xs">
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailSupplier }}</p>
          <p class="mt-1 font-bold text-primary">{{ getSupplierName(currentOrderDetail.supplier_id) }}</p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailStatus }}</p>
          <p class="mt-1 font-bold" :class="orderStatusTextClass(currentOrderDetail)">
            {{ orderStatusLabel(currentOrderDetail) }}
          </p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailCreated }}</p>
          <p class="mt-1 font-mono text-secondary">{{ formatDate(currentOrderDetail.created_at) }}</p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailExpected }}</p>
          <p class="mt-1 font-mono" :class="isOrderOverdue(currentOrderDetail) ? 'font-bold text-danger' : 'text-secondary'">
            {{ currentOrderDetail.expected_date ? formatDate(currentOrderDetail.expected_date) : tExt.noExpectedDate }}
          </p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailTerms }}</p>
          <p class="mt-1 font-mono text-secondary">{{ currentOrderDetail.payment_terms_days ?? 0 }} {{ $tv("días") }}</p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.detailInvoice }}</p>
          <p class="mt-1 font-mono text-secondary">{{ currentOrderDetail.supplier_invoice_no || "—" }}</p>
        </div>
      </div>
      <div v-if="currentOrderDetail.notes" class="mt-4 border-t border-line/70 pt-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ tExt.detailNotes }}</p>
        <p class="mt-1 whitespace-pre-wrap text-xs leading-5 text-secondary">{{ currentOrderDetail.notes }}</p>
      </div>
    </section>

    <section class="rounded-xl border border-line bg-surface p-4">
      <div class="mb-3 flex items-center justify-between">
        <p class="text-xs font-bold uppercase tracking-wider text-muted">{{ tExt.receiveProgress }}</p>
        <span class="font-mono text-xs font-bold text-accent">{{ orderProgressPercent(currentOrderDetail) }}%</span>
      </div>
      <div class="h-2 overflow-hidden rounded-full bg-surface-muted">
        <div class="h-full rounded-full bg-accent transition-all duration-500" :style="{ width: orderProgressPercent(currentOrderDetail) + '%' }"></div>
      </div>
      <div v-if="canViewCost" class="mt-3 grid grid-cols-3 gap-3 text-xs">
        <div>
          <p class="text-muted">{{ tExt.detailOrderedAmount }}</p>
          <p class="mt-1 font-mono tabular-nums font-bold text-primary">{{ formatMoney(currentOrderDetail.total_amount_usd) }}</p>
        </div>
        <div>
          <p class="text-muted">{{ tExt.detailReceivedAmount }}</p>
          <p class="mt-1 font-mono tabular-nums font-bold text-success">{{ formatMoney(orderReceivedAmount(currentOrderDetail)) }}</p>
        </div>
        <div>
          <p class="text-muted">{{ tExt.detailPending }}</p>
          <p class="mt-1 font-mono tabular-nums font-bold text-warning">{{ formatMoney(orderPendingAmount(currentOrderDetail)) }}</p>
        </div>
      </div>
      <div v-if="canViewCost" class="mt-2 grid grid-cols-3 gap-3 text-[10px] text-muted">
        <div>
          <p>{{ tExt.baseLabel }}</p>
          <p class="mt-0.5 font-mono tabular-nums font-bold text-secondary">{{ formatMoney(currentOrderDetail.base_amount_usd || 0) }}</p>
        </div>
        <div>
          <p>{{ tExt.ivaLabel }}</p>
          <p class="mt-0.5 font-mono tabular-nums font-bold text-secondary">{{ formatMoney(currentOrderDetail.iva_amount_usd || 0) }}</p>
        </div>
        <div>
          <p>{{ tExt.igtfLabel }}</p>
          <p class="mt-0.5 font-mono tabular-nums font-bold text-secondary">{{ formatMoney(currentOrderDetail.igtf_amount_usd || 0) }}</p>
        </div>
      </div>
      <div v-else class="mt-3 text-xs text-muted">
        {{ parsedDetailItems.length }} SKUs · {{ orderProgressPercent(currentOrderDetail) }}%
      </div>
      <div v-if="canViewCost && orderReceivedAmount(currentOrderDetail) > 0" class="mt-4 grid grid-cols-3 gap-3 border-t border-line/70 pt-3 text-[11px]">
        <div>
          <p class="text-muted">{{ $tv("Pagado") }}</p>
          <p class="mt-1 font-mono tabular-nums font-bold text-success">{{ formatMoney(currentOrderDetail.paid_amount_usd || 0) }}</p>
        </div>
        <div>
          <p class="text-muted">{{ $tv("Saldo") }}</p>
          <p class="mt-1 font-mono font-bold" :class="orderUnpaidAmount(currentOrderDetail) > 0 ? 'text-warning' : 'text-success'">
            {{ formatMoney(orderUnpaidAmount(currentOrderDetail)) }}
          </p>
        </div>
        <div>
          <p class="text-muted">{{ $tv("Vencimiento") }}</p>
          <p class="mt-1 font-bold text-secondary">
            {{ orderPaymentStatusLabel(currentOrderDetail.payment_status) }}
            <span v-if="currentOrderDetail.due_date" class="font-mono font-normal text-muted">· {{ formatDate(currentOrderDetail.due_date) }}</span>
          </p>
        </div>
      </div>
    </section>

    <section>
      <div class="mb-2 flex items-center justify-between">
        <h4 class="text-sm font-bold text-primary">{{ tExt.detailLines }}</h4>
        <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ parsedDetailItems.length }} SKUs</span>
      </div>
      <div class="overflow-hidden rounded-xl border border-line">
        <BaseTable
          embedded
          class="text-xs"
          :columns="detailLineColumns"
          :data="detailLineRows"
          row-key="__key"
          min-width="min-w-[600px]"
          :sticky-first-column="false"
          :empty-text="localize('Sin líneas')"
        >
          <template #cell-name="{ row: item }">
            <p class="font-bold text-primary">{{ item.name }}</p>
            <p class="font-mono text-[10px] text-muted">{{ item.code }} · {{ item.brand || "GENERAL" }}</p>
          </template>
          <template #cell-quantity="{ row: item }">
            <span class="font-mono tabular-nums text-secondary">{{ formatQty(item.quantity) }}</span>
          </template>
          <template #cell-received="{ row: item }">
            <span class="font-mono font-bold text-success">{{ receivedQtyForItem(currentOrderDetail, item) }}</span>
          </template>
          <template #cell-pending="{ row: item }">
            <span class="font-mono font-bold text-warning">{{ pendingQtyForItem(currentOrderDetail, item) }}</span>
          </template>
          <template #cell-subtotal="{ row: item }">
            <span class="font-mono tabular-nums text-secondary">{{ formatMoney(item.quantity * item.unit_price) }}</span>
          </template>
        </BaseTable>
      </div>
    </section>
  </div>
  <template #footer>
    <div class="flex w-full items-center justify-between gap-3">
      <AppButton variant="secondary" size="md" :icon="Printer" @click="$emit('print-a4', currentOrderDetail)">
        {{ tExt.btnPrintA4 }}
      </AppButton>
      <div class="flex items-center gap-3">
        <AppButton variant="secondary" size="md" @click="visible = false">{{ $tv('Cerrar') }}</AppButton>
        <AppButton
          v-if="canReturnOrder(currentOrderDetail) && canReceivePurchase"
          variant="danger-soft"
          size="md"
          :icon="RotateCcw"
          write-action
          @click="$emit('return', currentOrderDetail)"
        >
          {{ tExt.btnReturn }}
        </AppButton>
        <AppButton
          v-if="canReceiveOrder(currentOrderDetail) && canReceivePurchase"
          variant="primary"
          size="md"
          :icon="PackageCheck"
          write-action
          @click="$emit('receive', currentOrderDetail)"
        >
          {{ tExt.receiveTitle }}
        </AppButton>
      </div>
    </div>
  </template>
</BaseModal>
</template>

<script setup>
import { Printer, RotateCcw, PackageCheck } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import StatusBadge from "../ui/StatusBadge.vue";

const visible = defineModel("visible", { type: Boolean, default: false });

defineProps({
  currentOrderDetail: { type: Object, default: null },
  tExt: { type: Object, required: true },
  canViewCost: { type: Boolean, default: false },
  canReceivePurchase: { type: Boolean, default: false },
  getSupplierName: { type: Function, required: true },
  orderStatusTone: { type: Function, required: true },
  orderStatusLabel: { type: Function, required: true },
  orderStatusTextClass: { type: Function, required: true },
  isOrderOverdue: { type: Function, required: true },
  formatDate: { type: Function, required: true },
  orderProgressPercent: { type: Function, required: true },
  orderReceivedAmount: { type: Function, required: true },
  orderPendingAmount: { type: Function, required: true },
  orderUnpaidAmount: { type: Function, required: true },
  orderPaymentStatusLabel: { type: Function, required: true },
  parsedDetailItems: { type: Array, default: () => [] },
  detailLineColumns: { type: Array, default: () => [] },
  detailLineRows: { type: Array, default: () => [] },
  formatQty: { type: Function, required: true },
  receivedQtyForItem: { type: Function, required: true },
  pendingQtyForItem: { type: Function, required: true },
  formatMoney: { type: Function, required: true },
  localize: { type: Function, required: true },
  canReturnOrder: { type: Function, required: true },
  canReceiveOrder: { type: Function, required: true },
});

defineEmits(["print-a4", "return", "receive"]);
</script>
