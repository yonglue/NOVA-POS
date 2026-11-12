<template>
  <div
    class="fixed inset-0 z-[80] flex items-center justify-center bg-slate-950/60 p-3 backdrop-blur-sm md:p-6"
    @click.self="close"
  >
    <section
      role="dialog"
      aria-modal="true"
      :aria-label="dialogTitle"
      class="flex max-h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
    >
      <header
        class="flex items-center justify-between border-b border-line px-5 py-4 md:px-7"
      >
        <div>
          <h2 class="text-lg font-black text-primary">{{ dialogTitle }}</h2>
          <p class="mt-1 text-xs text-muted">
            {{ $tv("Escanee un código o busque por producto y presione Enter.") }}
          </p>
        </div>
        <button
          type="button"
          class="rounded-lg px-3 py-2 text-muted hover:bg-surface-raised hover:text-primary"
          :aria-label="$tv('Cerrar')"
          :disabled="isSubmitting"
          @click="close"
        >
          <X :size="20" />
        </button>
      </header>

      <div class="min-h-0 flex-1 space-y-4 overflow-y-auto p-5 md:p-7">
        <div class="relative">
          <label
            for="batch-product-search"
            class="mb-1.5 block text-xs font-bold uppercase tracking-wide text-secondary"
          >
            {{ $tv("Escanear o buscar producto") }}
          </label>
          <div class="flex gap-2">
            <div class="relative min-w-0 flex-1">
              <Search
                class="absolute left-3 top-1/2 -translate-y-1/2 text-muted"
                :size="18"
              />
              <input
                id="batch-product-search"
                ref="searchInput"
                v-model="searchQuery"
                type="search"
                autocomplete="off"
                :placeholder="$tv('Código de barras, OEM o nombre')"
                class="h-12 w-full rounded-xl border border-line bg-surface-raised pl-10 pr-4 text-sm text-primary outline-none focus:border-accent"
                :disabled="isSubmitting"
                @keydown.enter.prevent="addSearchResult"
              />
            </div>
            <button
              type="button"
              class="h-12 shrink-0 rounded-xl bg-accent px-5 text-sm font-bold text-white hover:bg-accent-hover disabled:opacity-50"
              :disabled="isSearching || !searchQuery.trim() || isSubmitting"
              @click="addSearchResult"
            >
              {{ isSearching ? $tv("Buscando...") : $tv("Agregar") }}
            </button>
          </div>

          <div
            v-if="searchResults.length > 0 && searchQuery.trim()"
            class="absolute left-0 right-0 top-full z-10 mt-1 max-h-64 overflow-y-auto rounded-xl border border-line bg-surface p-1 shadow-xl"
          >
            <button
              v-for="part in searchResults"
              :key="part.id"
              type="button"
              class="flex w-full items-center justify-between gap-4 rounded-lg px-3 py-2 text-left hover:bg-surface-raised"
              @click="addPart(part)"
            >
              <span class="min-w-0">
                <span class="block truncate text-sm font-bold text-primary">
                  {{ part.name }}
                </span>
                <span class="block truncate text-xs text-muted">
                  {{ part.oem }}<template v-if="part.barcode"> · {{ part.barcode }}</template>
                </span>
              </span>
              <span class="shrink-0 text-xs text-secondary">
                {{ $tv("Stock") }}: {{ part.stock }}
              </span>
            </button>
          </div>
        </div>

        <div
          v-if="direction === 'OUT' && hasInsufficientStock"
          role="alert"
          class="rounded-xl border border-rose-300 bg-rose-500/10 px-4 py-3 text-sm font-bold text-rose-700 dark:text-rose-400"
        >
          {{ $tv("Hay cantidades superiores al stock disponible. Corrija las filas marcadas.") }}
        </div>

        <div class="overflow-x-auto rounded-xl border border-line">
          <table class="w-full min-w-[760px] text-left">
            <thead class="bg-surface-raised text-xs font-bold uppercase text-muted">
              <tr>
                <th class="px-4 py-3">{{ $tv("Producto") }}</th>
                <th class="px-4 py-3 text-center">{{ $tv("Stock actual") }}</th>
                <th class="px-4 py-3 text-center">{{ $tv("Cantidad") }}</th>
                <th class="px-4 py-3 text-center">{{ $tv("Unidad") }}</th>
                <th class="px-4 py-3 text-right">{{ $tv("Precio unitario") }}</th>
                <th class="px-4 py-3 text-right">{{ $tv("Subtotal") }}</th>
                <th class="px-4 py-3 text-center">{{ $tv("Acciones") }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-if="items.length === 0">
                <td colspan="7" class="px-4 py-12 text-center text-sm text-muted">
                  {{ $tv("Escanee o busque productos para agregarlos.") }}
                </td>
              </tr>
              <tr
                v-for="item in items"
                :key="item.part.id"
                :class="
                  isInsufficient(item)
                    ? 'bg-rose-500/10 text-rose-700 dark:text-rose-400'
                    : 'text-primary'
                "
              >
                <td class="px-4 py-3">
                  <span class="block font-bold">{{ item.part.name }}</span>
                  <span class="text-xs text-muted">{{ item.part.oem }}</span>
                </td>
                <td class="px-4 py-3 text-center font-mono">
                  {{ item.part.stock }}
                </td>
                <td class="px-4 py-3 text-center">
                  <input
                    v-model.number="item.quantity"
                    type="number"
                    min="1"
                    step="1"
                    class="w-24 rounded-lg border border-line bg-surface px-2 py-2 text-center font-mono outline-none focus:border-accent"
                    :class="
                      isInsufficient(item)
                        ? 'border-rose-500 text-rose-600'
                        : ''
                    "
                    :aria-label="$tv('Cantidad')"
                    :disabled="isSubmitting"
                  />
                </td>
                <td class="px-4 py-3 text-center">
                  <select
                    v-model="item.unit"
                    class="rounded-lg border border-line bg-surface px-2 py-2 text-sm text-primary outline-none focus:border-accent"
                    :aria-label="$tv('Unidad')"
                    :disabled="isSubmitting"
                  >
                    <option value="base">{{ item.part.base_unit || '个' }}</option>
                    <option value="packaging">{{ item.part.packaging_unit || '箱' }}</option>
                  </select>
                </td>
                <td class="px-4 py-3 text-right">
                  <input
                    v-model.number="item.unit_price"
                    type="number"
                    min="0"
                    step="0.01"
                    class="w-28 rounded-lg border border-line bg-surface px-2 py-2 text-right font-mono outline-none focus:border-accent"
                    :aria-label="$tv('Precio unitario')"
                    :disabled="isSubmitting"
                  />
                </td>
                <td class="px-4 py-3 text-right font-mono font-bold">
                  ${{ lineTotal(item).toFixed(2) }}
                </td>
                <td class="px-4 py-3 text-center">
                  <button
                    type="button"
                    class="rounded-lg p-2 text-rose-600 hover:bg-rose-500/10"
                    :aria-label="$tv('Eliminar')"
                    :disabled="isSubmitting"
                    @click="removeItem(item.part.id)"
                  >
                    <Trash2 :size="17" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="grid gap-4 md:grid-cols-2">
          <label class="block text-xs font-bold uppercase tracking-wide text-secondary">
            {{ $tv("Motivo") }}
            <select
              v-model="reason"
              class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-normal normal-case text-primary outline-none focus:border-accent"
              :disabled="isSubmitting"
            >
              <option
                v-for="option in reasonOptions"
                :key="option.value"
                :value="option.value"
              >
                {{ $tv(option.label) }}
              </option>
            </select>
          </label>
          <label class="block text-xs font-bold uppercase tracking-wide text-secondary">
            {{ direction === "IN" ? $tv("Proveedor / nota (opcional)") : $tv("Nota (opcional)") }}
            <input
              v-model.trim="reference"
              type="text"
              maxlength="200"
              class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-normal normal-case text-primary outline-none focus:border-accent"
              :placeholder="$tv('Referencia o comentario')"
              :disabled="isSubmitting"
            />
          </label>
        </div>
          <div class="mt-4">
            <label class="block text-xs font-bold uppercase tracking-wide text-secondary">
              {{ $tv("Autorizado por (Opcional)") }}
            </label>
            <input
              v-model="authorizedBy"
              type="text"
              class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-normal text-primary outline-none focus:border-accent"
              :disabled="isSubmitting"
              placeholder="Ej: Gerente"
            />
          </div>
      </div>

      <footer
        class="flex flex-wrap items-center justify-between gap-4 border-t border-line bg-surface-raised/50 px-5 py-4 md:px-7"
      >
        <div>
          <span class="text-xs font-bold uppercase text-muted">
            {{ $tv("Total del movimiento") }}
          </span>
          <strong class="ml-3 font-mono text-xl text-primary">
            ${{ totalAmount.toFixed(2) }}
          </strong>
        </div>
        <div class="flex gap-2">
          <button
            type="button"
            class="rounded-xl border border-line px-5 py-3 text-sm font-bold text-secondary hover:bg-surface"
            :disabled="isSubmitting"
            @click="close"
          >
            {{ $tv("Cancelar") }}
          </button>
          <button
            type="button"
            class="rounded-xl px-6 py-3 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50"
            :class="direction === 'IN' ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-amber-600 hover:bg-amber-700'"
            :disabled="!canSubmit"
            @click="submit"
          >
            {{ isSubmitting ? $tv("Enviando...") : submitLabel }}
          </button>
        </div>
      </footer>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch, nextTick } from "vue";


