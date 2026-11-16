<template>
  <div class="px-6 py-4 border-t border-line flex flex-wrap items-center justify-between gap-3">
    <p class="text-xs text-muted" data-testid="tx-page-indicator">
      {{ pageInfoText }}
    </p>
    <div class="flex items-center gap-1.5">
      <button
        data-testid="tx-page-prev"
        @click="$emit('change-page', currentPage - 1)"
        :disabled="currentPage <= 1"
        class="px-3 py-1.5 text-xs font-semibold rounded-lg border border-line text-secondary hover:bg-surface-raised disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
      >
        ‹ {{ $tv('Anterior') }}
      </button>
      <button
        v-for="p in pages"
        :key="p"
        @click="$emit('change-page', p)"
        :class="p === currentPage ? 'bg-accent text-white border-blue-600 shadow-sm' : 'bg-surface text-secondary border-line hover:bg-surface-raised'"
        class="min-w-[34px] px-2 py-1.5 text-xs font-bold rounded-lg border transition-colors cursor-pointer"
      >
        {{ p }}
      </button>
      <button
        data-testid="tx-page-next"
        @click="$emit('change-page', currentPage + 1)"
        :disabled="currentPage >= totalPages"
        class="px-3 py-1.5 text-xs font-semibold rounded-lg border border-line text-secondary hover:bg-surface-raised disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
      >
        {{ $tv('Siguiente') }} ›
      </button>
    </div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({
  currentPage: { type: Number, required: true },
  totalPages: { type: Number, required: true },
  totalItems: { type: Number, default: 0 }
})
defineEmits(['change-page'])
const pages = computed(() => {
  const tp = props.totalPages; const cur = props.currentPage;
  const start = Math.max(1, cur - 2); const end = Math.min(tp, start + 4);
  const begin = Math.max(1, end - 4); const arr = [];
  for (let i = begin; i <= end; i++) arr.push(i);
  return arr;
})
const pageInfoText = computed(() => {
  return `Página ${props.currentPage} de ${props.totalPages} (${props.totalItems} registros)`;
})
</script>
