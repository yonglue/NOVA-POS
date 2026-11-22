<!-- 库存报表钻取：单个商品的库存流水 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Movimientos del producto')"
    size="3xl"
    body-class="p-0"
    @close="$emit('close')"
  >
    <div class="flex max-h-[78vh] flex-col">
      <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line/60 px-5 py-4">
        <div>
          <p class="text-sm font-bold text-primary">
            {{ product?.oem || "—" }} · {{ product?.name || "—" }}
          </p>
          <p class="mt-1 text-[11px] text-muted">
            {{ product?.brand || "—" }} · {{ product?.category || "—" }}
            <span v-if="data">
              · {{ $tv("Stock") }}: {{ product?.stock ?? 0 }} / {{ $tv("Punto Reposición") }}: {{ product?.min_stock ?? 0 }}
            </span>
          </p>
        </div>
        <AppButton variant="ghost" size="sm" @click="$emit('close')">{{ $tv("Cerrar ventana") }}</AppButton>
      </div>

      <div v-if="errorText" class="mx-5 mt-4 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
        {{ errorText }}
      </div>
      <div v-if="loading" class="px-5 py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>

      <template v-else-if="data">
        <div class="grid grid-cols-2 gap-2 px-5 py-4 md:grid-cols-3">
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Movimientos") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-primary">{{ data.total || 0 }}</p>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Entradas de inventario") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-success">{{ data.total_in || 0 }}</p>
          </div>
          <div class="rounded-lg border border-line/70 bg-surface-raised/40 px-3 py-2">
            <p class="text-[10px] font-semibold uppercase tracking-wide text-muted">{{ $tv("Salidas de inventario") }}</p>
            <p class="mt-1 font-mono text-sm font-bold text-warning">{{ data.total_out || 0 }}</p>
          </div>
        </div>

        <div class="min-h-0 flex-1 overflow-auto px-5 pb-4">
          <BaseTable
            embedded
            :columns="columns"
            :data="rows"
            row-key="__row"
            min-width="min-w-[900px]"
            :empty-text="$tv('Sin movimientos para este producto')"
          >
            <template #cell-type="{ row }">
              <span class="text-xs font-semibold">{{ typeLabel(row.type) }}</span>
            </template>
            <template #cell-quantity="{ row }">
              <span class="font-mono tabular-nums" :class="isInbound(row.type) ? 'text-success' : 'text-warning'">
                {{ isInbound(row.type) ? "+" : "" }}{{ row.quantity }}
              </span>
            </template>
            <template #cell-unit_price="{ row }">
              <span class="font-mono tabular-nums">{{ formatMoney(row.unit_price) }}</span>
            </template>
            <template #cell-total_amount="{ row }">
              <span class="font-mono tabular-nums">{{ formatMoney(row.total_amount) }}</span>
            </template>
          </BaseTable>
        </div>
      </template>
    </div>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { localize, useI18n } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  productId: { type: [Number, String], default: null },
});
defineEmits(["close"]);
const { currentLang } = useI18n();

const loading = ref(false);
const errorText = ref("");
const data = ref(null);

const product = computed(() => data.value?.product || null);
const rows = computed(() =>
  (data.value?.rows || []).map((row, index) => ({
    ...row,
    __row: `${row.id || index}-${index}`,
  })),
);
const showCosts = computed(() => (data.value?.rows || []).some((row) => "unit_price" in row));
const columns = computed(() => {
  void currentLang.value;
  const base = [
    { key: "timestamp", label: localize("Fecha"), kind: "date" },
    { key: "type", label: localize("Tipo"), kind: "text" },
    { key: "quantity", label: localize("Cantidad"), kind: "int", align: "right" },
    { key: "balance_after", label: localize("Saldo"), kind: "int", align: "right" },
  ];
  if (showCosts.value) {
    base.push(
      { key: "unit_price", label: localize("Costo (USD)"), kind: "money", align: "right" },
      { key: "total_amount", label: localize("Total (USD)"), kind: "money", align: "right" },
    );
  }
  base.push(
    { key: "customer_or_supplier", label: localize("Cliente / Proveedor"), kind: "text" },
    { key: "reason", label: localize("Motivo"), kind: "text" },
    { key: "operator", label: localize("Operador"), kind: "text" },
  );
  return base;
});

function isInbound(type) {
  return ["IN", "PURCHASE_RECEIVE"].includes(type);
}
const TYPE_KEYS = {
  IN: "Entrada de inventario",
  PURCHASE_RECEIVE: "Compra recibida",
  OUT: "Salida de inventario",
  ADJUSTMENT: "Ajuste de inventario",
};
function typeLabel(type) {
  return localize(TYPE_KEYS[type] || type || "—");
}

async function loadMovements() {
  if (!props.productId) return;
  loading.value = true;
  errorText.value = "";
  data.value = null;
  try {
    const res = await apiFetch(`/api/reports/center/inventory/${props.productId}/movements`);
    if (!res.ok) throw new Error(await readApiError(res));
    data.value = await res.json();
  } catch (e) {
    errorText.value = e.message || "No se pudieron cargar los movimientos";
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.visible, props.productId],
  ([visible]) => {
    if (visible) loadMovements();
  },
  { immediate: true },
);
</script>
