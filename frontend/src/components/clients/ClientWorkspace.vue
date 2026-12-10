<!-- 客户工作台：居中大弹窗，左边对账流水，右边操作与未付单据。 -->
<template>
  <div
    class="fixed inset-0 z-[90] flex items-center justify-center bg-slate-950/45 p-0 sm:p-4"
    @click.self="$emit('back')"
  >
    <div
      class="flex h-full max-h-dvh w-full flex-col overflow-hidden bg-surface-raised sm:h-auto sm:max-h-[90vh] sm:max-w-6xl sm:rounded-xl sm:border sm:border-line sm:shadow-2xl"
      role="dialog"
      aria-modal="true"
      :aria-label="client.name"
    >
        <!-- 顶部：客户身份 + 欠款 -->
        <header
          class="flex shrink-0 items-center gap-3 border-b border-line bg-surface px-4 py-3 md:px-6"
        >
          <AppButton
            variant="ghost"
            icon-only
            :icon="ArrowLeft"
            :tooltip="$tv('Volver')"
            data-testid="workspace-back"
            @click="$emit('back')"
          />
          <div class="min-w-0 flex-1">
            <h2 class="truncate text-base font-black text-primary md:text-lg">{{ client.name }}</h2>
            <p class="mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-muted">
              <span v-if="client.client_code" class="font-mono">{{ client.client_code }}</span>
              <span v-if="client.phone">{{ client.phone }}</span>
              <span v-if="client.rif_or_cedula" class="font-mono">{{ client.rif_or_cedula }}</span>
              <span
                class="rounded-sm px-1.5 py-0.5 text-[10px] font-bold"
                :class="normalizeTier(client.client_type) !== 'Normal' ? 'bg-wholesale-soft text-wholesale' : 'bg-accent/10 text-accent'"
              >{{ normalizeTier(client.client_type) }}</span>
              <span
                v-if="taxAgentKey(client)"
                class="rounded-sm border border-warning/30 bg-warning/10 px-1.5 py-0.5 text-[10px] font-bold text-warning"
              >{{ $tv(taxAgentKey(client)) }}</span>
            </p>
          </div>
          <div class="hidden text-right sm:block">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Deuda') }}</p>
            <p
              class="font-mono text-xl font-black leading-tight md:text-2xl"
              :class="debt > 0 ? 'text-danger' : 'text-success'"
            >{{ money(debt) }}</p>
            <!-- 档案欠款与流水合计对不上时立刻暴露，不要让收银员自己去猜。 -->
            <p v-if="debtDrift" class="text-[10px] font-bold text-warning">
              {{ $tv('Difiere del estado de cuenta') }} {{ money(debtDriftAbs) }}
            </p>
          </div>
        </header>

        <div class="flex-1 overflow-y-auto p-4 md:p-6">
          <div class="grid grid-cols-1 gap-4 xl:grid-cols-5">
            <!-- 左：流水 -->
            <section class="self-start overflow-hidden rounded-xl border border-line bg-surface shadow-xs xl:col-span-3">
              <div class="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
                <div class="flex items-center gap-3">
                  <h3 class="text-sm font-extrabold text-primary">{{ $tv('Estado de cuenta') }}</h3>
                  <AppSegmented
                    v-model="ledgerTab"
                    :items="[
                      { value: 'all', label: $tv('Todos') },
                      { value: 'payments', label: $tv('Cobros') },
                    ]"
                    size="sm"
                  />
                </div>
                <span class="text-[11px] text-muted">
                  {{ ledger.length }}
                  {{ ledger.length === 1 ? $tv('movimiento') : $tv('movimientos') }}
                </span>
              </div>

              <div v-if="statementLoading" class="px-4 py-12 text-center text-xs text-muted">
                {{ $tv('Cargando...') }}
              </div>
              <div v-else-if="!ledger.length" class="px-4 py-12 text-center">
                <p class="text-sm font-semibold text-secondary">{{ $tv('Sin movimientos') }}</p>
                <p class="mt-1 text-xs text-muted">{{ $tv('Este cliente todavía no tiene cargos ni cobros.') }}</p>
              </div>
              <div v-else class="max-h-[calc(100vh-260px)] overflow-y-auto">
                <table class="w-full min-w-[520px] border-collapse text-left text-sm">
                  <thead class="sticky top-0 z-10">
                    <tr class="border-b border-line bg-surface-raised text-[11px] font-bold uppercase tracking-wider text-muted">
                      <th class="px-3 py-2">{{ $tv('Fecha') }}</th>
                      <th class="px-3 py-2">{{ $tv('Documento') }}</th>
                      <th class="px-3 py-2 text-right">{{ $tv('Cargo') }}</th>
                      <th class="px-3 py-2 text-right">{{ $tv('Abono') }}</th>
                      <th class="px-3 py-2 text-right">{{ $tv('Saldo') }}</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-line">
                    <tr v-for="tx in ledger" :key="tx.key" class="hover:bg-surface-raised/60">
                      <td class="whitespace-nowrap px-3 py-2 font-mono text-[11px] text-muted">
                        {{ shortDate(tx.timestamp) }}
                      </td>
                      <td class="px-3 py-2">
                        <p class="font-mono text-xs font-semibold text-primary">{{ tx.reference || '—' }}</p>
                        <p class="text-[10px] text-muted">
                          {{ typeLabel(tx.type) }}
                          <span v-if="tx.type === 'CLIENT_REPAYMENT' && tx.bcv_rate">
                            · {{ rateText(tx.bcv_rate) }}
                          </span>
                          <span v-if="tx.payment_method" class="uppercase"> · {{ localize(tx.payment_method) }}</span>
                        </p>
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-danger">
                        {{ tx.balance_change_usd > 0 ? money(tx.balance_change_usd) : '' }}
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-success">
                        {{ tx.balance_change_usd < 0 ? money(-tx.balance_change_usd) : '' }}
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold text-primary">
                        {{ money(tx.balance_after_usd) }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            <!-- 右：操作 / 未付单据 / 资料 -->
            <aside class="space-y-4 xl:col-span-2">
              <!-- 欠款（窄屏显示） -->
              <div class="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 sm:hidden">
                <p class="text-[10px] font-semibold uppercase tracking-wide text-danger">{{ $tv('Deuda') }}</p>
                <p class="font-mono text-2xl font-black text-danger">{{ money(debt) }}</p>
              </div>

              <!-- 操作 -->
              <div class="space-y-2 rounded-xl border border-line bg-surface p-4 shadow-xs">
                <AppButton
                  v-if="canPay && debt > 0"
                  variant="primary"
                  size="md"
                  class="w-full"
                  data-testid="btn-open-repay"
                  @click="$emit('repay', client)"
                >{{ $tv('Cobrar') }}</AppButton>
                <div class="grid grid-cols-2 gap-2">
                  <AppButton variant="secondary" size="sm" @click="$emit('statement', client)">
                    {{ $tv('Estado de cuenta') }}
                  </AppButton>
                  <AppButton variant="secondary" size="sm" @click="$emit('whatsapp', client)">
                    WhatsApp
                  </AppButton>
                  <AppButton
                    v-if="canManage"
                    variant="secondary"
                    size="sm"
                    @click="$emit('edit', client)"
                  >{{ $tv('Editar') }}</AppButton>
                  <AppButton
                    v-if="canManage"
                    variant="danger-soft"
                    size="sm"
                    @click="$emit('delete', client)"
                  >{{ $tv('Eliminar') }}</AppButton>
                </div>
              </div>

              <!-- 未付单据 -->
              <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-xs">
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
                    class="flex items-center justify-between gap-3 px-4 py-2.5"
                  >
                    <div class="min-w-0">
                      <p class="truncate font-mono text-xs font-bold text-primary">{{ order.order_no }}</p>
                      <p class="mt-0.5 text-[11px] text-muted">
                        {{ order.date || '-' }} · {{ $tv('Tasa de la venta') }} {{ rateText(order.bcv_rate || 0) }}
                      </p>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="font-mono text-sm font-bold tabular-nums text-danger">
                        {{ money(order.unpaid_usd) }}
                      </span>
                      <AppButton
                        v-if="canPay"
                        variant="secondary"
                        size="sm"
                        data-testid="workspace-repay-order"
                        @click="$emit('repay-order', order)"
                      >{{ $tv('Cobrar') }}</AppButton>
                    </div>
                  </li>
                </ul>
              </div>

              <!-- 客户资料 -->
              <div class="space-y-3 rounded-xl border border-line bg-surface p-4 shadow-xs">
                <h4 class="text-xs font-bold text-primary">{{ $tv('Datos del cliente') }}</h4>
                <dl class="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <dt class="text-[10px] text-muted">{{ $tv('Plazo de Pago') }}</dt>
                    <dd class="mt-0.5 font-bold text-primary">{{ client.payment_terms || 30 }} {{ $tv('Días') }}</dd>
                  </div>
                  <div>
                    <dt class="text-[10px] text-muted">{{ $tv('Límite de Crédito') }}</dt>
                    <dd class="mt-0.5 font-mono font-bold text-primary">{{ money(client.credit_limit) }}</dd>
                  </div>
                  <div>
                    <dt class="text-[10px] text-muted">{{ $tv('Descuento Cliente') }}</dt>
                    <dd class="mt-0.5 font-bold text-primary">{{ rateText(client.discount_percent || 0) }} %</dd>
                  </div>
                  <div v-if="taxAgentKey(client)">
                    <dt class="text-[10px] text-muted">{{ $tv('Condición fiscal') }}</dt>
                    <dd class="mt-0.5 font-bold text-warning">{{ $tv(taxAgentKey(client)) }}</dd>
                  </div>
                  <div v-if="client.tax_agent_type === 'SPE' && client.spe_valid_until">
                    <dt class="text-[10px] text-muted">{{ $tv('Vigencia SPE') }}</dt>
                    <dd class="mt-0.5 font-mono font-bold text-primary">{{ formatDateOnly(client.spe_valid_until) }}</dd>
                  </div>
                  <div>
                    <dt class="text-[10px] text-muted">{{ $tv('Tasa BCV') }}</dt>
                    <dd class="mt-0.5 font-mono font-bold text-primary">{{ rateText(bcvRate || 0) }}</dd>
                  </div>
                  <div v-if="client.address" class="col-span-2">
                    <dt class="text-[10px] text-muted">{{ $tv('Dirección') }}</dt>
                    <dd class="mt-0.5 text-primary">{{ client.address }}</dd>
                  </div>
                  <div v-if="client.notes" class="col-span-2">
                    <dt class="text-[10px] text-muted">Notas</dt>
                    <dd class="mt-0.5 text-primary">{{ client.notes }}</dd>
                  </div>
                </dl>
              </div>
            </aside>
          </div>
        </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from "vue";
import { ArrowLeft } from "lucide-vue-next";
import { localize } from "../../composables/useI18n";
import { formatNumber, formatMoney } from "../../utils/money";
import { normalizeTier } from "../../utils/pricing";
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";

const props = defineProps({
  client: { type: Object, default: () => ({}) },
  aging: { type: Object, default: null },
  openOrders: { type: Array, default: () => [] },
  openOrdersLoading: Boolean,
  statement: { type: Object, default: null },
  statementLoading: Boolean,
  bcvRate: { type: [Number, String], default: 0 },
  canManage: Boolean,
  canPay: Boolean,
});

defineEmits(["back", "repay", "repay-order", "statement", "whatsapp", "edit", "delete"]);

const ledgerTab = ref("all");

const money = (value) => formatMoney(value);
const rateText = (value) => formatNumber(value, 4);
const debt = computed(() => Number(props.client?.debt || 0));

// 档案里的欠款 与 这张流水算出来的余额 的差；不为零说明这笔账有历史遗留。
const debtDrift = computed(() => {
  const diff = Number(props.statement?.balance_difference_usd || 0);
  return Math.abs(diff) >= 0.01 ? diff : 0;
});
const debtDriftAbs = computed(() => Math.abs(debtDrift.value));

const typeLabel = (type) =>
  localize({
    ORDER_CHARGE: "Factura fiada",
    POS_PAYMENT: "Pago al vender",
    CLIENT_REPAYMENT: "Cobro",
    ORDER_REFUND: "Devolución",
  }[type] || type);

const taxAgentKey = (client) => {
  const type = String(client?.tax_agent_type || "NONE").toUpperCase();
  if (type === "SPE") return "Contribuyente Especial";
  if (type === "STATE") return "Ente público";
  if (type === "PRECIOUS_METALS") return "Metales preciosos";
  return client?.is_special_taxpayer ? "Contribuyente Especial" : "";
};

// 一律按委内瑞拉业务日显示，不能跟浏览器的时区跑。
const formatDateOnly = (value) => {
  const [year, month, day] = String(value || "").slice(0, 10).split("-");
  return year && month && day ? `${day}/${month}/${year}` : "—";
};

const shortDate = (iso) => {
  if (!iso) return "—";
  const [year, month, day] = new Date(iso)
    .toLocaleDateString("en-CA", { timeZone: "America/Caracas" })
    .split("-");
  return `${day}/${month}/${year}`;
};

const ledger = computed(() => {
  const rows = (props.statement?.transactions || []).map((tx, index) => ({
    ...tx,
    key: `${tx.type}-${tx.reference || index}-${tx.timestamp || index}`,
  }));
  if (ledgerTab.value === "payments") {
    return rows.filter((row) => row.type === "CLIENT_REPAYMENT").reverse();
  }
  return rows.slice().reverse();
});
</script>
