<!-- src/components/UpdateBanner.vue -->
<template>
  <Transition name="slide-down">
    <div
      v-if="visible && updateAvailable"
      class="fixed top-0 left-0 right-0 z-[200] bg-amber-500/10 dark:bg-amber-950/30 /40 border-b border-transparent shadow-md"
    >
      <div
        class="max-w-[1600px] mx-auto px-4 py-2.5 flex items-center justify-between gap-3"
      >
        <div class="flex items-center gap-2.5 min-w-0">
          <Sparkles :size="18" class="text-amber-600 dark:text-amber-500 dark:text-amber-500 shrink-0" />
          <div class="min-w-0">
            <p class="text-sm font-bold text-amber-900 truncate">
              {{ tExt.title.replace("{v}", serverVersion) }}
            </p>
            <p v-if="buildDate" class="text-[10px] text-amber-700 dark:text-amber-400/80 /80">
              {{ tExt.buildDate }} {{ buildDate }}
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <button
            @click="reload"
            class="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-bold shadow-sm transition-colors cursor-pointer flex items-center gap-1"
          >
            <RefreshCw :size="12" />
            {{ tExt.refreshBtn }}
          </button>
          <button
            @click="dismiss"
            class="px-3 py-1.5 bg-transparent hover:bg-amber-100/60 dark:hover:bg-amber-900/30 text-amber-900 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
          >
            {{ tExt.dismissBtn }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { computed } from "vue";
import { Sparkles, RefreshCw } from "lucide-vue-next";
import { useI18n, localize } from "../composables/useI18n";
import { useAppVersion } from "../composables/useAppVersion";

defineProps({
  visible: { type: Boolean, default: false },
});

const { serverVersion, buildDate, updateAvailable, dismiss, reload } =
  useAppVersion();

const tExt = computed(() => (localize({
  title: "Sistema actualizado a v{v}, refresque para aplicar",
  buildDate: "Fecha de compilación",
  refreshBtn: "Refrescar",
  dismissBtn: "Después",
})));
</script>

<style scoped>
.slide-down-enter-active,
.slide-down-leave-active {
  transition:
    transform 0.3s ease,
    opacity 0.3s ease;
}
.slide-down-enter-from,
.slide-down-leave-to {
  transform: translateY(-100%);
  opacity: 0;
}
</style>
