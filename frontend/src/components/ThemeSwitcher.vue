<!-- src/components/ThemeSwitcher.vue -->
<template>
  <button
    data-testid="theme-toggle"
    @click="toggleThemeWithTransition($event)"
    class="flex items-center justify-center w-8 h-8 rounded-lg text-muted hover:bg-surface-raised hover:text-primary transition-colors duration-150"
    :title="`${currentOption.label} →`"
  >
    <Transition name="fade" mode="out-in">
      <component
        :is="currentOption.icon"
        :size="17"
        :stroke-width="2"
        :key="currentOption.value"
      />
    </Transition>
  </button>
</template>

<script setup>
import { computed } from "vue";
import { Sun, Moon, Monitor } from "lucide-vue-next";
import { useTheme } from "../composables/useTheme";
import { useI18n } from "../composables/useI18n";

const { theme, toggleThemeWithTransition } = useTheme();
const { t } = useI18n();

const options = computed(() => [
  { value: "light", icon: Sun, label: t.value.common.themeLight },
  { value: "dark", icon: Moon, label: t.value.common.themeDark },
  { value: "system", icon: Monitor, label: t.value.common.themeSystem },
]);

const currentOption = computed(
  () => options.value.find((o) => o.value === theme.value) || options.value[0],
);
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