import { Search, Trash2, X } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const props = defineProps({
  direction: { type: String, required: true, validator: (value) => ["IN", "OUT"].includes(value) },
});

const emit = defineEmits(["close", "submitted"]);
const { showToast } = useNotifications();
const items = ref([]);
const authorizedBy = ref("")
const reason = ref("");
const reference = ref("");
const searchQuery = ref("");
const searchResults = ref([]);
const searchedQuery = ref("");
const isSearching = ref(false);
const isSubmitting = ref(false);
const searchInput = ref(null);
let searchTimer;
let searchRequestId = 0;

const inboundReasons = [
  { value: "MANUAL_RECEIPT", label: "Reposición manual" },
  { value: "CUSTOMER_RETURN", label: "Devolución de cliente" },
];
const outboundReasons = [
  { value: "DAMAGE", label: "Producto dañado" },
  { value: "INVENTORY_LOSS", label: "Pérdida de inventario" },
  { value: "SUPPLIER_RETURN", label: "Devolución a proveedor" },
];
const reasonOptions = computed(() =>
  props.direction === "IN" ? inboundReasons : outboundReasons,
);
const dialogTitle = computed(() =>
  props.direction === "IN"
    ? localize("Carga masiva de inventario")
    : localize("Descarga masiva de inventario"),
);
const submitLabel = computed(() =>
  props.direction === "IN"
    ? localize("Confirmar entrada")
    : localize("Confirmar salida"),
);
const hasInsufficientStock = computed(() => items.value.some(isInsufficient));
const hasInvalidItem = computed(() =>
  items.value.some(
    (item) =>
      !Number.isInteger(Number(item.quantity)) ||
      Number(item.quantity) <= 0 ||
      !Number.isFinite(Number(item.unit_price)) ||
      Number(item.unit_price) < 0,
  ),
);
const totalAmount = computed(() =>
  items.value.reduce((sum, item) => sum + lineTotal(item), 0),
);
const canSubmit = computed(
  () =>
    items.value.length > 0 &&
    !!reason.value &&
    !hasInvalidItem.value &&
    !(props.direction === "OUT" && hasInsufficientStock.value) &&
    !isSubmitting.value,
);

