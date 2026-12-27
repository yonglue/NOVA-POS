<template>
  <BaseModal
    :visible="visible"
    :z-index="300"
    size="3xl"
    body-class="p-0"
    :title="$tv('Estado de cuenta histórico')"
    @update:visible="emit('update:visible', $event)"
  >
    <template #header>
      <div class="min-w-0">
        <DialogTitle class="text-base font-extrabold text-primary">
          {{ $tv("Estado de cuenta histórico") }}
        </DialogTitle>
        <p class="mt-0.5 text-xs text-muted">
          {{ client?.store_name || client?.name }} |
          {{ $tv("RIF / Cédula") }}: {{ client?.rif_or_cedula || "Ninguno" }}
        </p>
      </div>
    </template>
    <template #header-actions>
      <AppButton variant="secondary" size="sm" :icon="Download" @click="emit('download-pdf')">
        {{ $tv("Descargar PDF") }}
      </AppButton>
      <AppButton variant="secondary" size="sm" :icon="Printer" @click="emit('print')">
        {{ $tv("Imprimir estado") }}
      </AppButton>
    </template>

    <div id="statement-print-area" class="p-6">
        <div class="mb-5 border-b border-line pb-4 text-center">
          <h2 class="text-xl font-black text-primary">
            {{ $tv("Estado de Cuenta") }}
          </h2>
          <p class="mt-1 text-xs text-muted">
            {{ tExt.generatedTime }} {{ localeDateTime(new Date()) }}
          </p>
        </div>

        <div class="mb-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <p class="text-xs font-semibold uppercase tracking-wide text-muted">
              {{ $tv("Saldo calculado") }}
            </p>
            <p class="mt-1 font-mono text-2xl font-black text-primary">
              {{ formatUsd(statementData?.closing_balance_usd) }}
            </p>
            <p class="mt-1 text-xs text-muted">
              {{ $tv("Saldo inicial") }}:
              {{ formatUsd(statementData?.opening_balance_usd) }}
            </p>
          </div>
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <p class="text-xs font-semibold uppercase tracking-wide text-muted">
              {{ $tv("Deuda del sistema") }}
            </p>
            <p class="mt-1 font-mono text-2xl font-black text-danger ">
              {{ formatUsd(statementData?.stored_debt_usd) }}
            </p>
          </div>
        </div>

        <div
          v-if="hasBalanceDifference"
          role="alert"
          class="mb-5 rounded-lg border border-accent/30 bg-accent/10 p-3 text-sm text-accent"
        >
          <p class="font-bold">{{ $tv("Diferencia de saldo") }}</p>
          <p class="mt-1">
            {{ $tv("El saldo calculado no coincide con la deuda del sistema.") }}
            <span class="font-mono font-bold">
              {{ formatUsd(statementData?.balance_difference_usd) }}
            </span>
          </p>
        </div>

        <div class="mb-3 flex gap-2">
          <AppSegmented
            :model-value="activeTab"
            :items="[
              { value: 'all', label: $tv('Todos los movimientos') },
              { value: 'repayments', label: $tv('Historial de Pagos') },
            ]"
            @update:model-value="activeTab = $event"
          />
        </div>

        <BaseTable
          embedded
          :columns="statementColumns"
          :data="statementRows"
          row-key="__key"
          min-width="min-w-[1050px]"
          :sticky-first-column="false"
          :empty-text="loading ? $tv('Cargando estado de cuenta...') : $tv('No hay movimientos')"
        >
          <template #cell-timestamp="{ row: tx }">
            <span class="whitespace-nowrap font-mono text-xs text-muted">{{ localeDateTime(tx.timestamp) }}</span>
          </template>
          <template #cell-type="{ row: tx }">
            <span
              class="inline-flex whitespace-nowrap rounded-sm px-2 py-0.5 text-[11px] font-bold"
              :class="badgeClass(tx.type)"
            >
              {{ $tv(typeLabel(tx.type)) }}
            </span>
          </template>
          <template #cell-reference="{ row: tx }">
            <span class="font-mono text-xs font-semibold text-primary">{{ tx.reference || "—" }}</span>
          </template>
          <template #cell-amount="{ row: tx }">
            <span class="whitespace-nowrap font-mono">{{ formatUsd(tx.amount_usd) }}</span>
          </template>
          <template #cell-rate="{ row: tx }">
            <span class="whitespace-nowrap font-mono text-xs text-muted">
              {{
                tx.type === "CLIENT_REPAYMENT" && Number(tx.bcv_rate) > 0
                  ? formatMoney(tx.bcv_rate, { withSymbol: false })
                  : "—"
              }}
            </span>
          </template>
          <template #cell-returned="{ row: tx }">
            <span class="whitespace-nowrap font-mono text-success">
              {{ tx.type === "ORDER_REFUND" ? formatUsd(tx.returned_paid_usd) : "—" }}
            </span>
          </template>
          <template #cell-reversed="{ row: tx }">
            <span class="whitespace-nowrap font-mono text-accent">
              {{ tx.type === "ORDER_REFUND" ? formatUsd(tx.reversed_debt_usd) : "—" }}
            </span>
          </template>
          <template #cell-change="{ row: tx }">
            <span
              class="whitespace-nowrap font-mono font-semibold"
              :class="Number(tx.balance_change_usd) > 0 ? 'text-danger' : 'text-success'"
            >
              {{ formatUsd(tx.balance_change_usd, true) }}
            </span>
          </template>
          <template #cell-balance="{ row: tx }">
            <span class="whitespace-nowrap font-mono font-bold">{{ formatUsd(tx.balance_after_usd) }}</span>
          </template>
        </BaseTable>
    </div>

    <!-- 打印专用：只输出报表头 + 9 列完整表格，不打印弹窗按钮/汇总卡/筛选 tab -->
    <div id="statement-print-template" class="hidden" aria-hidden="true">
      <div class="sp-head">
        <div class="sp-head-main">
          <div class="sp-title">{{ $tv("Estado de Cuenta") }}</div>
          <div class="sp-client">{{ client?.store_name || client?.name || "—" }}</div>
          <div class="sp-meta">
            {{ $tv("RIF / Cédula") }}: {{ client?.rif_or_cedula || "Ninguno" }}
          </div>
        </div>
        <div class="sp-head-side">
          <div class="sp-meta">{{ tExt?.generatedTime }} {{ localeDateTime(new Date()) }}</div>
        </div>
      </div>

      <!-- 打印专用表格：沿用 .sp-table 的打印样式，不迁 BaseTable -->
