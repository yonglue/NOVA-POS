<!-- src/components/ui/AppDisclosure.vue -->
<!--
  「一行结论 + 折叠推导」。用于操作指引、规则解释这类"看一次就够"的长说明。

  不要用它藏口径提示：IVA / IGTF / BCV 汇率、欠款为实时余额、作废后果
  这类会直接影响金额理解的内容必须常显，宁可占地方。

  用法：
    <AppDisclosure summary="Tres pasos: usuario, puesto, permisos">
      <ol>…</ol>
    </AppDisclosure>
-->
<template>
  <div
    class="rounded-xl border border-line"
    :class="surface ? 'bg-surface shadow-sm' : 'bg-surface-raised/60'"
  >
    <button
      type="button"
      class="flex w-full items-center gap-2 px-4 py-2.5 text-left"
      :aria-expanded="open"
      @click="open = !open"
    >
      <Info :size="14" class="shrink-0 text-accent" />
      <span class="min-w-0 flex-1 text-xs font-semibold text-secondary">
        <slot name="summary">{{ summary }}</slot>
      </span>
      <span class="shrink-0 text-[11px] font-medium text-muted">{{ open ? $tv("Ocultar") : $tv("Ver detalle") }}</span>
      <ChevronDown
        :size="14"
        class="shrink-0 text-muted transition-transform"
        :class="open ? 'rotate-180' : ''"
      />
    </button>
    <div v-if="open" class="border-t border-line/60 px-4 py-3">
      <slot />
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from "vue";
import { ChevronDown, Info } from "lucide-vue-next";

const props = defineProps({
  summary: { type: String, default: "" },
  defaultOpen: { type: Boolean, default: false },
  surface: { type: Boolean, default: false },
});

const open = ref(props.defaultOpen);
watch(
  () => props.defaultOpen,
  (v) => (open.value = v),
);
</script>
