<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-[100] flex items-center justify-center erp-modal-overlay p-4"
    @click.self="emit('update:visible', false)"
  >
    <div
      class="flex max-h-[90vh] w-full max-w-7xl flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-2xl"
    >
      <div
        class="flex shrink-0 items-center justify-between border-b border-line bg-surface-raised/50 px-6 py-4"
      >
        <div>
          <h3 class="text-base font-extrabold text-primary">
            {{ $tv("Estado de cuenta histórico") }}
          </h3>
          <p class="mt-0.5 text-xs text-muted">
            {{ client?.store_name || client?.name }} |
            {{ $tv("RIF / Cédula") }}: {{ client?.rif_or_cedula || "Ninguno" }}
          </p>
        </div>
        <div class="flex items-center gap-2">
          <AppButton variant="secondary" size="sm" :icon="Download" class="mr-2" @click="emit('download-pdf')">
            {{ $tv("Descargar PDF") }}
          </AppButton>
          <AppButton variant="secondary" size="sm" :icon="Printer" @click="emit('print')">
            {{ $tv("Imprimir estado") }}
          </AppButton>
          <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="emit('update:visible', false)" />
        </div>
      </div>

      <div id="statement-print-area" class="flex-1 overflow-y-auto p-6">
        <div class="mb-5 border-b border-line pb-4 text-center">
          <h2 class="text-xl font-black text-primary">
            {{ $tv("TOS ERP - Estado de Cuenta") }}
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
          class="mb-5 rounded-lg border border-warning bg-warning/15 p-3 text-sm text-warning   "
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

        <div class="overflow-x-auto">
          <table class="w-full min-w-[1050px] border-collapse text-left text-sm">
            <thead>
              <tr class="border-b border-line bg-surface-raised text-[11px] font-bold text-muted uppercase tracking-wider">
                <th class="px-3">{{ $tv("Fecha") }}</th>
                <th class="px-3">{{ $tv("Tipo") }}</th>
                <th class="px-3">{{ $tv("Nro. Referencia") }}</th>
                <th class="px-3 text-right">{{ $tv("Monto") }}</th>
                <th class="px-3 text-right">{{ $tv("Tasa") }}</th>
                <th class="px-3 text-right">{{ $tv("Efectivo devuelto") }}</th>
                <th class="px-3 text-right">{{ $tv("Deuda cancelada") }}</th>
                <th class="px-3 text-right">{{ $tv("Variación del saldo") }}</th>
                <th class="px-3 text-right">{{ $tv("Saldo después del movimiento") }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="tx in visibleTransactions"
                :key="`${tx.type}-${tx.reference}-${tx.timestamp}`"
                class="hover:bg-surface-raised/60"
              >
                <td class="whitespace-nowrap px-3 font-mono text-xs text-muted">
                  {{ localeDateTime(tx.timestamp) }}
                </td>
                <td class="px-3">
                  <span
                    class="inline-flex whitespace-nowrap rounded-sm px-2 py-0.5 text-[11px] font-bold"
                    :class="badgeClass(tx.type)"
                  >
                    {{ $tv(typeLabel(tx.type)) }}
                  </span>
                </td>
                <td class="px-3 font-mono text-xs font-semibold text-primary">
                  {{ tx.reference || "—" }}
                </td>
                <td class="whitespace-nowrap px-3 text-right font-mono">
                  {{ formatUsd(tx.amount_usd) }}
                </td>
                <td class="whitespace-nowrap px-3 text-right font-mono text-xs text-muted">
                  {{
                    tx.type === "CLIENT_REPAYMENT" && Number(tx.bcv_rate) > 0
                      ? formatMoney(tx.bcv_rate, { withSymbol: false })
                      : "—"
                  }}
                </td>
                <td class="whitespace-nowrap px-3 text-right font-mono text-success">
                  {{ tx.type === "ORDER_REFUND" ? formatUsd(tx.returned_paid_usd) : "—" }}
                </td>
                <td class="whitespace-nowrap px-3 text-right font-mono text-warning">
                  {{ tx.type === "ORDER_REFUND" ? formatUsd(tx.reversed_debt_usd) : "—" }}
                </td>
                <td
                  class="whitespace-nowrap px-3 text-right font-mono font-semibold"
                  :class="Number(tx.balance_change_usd) > 0 ? 'text-danger ' : 'text-success'"
                >
                  {{ formatUsd(tx.balance_change_usd, true) }}
                </td>
                <td class="whitespace-nowrap px-3 text-right font-mono font-bold">
                  {{ formatUsd(tx.balance_after_usd) }}
                </td>
              </tr>
              <tr v-if="loading">
                <td colspan="9" class="px-3 text-center text-sm text-muted">
                  {{ $tv("Cargando estado de cuenta...") }}
                </td>
              </tr>
              <tr v-else-if="visibleTransactions.length === 0">
                <td colspan="9" class="px-3 text-center text-sm text-muted">
                  {{ $tv("No hay movimientos") }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { Download, Printer, X } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import { localeDateTime } from "../utils/date";
import { formatMoney } from "../utils/money";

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
    CLIENT_REPAYMENT: "bg-green-100 text-green-800  ",
    ORDER_REFUND: "bg-orange-100 text-orange-800 dark:bg-orange-950/50 dark:text-orange-300",
  })[type] || "bg-surface-muted text-secondary";

watch(
  () => props.visible,
  (visible) => {
    if (visible) activeTab.value = "all";
  },
);

const handleKeydown = (event) => {
  if (event.key === "Escape" && props.visible) {
    emit("update:visible", false);
  }
};

onMounted(() => window.addEventListener("keydown", handleKeydown));
onUnmounted(() => window.removeEventListener("keydown", handleKeydown));
</script>
