<template>
  <div ref="rootEl">
    <!-- 空列表 -->
    <p v-if="!hasData" class="text-center py-8 text-xs text-muted">
      {{ $tv(emptyText) }}
    </p>
    <!-- 有数据：sentinel + 到底提示 -->
    <template v-else>
      <div ref="sentinelEl" data-testid="list-end-hint-sentinel" aria-hidden="true" class="h-px"></div>
      <Transition name="hint-fade">
        <p v-if="showEnd && !hasMore && !loading" class="text-center py-6 text-xs text-muted select-none">
          {{ $tv(endText) }}
        </p>
      </Transition>
    </template>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted, nextTick } from 'vue'

const props = defineProps({
  hasData: { type: Boolean, default: true },
  hasMore: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  emptyText: { type: String, default: 'Aquí no hay nada :(' },
  endText: { type: String, default: 'No hay más :(' },
})

const rootEl = ref(null)
const sentinelEl = ref(null)
const showEnd = ref(false)
let observer = null

function getScrollParent(el) {
  let node = el?.parentElement
  while (node) {
    const style = getComputedStyle(node)
    if (/(auto|scroll)/.test(style.overflowY)) return node
    node = node.parentElement
  }
  return null // viewport
}

function teardown() {
  if (observer) { observer.disconnect(); observer = null }
  showEnd.value = false
}

function setup() {
  teardown()
  if (!props.hasData || props.hasMore || props.loading) return

  nextTick(() => {
    const root = rootEl.value
    const sentinel = sentinelEl.value
    if (!root || !sentinel) return

    const scrollEl = getScrollParent(root)
    const scrollHeight = scrollEl ? scrollEl.scrollHeight : document.documentElement.scrollHeight
    const clientHeight = scrollEl ? scrollEl.clientHeight : window.innerHeight

    // 内容不满一屏：不显示"到底"提示
    if (scrollHeight <= clientHeight + 20) return

    observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting) showEnd.value = true
      },
      { root: scrollEl, rootMargin: '0px 0px 200px 0px', threshold: 0 }
    )
    observer.observe(sentinel)
  })
}

watch(() => [props.hasData, props.hasMore, props.loading], setup)
onMounted(setup)
onUnmounted(teardown)
</script>

<style scoped>
.hint-fade-enter-active, .hint-fade-leave-active { transition: opacity 0.25s ease; }
.hint-fade-enter-from, .hint-fade-leave-to { opacity: 0; }
</style>
