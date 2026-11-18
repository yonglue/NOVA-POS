<!-- src/components/ui/AppSpinner.vue -->
<!-- 统一加载指示器：全站只有这一种 spinner，尺寸三档 -->
<script setup>
import { computed } from "vue";
import { Loader2 } from "lucide-vue-next";

const props = defineProps({
  size: { type: String, default: "md" }, // sm | md | lg
  label: { type: String, default: "" },
});

const ICON_SIZE = { sm: 16, md: 24, lg: 32 };
const iconSize = computed(() => ICON_SIZE[props.size] || 24);
</script>

<template>
  <div class="flex flex-col items-center justify-center gap-2 py-8 text-muted">
    <Loader2 :size="iconSize" class="animate-spin text-accent" />
    <span v-if="label" class="text-xs">{{ label }}</span>
  </div>
</template>
