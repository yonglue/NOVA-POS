<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
    @click.self="emit('update:visible', false)"
  >
    <div
      class="flex max-h-[90vh] w-full max-w-7xl flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-2xl"
    >
      <div
        class="flex shrink-0 items-center justify-between border-b border-line bg-surface-raised/50 p-5"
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
          <button
            @click="emit('download-pdf')"
            class="mr-2 cursor-pointer rounded-lg bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-md transition-colors hover:bg-emerald-700"
          >
            {{ $tv("Descargar PDF") }}
          </button>
          <button
            @click="emit('print')"
            class="cursor-pointer rounded-lg bg-indigo-600 px-4 py-2 text-xs font-bold text-white shadow-md transition-colors hover:bg-indigo-700"
          >
            {{ $tv("Imprimir estado") }}
          </button>
          <button
            @click="emit('update:visible', false)"
            class="cursor-pointer p-1 text-lg font-bold text-muted hover:text-primary"
            :aria-label="$tv('Cerrar')"
          >
            ×
          </button>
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
            <p class="mt-1 font-mono text-2xl font-black text-rose-600 dark:text-rose-400">
              {{ formatUsd(statementData?.stored_debt_usd) }}
            </p>
          </div>
        </div>

        <div
          v-if="hasBalanceDifference"
          role="alert"
          class="mb-5 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200"
        >
          <p class="font-bold">{{ $tv("Diferencia de saldo") }}</p>
          <p class="mt-1">
            {{ $tv("El saldo calculado no coincide con la deuda del sistema.") }}
            <span class="font-mono font-bold">
              {{ formatUsd(statementData?.balance_difference_usd) }}
            </span>
          </p>
        </div>

        <div class="mb-3 flex gap-2 border-b border-line" role="tablist">
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'all'"
            @click="activeTab = 'all'"
            class="border-b-2 px-4 py-2 text-sm font-bold transition-colors"
            :class="
              activeTab === 'all'
                ? 'border-accent text-accent'
                : 'border-transparent text-muted hover:text-primary'
            "
          >
            {{ $tv("Todos los movimientos") }}
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'repayments'"
            @click="activeTab = 'repayments'"
            class="border-b-2 px-4 py-2 text-sm font-bold transition-colors"
            :class="
              activeTab === 'repayments'
                ? 'border-accent text-accent'
                : 'border-transparent text-muted hover:text-primary'
            "
          >
            {{ $tv("Historial de Pagos") }}
          </button>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full min-w-[1050px] border-collapse text-left text-sm">
            <thead>
              <tr class="border-b border-line bg-surface-muted text-xs font-bold text-secondary">
                <th class="px-3 py-2">{{ $tv("Fecha") }}</th>
                <th class="px-3 py-2">{{ $tv("Tipo") }}</th>
                <th class="px-3 py-2">{{ $tv("Nro. Referencia") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Monto") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Efectivo devuelto") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Deuda cancelada") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Variación del saldo") }}</th>
                <th class="px-3 py-2 text-right">{{ $tv("Saldo después del movimiento") }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="tx in visibleTransactions"
                :key="`${tx.type}-${tx.reference}-${tx.timestamp}`"
                class="hover:bg-surface-raised/60"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono text-xs text-muted">
                  {{ localeDateTime(tx.timestamp) }}
                </td>
                <td class="px-3 py-2">
                  <span
                    class="inline-flex whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-bold"
                    :class="badgeClass(tx.type)"
                  >
                    {{ $tv(typeLabel(tx.type)) }}
                  </span>
                </td>
                <td class="px-3 py-2 font-mono text-xs font-semibold text-primary">
                  {{ tx.reference || "—" }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono">
                  {{ formatUsd(tx.amount_usd) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-emerald-700 dark:text-emerald-400">
                  {{ tx.type === "ORDER_REFUND" ? formatUsd(tx.returned_paid_usd) : "—" }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-orange-700 dark:text-orange-400">
                  {{ tx.type === "ORDER_REFUND" ? formatUsd(tx.reversed_debt_usd) : "—" }}
                </td>
                <td
                  class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold"
                  :class="Number(tx.balance_change_usd) > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-700 dark:text-emerald-400'"
                >
                  {{ formatUsd(tx.balance_change_usd, true) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-bold">
                  {{ formatUsd(tx.balance_after_usd) }}
                </td>
              </tr>
              <tr v-if="loading">
                <td colspan="8" class="px-3 py-10 text-center text-sm text-muted">
                  {{ $tv("Cargando estado de cuenta...") }}
                </td>
              </tr>
              <tr v-else-if="visibleTransactions.length === 0">
                <td colspan="8" class="px-3 py-10 text-center text-sm text-muted">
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
import { localeDateTime } from "../utils/date";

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
  const formatted = `$ ${Math.abs(amount).toFixed(2)}`;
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
    ORDER_CHARGE: "bg-rose-100 text-rose-800 dark:bg-rose-950/50 dark:text-rose-300",
    POS_PAYMENT: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300",
    CLIENT_REPAYMENT: "bg-green-100 text-green-800 dark:bg-green-950/50 dark:text-green-300",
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
