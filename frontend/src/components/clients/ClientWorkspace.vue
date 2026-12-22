<!-- 客户工作台：与其他业务弹窗共用 DialogShell，左侧流水，右侧操作与未付单据。 -->
<template>
  <DialogShell
    :visible="true"
    size="2xl"
    body-class="p-0"
    panel-class="max-h-[90vh]"
    :closable="false"
    :title="$tv('Detalle del cliente')"
    @close="$emit('back')"
  >
    <template #header-actions>
      <AppButton
        variant="ghost"
        size="sm"
        icon-only
        :icon="X"
        :tooltip="$tv('Cerrar')"
        data-testid="workspace-back"
        @click="$emit('back')"
      />
    </template>

    <div class="p-4 md:p-6">

      <section class="mb-4 rounded-xl border border-line bg-surface px-4 py-3 shadow-xs">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0">
            <h2 class="truncate text-lg font-black text-primary" :title="clientDisplayName(client)">{{ clientDisplayName(client) }}</h2>
            <p v-if="clientSecondaryName(client)" class="mt-0.5 truncate text-[11px] font-semibold text-secondary" :title="clientSecondaryName(client)">
              {{ clientSecondaryName(client) }}
            </p>
            <p class="mt-1 flex flex-wrap items-center gap-x-2 text-[11px] text-muted">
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
          <div class="shrink-0 text-right">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv('Deuda') }}</p>
            <p
              class="font-mono text-2xl font-black leading-tight"
              :class="debt > 0 ? 'text-danger' : 'text-success'"
            >{{ money(debt) }}</p>
            <!-- 档案欠款与流水合计对不上时立刻暴露，不要让收银员自己去猜。 -->
            <p v-if="debtDrift" class="text-[10px] font-bold text-warning">
              {{ $tv('Difiere del estado de cuenta') }} {{ money(debtDriftAbs) }}
            </p>
          </div>
        </div>
      </section>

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
          <div v-else class="max-h-[calc(90vh-380px)] overflow-y-auto">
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
                    <div class="flex flex-wrap items-center gap-1">
                      <p class="font-mono text-xs font-semibold text-primary">{{ tx.reference || '—' }}</p>
                      <span
                        v-if="tx.voided"
                        class="rounded bg-danger/15 px-1.5 py-0.5 text-[10px] font-bold text-danger"
                      >{{ $tv('Anulado') }}</span>
                    </div>
                    <p class="text-[10px] text-muted">
                      {{ typeLabel(tx.type) }}
                      <span v-if="tx.type === 'CLIENT_REPAYMENT' && tx.bcv_rate">
                        · {{ rateText(tx.bcv_rate) }}
                      </span>
                      <span v-if="tx.payment_method" class="uppercase"> · {{ localize(tx.payment_method) }}</span>
                    </p>
                    <p v-if="tx.voided" class="mt-0.5 text-[10px] text-danger">
                      {{ $tv('Anulado por') }} {{ tx.voided_by || '—' }}
                      <span v-if="tx.voided_at"> · {{ shortDate(tx.voided_at) }}</span>
                    </p>
                    <p v-if="tx.voided && tx.void_reason" class="mt-0.5 text-[10px] text-danger">
                      {{ $tv('Motivo') }}: {{ tx.void_reason }}
                    </p>
                  </td>
                  <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-danger">
                    {{ tx.balance_change_usd > 0 ? money(tx.balance_change_usd) : '' }}
                  </td>
                  <td
                    class="whitespace-nowrap px-3 py-2 text-right font-mono"
                    :class="tx.voided ? 'text-muted line-through' : 'text-success'"
                  >
                    <template v-if="tx.voided">
                      {{ money(Number(tx.amount_usd || 0) - Number(tx.change_usd || 0)) }}
                    </template>
                    <template v-else>
                      {{ tx.balance_change_usd < 0 ? money(-tx.balance_change_usd) : '' }}
                    </template>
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

          <!-- 主操作：收款。其余操作固定在弹窗右下角。 -->
          <div v-if="canPay && debt > 0" class="rounded-xl border border-line bg-surface p-4 shadow-xs">
            <AppButton
              variant="primary"
              size="md"
              class="w-full"
              data-testid="btn-open-repay"
              @click="$emit('repay', client)"
            >{{ $tv('Cobrar') }}</AppButton>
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
                  <p class="mt-0.5 flex flex-wrap items-center gap-x-1 text-[10px] text-muted">
                    <template v-if="order.due_date">
                      <span>{{ $tv('Vence') }} {{ formatDateOnly(order.due_date) }}</span>
                      <span>·</span>
                    </template>
                    <span
                      class="font-semibold"
                      :class="orderOverdueDays(order) > 0 ? 'text-danger' : 'text-muted'"
                    >{{ orderOverdueText(order) }}</span>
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
              <div v-if="clientCreditControlEnabled">
                <dt class="text-[10px] text-muted">{{ $tv('Plazo de Pago') }}</dt>
                <dd class="mt-0.5 font-bold text-primary">
                  {{ Number(client.payment_terms || 0) > 0 ? `${client.payment_terms} ${$tv('Días')}` : $tv('Sin plazo') }}
                </dd>
              </div>
              <div v-if="clientCreditControlEnabled">
                <dt class="text-[10px] text-muted">{{ $tv('Límite de Crédito') }}</dt>
                <dd class="mt-0.5 font-mono font-bold text-primary">
                  {{ Number(client.credit_limit || 0) > 0 ? money(client.credit_limit) : $tv('Sin límite') }}
                </dd>
              </div>
              <div>
                <dt class="text-[10px] text-muted">{{ $tv('Descuento Cliente') }}</dt>
                <dd class="mt-0.5 font-bold text-primary">{{ formatDiscountPercent(client.discount_percent || 0) }}</dd>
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
    <template #footer>
      <div class="flex w-full flex-wrap items-center justify-end gap-2">
        <AppButton
          v-if="canManage"
          variant="danger"
          size="md"
          write-action
          @click="$emit('delete', client)"
        >{{ $tv('Eliminar') }}</AppButton>
        <AppButton variant="secondary" size="md" @click="$emit('statement', client)">
          {{ $tv('Estado de cuenta') }}
        </AppButton>
        <AppButton variant="secondary" size="md" @click="$emit('whatsapp', client)">
          WhatsApp
        </AppButton>
        <AppButton
          v-if="canManage"
          variant="primary"
          size="md"
          write-action
          @click="$emit('edit', client)"
        >{{ $tv('Editar') }}</AppButton>
      </div>
    </template>

  </DialogShell>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { X } from "lucide-vue-next";
