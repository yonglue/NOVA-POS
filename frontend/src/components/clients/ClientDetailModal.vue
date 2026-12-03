<!-- src/components/clients/ClientDetailModal.vue -->
<!-- 客户详情：只读。编辑/收款各自独立弹窗，这里不再切模式。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="client?.store_name || client?.name || $tv('Cliente')"
    size="3xl"
    body-class="p-0"
    @close="$emit('close')"
  >
    <div class="max-h-[72vh] overflow-y-auto p-6 space-y-5">
      <!-- 欠款 -->
      <div class="rounded-xl border border-danger/30 bg-danger/10 p-4 space-y-1">
        <div class="text-xs font-semibold text-danger">{{ $tv('Deuda Actual') }}</div>
        <div class="flex flex-wrap items-baseline gap-2">
          <span class="text-2xl font-bold font-mono text-danger">{{
            formatMoney(client?.debt)
          }}</span>
          <span class="text-xs font-medium text-danger/80">
            (≈ {{ formatBsAmount((client?.debt || 0) * bcvRate) }})
          </span>
        </div>
      </div>

      <!-- 账龄 -->
      <div v-if="aging" class="rounded-xl border border-line bg-surface-raised p-4">
        <div class="mb-3 flex items-center justify-between gap-3">
          <h4 class="text-xs font-bold text-primary">{{ $tv('Resumen de Antigüedad') }}</h4>
          <BaseDateRange
            :start-date="agingAsOf"
            mode="single"
            size="sm"
            :clearable="false"
            test-id="client-aging-detail-as-of"
            @update:start-date="$emit('update:agingAsOf', $event)"
            @change="$emit('refresh-aging')"
          />
        </div>
        <div class="grid grid-cols-2 gap-3 text-center sm:grid-cols-4">
          <div>
            <p class="mb-1 text-[10px] text-muted">{{ $tv('Por Vencer') }}</p>
            <p class="text-sm font-bold text-primary">{{ formatMoney(aging.current) }}</p>
          </div>
          <div>
            <p class="mb-1 text-[10px] text-muted">{{ $tv('1-30 Días') }}</p>
            <p class="text-sm font-bold text-warning">{{ formatMoney(aging.overdue_1_30) }}</p>
          </div>
          <div>
            <p class="mb-1 text-[10px] text-muted">{{ $tv('31-60 Días') }}</p>
            <p class="text-sm font-bold text-danger">{{ formatMoney(aging.overdue_31_60) }}</p>
          </div>
          <div>
            <p class="mb-1 text-[10px] text-muted">{{ $tv('60+ Días') }}</p>
            <p class="text-sm font-bold text-danger">{{ formatMoney(aging.overdue_60_plus) }}</p>
          </div>
        </div>
      </div>

      <!-- 未付单据：按单收款时带出这张单的开票汇率 -->
      <div v-if="canPay" class="overflow-hidden rounded-xl border border-line bg-surface">
        <div class="flex items-center justify-between border-b border-line bg-surface-raised px-4 py-2.5">
          <h4 class="text-xs font-bold text-primary">{{ $tv('Facturas pendientes') }}</h4>
          <span class="text-[11px] font-semibold text-muted">{{ openOrders.length }}</span>
        </div>
        <div v-if="openOrdersLoading" class="px-4 py-6 text-center text-xs text-muted">
          {{ $tv('Cargando...') }}
        </div>
        <div v-else-if="!openOrders.length" class="px-4 py-6 text-center text-xs text-muted">
          {{ $tv('Sin facturas pendientes') }}
        </div>
        <ul v-else class="divide-y divide-line">
          <li
            v-for="order in openOrders"
            :key="order.id"
            class="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5"
          >
            <div class="min-w-0">
              <p class="truncate font-mono text-xs font-bold text-primary">{{ order.order_no }}</p>
              <p class="mt-0.5 text-[11px] text-muted">
                {{ order.date || '-' }} · {{ $tv('Tasa de la venta') }} {{ formatRate(order.bcv_rate) }}
              </p>
            </div>
            <div class="flex items-center gap-3">
              <span class="font-mono text-sm font-bold tabular-nums text-danger">
                {{ formatMoney(order.unpaid_usd) }}
              </span>
              <AppButton
                variant="secondary"
                size="sm"
                write-action
                data-testid="btn-repay-order"
                @click="$emit('repay-order', order)"
              >{{ $tv('Cobrar') }}</AppButton>
            </div>
          </li>
        </ul>
      </div>

      <!-- 资料 -->
      <div class="grid grid-cols-2 gap-4 text-sm">
        <div>
          <p class="mb-1 text-[11px] font-medium text-muted">{{ $tv('Código') }}</p>
          <p class="font-mono font-bold text-primary">{{ client?.client_code || '-' }}</p>
        </div>
        <div>
          <p class="mb-1 text-[11px] font-medium text-muted">{{ t.clients.colType }}</p>
          <span
            class="inline-flex rounded-sm px-2 py-0.5 text-[11px] font-semibold"
            :class="
              client?.client_type === 'Mayorista'
                ? 'bg-wholesale-soft text-wholesale'
                : 'bg-accent/10 text-accent'
            "
          >
            {{ client?.client_type === 'Mayorista' ? $tv('Mayorista') : $tv('Normal') }}
          </span>
        </div>
        <div class="col-span-2">
          <p class="mb-1 text-[11px] font-medium text-muted">{{ t.clients.colName }}</p>
          <p class="font-bold text-primary">{{ client?.name }}</p>
        </div>
        <div>
          <p class="mb-1 text-[11px] font-medium text-muted">{{ t.clients.colPhone }}</p>
          <p class="font-mono text-primary">{{ client?.phone || '-' }}</p>
        </div>
        <div>
          <p class="mb-1 text-[11px] font-medium text-muted">{{ t.clients.colRif }}</p>
          <p class="font-mono text-primary">{{ client?.rif_or_cedula || '-' }}</p>
        </div>
        <div class="col-span-2">
          <p class="mb-1 text-[11px] font-medium text-muted">{{ t.clients.colAddress }}</p>
          <p class="text-primary">{{ client?.address || '-' }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface-raised p-3">
          <p class="mb-1 text-[11px] font-medium text-muted">{{ $tv('Plazo de Pago') }}</p>
          <p class="text-base font-bold text-primary">
            {{ client?.payment_terms || 30 }} {{ $tv('Días') }}
          </p>
        </div>
        <div class="rounded-xl border border-line bg-surface-raised p-3">
          <p class="mb-1 text-[11px] font-medium text-muted">{{ $tv('Descuento Cliente') }}</p>
          <p class="text-base font-bold text-primary">
            {{ formatNumber(Number(client?.discount_percent || 0), 2) }} %
          </p>
        </div>
        <div class="col-span-2 rounded-xl border border-accent bg-accent/10 p-3">
          <p class="mb-1 text-[11px] font-medium text-accent">{{ $tv('Límite de Crédito') }}</p>
          <p class="text-lg font-bold text-accent">{{ formatMoney(client?.credit_limit) }}</p>
        </div>
        <div v-if="client?.notes" class="col-span-2">
          <p class="mb-1 text-[11px] font-medium text-muted">{{ $tv('Notas') }}</p>
          <p class="text-xs text-primary">{{ client.notes }}</p>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="flex w-full flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <AppButton
            v-if="canManage"
            variant="danger-soft"
            size="sm"
            write-action
            @click="$emit('delete', client)"
          >{{ $tv('Eliminar') }}</AppButton>
          <AppButton
            v-if="canViewLedger"
            variant="secondary"
            size="sm"
            @click="$emit('statement', client)"
          >{{ $tv('Estado de cuenta') }}</AppButton>
          <AppButton
            variant="ghost"
            size="sm"
            class="bg-[#25D366]/10 text-[#25D366] hover:bg-[#25D366]/15"
            @click="$emit('whatsapp', client)"
          >WhatsApp</AppButton>
        </div>
        <div class="flex items-center gap-2">
          <AppButton v-if="canManage" variant="secondary" size="md" @click="$emit('edit', client)">
            {{ $tv('Editar') }}
          </AppButton>
          <AppButton
            v-if="canPay && (client?.debt || 0) > 0"
            variant="success"
            size="md"
            data-testid="btn-open-repay"
            write-action
            @click="$emit('repay', client)"
          >{{ $tv('Cobro') }}</AppButton>
        </div>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { useI18n } from "../../composables/useI18n";
import { formatMoney, formatBsAmount, formatNumber } from "../../utils/money";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseDateRange from "../ui/BaseDateRange.vue";

defineProps({
  visible: Boolean,
  client: Object,
  aging: Object,
  agingAsOf: String,
  bcvRate: { type: [Number, String], default: 0 },
  canManage: Boolean,
  canPay: Boolean,
  canViewLedger: Boolean,
  openOrders: { type: Array, default: () => [] },
  openOrdersLoading: Boolean,
});
defineEmits([
  "close",
  "edit",
  "delete",
  "repay",
  "repay-order",
  "statement",
  "whatsapp",
  "refresh-aging",
  "update:agingAsOf",
]);

const { t } = useI18n();

const formatRate = (value) => {
  const n = Number(value) || 0;
  return n ? n.toFixed(4) : "0.0000";
};
</script>
