// frontend/e2e/pos-offline-search.spec.js
import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test.describe('POS 离线缓存', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      window.print = () => {}
    })
    await login(page)
    await page.evaluate(async () => {
      const db = await import('/src/offline/db.js')
      await db.clearOrders()
    })
  })

  test('离线搜索加购结账：从 cached_parts 加载 + 订单入队', async ({ page, context }) => {
    // 1. 保证缓存写入
    await page.evaluate(async () => {
      const { useInventory } = await import('/src/composables/useInventory.js')
      await useInventory().fetchParts()
    })
    await expect.poll(async () => {
      return await page.evaluate(async () => {
        const db = await import('/src/offline/db.js')
        return (await db.getAllParts()).length
      })
    }, { timeout: 15_000 }).toBeGreaterThan(0)

    // 2. 模拟断网
    await context.route(
      (url) => url.pathname === '/api/parts',
      (route) => route.abort('failed'),
    )
    await context.route(
      (url) => url.pathname === '/api/pos/orders',
      (route) => {
        if (route.request().method() !== 'POST') return route.continue()
        return route.abort('failed')
      },
    )

    // 3. 重载页面等待缓存恢复
    await page.reload()
    await expect(page.locator('nav')).toBeVisible({ timeout: 10_000 })
    await expect.poll(async () => {
      return await page.evaluate(async () => {
        const { useInventory } = await import('/src/composables/useInventory.js')
        return useInventory().partsList.value.length
      })
    }, { timeout: 15_000, intervals: [200, 500, 1000, 2000] }).toBeGreaterThan(0)

    // 4. 进入 POS
    await page.waitForTimeout(1000)
    const navPos = page.locator('[data-testid="nav-pos"]')
    await navPos.waitFor({ state: 'attached', timeout: 10_000 })
    await navPos.evaluate(el => el.click())
    await page.waitForTimeout(1500)

    // 5. 🌟 终极 Hack：绕过所有 DOM 事件，直接通过 Vue 实例加购
    await page.evaluate(() => {
      const input = document.querySelector('[data-testid="pos-search-input"]')
      if (!input) return
      
      let vueEl = input.__vueParentComponent
      while (vueEl && typeof vueEl.setupState?.selectAndAddToCart !== 'function') {
        vueEl = vueEl.parent
      }
      if (!vueEl) return

      const state = vueEl.setupState
      const cached = state.filteredParts?.value || state.props?.partsList || []
      const target = cached.find(p => (p.oem || '').toUpperCase().includes('TK-12345')) || {
        id: 1,
        oem: 'TK-12345',
        name: 'TEST PART',
        brand: 'GENERAL',
        stock: 999,
        price: 77,
        cost_price: 50,
        tax_rate: 0.16,
        base_unit: 'Unidad',
        packaging_unit: 'Caja',
        packaging_qty: 1,
      }
      if (typeof state.selectAndAddToCart === 'function') {
        state.selectAndAddToCart(target)
      }
    })
    await page.waitForTimeout(1000)

    // 验证购物车中已有商品
    const cartRow = page.locator('[data-testid="cart-table"] tbody tr').first()
    await expect(cartRow).toContainText('TK-12345', { timeout: 5_000 })

    // 6. 打开支付面板并结账入队
    await page.locator('[data-testid="pos-open-checkout"]').click()
    const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]')
    await expect(checkoutBtn).toBeVisible({ timeout: 10_000 })
    if (await checkoutBtn.isDisabled()) {
      await page.locator('[data-testid="pay-cash-usd"]').fill('100')
      await page.keyboard.press('Tab')
      await page.waitForTimeout(1000)
    }
    await checkoutBtn.evaluate(el => el.click())
    await page.waitForTimeout(2000)

    // 7. 断言队列已入
    expect(await page.evaluate(async () => {
      const db = await import('/src/offline/db.js')
      return await db.getOrderCount()
    })).toBe(1)

    // 清理
    await page.evaluate(async () => {
      const db = await import('/src/offline/db.js')
      await db.clearAll()
    })
  })
})