const lineTotal = (item) =>
  baseQuantity(item) * (Number(item.unit_price) || 0);

const baseQuantity = (item) =>
  (Number(item.quantity) || 0) *
  (item.unit === "packaging" ? Number(item.part.packaging_qty) || 1 : 1);

const isInsufficient = (item) =>
  props.direction === "OUT" &&
  baseQuantity(item) > Number(item.part.stock);

const close = () => {
  if (!isSubmitting.value) emit("close");
};

const addPart = (part) => {
  const existing = items.value.find((item) => item.part.id === part.id);
  if (existing) {
    existing.quantity = (Number(existing.quantity) || 0) + 1;
  } else {
    items.value.push({
      part,
      quantity: 1,
      unit: "base",
      unit_price: Number(part.cost_price) || 0,
    });
  }
  searchQuery.value = "";
  searchResults.value = [];
  nextTick(() => searchInput.value?.focus());
};

const searchParts = async (query) => {
  const term = query.trim();
  if (!term) {
    searchResults.value = [];
    searchedQuery.value = "";
    return [];
  }

  const requestId = ++searchRequestId;
  searchResults.value = [];
  isSearching.value = true;
  try {
    const response = await apiFetch(
      `/api/parts/search?q=${encodeURIComponent(term)}`,
    );
    if (!response.ok) {
      showToast(await readApiError(response), "error");
      searchResults.value = [];
      return null;
    }
    const data = await response.json();
    const results = Array.isArray(data) ? data.filter(Boolean) : [];
    if (requestId === searchRequestId) {
      searchedQuery.value = term;
      searchResults.value = results;
    }
    return results;
  } catch (error) {
    console.error("Failed to search products for batch inventory movement", error);
    showToast(localize("No se pudieron buscar productos."), "error");
    if (requestId === searchRequestId) {
      searchedQuery.value = term;
      searchResults.value = [];
    }
    return null;
  } finally {
    if (requestId === searchRequestId) isSearching.value = false;
  }
};

