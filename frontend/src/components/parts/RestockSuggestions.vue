<script setup>
import { ref, computed, onMounted } from "vue";
import { apiFetch } from "../../utils/api";
import { useI18n } from "../../composables/useI18n";

const emit = defineEmits(["create-po-from-suggestions", "navigate-back"]);
const { t } = useI18n();

const restockSuggestions = ref([]);
const selectedSuggestionIds = ref([]);

const isAllSuggestionsSelected = computed(
  () =>
    restockSuggestions.value.length > 0 &&
    selectedSuggestionIds.value.length === restockSuggestions.value.length,
);

const fetchRestockSuggestions = async () => {
  try {
    const res = await apiFetch("/api/procurement/suggestions");
    if (res.ok) {
      const data = await res.json();
      restockSuggestions.value = Array.isArray(data) ? data.filter(Boolean) : [];
      selectedSuggestionIds.value = [];
    }
  } catch (e) {
    console.error(e);
  }
};

const toggleSuggestionSelect = (oem) => {
  const idx = selectedSuggestionIds.value.indexOf(oem);
  if (idx > -1) selectedSuggestionIds.value.splice(idx, 1);
  else selectedSuggestionIds.value.push(oem);
};

const toggleSelectAllSuggestions = (e) => {
  if (e.target.checked)
    selectedSuggestionIds.value = restockSuggestions.value.map((i) => i.oem);
  else selectedSuggestionIds.value = [];
};

const generatePOFromSuggestions = () => {
  const selectedItems = restockSuggestions.value.filter((i) =>
    selectedSuggestionIds.value.includes(i.oem),
  );
  if (selectedItems.length === 0) return;
  emit("create-po-from-suggestions", selectedItems);
  emit("navigate-back");
};

onMounted(fetchRestockSuggestions);
</script>

<template>
  <div class="space-y-4 mt-2">
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-4"
    >
      <p class="text-xs text-amber-700 dark:text-amber-400 font-bold">
        {{ $tv("Los productos con stock bajo aparecerán aquí. Selecciónelos para generar una orden.") }}
      </p>
      <button
        @click="fetchRestockSuggestions"
        class="text-xs bg-surface border border-line hover:bg-surface-raised h-[38px] px-4 rounded-md font-bold text-secondary shadow-sm hover:bg-surface-raised cursor-pointer"
      >
        Actualizar
      </button>
    </div>
    <div
      class="bg-surface rounded-xl border border-line/80 shadow-xs flex flex-col overflow-hidden"
    >
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead class="bg-surface-raised/50 shadow-sm z-10">
            <tr
              class="border-b border-line text-xs font-black text-muted uppercase tracking-wider"
            >
              <th class="py-3 px-4 w-12 text-center">
                <input
                  type="checkbox"
                  :checked="isAllSuggestionsSelected"
                  @change="toggleSelectAllSuggestions"
                  class="rounded border-line-strong text-amber-500 dark:text-amber-400 w-4 h-4 cursor-pointer"
                />
              </th>
              <th class="py-3 px-4">
                {{ t?.restock?.product || $tv("Producto") }}
              </th>
              <th class="py-3 px-4">{{ $tv('Stock Actual') }}</th>
              <th class="py-3 px-4 text-emerald-600 dark:text-emerald-400">
                Reponer
              </th>
              <th class="py-3 px-4">{{ $tv('Costo') }}</th>
              <th class="py-3 px-4">
                {{ t?.restock?.totalEstimated || $tv("Total Estimado") }}
              </th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-700 text-sm">
            <tr v-if="restockSuggestions.length === 0">
              <td
                colspan="6"
                class="py-16 text-center text-muted text-xs font-bold"
              > {{ $tv('Inventario saludable, sin sugerencias.') }} </td>
            </tr>
            <tr
              v-for="item in restockSuggestions"
              :key="item.oem"
              :class="[
                'transition-colors cursor-pointer',
                selectedSuggestionIds.includes(item.oem)
                  ? 'bg-amber-500/10 dark:bg-amber-950/30'
                  : 'hover:bg-surface-raised/50',
              ]"
            >
              <td class="py-3 px-4 text-center" @click.stop>
                <input
                  type="checkbox"
                  :checked="selectedSuggestionIds.includes(item.oem)"
                  @change="toggleSuggestionSelect(item.oem)"
                  class="rounded border-line-strong text-amber-500 dark:text-amber-400 w-4 h-4 cursor-pointer"
                />
              </td>
              <td class="py-3 px-4">
                <div class="font-bold text-primary">{{ item.name }}</div>
                <div class="text-xs text-accent dark:text-accent font-mono">
                  {{ item.oem }}
                </div>
              </td>
              <td class="py-3 px-4">
                <span
                  class="bg-rose-500/10 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 px-2 py-1 rounded-md text-xs font-bold"
                  >{{ item.current_stock }}</span
                >
              </td>
              <td
                class="py-3 px-4 font-mono font-bold text-emerald-600 dark:text-emerald-400"
              >
                + {{ item.suggested_qty }}
              </td>
              <td class="py-3 px-4 font-mono text-secondary">
                $ {{ Number(item.unit_price).toFixed(2) }}
              </td>
              <td class="py-3 px-4 font-mono font-bold text-primary">
                $ {{ Number(item.estimated_cost).toFixed(2) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div
        class="p-4 border-t border-line/60 bg-surface-raised/50 flex items-center justify-between shrink-0"
      >
        <span class="text-xs font-bold text-muted"
          > {{ $tv('Seleccionados') }} <strong class="text-amber-600 dark:text-amber-500">{{
            selectedSuggestionIds.length
          }}</strong> {{ $tv('productos') }} </span
        >
        <button
          @click="generatePOFromSuggestions"
          :disabled="selectedSuggestionIds.length === 0"
          class="px-5 h-[38px] bg-amber-500 hover:bg-amber-600 disabled:bg-slate-200 dark:disabled:bg-slate-700 disabled:text-muted text-white rounded-md text-xs font-bold shadow-sm cursor-pointer"
        > {{ $tv('Generar Orden') }} </button>
      </div>
    </div>
  </div>
</template>
