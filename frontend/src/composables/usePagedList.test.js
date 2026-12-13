import { describe, expect, it } from 'vitest'
import { nextTick, ref } from 'vue'

import { usePagedList } from './usePagedList'

function rows(count, start = 0) {
  return Array.from({ length: count }, (_, index) => ({ id: start + index + 1 }))
}

describe('usePagedList 本地模式', () => {
  it('按页大小切片并给出 1 基范围', () => {
    const source = ref(rows(45))
    const { items, totalPages, rangeStart, rangeEnd } = usePagedList(source, { pageSize: 20 })

    expect(totalPages.value).toBe(3)
    expect(items.value).toHaveLength(20)
    expect(items.value[0].id).toBe(1)
    expect(rangeStart.value).toBe(1)
    expect(rangeEnd.value).toBe(20)
  })

  it('翻页与越界收敛', () => {
    const source = ref(rows(45))
    const { items, currentPage, goToPage } = usePagedList(source, { pageSize: 20 })

    goToPage(9)
    expect(currentPage.value).toBe(3)
    expect(items.value).toHaveLength(5)
    expect(items.value[0].id).toBe(41)

    goToPage(0)
    expect(currentPage.value).toBe(1)
  })

  it('过滤后页数变少会自动回落到最后一页', async () => {
    const source = ref(rows(45))
    const { currentPage, goToPage, resetPage } = usePagedList(source, { pageSize: 20 })

    goToPage(3)
    source.value = rows(5)
    await nextTick()
    expect(currentPage.value).toBe(1)
  })

  it('resetPage 回到第一页', () => {
    const source = ref(rows(45))
    const { currentPage, goToPage, resetPage } = usePagedList(source, { pageSize: 20 })

    goToPage(2)
    resetPage()
    expect(currentPage.value).toBe(1)
  })
})

describe('usePagedList 远程模式', () => {
  it('用 total 计算页数，不切片当前页数据', () => {
    const pageRows = ref(rows(20, 40))
    const total = ref(45)
    const { items, totalPages, rangeStart, rangeEnd } = usePagedList(pageRows, {
      pageSize: 20,
      total,
    })

    expect(totalPages.value).toBe(3)
    expect(items.value).toHaveLength(20)
    expect(rangeStart.value).toBe(1)
    expect(rangeEnd.value).toBe(20)

    total.value = 0
    expect(totalPages.value).toBe(1)
    expect(rangeEnd.value).toBe(0)
  })
})