watch(searchQuery, (query) => {
  clearTimeout(searchTimer);
  if (!query.trim()) {
    searchResults.value = [];
    searchedQuery.value = "";
    return;
  }
  searchTimer = setTimeout(() => searchParts(query), 250);
});

const addSearchResult = async () => {
  const term = searchQuery.value.trim();
  if (!term || isSearching.value) return;
  clearTimeout(searchTimer);
  const results = searchedQuery.value === term
    ? searchResults.value
    : await searchParts(term);
  if (!results) return;
  if (results.length === 0) {
    showToast(localize("No se encontraron productos."), "error");
    return;
  }

  const normalizedTerm = term.toLocaleLowerCase();
  const exactMatch = results.find(
    (part) =>
      part.barcode?.toLocaleLowerCase() === normalizedTerm ||
      part.oem?.toLocaleLowerCase() === normalizedTerm,
  );
  if (exactMatch) {
    addPart(exactMatch);
  } else if (results.length === 1) {
    addPart(results[0]);
  } else {
    showToast(localize("Seleccione un producto de la lista."));
  }
};

const removeItem = (partId) => {
  items.value = items.value.filter((item) => item.part.id !== partId);
};

const submit = async () => {
  if (!canSubmit.value) return;
  isSubmitting.value = true;
  try {
    const response = await apiFetch("/api/inventory/batch-movements", {
      method: "POST",
      body: JSON.stringify({
        direction: props.direction,
        reason: reason.value,
        authorized_by: authorizedBy.value,
        reference: reference.value,
        items: items.value.map((item) => ({
          part_id: item.part.id,
          quantity: Number(item.quantity),
          unit: item.unit,
          unit_price: Number(item.unit_price),
        })),
      }),
    });
    if (!response.ok) {
      showToast(await readApiError(response), "error");
      return;
    }

    const result = await response.json();
    showToast(
      `${localize("Movimiento de inventario guardado.")} ${result.batch_no || ""}`,
      "success",
    );
    emit("submitted", result);
    emit("close");
  } catch (error) {
    console.error("Failed to submit batch inventory movement", error);
    showToast(localize("No se pudo guardar el movimiento de inventario."), "error");
  } finally {
    isSubmitting.value = false;
  }
};

watch(
  () => props.direction,
  (direction) => {
    reason.value =
      direction === "IN" ? inboundReasons[0].value : outboundReasons[0].value;
  },
  { immediate: true },
);

watch(
  searchInput,
  (input) => {
    if (input) nextTick(() => input.focus());
  },
  { flush: "post" },
);

onBeforeUnmount(() => clearTimeout(searchTimer));

onMounted(() => {
  const draft = localStorage.getItem('batch_inventory_draft');
  if (draft) {
    try {
      const parsed = JSON.parse(draft);
      if (Array.isArray(parsed) && parsed.length > 0) {
        items.value = parsed;
        // 重新计算金额等，如果原代码有这个需求
      }
    } catch (e) {
      console.error("Failed to parse draft", e);
    }
  }
});

// 监听 items 变化，实时保存
watch(items, (newVal) => {
  if (newVal.length > 0) {
    localStorage.setItem('batch_inventory_draft', JSON.stringify(newVal));
  } else {
    localStorage.removeItem('batch_inventory_draft');
  }
}, { deep: true });

// 清除草稿的方法
const clearDraft = () => {
  localStorage.removeItem('batch_inventory_draft');
};

</script>
