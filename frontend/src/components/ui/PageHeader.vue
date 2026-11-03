<!-- src/components/ui/PageHeader.vue -->
<script setup>
import { computed } from "vue";

const props = defineProps({
  icon: { type: [Object, Function], required: true },
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
  variant: {
    type: String,
    default: "page",
    validator: (v) => ["page", "card", "hero", "mobile"].includes(v),
  },
});

const iconSize = computed(() => (props.variant === "mobile" ? 18 : 20));

const titleClass = computed(() => {
  switch (props.variant) {
    case "card":
      return "text-lg font-bold text-primary  flex items-center gap-2";
    case "hero":
      return "text-2xl font-black text-primary  flex items-center gap-2";
    case "mobile":
      return "text-lg font-bold text-primary  flex items-center gap-2";
    case "page":
    default:
      return "text-xl font-bold text-primary  flex items-center gap-2";
  }
});

const subtitleClass = computed(() =>
  props.variant === "hero"
    ? "text-sm text-muted  mt-1 font-medium"
    : "text-xs text-muted  mt-1",
);
</script>

<template>
  <div class="flex flex-wrap items-center justify-between gap-4">
    <div>
      <h2 :class="titleClass">
        <component :is="icon" :size="iconSize" class="text-accent dark:text-accent shrink-0" />
        <span>{{ title }}</span>
      </h2>
      <p v-if="subtitle" :class="subtitleClass">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="flex items-center gap-2.5 flex-wrap">
      <slot name="actions" />
    </div>
  </div>
</template>
