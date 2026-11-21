<template>
  <button
    type="button"
    data-testid="mobile-refresh"
    :disabled="busy"
    :aria-label="label"
    :title="label"
    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-line bg-surface text-accent shadow-xs transition-all active:scale-95 disabled:opacity-50"
    @click="run"
  >
    <RefreshCw :size="16" :class="busy ? 'animate-spin' : ''" />
  </button>
</template>

<script setup>
import { ref } from "vue";
import { RefreshCw } from "lucide-vue-next";

const props = defineProps({
  action: { type: Function, required: true },
  label: { type: String, default: "Actualizar" },
});

const busy = ref(false);

const run = async () => {
  if (busy.value) return;
  busy.value = true;
  const startedAt = Date.now();
  try {
    await props.action?.();
  } catch (error) {
    console.error("Mobile refresh failed", error);
  } finally {
    // 接口很快时也保留一点旋转反馈，避免按钮闪一下像没点到
    const remaining = 450 - (Date.now() - startedAt);
    if (remaining > 0) await new Promise((resolve) => setTimeout(resolve, remaining));
    busy.value = false;
  }
};
</script>
