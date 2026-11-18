<!-- src/components/UpdateBanner.vue -->
<template>
  <Transition name="slide-down">
    <div
      v-if="visible && updateAvailable"
      class="fixed top-0 left-0 right-0 z-[200] bg-warning/10  border-b border-transparent shadow-md"
    >
      <div
        class="max-w-[1600px] mx-auto px-4 py-2.5 flex items-center justify-between gap-3"
      >
        <div class="flex items-center gap-2.5 min-w-0">
          <Sparkles :size="16" class="text-warning  shrink-0" />
          <div class="min-w-0">
            <p class="text-sm font-bold text-warning truncate">
              {{ tExt.title.replace("{v}", serverVersion) }}
            </p>
            <p v-if="buildDate" class="text-[10px] text-warning ">
              {{ tExt.buildDate }} {{ buildDate }}
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <AppButton
            variant="primary"
            size="xs"
            :icon="RefreshCw"
            @click="reload"
          >
            {{ tExt.refreshBtn }}
          </AppButton>
          <AppButton
            variant="ghost"
            size="xs"
            class="text-warning hover:bg-warning/10"
            @click="dismiss"
          >
            {{ tExt.dismissBtn }}
          </AppButton>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { computed } from "vue";
import { Sparkles, RefreshCw } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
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
