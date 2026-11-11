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
          <tr v-if="parts.length === 0">
            <td colspan="6" class="px-4 py-12 text-center text-muted">
              {{ $tv("No hay productos registrados.") }}
            </td>
          </tr>
          <tr v-for="part in parts" :key="part.id" class="text-primary">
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
              {{ Number(part.stock) || 0 }}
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
import { computed } from "vue";

const props = defineProps({
  parts: { type: Array, default: () => [] },
});

const totalCostValue = computed(() =>
  props.parts.reduce(
    (total, part) =>
      total + (Number(part.stock) || 0) * (Number(part.cost_price) || 0),
    0,
  ),
);
</script>
