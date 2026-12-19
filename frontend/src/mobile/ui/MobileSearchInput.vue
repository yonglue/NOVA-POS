<template>
  <div class="relative w-full">
    <Search :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
    <input
      :value="modelValue"
      type="search"
      enterkeyhint="search"
      :placeholder="placeholder"
      :aria-label="ariaLabel || placeholder"
      class="h-11 w-full rounded-xl border border-line bg-surface pl-9 pr-12 text-sm text-primary shadow-sm outline-none transition-colors placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/15"
      @input="$emit('update:modelValue', $event.target.value); $emit('input', $event)"
    />
    <button
      v-if="modelValue"
      type="button"
      :aria-label="clearLabel"
      class="absolute right-0.5 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-surface-muted text-muted active:scale-90"
      @click="$emit('update:modelValue', ''); $emit('clear')"
    >
      <X :size="14" />
    </button>
  </div>
</template>

<script setup>
import { Search, X } from "lucide-vue-next";

// 移动端搜索框：44px 高，带清除按钮；清除时先清空 v-model 再触发 clear
defineProps({
  modelValue: { type: String, default: "" },
  placeholder: { type: String, default: "" },
  ariaLabel: { type: String, default: "" },
  clearLabel: { type: String, default: "Limpiar búsqueda" },
});
defineEmits(["update:modelValue", "input", "clear"]);
</script>