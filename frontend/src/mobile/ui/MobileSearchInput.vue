<template>
  <div class="relative w-full">
    <Search :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
    <input
      :id="inputId"
      :value="modelValue"
      type="search"
      enterkeyhint="search"
      :placeholder="placeholder"
      :aria-label="ariaLabel || placeholder"
      class="h-11 w-full rounded-xl border border-line bg-surface pl-9 text-sm text-primary shadow-sm outline-none transition-colors placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/15"
      :class="inputPadRight"
      @input="$emit('update:modelValue', $event.target.value); $emit('input', $event)"
    />
    <div
      v-if="modelValue || $slots.trailing"
      class="absolute right-0.5 top-1/2 flex -translate-y-1/2 items-center gap-0.5"
    >
      <button
        v-if="modelValue"
        type="button"
        :aria-label="clearLabel"
        class="flex h-10 w-10 items-center justify-center rounded-full bg-surface-muted text-muted active:scale-90"
        @click="$emit('update:modelValue', ''); $emit('clear')"
      >
        <X :size="14" />
      </button>
      <slot name="trailing" />
    </div>
  </div>
</template>

<script setup>
import { computed, useSlots } from "vue";
import { Search, X } from "lucide-vue-next";

// 移动端搜索框：44px 高，带清除按钮；清除时先清空 v-model 再触发 clear。
// #trailing 插槽用于搜索框内的右侧操作（如扫码），有内容时自动预留右侧内边距。
const props = defineProps({
  modelValue: { type: String, default: "" },
  placeholder: { type: String, default: "" },
  ariaLabel: { type: String, default: "" },
  inputId: { type: String, default: "" },
  clearLabel: { type: String, default: "Limpiar búsqueda" },
});
defineEmits(["update:modelValue", "input", "clear"]);

const slots = useSlots();
const inputPadRight = computed(() => (props.modelValue && slots.trailing ? "pr-[88px]" : "pr-12"));
</script>