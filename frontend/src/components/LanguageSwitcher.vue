<!-- src/components/LanguageSwitcher.vue -->
<template>
  <div
    class="relative flex h-8 items-center rounded-lg border border-line/70 bg-surface p-0.5 shadow-2xs"
    role="group"
    :aria-label="$tv('Cambiar idioma')"
    data-testid="language-switcher"
  >
    <!-- 滑动指示器 -->
    <span
      class="pointer-events-none absolute bottom-0.5 top-0.5 w-7 rounded-md bg-accent/12 ring-1 ring-inset ring-accent/20 transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]"
      :style="{ transform: `translateX(${activeIndex * 28}px)` }"
    ></span>

    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      class="relative z-10 flex h-7 w-7 items-center justify-center rounded-md text-[14px] leading-none transition-all duration-200"
      :class="
        currentLang === option.value
          ? 'opacity-100'
          : 'opacity-45 grayscale-[0.15] hover:opacity-100 hover:grayscale-0'
      "
      :title="option.label"
      :aria-label="option.label"
      :aria-pressed="currentLang === option.value"
      :data-testid="`lang-${option.value}`"
      @click="setLanguage(option.value)"
    >
      {{ option.flag }}
    </button>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { useI18n } from "../composables/useI18n";

const { currentLang, setLanguage } = useI18n();

const options = [
  { value: "es", label: "Español", flag: "🇪🇸" },
  { value: "zh", label: "中文", flag: "🇨🇳" },
  { value: "en", label: "English", flag: "🇺🇸" },
];

const activeIndex = computed(() =>
  Math.max(
    0,
    options.findIndex((option) => option.value === currentLang.value),
  ),
);
</script>
