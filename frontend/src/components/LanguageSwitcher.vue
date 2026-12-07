<!-- src/components/LanguageSwitcher.vue -->
<template>
  <div
    class="relative flex h-10 items-center rounded-lg border border-line bg-surface p-0.5 shadow-sm"
    role="group"
    :aria-label="$tv('Cambiar idioma')"
    data-testid="language-switcher"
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
      class="relative z-10 flex h-9 w-8 items-center justify-center rounded-md leading-none transition-all duration-200"
      :class="
        currentLang === option.value
          ? 'opacity-100'
          : 'opacity-45 hover:opacity-100'
      "
      :title="option.label"
      :aria-label="option.label"
      :aria-pressed="currentLang === option.value"
      :data-testid="`lang-${option.value}`"
      @click="setLanguage(option.value)"
    >
      <!-- 内联 SVG：Windows 没有国旗 emoji 字体，用 emoji 会显示成方框 -->
      <svg
        v-if="option.value === 'es'"
        viewBox="0 0 24 16"
        class="h-4 w-6 rounded-[2px] ring-1 ring-inset ring-black/10"
        aria-hidden="true"
      >
        <rect width="24" height="16" fill="#AA151B" />
        <rect y="4" width="24" height="8" fill="#F1BF00" />
      </svg>
      <svg
        v-else-if="option.value === 'zh'"
        viewBox="0 0 24 16"
        class="h-4 w-6 rounded-[2px] ring-1 ring-inset ring-black/10"
        aria-hidden="true"
      >
        <rect width="24" height="16" fill="#DE2910" />
        <polygon
          points="5,2.4 5.65,4 7.1,4.1 6,5 6.4,6.5 5,5.6 3.6,6.5 4,5 2.9,4.1 4.35,4"
          fill="#FFDE00"
        />
      </svg>
      <svg
        v-else
        viewBox="0 0 24 16"
        class="h-4 w-6 rounded-[2px] ring-1 ring-inset ring-black/10"
        aria-hidden="true"
      >
        <rect width="24" height="16" fill="#FFFFFF" />
        <g fill="#B22234">
          <rect width="24" height="1.23" />
          <rect y="2.46" width="24" height="1.23" />
          <rect y="4.92" width="24" height="1.23" />
          <rect y="7.38" width="24" height="1.23" />
          <rect y="9.85" width="24" height="1.23" />
          <rect y="12.31" width="24" height="1.23" />
          <rect y="14.77" width="24" height="1.23" />
        </g>
        <rect width="10" height="8.6" fill="#3C3B6E" />
      </svg>
    </button>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { useI18n } from "../composables/useI18n";

const { currentLang, setLanguage } = useI18n();

const options = [
  { value: "es", label: "Español" },
  { value: "zh", label: "中文" },
  { value: "en", label: "English" },
];

const activeIndex = computed(() =>
  Math.max(
    0,
    options.findIndex((option) => option.value === currentLang.value),
  ),
);
</script>
