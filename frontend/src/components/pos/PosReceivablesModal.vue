<!-- src/components/pos/PosReceivablesModal.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cuentas por cobrar vencidas')"
    size="standard"
    panel-class="!h-[589px] !w-[94vw] !max-w-[1180px] !max-h-[88vh]"
    body-class="p-0 overflow-hidden"
    @update:visible="$emit('update:visible', $event)"
  >
    <div ref="listRef" class="flex h-full min-h-0 flex-col gap-5 overflow-y-auto p-5">
      <!-- 汇总 -->
      <div class="grid grid-cols-3 gap-3">
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <div class="text-[11px] font-bold uppercase text-muted tracking-wide">{{ $tv("Total vencido") }}</div>
          <div class="mt-1 font-mono font-black text-danger text-lg leading-tight">
            {{ formatMoney(summary.total_overdue_usd || 0) }}
          </div>
        </div>
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <div class="text-[11px] font-bold uppercase text-muted tracking-wide">{{ $tv("Clientes") }}</div>
          <div class="mt-1 font-mono font-black text-primary text-lg leading-tight">{{ summary.clients_count || 0 }}</div>
        </div>
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <div class="text-[11px] font-bold uppercase text-muted tracking-wide">{{ $tv("Facturas") }}</div>
          <div class="mt-1 font-mono font-black text-primary text-lg leading-tight">{{ summary.orders_count || 0 }}</div>
        </div>
      </div>

      <div class="text-[11px] text-muted font-bold">
        {{ $tv("Corte") }}: <span class="font-mono text-secondary">{{ summary.as_of || "-" }}</span>
        · {{ $tv("Solo se listan facturas con saldo y fecha de vencimiento pasada") }}
      </div>

      <AppEmptyState
        v-if="!loading && !(summary.clients || []).length"
        :icon="CheckCircle2"
        :title="$tv('Sin cuentas vencidas')"
        :description="$tv('Todas las facturas a crédito están al día.')"
      />

      <div v-else class="flex flex-col gap-2">
        <div
          v-for="row in summary.clients"
          :key="row.client_id || row.client_name"
          :data-active="activeIndex === clientFlatIndex(row)"
          :class="[
            'rounded-xl border bg-danger/5 overflow-hidden',
            activeIndex === clientFlatIndex(row) ? 'border-danger ring-1 ring-danger/40' : 'border-danger/30',
          ]"
        >
          <div class="flex items-center justify-between gap-3 px-4 py-3 cursor-pointer" @click="toggle(row)">
            <div class="min-w-0">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="font-bold text-primary truncate">{{ row.client_name }}</span>
                <span class="px-2 py-0.5 rounded border border-danger/40 bg-danger/10 text-danger text-[10px] font-black">
                  {{ row.max_days_overdue }} {{ $tv("días") }}
                </span>
                <span v-if="row.phone" class="text-[11px] text-muted font-mono">{{ row.phone }}</span>
              </div>
              <div class="text-[11px] text-muted font-mono mt-1">
                {{ $tv("Vence desde") }}: {{ row.oldest_due }} ·
                {{ $tv("Deuda total cliente") }}: {{ formatMoney(row.debt) }}<template v-if="clientCreditControlEnabled && Number(row.credit_limit || 0) > 0"> / {{ formatMoney(row.credit_limit) }}</template>
              </div>
            </div>
            <div class="flex items-center gap-3 shrink-0">
              <div class="font-mono font-black text-danger">{{ formatMoney(row.overdue_amount) }}</div>
              <AppButton
                v-if="row.phone"
                variant="secondary"
                size="sm"
                :icon="MessageCircle"
                :tooltip="$tv('Enviar recordatorio por WhatsApp')"
                @click.stop="openWhatsApp(row)"
              />
              <ChevronDown
                :size="16"
                class="text-muted transition-transform"
                :class="expanded.has(row.client_id || row.client_name) ? 'rotate-180' : ''"
              />
            </div>
          </div>

          <div v-if="expanded.has(row.client_id || row.client_name)" class="border-t border-danger/20 bg-surface">
            <div
              v-for="order in row.orders"
              :key="order.order_id"
              :data-active="activeIndex === orderFlatIndex(row, order)"
              :class="[
                'grid grid-cols-12 gap-2 items-center px-4 py-2 text-[11px] border-b border-line/40 last:border-0 transition-colors',
                activeIndex === orderFlatIndex(row, order) ? 'bg-accent/10' : '',
              ]"
            >
              <span class="col-span-3 font-mono font-bold text-accent">{{ order.order_no }}</span>
              <span class="col-span-2 font-mono text-muted">{{ order.due_date }}</span>
              <span class="col-span-2 font-mono" :class="order.days_overdue > 0 ? 'text-danger font-bold' : 'text-muted'">
                {{ order.days_overdue > 0 ? order.days_overdue + "d" : "-" }}
              </span>
              <span class="col-span-2 font-mono text-secondary">{{ formatMoney(order.paid_usd) }}</span>
              <span class="col-span-2 font-mono font-bold text-primary">{{ formatMoney(order.total_usd) }}</span>
              <span class="col-span-1 text-right font-mono font-black text-danger">{{ formatMoney(order.outstanding_usd) }}</span>
            </div>
            <div class="px-4 py-2 text-[10px] text-muted font-mono grid grid-cols-12 gap-2">
              <span class="col-span-3">{{ $tv("Factura") }}</span>
              <span class="col-span-2">{{ $tv("Vence") }}</span>
              <span class="col-span-2">{{ $tv("Atraso") }}</span>
              <span class="col-span-2">{{ $tv("Abonado") }}</span>
              <span class="col-span-2">{{ $tv("Total") }}</span>
              <span class="col-span-1 text-right">{{ $tv("Saldo") }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <span class="text-[11px] text-muted font-bold mr-auto">{{ $tv("↑↓ elegir · Enter ver facturas") }}</span>
      <AppButton variant="secondary" size="lg" @click="$emit('update:visible', false)">
        {{ $tv("Cerrar") }}
      </AppButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import { ChevronDown, MessageCircle, CheckCircle2 } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import AppEmptyState from "../ui/AppEmptyState.vue";
import { formatMoney } from "../../utils/money";
import { localize } from "../../composables/useI18n";
import { useClientCreditControl } from "../../composables/useClientCreditControl";
import { useListKeyboardNav } from "../../composables/useListKeyboardNav";

const props = defineProps({
  visible: Boolean,
  loading: Boolean,
  summary: { type: Object, default: () => ({ clients: [] }) },
  companyName: { type: String, default: "" },
});
const emit = defineEmits(["update:visible", "refresh"]);

const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();
onMounted(() => { loadClientCreditControl(); });

const expanded = ref(new Set());
const toggle = (row) => {
  const key = row.client_id || row.client_name;
  const next = new Set(expanded.value);
  next.has(key) ? next.delete(key) : next.add(key);
  expanded.value = next;
};

watch(
  () => props.visible,
  (open) => {
    if (!open) return;
    // 打开时默认展开最久逾期的一个客户，减少一次点击
    const rows = props.summary?.clients || [];
    expanded.value = new Set(rows.length && rows[0] ? [rows[0].client_id || rows[0].client_name] : []);
  },
);

// 与 Pendientes 同口径：↑↓ 走「客户 → 展开后的发票」二级列表，Enter 展开/收起。
const clientKey = (row) => String(row?.client_id ?? row?.client_name ?? "");
const orderKey = (row, order) => `${clientKey(row)}#${order?.order_id ?? order?.order_no ?? ""}`;

const flatRows = computed(() => {
  const out = [];
  for (const row of props.summary?.clients || []) {
    out.push({ kind: "client", key: clientKey(row), row });
    if (expanded.value.has(row.client_id || row.client_name)) {
      for (const order of row.orders || []) {
        out.push({ kind: "order", key: orderKey(row, order), row, order });
      }
    }
  }
  return out;
});

const clientFlatIndex = (row) =>
  flatRows.value.findIndex((entry) => entry.kind === "client" && entry.key === clientKey(row));

const orderFlatIndex = (row, order) =>
  flatRows.value.findIndex((entry) => entry.kind === "order" && entry.key === orderKey(row, order));

const { activeIndex, listRef } = useListKeyboardNav({
  isOpen: computed(() => props.visible),
  rows: flatRows,
  keyOf: (entry) => entry.key,
  onEnter: (entry) => {
    if (entry.kind === "client") toggle(entry.row);
  },
});

const moneyText = (value) => formatMoney(value || 0, { withSymbol: true });

const openWhatsApp = (row) => {
  const digits = String(row.phone || "").replace(/\D/g, "");
  if (!digits) return;
  // 本地号码 0412xxxxxxx → 国际格式 58412xxxxxxx
  const intl = digits.startsWith("58") ? digits : "58" + digits.replace(/^0/, "");
  const text =
    `Hola ${row.client_name}, le escribimos de ${props.companyName || "la empresa"}. ` +
    `Su cuenta presenta un saldo vencido de ${moneyText(row.overdue_amount)} ` +
    `(${row.orders.length} factura(s), la más antigua vencida hace ${row.max_days_overdue} días). ` +
    `Por favor indíquenos cuándo puede realizar el abono. Gracias.`;
  window.open(`https://wa.me/${intl}?text=${encodeURIComponent(text)}`, "_blank");
};
</script>