<table class="sp-table">
        <colgroup>
          <col style="width: 15%" />
          <col style="width: 10%" />
          <col style="width: 17%" />
          <col style="width: 9%" />
          <col style="width: 7%" />
          <col style="width: 11%" />
          <col style="width: 11%" />
          <col style="width: 9%" />
          <col style="width: 11%" />
        </colgroup>
        <thead>
          <tr>
            <th>{{ $tv("Fecha") }}</th>
            <th>{{ $tv("Tipo") }}</th>
            <th>{{ $tv("Nro. Referencia") }}</th>
            <th class="sp-right">{{ $tv("Monto") }}</th>
            <th class="sp-right">{{ $tv("Tasa") }}</th>
            <th class="sp-right">{{ $tv("Efectivo devuelto") }}</th>
            <th class="sp-right">{{ $tv("Deuda cancelada") }}</th>
            <th class="sp-right">{{ $tv("Variación del saldo") }}</th>
            <th class="sp-right">{{ $tv("Saldo después del movimiento") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="tx in transactions" :key="`print-${tx.type}-${tx.reference}-${tx.timestamp}`">
            <td class="sp-nowrap sp-mono">{{ localeDateTime(tx.timestamp) }}</td>
            <td class="sp-nowrap" :class="`sp-type-${tx.type || 'OTHER'}`">{{ $tv(typeLabel(tx.type)) }}</td>
            <td class="sp-mono">{{ tx.reference || "—" }}</td>
            <td class="sp-right sp-nowrap sp-mono">{{ formatPrintUsd(tx.amount_usd) }}</td>
            <td class="sp-right sp-nowrap sp-mono">
              {{
                tx.type === "CLIENT_REPAYMENT" && Number(tx.bcv_rate) > 0
                  ? formatMoney(tx.bcv_rate, { withSymbol: false })
                  : "—"
              }}
            </td>
            <td class="sp-right sp-nowrap sp-mono">
              {{ tx.type === "ORDER_REFUND" ? formatPrintUsd(tx.returned_paid_usd) : "—" }}
            </td>
            <td class="sp-right sp-nowrap sp-mono">
              {{ tx.type === "ORDER_REFUND" ? formatPrintUsd(tx.reversed_debt_usd) : "—" }}
            </td>
            <td
              class="sp-right sp-nowrap sp-mono"
              :class="Number(tx.balance_change_usd) > 0 ? 'sp-debt-up' : 'sp-debt-down'"
            >
              {{ formatPrintUsd(tx.balance_change_usd, true) }}
            </td>
            <td class="sp-right sp-nowrap sp-mono sp-strong">
              {{ formatPrintUsd(tx.balance_after_usd) }}
            </td>
          </tr>
          <tr v-if="!loading && transactions.length === 0">
            <td colspan="9" class="sp-empty">{{ $tv("No hay movimientos") }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Download, Printer } from "lucide-vue-next";
import { DialogTitle } from "reka-ui";
import BaseModal from "./ui/BaseModal.vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import { localeDateTime } from "../utils/date";
import { formatMoney } from "../utils/money";
import { localize } from "../composables/useI18n";

const emit = defineEmits(["update:visible", "download-pdf", "print"]);

const props = defineProps({
  visible: Boolean,
  client: Object,
  statementData: Object,
  loading: Boolean,
  tExt: Object,
});

const activeTab = ref("all");
const transactions = computed(() => props.statementData?.transactions || []);
const visibleTransactions = computed(() =>
  activeTab.value === "repayments"
    ? transactions.value.filter((tx) => tx.type === "CLIENT_REPAYMENT")
    : transactions.value,
);
const hasBalanceDifference = computed(
  () => Number(props.statementData?.balance_difference_usd || 0) !== 0,
);

const formatUsd = (value, includeSign = false) => {
  const amount = Number(value || 0);
  const formatted = `$ ${formatMoney(Math.abs(amount), { withSymbol: false })}`;
  if (!includeSign || amount === 0) return amount < 0 ? `-${formatted}` : formatted;
  return `${amount > 0 ? "+" : "-"}${formatted}`;
};

// A4 打印专用：美元金额不带 $ 符号，界面弹窗仍沿用 formatUsd。
const formatPrintUsd = (value, includeSign = false) => {
  const amount = Number(value || 0);
  const formatted = formatMoney(Math.abs(amount), { withSymbol: false });
  if (!includeSign || amount === 0) return amount < 0 ? `-${formatted}` : formatted;
  return `${amount > 0 ? "+" : "-"}${formatted}`;
};

const typeLabel = (type) =>
  ({
    ORDER_CHARGE: "Consumo",
    POS_PAYMENT: "Pago en POS",
    CLIENT_REPAYMENT: "Pago posterior",
    ORDER_REFUND: "Reembolso",
  })[type] || type;

const badgeClass = (type) =>
  ({
    ORDER_CHARGE: "bg-danger/15 text-danger  ",
    POS_PAYMENT: "bg-success/15 text-success  ",
    CLIENT_REPAYMENT: "bg-success/10 text-success",
    ORDER_REFUND: "bg-danger/10 text-danger",
  })[type] || "bg-surface-muted text-secondary";

watch(
  () => props.visible,
  (visible) => {
    if (visible) activeTab.value = "all";
  },
);


const statementColumns = computed(() => [
  { key: "timestamp", label: localize("Fecha"), headerClass: "px-3", cellClass: "px-3" },
  { key: "type", label: localize("Tipo"), headerClass: "px-3", cellClass: "px-3" },
  { key: "reference", label: localize("Nro. Referencia"), headerClass: "px-3", cellClass: "px-3" },
  { key: "amount", label: localize("Monto"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "rate", label: localize("Tasa"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "returned", label: localize("Efectivo devuelto"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "reversed", label: localize("Deuda cancelada"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "change", label: localize("Variación del saldo"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "balance", label: localize("Saldo después del movimiento"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const statementRows = computed(() =>
  visibleTransactions.value.map((tx) => ({
    ...tx,
    __key: `${tx.type}-${tx.reference}-${tx.timestamp}`,
  })),
);
</script>