import { localize, localizeTemplate } from "../../composables/useI18n";
import { useClientCreditControl } from "../../composables/useClientCreditControl";
import { formatNumber, formatMoney } from "../../utils/money";
import { clientDisplayName, clientSecondaryName, formatDiscountPercent } from "../../utils/clientDisplay";
import { normalizeTier } from "../../utils/pricing";
import AppButton from "../ui/AppButton.vue";
import DialogShell from "../ui/DialogShell.vue";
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
const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();
onMounted(() => { loadClientCreditControl(); });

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

// 未付发票按当前账龄截止日算，和上面的账龄卡片、列表口径一致。
const orderOverdueDays = (order) => {
  const agingOrder = (props.aging?.orders || []).find(
    (item) => Number(item.order_id) === Number(order.id),
  );
  if (agingOrder?.overdue_days != null) return Number(agingOrder.overdue_days);
  const due = String(order.due_date || "").slice(0, 10);
  if (!due) return null;
  const asOf = String(props.aging?.as_of || new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }));
  const days = Math.floor(
    (new Date(`${asOf}T00:00:00`) - new Date(`${due}T00:00:00`)) / 86400000,
  );
  return days > 0 ? days : 0;
};

const orderOverdueText = (order) => {
  const days = orderOverdueDays(order);
  if (days == null) return localize("Sin fecha de vencimiento");
  if (days > 0) return localizeTemplate("Vencida hace {days} días", { days });
  return localize("Por vencer");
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
