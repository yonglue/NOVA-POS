<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-xl font-bold text-primary">
          {{ $tv("Existencias") }}
        </h2>
        <p class="mt-1 text-xs text-muted">
          {{ $tv("Stock disponible y valoración al costo.") }}
        </p>
      </div>
      <div class="flex items-center gap-3">
        <select v-model="selectedCategory" class="bg-surface border border-line rounded-xl px-4 py-2.5 text-sm font-bold outline-none focus:border-accent">
          <option value="ALL">{{ $tv("Todas las Categorías") }}</option>
          <option v-for="c in categoriesList.filter(c => c.name !== 'General')" :key="c.id" :value="c.name">{{ c.name }}</option>
        </select>
      </div>
      <div class="rounded-xl border border-line bg-surface px-4 py-3">
        <span class="mr-3 text-xs font-bold uppercase text-muted">
          {{ $tv("Valor total del inventario") }}
        </span>
        <strong class="font-mono text-lg text-primary">
          ${{ totalCostValue.toFixed(2) }}
        </strong>
      </div>
    </div>

    <div class="overflow-x-auto rounded-xl border border-line bg-surface">
      <table class="w-full min-w-[760px] text-left">
        <thead class="bg-surface-raised text-xs font-bold uppercase text-muted">
          <tr>
            <th class="px-4 py-3">{{ $tv("Código/OEM") }}</th>
            <th class="px-4 py-3">{{ $tv("Producto") }}</th>
            <th class="px-4 py-3">{{ $tv("Ubicación") }}</th>
            <th class="px-4 py-3 text-right">{{ $tv("Existencias") }}</th>
            <th class="px-4 py-3 text-right">{{ $tv("Costo unitario") }}</th>
            <th class="px-4 py-3 text-right">{{ $tv("Valor del stock") }}</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line text-sm">
          <tr v-if="filteredParts.length === 0">
            <td colspan="6" class="px-4 py-12 text-center text-muted">
              {{ $tv("No hay productos registrados.") }}
            </td>
          </tr>
          <tr v-for="part in filteredParts" :key="part.id" class="text-primary">
            <td class="px-4 py-3 font-mono font-bold text-accent dark:text-accent">
              {{ part.oem }}
            </td>
            <td class="px-4 py-3">
              <span class="block font-bold">{{ part.name }}</span>
              <span class="text-xs text-muted">{{ part.brand }}</span>
            </td>
            <td class="px-4 py-3 text-secondary">
              {{ part.bin_location || "-" }}
            </td>
            <td class="px-4 py-3 text-right font-mono font-bold">
              {{ Number(part.stock) || 0 }} <span class="text-xs text-muted font-normal">{{ part.base_unit || 'Unidad' }}</span>
            </td>
            <td class="px-4 py-3 text-right font-mono">
              ${{ (Number(part.cost_price) || 0).toFixed(2) }}
            </td>
            <td class="px-4 py-3 text-right font-mono font-bold">
              ${{ ((Number(part.stock) || 0) * (Number(part.cost_price) || 0)).toFixed(2) }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { ref, computed } from "vue";
const props = defineProps({
  parts: { type: Array, default: () => [] },
  categoriesList: { type: Array, default: () => [] }
});
const selectedCategory = ref("ALL");
const filteredParts = computed(() => {
  if (selectedCategory.value === "ALL") return props.parts;
  return props.parts.filter(p => p.category === selectedCategory.value);
});

const totalCostValue = computed(() =>
  filteredParts.value.reduce(
    (acc, p) => acc + (Number(p.stock) || 0) * (Number(p.cost_price) || 0),
    0
  )
);
</script>
