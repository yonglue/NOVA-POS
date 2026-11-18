<!-- src/components/ui/AppEmptyState.vue -->
<!--
  统一空状态。替代 8 种"无数据 / Sin datos / No hay ..." 的一次性写法。

  用法：
    <AppEmptyState :icon="PackageSearch" title="Sin productos" description="Aún no hay productos registrados">
      <AppButton size="sm" :icon="Plus">Agregar</AppButton>
    </AppEmptyState>
-->
<script setup>
import { computed } from "vue";
import { Inbox } from "lucide-vue-next";

const props = defineProps({
  icon: { type: [Object, Function], default: null },
  title: { type: String, default: "" },
  description: { type: String, default: "" },
  size: { type: String, default: "md" }, // sm | md
});

const resolvedIcon = computed(() => props.icon || Inbox);
const iconSize = computed(() => (props.size === "sm" ? 28 : 40));
</script>

<template>
  <div :class="['flex flex-col items-center justify-center text-center gap-2 px-4', size === 'sm' ? 'py-6' : 'py-10']">
    <component :is="resolvedIcon" :size="iconSize" class="text-muted/70 shrink-0" />
    <p v-if="title" class="text-sm font-bold text-secondary">{{ title }}</p>
    <p v-if="description" class="text-xs text-muted max-w-xs">{{ description }}</p>
    <div v-if="$slots.default" class="mt-2 flex items-center gap-2">
      <slot />
    </div>
  </div>
</template>
