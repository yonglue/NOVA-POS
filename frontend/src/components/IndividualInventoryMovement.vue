<!-- 单笔出入库：自由加减入口归到 Cargar y descargar > Individual -->
<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface px-4 py-3">
      <div>
        <h3 class="text-sm font-black text-primary">{{ $tv("Movimiento individual") }}</h3>
        <p class="mt-0.5 text-[11px] text-muted">
          {{ $tv("Registra una entrada o salida manual. El stock no puede quedar negativo.") }}
        </p>
      </div>
      <AppSegmented
        :model-value="direction"
        :items="directionTabs"
        size="sm"
        :aria-label="$tv('Tipo')"
        @update:model-value="direction = $event"
      />
    </div>

    <div class="overflow-visible rounded-xl border border-line bg-surface shadow-xs">
      <div class="grid gap-4 p-4 md:grid-cols-2">
        <div class="relative">
          <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv("Producto") }}</label>
          <input
            ref="searchRef"
            v-model="query"
            data-testid="inventory-individual-product"
            type="text"
            :placeholder="$tv('Buscar producto por código o nombre')"
            class="h-[34px] w-full rounded-lg border border-line bg-surface px-3 text-[13px] font-semibold text-primary placeholder:font-medium outline-none focus:border-accent"
            @input="handleSearch"
            @keydown="handleSearchKeydown"
          />
          <div
            v-if="searchResults.length || searching || searchError || searchTouched"
            class="absolute left-0 right-0 z-50 mt-1 overflow-hidden rounded-lg border border-line bg-surface shadow-xl"
            style="top: 100%"
          >
            <div v-if="searchResults.length" class="max-h-[320px] overflow-y-auto">
              <button
                v-for="item in searchResults"
                :key="item.id"
                type="button"
                class="flex w-full items-center justify-between border-b border-line px-3 py-2 text-left last:border-0 hover:bg-surface-raised"
                @mousedown.prevent="selectPart(item)"
              >
                <span class="min-w-0">
                  <span class="block truncate text-xs font-bold text-primary">{{ item.name }}</span>
                  <span class="font-mono text-[10px] text-muted">{{ item.oem }}</span>
                </span>
                <span class="shrink-0 font-mono text-[11px] text-muted">{{ $tv("Stock") }}: {{ formatQty(item.stock) }}</span>
              </button>
            </div>
            <p v-else-if="searching" class="px-3 py-3 text-xs text-muted">{{ $tv("Buscando...") }}</p>
            <p v-else-if="searchError" class="px-3 py-3 text-xs text-danger">{{ $tv("No se pudo buscar. Intente de nuevo.") }}</p>
            <p v-else class="px-3 py-3 text-xs text-muted">{{ $tv("Sin resultados") }}</p>
            <p v-if="searchResults.length" class="border-t border-line px-3 py-1.5 text-[10px] text-muted">
              {{ $tv("Mostrando") }} {{ searchResults.length }} / {{ searchTotal }} {{ $tv("resultados") }}
            </p>
          </div>
          <p v-if="selected" class="mt-1 text-[11px] text-muted">
            <span class="font-mono font-bold text-secondary">{{ selected.oem }}</span>
            · {{ selected.name }}
          </p>
        </div>

        <div class="rounded-xl border border-line bg-surface-raised/50 p-3">
          <p class="text-[10px] font-bold uppercase tracking-wide text-muted">{{ $tv("Stock actual") }}</p>
          <p class="mt-1 font-mono text-2xl font-black text-primary">
            {{ selected ? formatQty(selected.stock) : "—" }}
          </p>
          <p v-if="isInsufficient" class="mt-1 text-[11px] font-semibold text-danger">
            {{ $tv("Stock insuficiente") }} ({{ formatQty(selected?.stock ?? 0) }} < {{ formatQty(quantity) }})
          </p>
          <p v-else-if="selected" class="mt-1 text-[11px] text-muted">
            {{ direction === "IN" ? $tv("Entrada de mercancía") : $tv("Salida de mercancía") }}
          </p>
        </div>
      </div>

      <div class="grid gap-4 px-4 pb-4 md:grid-cols-3">
        <BaseInput
          v-model.number="quantity"
          data-testid="inventory-individual-quantity"
          type="number"
          :min="selected?.base_unit_allows_decimal ? '0.001' : '1'"
          :step="qtyStep(Boolean(selected?.base_unit_allows_decimal))"
          :inputmode="qtyInputMode(Boolean(selected?.base_unit_allows_decimal))"
          :label="$tv('Cantidad')"
          @change="normalizeQuantity"
        />
        <BaseInput
          v-model.number="unitPrice"
          type="number"
          step="0.01"
          min="0"
          :label="$tv('Precio unitario')"
        />
        <BaseInput
          v-model="counterparty"
          :label="$tv('Proveedor / Nota')"
          :placeholder="$tv('Referencia o comentario')"
        />
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
        <p class="text-[11px] text-muted">
          {{ $tv("La validación final de stock la hace el servidor al confirmar.") }}
        </p>
        <AppButton
          variant="primary"
          size="md"
          write-action
          data-testid="inventory-individual-submit"
          :loading="isSubmitting"
          :disabled="!canSubmit"
          @click="submit"
        >
          {{ $tv("Registrar Movimiento") }}
        </AppButton>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseInput from "./ui/BaseInput.vue";
