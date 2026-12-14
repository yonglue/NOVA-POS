<!-- 班次审计：签账 / 重算 / 实盘三方对照，并把归属异常的单据点名。只读，不改任何数据。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Auditoría del turno')"
    size="2xl"
    body-class="p-5 space-y-4"
    @update:visible="$emit('update:visible', $event)"
  >
    <div v-if="loading" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>
    <div v-else-if="error" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
      {{ error }}
    </div>
    <template v-else-if="audit">
      <!-- 抬头 -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
          <p class="font-mono text-base font-black text-primary">
            #{{ audit.shift.id }} · {{ audit.shift.operator || audit.shift.opened_by || "—" }}
          </p>
          <span class="text-[11px] text-muted">
            {{ audit.window.start }} → {{ audit.window.end }}
          </span>
        </div>
        <div class="flex items-center gap-4 text-right">
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Tasa BCV") }}</p>
            <p class="font-mono text-sm font-bold text-primary">{{ formatNumber(audit.window.rate, 4) }}</p>
          </div>
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Registrado") }}</p>
            <p class="font-mono text-sm font-bold text-primary">{{ formatMoney(audit.booked.total_revenue_usd) }}</p>
          </div>
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Recalculado") }}</p>
            <p class="font-mono text-sm font-bold" :class="Math.abs(audit.recomputed.net_cash_flow_usd - audit.booked.total_revenue_usd) > 0.01 ? 'text-danger' : 'text-primary'">
              {{ formatMoney(audit.recomputed.net_cash_flow_usd) }}
            </p>
          </div>
        </div>
      </div>

      <!-- 检查项 -->
      <div
        class="rounded-lg border px-3 py-2"
        :class="audit.checks.length ? 'border-warning/30 bg-warning/10' : 'border-success/30 bg-success/10'"
      >
        <p class="text-[11px] font-bold uppercase tracking-wide" :class="audit.checks.length ? 'text-warning' : 'text-success'">
          {{ $tv("Hallazgos") }}
        </p>
        <ul v-if="audit.checks.length" class="mt-1 space-y-1 text-xs text-primary">
          <li v-for="(check, index) in audit.checks" :key="index" class="flex gap-1.5">
            <span class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full" :class="check.severity === 'danger' ? 'bg-danger' : 'bg-warning'"></span>
            <span>{{ describe(check) }}</span>
          </li>
        </ul>
        <p v-else class="mt-1 text-xs font-semibold text-success">{{ $tv("Sin hallazgos") }}</p>
      </div>

      <!-- 渠道对照 -->
      <div>
        <p class="mb-2 text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Canales") }}</p>
        <div class="overflow-hidden rounded-lg border border-line">
          <BaseTable
            embedded
            :columns="channelColumns"
            :data="audit.channels"
            row-key="key"
            min-width="min-w-[640px]"
            :empty-text="$tv('Sin datos')"
          >
            <template #cell-key="{ row }">
              <span class="text-xs font-semibold text-primary">{{ channelLabel(row.key) }}</span>
              <span class="ml-1 text-[10px] text-muted">{{ row.currency }}</span>
            </template>
            <template #cell-booked="{ row }">
              <span class="font-mono text-xs tabular-nums">{{ money(row.booked) }}</span>
            </template>
            <template #cell-recomputed="{ row }">
              <span class="font-mono text-xs tabular-nums">{{ money(row.recomputed) }}</span>
            </template>
            <template #cell-actual="{ row }">
              <span class="font-mono text-xs tabular-nums">{{ row.actual === null ? "—" : money(row.actual) }}</span>
            </template>
            <template #cell-gap="{ row }">
              <span
                class="font-mono text-xs font-bold tabular-nums"
                :class="Math.abs(row.delta_booked_recomputed) > 0.01 ? 'text-danger' : 'text-muted'"
              >
                {{ signed(row.delta_booked_recomputed) }}
              </span>
            </template>
          </BaseTable>
        </div>
      </div>

      <!-- 归属分布 -->
      <div>
        <p class="mb-2 text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Atribución de documentos") }}</p>
        <div class="overflow-hidden rounded-lg border border-line">
          <BaseTable
            embedded
            :columns="attributionColumns"
            :data="attributionRows"
            row-key="type"
            min-width="min-w-[720px]"
            :empty-text="$tv('Sin datos')"
          >
            <template #cell-type="{ row }">
              <span class="text-xs font-semibold text-primary">{{ $tv(row.label) }}</span>
            </template>
            <template #cell-owned="{ row }">
              <span class="text-xs">{{ bucketText(row.owned) }}</span>
            </template>
            <template #cell-window_only="{ row }">
              <span class="text-xs" :class="row.window_only.count ? 'text-warning font-semibold' : 'text-muted'">
                {{ bucketText(row.window_only) }}
              </span>
            </template>
            <template #cell-owned_after_end="{ row }">
              <span class="text-xs" :class="row.owned_after_end.count ? 'text-danger font-semibold' : 'text-muted'">
                {{ bucketText(row.owned_after_end) }}
              </span>
            </template>
            <template #cell-other_shift="{ row }">
              <span class="text-xs text-muted">{{ bucketText(row.other_shift) }}</span>
            </template>
          </BaseTable>
        </div>
      </div>

      <!-- 异常单据样例 -->
      <div v-if="audit.samples && audit.samples.owned_after_end.length" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2">
        <p class="text-[11px] font-bold uppercase tracking-wide text-danger">{{ $tv("Documentos después del cierre") }}</p>
        <ul class="mt-1 space-y-0.5 text-xs text-primary">
          <li v-for="row in audit.samples.owned_after_end" :key="`${row.kind}-${row.id}`" class="font-mono">
            {{ row.doc_no }} · {{ row.at }} · {{ money(row.amount_usd) }}
          </li>
        </ul>
      </div>

      <p class="text-[11px] text-muted">{{ $tv("Solo lectura: la auditoría no modifica el turno") }}</p>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney, formatNumber } from "../../utils/money";
