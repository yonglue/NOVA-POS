<template>
  <Teleport to="body">
    <Transition name="global-toast">
      <div 
        v-if="visible" 
        class="pointer-events-none fixed top-[calc(16px+env(safe-area-inset-top))] left-1/2 -translate-x-1/2 z-[999999] w-max max-w-[92vw] text-white text-sm font-bold shadow-lg flex transition-colors md:max-w-[420px] md:top-6 md:left-auto md:right-6 md:translate-x-0"
        :class="[
          isError ? 'bg-danger' : 'bg-success',
          isLong ? 'items-start gap-2.5 rounded-xl px-4 py-3 text-left' : 'items-center gap-2 rounded-full px-6 py-2.5',
        ]"
      >
        <svg v-if="isError" class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M6 18L18 6M6 6l12 12"></path>
        </svg>
        <svg v-else class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path>
        </svg>
        <span v-if="parts" class="min-w-0">
          <span class="block text-[13px] font-black leading-tight">{{ parts.title }}</span>
          <dl v-if="rows" class="mt-1.5 grid gap-0.5 text-xs">
            <div
              v-for="row in rows"
              :key="row.label"
              class="flex items-baseline justify-between gap-6"
            >
              <dt class="text-white/85">{{ row.label }}</dt>
              <dd class="font-mono font-bold tabular-nums">{{ row.amount }}</dd>
            </div>
          </dl>
          <span v-else class="mt-1 block whitespace-normal break-words text-xs font-semibold leading-snug text-white/90">{{ parts.detail }}</span>
        </span>
        <span v-else :class="isLong ? 'whitespace-normal break-words leading-snug' : 'whitespace-nowrap'">{{ message }}</span>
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
// 短提示保持胶囊形；带金额的多句提示（额度、库存、对账）改为可换行的块，
// 否则 whitespace-nowrap 会把整句拉成一条超出屏幕的横条。
const isLong = computed(() => String(props.message || '').length > 30)
// "标题\n明细" 两段式提示（额度、对账）：标题加粗一行，明细小一号，
// 同一套版式，运营扫一眼就能对上金额。
const parts = computed(() => {
  const text = String(props.message || '')
  const idx = text.indexOf('\n')
  if (idx <= 0) return null
  const detail = text.slice(idx + 1).trim()
  return detail ? { title: text.slice(0, idx).trim(), detail } : null
})
// 明细形如 "A $x · B $y · C $z" 时拆成两列：标签左、金额右，
// 金额用等宽 + tabular-nums，三行数字右边缘对齐，一眼能比对。
const rows = computed(() => {
  if (!parts.value) return null
  const segments = parts.value.detail.split(' · ')
  if (segments.length < 2) return null
  const parsed = segments.map((segment) => {
    const match = segment.match(/^(.*?)(\$.*)$/)
    return match
      ? { label: match[1].trim(), amount: match[2].trim() }
      : null
  })
  return parsed.every(Boolean) ? parsed : null
})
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
