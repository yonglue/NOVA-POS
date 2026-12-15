<!-- src/components/ConfiguracionView.vue -->
<!-- 库存主数据：从 Inventario 一级 tab 降级到这里，避免日常作业页被主数据设置挤满。 -->
<template>
  <div ref="rootRef" class="w-full min-w-0">
    <section class="overflow-hidden rounded-xl border border-line bg-surface shadow-xs">
      <div class="p-4">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <h2 class="text-base font-bold text-primary">{{ $tv("Configuración de inventario") }}</h2>
          <p class="mt-1 text-xs leading-relaxed text-muted">
            {{ $tv("Catálogos que no cambian en la operación diaria. El catálogo de productos y los movimientos siguen en Inventario.") }}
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
      </div>

      <CategoriesView v-if="activeSection === 'categories' && canViewParts" embedded />
      <UnitsView v-else-if="activeSection === 'units' && canViewParts" embedded />
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";

import { localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import AppSegmented from "./ui/AppSegmented.vue";
import CategoriesView from "./parts/CategoriesView.vue";
import UnitsView from "./parts/UnitsView.vue";

const { hasPermission } = usePermissions();
const canViewParts = computed(() => hasPermission("parts:view"));

const sections = computed(() => {
  const items = [];
  if (canViewParts.value) {
    items.push({ value: "categories", label: localize("Categoría"), testId: "inventory-config-tab-categories" });
    items.push({ value: "units", label: localize("Unidades"), testId: "inventory-config-tab-units" });
  }
  return items;
});

const activeSection = ref(canViewParts.value ? "categories" : "");
const rootRef = ref(null);

// 切 Categoría / Unidades 之后光标直接进"新建"输入框。
const focusFirstField = () => {
  const el = rootRef.value?.querySelector(
    'input:not([type="checkbox"]):not([type="radio"]):not([disabled]):not([readonly])',
  );
  el?.focus({ preventScroll: true });
};

watch(activeSection, () => nextTick(focusFirstField));
onMounted(() => nextTick(focusFirstField));
</script>
