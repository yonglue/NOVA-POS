<!-- src/components/LanguageSwitcher.vue -->
<template>
  <div ref="rootRef" class="relative">
    <button
      type="button"
      data-testid="language-switcher"
      class="group flex h-8 items-center gap-2 rounded-lg border border-line/70 bg-surface px-2.5 text-secondary shadow-2xs transition-all duration-200 hover:border-accent/30 hover:bg-surface-raised hover:text-primary"
      :aria-expanded="open"
      aria-haspopup="listbox"
      :title="$tv('Cambiar idioma')"
      @click="open = !open"
    >
      <span class="text-[14px] leading-none">{{ current.flag }}</span>
      <span class="text-[10px] font-semibold">{{ current.label }}</span>
      <ChevronDown
        :size="13"
        :stroke-width="2.2"
        class="transition-transform duration-200"
        :class="open ? 'rotate-180' : ''"
      />
    </button>

    <Transition name="lang-menu">
      <div
        v-if="open"
        class="absolute right-0 top-[calc(100%+8px)] z-[70] w-44 overflow-hidden rounded-xl border border-line bg-surface p-1.5 shadow-xl shadow-black/10"
        role="listbox"
        :aria-label="$tv('Idioma')"
      >
        <button
          v-for="option in options"
          :key="option.value"
          type="button"
          role="option"
          :aria-selected="option.value === currentLang"
          class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors duration-150"
          :class="
            option.value === currentLang
              ? 'bg-accent/10 text-accent'
              : 'text-secondary hover:bg-surface-raised hover:text-primary'
          "
          @click="selectLanguage(option.value)"
        >
          <span class="text-[16px] leading-none">{{ option.flag }}</span>
          <span class="flex-1">
            <span class="block text-xs font-bold leading-none">{{ option.label }}</span>
            <span class="mt-1 block text-[9px] font-semibold uppercase tracking-[0.12em] opacity-60">
              {{ option.short }}
            </span>
          </span>
          <Check v-if="option.value === currentLang" :size="14" :stroke-width="2.4" />
        </button>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { Check, ChevronDown } from "lucide-vue-next";
import { useI18n } from "../composables/useI18n";

const { currentLang, setLanguage } = useI18n();

const rootRef = ref(null);
const open = ref(false);

const options = [
  { value: "es", label: "Español", short: "ES", flag: "🇪🇸" },
  { value: "zh", label: "中文", short: "ZH", flag: "🇨🇳" },
  { value: "en", label: "English", short: "EN", flag: "🇺🇸" },
];

const current = computed(
  () => options.find((option) => option.value === currentLang.value) || options[0],
);

const selectLanguage = (lang) => {
  setLanguage(lang);
  open.value = false;
};

const onDocumentPointerDown = (event) => {
  if (open.value && rootRef.value && !rootRef.value.contains(event.target)) {
    open.value = false;
  }
};

const onKeydown = (event) => {
  if (event.key === "Escape") open.value = false;
};

onMounted(() => {
  document.addEventListener("pointerdown", onDocumentPointerDown);
  document.addEventListener("keydown", onKeydown);
});

onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", onDocumentPointerDown);
  document.removeEventListener("keydown", onKeydown);
});
</script>

<style scoped>
.lang-menu-enter-active,
.lang-menu-leave-active {
  transition:
    opacity 0.16s ease,
    transform 0.16s cubic-bezier(0.16, 1, 0.3, 1);
}
.lang-menu-enter-from,
.lang-menu-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.98);
}
</style>
