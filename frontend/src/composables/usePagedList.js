import { computed, getCurrentInstance, onMounted, onScopeDispose, ref, watch } from 'vue'

/**
 * 列表分页的单一实现。
 *
 * 两种模式：
 * - 本地模式（默认）：传入 computed 过滤后的数组，内部切片。
 * - 远程模式：传 `total` ref，切片由后端完成，`source` 只是当前页数据。
 *
 * 过滤条件变化后调用 `resetPage()`；总页数变少时自动回落到最后一页，
 * 避免删到空页或筛选后停在越界页。
 */
export function usePagedList(source, options = {}) {
  const pageSize = options.pageSize ?? 20
  const total = options.total ?? null
  const isRemote = total !== null

  const currentPage = ref(1)

  const rowCount = computed(() => {
    if (isRemote) return Math.max(0, Number(total.value || 0))
    const rows = source?.value
    return Array.isArray(rows) ? rows.length : 0
  })

  const totalPages = computed(() => Math.max(1, Math.ceil(rowCount.value / pageSize)))

  const items = computed(() => {
    const rows = source?.value
    const list = Array.isArray(rows) ? rows : []
    if (isRemote) return list
    const start = (currentPage.value - 1) * pageSize
    return list.slice(start, start + pageSize)
  })

  const rangeStart = computed(() =>
    rowCount.value === 0 ? 0 : (currentPage.value - 1) * pageSize + 1
  )
  const rangeEnd = computed(() => Math.min(currentPage.value * pageSize, rowCount.value))

  function clampPage(page) {
    const value = Number(page)
    const safe = Number.isFinite(value) ? Math.trunc(value) : 1
    return Math.min(Math.max(1, safe), totalPages.value)
  }

  function goToPage(page) {
    currentPage.value = clampPage(page)
    return currentPage.value
  }

  function resetPage() {
    currentPage.value = 1
  }

  // 页数变少（删除/筛选）时回落到最后一页，避免停留在空页。
  // 组件内延后到 mounted 再建 watch：watch 首次会同步求值 totalPages，
  // 若 total 依赖了 setup 后段才声明的 computed（如 ReportsView 的 data），
  // 会在 setup 期间触发 TDZ（Cannot access 'x' before initialization）。
  const watchTotalPages = () => {
    const stop = watch(totalPages, (pages) => {
      if (currentPage.value > pages) currentPage.value = pages
    })
    if (getCurrentInstance()) onScopeDispose(stop)
  }
  if (getCurrentInstance()) onMounted(watchTotalPages)
  else watchTotalPages()

  return {
    currentPage,
    pageSize,
    totalPages,
    items,
    rangeStart,
    rangeEnd,
    goToPage,
    resetPage,
  }
}
