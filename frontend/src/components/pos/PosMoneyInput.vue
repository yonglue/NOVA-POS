<template>
  <input
    ref="inputEl"
    :value="modelValue"
    @input="$emit('update:modelValue', Number($event.target.value))"
    type="text"
    inputmode="decimal"
    :placeholder="placeholder"
    class="w-full min-w-0 bg-transparent text-right font-mono font-black text-primary outline-none ring-0 border-0 focus:ring-0 focus:outline-none text-2xl p-0 placeholder-muted/50"
    @keydown.space.prevent="$emit('space')"
    @keydown.up.prevent="$emit('up')"
    @keydown.down.prevent="$emit('down')"
    @keydown.enter.prevent="$emit('enter')"
  />
</template>

<script setup>
import { ref } from "vue";

defineProps({
  modelValue: { type: Number, default: 0 },
  step: { type: Number, default: 10 },
  placeholder: { type: String, default: "0.00" },
});

defineEmits(["update:modelValue", "space", "up", "down", "enter"]);

const inputEl = ref(null);
defineExpose({
  focus: () => inputEl.value?.focus(),
});
</script>