import { formatQty, qtyStep, qtyInputMode, normalizeQty } from "../utils/quantity";

const emit = defineEmits(["submitted"]);
const { showToast } = useNotifications();

const direction = ref("OUT");
const query = ref("");
const selected = ref(null);
const quantity = ref(1);
const unitPrice = ref(0);
const counterparty = ref("");
const searchResults = ref([]);
const searching = ref(false);
const searchError = ref(false);
const searchTouched = ref(false);
const searchTotal = ref(0);
const isSubmitting = ref(false);
const searchRef = ref(null);

// 进入"单笔"页签就把光标放到搜索框。
onMounted(() => nextTick(() => searchRef.value?.focus()));
let searchTimer;
let submissionId = "";

const directionTabs = computed(() => [
  { value: "OUT", label: localize("Salida de mercancía"), testId: "inventory-individual-direction-out" },
  { value: "IN", label: localize("Entrada de mercancía"), testId: "inventory-individual-direction-in" },
]);

const isInsufficient = computed(
  () =>
    direction.value === "OUT" &&
    selected.value &&
    Number(quantity.value) > Number(selected.value.stock),
);

const allowDecimal = computed(() =>
  Boolean(selected.value?.base_unit_allows_decimal),
);
const quantityMin = computed(() => (allowDecimal.value ? 0.001 : 1));
const normalizeQuantity = () => {
  quantity.value = normalizeQty(quantity.value, {
    allowDecimal: allowDecimal.value,
    min: quantityMin.value,
  });
};
const canSubmit = computed(
  () =>
    !!selected.value &&
    Number(quantity.value) > 0 &&
    (allowDecimal.value || Number.isInteger(Number(quantity.value))) &&
    Number(unitPrice.value) >= 0 &&
    !isInsufficient.value &&
    !isSubmitting.value,
);

const handleSearch = () => {
  selected.value = null;
  searchResults.value = [];
  searchError.value = false;
  searchTouched.value = true;
  searchTotal.value = 0;
  const q = query.value.trim();
  clearTimeout(searchTimer);
  if (!q) {
    searching.value = false;
    return;
  }
  searching.value = true;
  searchTimer = setTimeout(async () => {
    try {
      const res = await apiFetch(`/api/products/search?q=${encodeURIComponent(q)}`);
      if (!res.ok) throw new Error(await readApiError(res));
      const data = await res.json();
      const list = Array.isArray(data) ? data : [];
      searchTotal.value = list.length;
      searchResults.value = list.slice(0, 12);
    } catch (e) {
      console.error(e);
      searchResults.value = [];
      searchError.value = true;
    } finally {
      searching.value = false;
    }
  }, 250);
};

const handleSearchKeydown = (event) => {
  if (event.key === "Enter" && searchResults.value.length) {
    event.preventDefault();
    selectPart(searchResults.value[0]);
  } else if (event.key === "Escape") {
    searchResults.value = [];
  }
};

const selectPart = (part) => {
  selected.value = part;
  query.value = `${part.oem} · ${part.name}`;
  searchResults.value = [];
  searching.value = false;
  searchError.value = false;
  searchTouched.value = false;
  searchTotal.value = 0;
  unitPrice.value = Number(part.cost_price) || 0;
  quantity.value = 1;
  nextTick(() => searchRef.value?.focus());
};

const reset = () => {
  selected.value = null;
  query.value = "";
  quantity.value = 1;
  unitPrice.value = 0;
  counterparty.value = "";
  searchResults.value = [];
  searching.value = false;
  searchError.value = false;
  searchTouched.value = false;
  searchTotal.value = 0;
  submissionId = "";
  nextTick(() => searchRef.value?.focus());
};

const submit = async () => {
  if (!canSubmit.value || !selected.value) return;
  isSubmitting.value = true;
  if (!submissionId) {
    submissionId =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : Date.now().toString(36) + Math.random().toString(36).slice(2);
  }
  const payloadOem = selected.value.oem;
  try {
    const res = await apiFetch("/api/transactions", {
      method: "POST",
      requestId: submissionId,
      body: JSON.stringify({
        type: direction.value,
        part_oem: selected.value.oem,
        part_name: selected.value.name,
        quantity: normalizeQty(quantity.value, {
          allowDecimal: Boolean(selected.value?.base_unit_allows_decimal),
          min: quantityMin.value,
        }),
        unit_price: Number(unitPrice.value),
        customer_or_supplier: counterparty.value,
      }),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    // 入库/出库成功后，直接把新的库存结余写进提示里：
    // 这张表单保存后会清空，不写出来收银员看不出库存已经动了。
    let stockAfter = null;
    try {
      const saved = await res.json();
      stockAfter = saved?.balance_after ?? null;
    } catch (_) {
      stockAfter = null;
    }
    const okText =
      stockAfter === null
        ? localize("Registro guardado")
        : `${localize("Registro guardado")} · ${localize("Stock")}: ${formatQty(stockAfter)}`;
    showToast(okText, "success");
    reset();
    window.dispatchEvent(new Event("erp:inventory-changed"));
    emit("submitted", { oem: payloadOem, direction: direction.value });
  } catch (e) {
    console.error(e);
    showToast(localize("No se pudo guardar el movimiento de inventario."), "error");
  } finally {
    isSubmitting.value = false;
  }
};
</script>