import { localize, localizeTemplate, useI18n } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  shiftId: { type: [Number, String], default: null },
});
defineEmits(["update:visible"]);

const loading = ref(false);
const error = ref("");
const audit = ref(null);

const CHANNEL_LABEL = {
  cashUsd: "Efectivo USD",
  cashBs: "Efectivo Bs",
  cardPos: "Punto de Venta",
  biopago: "Biopago",
  pagoMovil: "Pago Móvil",
  transfer: "Transferencia Bs",
  zelle: "Zelle",
  usdt: "USDT",
};
const TYPE_LABEL = {
  sales: "Ventas",
  refunds: "Devoluciones",
  payments: "Cobros",
  expenses: "Gastos",
  payroll: "Nómina",
};

const { currentLang } = useI18n();

const channelColumns = computed(() => {
  void currentLang.value;
  return [
    { key: "key", label: localize("Canal") },
    { key: "booked", label: localize("Registrado"), align: "right" },
    { key: "recomputed", label: localize("Recalculado"), align: "right" },
    { key: "actual", label: localize("Contado"), align: "right" },
    { key: "gap", label: localize("Dif. registro/recalculo"), align: "right" },
  ];
});
const attributionColumns = computed(() => {
  void currentLang.value;
  return [
    { key: "type", label: localize("Tipo") },
    { key: "owned", label: localize("En este turno"), align: "right" },
    { key: "window_only", label: localize("Sin turno (por horario)"), align: "right" },
    { key: "owned_after_end", label: localize("Después del cierre"), align: "right" },
    { key: "other_shift", label: localize("Otro turno"), align: "right" },
  ];
});

const attributionRows = computed(() =>
  (audit.value?.attribution || []).map((row) => ({ ...row, label: TYPE_LABEL[row.type] || row.type })),
);

function channelLabel(key) {
  return CHANNEL_LABEL[key] || key;
}
function money(value) {
  return formatMoney(Number(value || 0));
}
function signed(value) {
  const num = Number(value || 0);
  if (Math.abs(num) <= 0.01) return "0,00";
  return `${num > 0 ? "+" : ""}${formatMoney(num)}`;
}
function bucketText(bucket) {
  if (!bucket || !bucket.count) return "—";
  return `${bucket.count} · ${formatMoney(bucket.amount_usd)}`;
}

function describe(check) {
  const p = check.params || {};
  switch (check.code) {
    case "channel_mismatch":
      return localizeTemplate(
        "El canal {canal} no cuadra: registrado {registrado}, recalculado {recalculado}",
        { canal: channelLabel(p.channel), registrado: money(p.booked), recalculado: money(p.recomputed) },
      );
    case "owned_after_boundary":
      return localizeTemplate(
        "{n} documento(s) de {tipo} por {monto} siguen colgados de este turno pero quedaron después del cierre",
        { n: p.count, tipo: localizeType(p.kind), monto: money(p.amount_usd) },
      );
    case "no_shift_attribution":
      return localizeTemplate(
        "{n} documento(s) de {tipo} sin turno, contados solo por horario ({monto})",
        { n: p.count, tipo: localizeType(p.kind), monto: money(p.amount_usd) },
      );
    case "revenue_mismatch":
      return localizeTemplate(
        "Los ingresos registrados ({registrado}) no coinciden con el recálculo ({recalculado})",
        { registrado: money(p.booked), recalculado: money(p.recomputed) },
      );
    case "closing_in_progress":
      return localizeTemplate("El turno está en cierre (CLOSING); espere o revise el bloqueo", {});
    case "opening_float_pending":
      return localizeTemplate("El fondo de apertura sigue pendiente", {});
    default:
      return check.code;
  }
}
function localizeType(kind) {
  return TYPE_LABEL[kind] || kind;
}

async function load() {
  if (!props.visible || !props.shiftId) return;
  loading.value = true;
  error.value = "";
  audit.value = null;
  try {
    const res = await apiFetch(`/api/pos/shifts/${props.shiftId}/audit`);
    if (!res.ok) throw new Error(await readApiError(res));
    audit.value = await res.json();
  } catch (e) {
    error.value = e.message || localize("No se pudo cargar la auditoría");
  } finally {
    loading.value = false;
  }
}

watch(() => [props.visible, props.shiftId], load, { immediate: true });
</script>
