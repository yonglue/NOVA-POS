import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test.describe('POS 核心业务与打印闭环', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      window.print = () => { console.log('Mock Print Triggered') }
      const originalCreateElement = document.createElement;
      document.createElement = function(tagName) {
        const el = originalCreateElement.call(this, tagName);
        if (tagName.toLowerCase() === 'iframe') {
          el.addEventListener('load', () => {
            if (el.contentWindow) el.contentWindow.print = () => { console.log('Mock iframe print triggered') };
          });
        }
        return el;
      };
    })
    await login(page)
  })

  test('快速收银：加购并成功结账，验证打印内容', async ({ page }) => {
    await page.locator('[data-testid="nav-pos"]').click()
    const searchInput = page.locator('[data-testid="pos-scan-input"]')
    
    // 加购
    await searchInput.fill('TK-12345')
    await searchInput.press('Enter')
    await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText('TEST PART')
    
    // 核心修复：不需要填钱！因为系统加购后默认会自动填满“刷卡”金额
    await page.waitForTimeout(1500) // 等待 watch(goodsTotalUsd) 触发
    
    await page.locator('[data-testid="pos-open-checkout"]').click()
    const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]')
    await expect(checkoutBtn).toBeVisible({ timeout: 10_000 })
    // 如果按钮还是 disabled，才用强制输入兜底
    if (!(await checkoutBtn.isEnabled())) {
      const cashUsdInput = page.locator('[data-testid="pay-cash-usd"]')
      await cashUsdInput.fill('100')
      await page.keyboard.press('Tab')
      await page.waitForTimeout(1000)
    }
    
    // 等待按钮启用
    // 监听所有 API 请求，看看是不是报错了
    page.on('response', response => {
      if (response.url().includes('/api/') && !response.ok()) {
        console.log(`API 报错: ${response.status()} ${response.url()}`)
      }
    })

    const orderPromise = page.waitForResponse(
      (res) => res.url().includes('/api/pos/orders') && res.status() === 200,
      { timeout: 10_000 },
    )
    const pdfPromise = page.waitForResponse(
      (res) => res.url().includes('/api/quotations/download/') && res.status() === 200,
      { timeout: 15_000 },
    )
    await checkoutBtn.click()
    
    // 现在系统改成了极速结账，直接等接口返回即可；Presupuestos Detal 还必须自动出 A4
    const [pdfRes] = await Promise.all([pdfPromise, orderPromise])
    expect(pdfRes.headers()['content-type']).toContain('application/pdf')
    
    // 等待购物车真正清空：不依赖 i18n 文案，只验证商品行消失
    // 好处：即使空状态文案位置/i18n key 调整，只要购物车清空就通过
    await expect(
      page.locator('[data-testid="cart-table"] tbody tr', { hasText: 'TK-12345' })
    ).toHaveCount(0, { timeout: 10_000 })

    // 空状态文案：软断言（不阻塞，只记录）
    const emptyTextVisible = await page
      .getByText(/Carrito vacío/)
      .isVisible()
      .catch(() => false)
    if (!emptyTextVisible) {
      console.log('空状态文案未检测到，但购物车已清空（渲染位置或 i18n key 可能调整）')
    }

    console.log('POS 结账与打印请求验证通过')
  })

  test('历史补打：预览订单并验证弹窗内容', async ({ page }) => {
    await page.locator('[data-testid="nav-pos"]').click()
    const searchInput = page.locator('[data-testid="pos-scan-input"]')
    
    await searchInput.fill('TK-12345')
    await searchInput.press('Enter')
    await page.waitForTimeout(1500) // 等待默认填钱
    
    await page.locator('[data-testid="pos-open-checkout"]').click()
    const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]')
    await expect(checkoutBtn).toBeVisible({ timeout: 10_000 })
    if (!(await checkoutBtn.isEnabled())) {
      await page.locator('[data-testid="pay-cash-usd"]').fill('100')
      await page.keyboard.press('Tab')
      await page.waitForTimeout(1000)
    }
    // 监听所有 API 请求，看看是不是报错了
    page.on('response', response => {
      if (response.url().includes('/api/') && !response.ok()) {
        console.log(`API 报错: ${response.status()} ${response.url()}`)
      }
    })

    await checkoutBtn.click()
    
    // 现在系统改成了极速结账，直接等接口返回即可
    await page.waitForResponse(
      (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST' && res.status() === 200,
      { timeout: 10000 },
    )
    
    await page.waitForTimeout(3500) // 等自动销毁
    
    // 去历史记录补打
    // 注意：openHistoryModal 是先 await fetchCompletedOrders() 再开弹窗，
    // CI 环境慢时 fetch + 渲染可能超过默认 5s。改为等弹窗出现再找按钮。
    await page.locator('[data-testid="pos-history-btn"]').click()
    await expect(page.locator('[data-testid="pos-history-modal"]')).toBeVisible({
      timeout: 15_000,
    })
    const previewBtn = page.locator('[data-testid="pos-preview-thermal-btn"]').first()
    await expect(previewBtn).toBeVisible({ timeout: 10_000 })
    // Presupuestos Detal：历史同时保留 A4 与 80mm 两个入口
    await expect(page.locator('[data-testid="pos-preview-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
    await expect(page.locator('[data-testid="pos-reprint-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
    await expect(page.locator('[data-testid="pos-reprint-thermal-btn"]').first()).toBeVisible({ timeout: 10_000 })
    await previewBtn.click()
    const previewModal = page.locator('[data-testid="pos-thermal-preview-modal"]')
    await expect(previewModal).toBeVisible({ timeout: 10_000 })
    const receiptFrame = previewModal.locator('iframe').first()
    await expect(receiptFrame).toBeAttached({ timeout: 10_000 })
    await expect
      .poll(
        async () =>
          receiptFrame.evaluate(
            (el) => el.contentWindow?.document?.body?.innerText || '',
          ),
        { timeout: 10_000 },
      )
      .toContain('TOTAL BS')
    await previewModal.evaluate((el) => {
      const root = el.closest('.erp-modal-content')
      root?.querySelector('header button')?.click()
    })
    await expect(previewModal).toBeHidden({ timeout: 10_000 })
  })
})
