<!-- src/components/ThemeSwitcher.vue -->
<template>
  <div
    class="relative flex h-10 items-center rounded-lg border border-line bg-surface p-0.5 shadow-sm"
    role="group"
    :aria-label="$tv('Tema')"
  >
    <!-- 滑动指示器 -->
    <span
      class="pointer-events-none absolute bottom-0.5 top-0.5 w-8 rounded-md bg-accent/12 ring-1 ring-inset ring-accent/20 transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]"
      :style="{ transform: `translateX(${activeIndex * 32}px)` }"
    ></span>

    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      class="relative z-10 flex h-9 w-8 items-center justify-center rounded-md transition-colors duration-200"
      :class="
        theme === option.value
          ? 'text-accent'
          : 'text-muted hover:text-primary'
      "
      :title="option.label"
      :aria-label="option.label"
      :aria-pressed="theme === option.value"
      :data-testid="`theme-${option.value}`"
      @click="(event) => setThemeWithTransition(option.value, event)"
    >
      <component :is="option.icon" :size="15" :stroke-width="2.1" />
    </button>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { Sun, Moon, Monitor } from "lucide-vue-next";
import { useTheme } from "../composables/useTheme";
import { useI18n } from "../composables/useI18n";

const { theme, setThemeWithTransition } = useTheme();
const { t } = useI18n();

const options = computed(() => [
  { value: "light", icon: Sun, label: t.value.common.themeLight },
  { value: "dark", icon: Moon, label: t.value.common.themeDark },
  { value: "system", icon: Monitor, label: t.value.common.themeSystem },
]);

const activeIndex = computed(() =>
  Math.max(0, options.value.findIndex((option) => option.value === theme.value)),
);
</script>
