<template>
  <Teleport to="body">
    <Transition name="global-toast">
      <div 
        v-if="visible" 
        class="pointer-events-none fixed top-4 left-1/2 -translate-x-1/2 z-[999999] text-white text-sm font-bold px-6 py-2.5 rounded-full shadow-lg flex items-center gap-2 transition-colors w-max max-w-[90vw] md:top-6 md:left-auto md:right-6 md:translate-x-0" 
        :class="isError ? 'bg-danger' : 'bg-success'"
      >
        <svg v-if="isError" class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M6 18L18 6M6 6l12 12"></path>
        </svg>
        <svg v-else class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path>
        </svg>
        <span class="whitespace-nowrap">{{ message }}</span>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed } from 'vue'
const props = defineProps({
  message: String,
  type: String,
})
const visible = computed(() => !!props.message)
const isError = computed(() => props.type === 'error' || props.type === 'danger')
</script>

<style scoped>
.global-toast-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.global-toast-leave-active { transition: all 0.2s ease-in; }
.global-toast-enter-from, .global-toast-leave-to { opacity: 0; transform: translate(-50%, -20px); }
@media (min-width: 768px) {
  .global-toast-enter-from, .global-toast-leave-to { transform: translate(20px, 0); }
}
</style>
