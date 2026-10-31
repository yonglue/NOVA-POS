<!-- src/components/ui/PageHeader.vue -->
<script setup>
import { computed } from 'vue'

const props = defineProps({
  icon: { type: [Object, Function], required: true },
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  variant: {
    type: String,
    default: 'page',
    validator: (v) => ['page', 'card', 'hero', 'mobile'].includes(v),
  },
})

const iconSize = computed(() => (props.variant === 'mobile' ? 18 : 20))

const titleClass = computed(() => {
  switch (props.variant) {
    case 'card':
      return 'text-lg font-bold text-slate-800 dark:text-slate-200 flex items-center gap-2'
    case 'hero':
      return 'text-2xl font-black text-slate-900 dark:text-slate-100 flex items-center gap-2'
    case 'mobile':
      return 'text-lg font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2'
    case 'page':
    default:
      return 'text-xl font-bold text-slate-800 dark:text-slate-200 flex items-center gap-2'
  }
})

const subtitleClass = computed(() =>
  props.variant === 'hero'
    ? 'text-sm text-slate-500 dark:text-slate-400 mt-1 font-medium'
    : 'text-xs text-slate-500 dark:text-slate-400 mt-1'
)
</script>

<template>
  <div class="flex flex-wrap items-center justify-between gap-4">
    <div>
      <h2 :class="titleClass">
        <component :is="icon" :size="iconSize" class="text-accent shrink-0" />
        <span>{{ title }}</span>
      </h2>
      <p v-if="subtitle" :class="subtitleClass">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="flex items-center gap-2.5 flex-wrap">
      <slot name="actions" />
    </div>
  </div>
</template>
