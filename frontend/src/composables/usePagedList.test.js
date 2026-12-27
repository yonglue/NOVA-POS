import { describe, expect, it } from 'vitest'
import { computed, defineComponent, h, nextTick, ref } from 'vue'
import { mount } from '@vue/test-utils'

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
    const { currentPage, goToPage } = usePagedList(source, { pageSize: 20 })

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

describe('usePagedList 组件内惰性监听', () => {
  it('total 依赖 setup 后段声明时不触发 TDZ，mounted 后仍能回落页码', async () => {
    const wrapper = mount(
      defineComponent({
        setup() {
          const { currentPage, goToPage, totalPages } = usePagedList(null, {
            pageSize: 10,
            // eslint-disable-next-line no-use-before-define -- 故意模拟 setup 后段声明导致的 TDZ 场景
            total: computed(() => Number(data.value.total || 0)),
          })
          // 故意声明在使用之后：watch 若在 setup 同步求值会报 Cannot access 'data' before initialization
          const data = ref({ total: 25 })
          goToPage(3)
          return () => h('div', `${currentPage.value}/${totalPages.value}`)
        },
      }),
    )

    await nextTick()
    expect(wrapper.text()).toBe('3/3')

    wrapper.unmount()
  })
})
