<template>
  <div
    class="flex h-10 w-full min-w-0 items-center justify-center gap-2 rounded-lg border px-3"
    :class="toneBox"
    data-testid="pos-cart-summary"
    :data-mode="tone"
  >
    <ShoppingCart :size="14" class="shrink-0" :class="toneText" />
    <span
      class="min-w-0 truncate text-[11px] font-black uppercase tracking-[0.06em]"
      :class="toneText"
    >
      <span class="font-mono tabular-nums">{{ count }}</span>
      <span class="ml-1">{{ label }}</span>
    </span>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { ShoppingCart } from "lucide-vue-next";

const props = defineProps({
  count: { type: Number, default: 0 },
  label: { type: String, required: true },
  tone: {
    type: String,
    default: "detal",
    validator: (value) => ["detal", "mayor"].includes(value),
  },
});

const toneBox = computed(() =>
  props.tone === "mayor"
    ? "border-wholesale/40 bg-wholesale/5"
    : "border-accent/30 bg-accent/5",
);

const toneText = computed(() =>
  props.tone === "mayor" ? "text-wholesale" : "text-accent",
);
</script>
