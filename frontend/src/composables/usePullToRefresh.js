import { computed, onMounted, onUnmounted, ref } from 'vue'

const THRESHOLD = 72
const MAX_PULL = 96
const HOLD_MS = 700

export function usePullToRefresh(scrollRef, onRefresh) {
  const pullDistance = ref(0)
  const isRefreshing = ref(false)
  const tracking = ref(false)
  const startY = ref(0)
  const startX = ref(0)
  const isReady = computed(() => pullDistance.value >= THRESHOLD)

  let el = null
  let resetTimer = null

  const reset = () => {
    tracking.value = false
    pullDistance.value = 0
  }

  const onTouchStart = (event) => {
    if (isRefreshing.value || event.touches.length !== 1) return
    el = scrollRef.value
    if (!el || el.scrollTop > 0) return
    startY.value = event.touches[0].clientY
    startX.value = event.touches[0].clientX
    tracking.value = true
  }

  const onTouchMove = (event) => {
    if (!tracking.value || isRefreshing.value) return
    el = scrollRef.value
    if (!el) return

    const currentY = event.touches[0].clientY
    const currentX = event.touches[0].clientX
    const diffY = currentY - startY.value
    const diffX = currentX - startX.value

    // 横向手势交给子页面的左滑返回，不抢事件。
    if (Math.abs(diffX) > Math.abs(diffY) && Math.abs(diffX) > 8) {
      reset()
      return
    }
    if (diffY <= 0 || el.scrollTop > 0) {
      pullDistance.value = 0
      return
    }

    if (event.cancelable) event.preventDefault()
    const damped = Math.pow(diffY, 0.85)
    pullDistance.value = Math.min(MAX_PULL, damped)
  }

  const refresh = async () => {
    if (isRefreshing.value) return
    isRefreshing.value = true
    pullDistance.value = 56

    try {
      await Promise.all([
        Promise.resolve(onRefresh?.()),
        new Promise((resolve) => { resetTimer = setTimeout(resolve, HOLD_MS) }),
      ])
    } finally {
      isRefreshing.value = false
      pullDistance.value = 0
      resetTimer = null
    }
  }

  const onTouchEnd = () => {
    if (!tracking.value) return
    tracking.value = false
    if (pullDistance.value >= THRESHOLD) {
      refresh()
    } else {
      pullDistance.value = 0
    }
  }

  onMounted(() => {
    el = scrollRef.value
    if (!el) return
    el.addEventListener('touchstart', onTouchStart, { passive: true })
    el.addEventListener('touchmove', onTouchMove, { passive: false })
    el.addEventListener('touchend', onTouchEnd, { passive: true })
    el.addEventListener('touchcancel', reset, { passive: true })
  })

  onUnmounted(() => {
    if (resetTimer) clearTimeout(resetTimer)
    if (!el) return
    el.removeEventListener('touchstart', onTouchStart)
    el.removeEventListener('touchmove', onTouchMove)
    el.removeEventListener('touchend', onTouchEnd)
    el.removeEventListener('touchcancel', reset)
  })

  return { pullDistance, isRefreshing, isReady, refresh }
}
