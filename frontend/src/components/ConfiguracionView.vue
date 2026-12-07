<!-- src/components/ConfiguracionView.vue -->
<!-- 库存主数据：从 Inventario 一级 tab 降级到这里，避免日常作业页被主数据设置挤满。 -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <section class="rounded-xl border border-line bg-surface p-4 shadow-xs">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <h2 class="text-base font-bold text-primary">{{ $tv("Configuración de inventario") }}</h2>
          <p class="mt-1 text-xs leading-relaxed text-muted">
            {{ $tv("Catálogos y precios que no cambian en la operación diaria. El catálogo de productos y los movimientos siguen en Inventario.") }}
          </p>
        </div>
        <span class="shrink-0 rounded-md bg-surface-raised px-2.5 py-1 text-[10px] font-bold text-muted">
          {{ $tv("Datos maestros") }}
        </span>
      </div>

      <div class="mt-4 overflow-x-auto">
        <AppSegmented
          :model-value="activeSection"
          :items="sections"
          size="sm"
          :aria-label="$tv('Configuración de inventario')"
          @update:model-value="activeSection = $event"
        />
      </div>

      <p class="mt-3 text-[11px] text-muted">
        {{ $tv("Estos catálogos se movieron desde Inventario.") }}
      </p>
    </section>

    <CategoriesView v-if="activeSection === 'categories' && canViewParts" />
    <UnitsView v-else-if="activeSection === 'units' && canViewParts" />
    <PriceAdjustView
      v-else-if="activeSection === 'price-adjust' && canManageInventory"
      :parts-list="partsList"
      :search-query="searchQuery"
      :selected-brand="selectedBrand"
    />
  </div>
</template>

<script setup>
import { computed, ref } from "vue";

import { localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import AppSegmented from "./ui/AppSegmented.vue";
import CategoriesView from "./parts/CategoriesView.vue";
import UnitsView from "./parts/UnitsView.vue";
import PriceAdjustView from "./parts/PriceAdjustView.vue";

defineProps({
  partsList: { type: Array, default: () => [] },
  searchQuery: { type: String, default: "" },
  selectedBrand: { type: String, default: "ALL" },
});

const { hasPermission } = usePermissions();
const canViewParts = computed(() => hasPermission("parts:view"));
const canManageInventory = computed(() => hasPermission("parts:manage"));

const sections = computed(() => {
  const items = [];
  if (canViewParts.value) {
    items.push({ value: "categories", label: localize("Departamentos"), testId: "inventory-config-tab-categories" });
    items.push({ value: "units", label: localize("Unidades"), testId: "inventory-config-tab-units" });
  }
  if (canManageInventory.value) {
    items.push({ value: "price-adjust", label: localize("Ajustes de Precios"), testId: "inventory-config-tab-price-adjust" });
  }
  return items;
});

const activeSection = ref(
  canViewParts.value
    ? "categories"
    : canManageInventory.value
      ? "price-adjust"
      : "",
);
</script>
