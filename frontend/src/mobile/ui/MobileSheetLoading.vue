<template>
  <Teleport to="body">
    <div
      class="mobile-sheet-loading-scrim fixed inset-0 z-[var(--mobile-z-bottom-sheet)] flex items-center justify-center px-6"
      role="status"
      aria-live="polite"
      aria-busy="true"
      data-testid="mobile-sheet-loading"
    >
      <div class="flex items-center gap-2 rounded-xl border border-line bg-surface px-4 py-2.5 text-primary shadow-lg">
        <Loader2 :size="16" class="animate-spin text-accent" />
        <span class="text-xs font-semibold">{{ $tv("Cargando...") }}</span>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { Loader2 } from "lucide-vue-next";
</script>

<style scoped>
.mobile-sheet-loading-scrim {
  background-color: var(--color-scrim);
}
</style>