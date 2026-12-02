import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const FIXTURE_CLIENT = 'E2E-MAYOR-PRINT'
const PRODUCT_OEM = 'TK-12345'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test.beforeAll(async ({ request }) => {
  const loginRes = await request.post(`${API_BASE}/api/auth/login`, {
    data: { username: USERNAME, password: PASSWORD },
  })
  expect(loginRes.ok()).toBeTruthy()
  const { access_token } = await loginRes.json()
  const headers = { Authorization: `Bearer ${access_token}` }

  const clients = await (await request.get(`${API_BASE}/api/clients`, { headers })).json()
  if (!clients.find((c) => c.name === FIXTURE_CLIENT)) {
    const createRes = await request.post(`${API_BASE}/api/clients`, {
      headers,
      data: {
        name: FIXTURE_CLIENT,
        client_type: 'Mayorista',
        phone: '+584140000098',
        payment_terms: 30,
      },
    })
    expect(createRes.ok()).toBeTruthy()
  }
})

test('Mayor 确认单只走 A4，历史不出现热敏补打', async ({ page }) => {
  await page.addInitScript(() => {
    window.print = () => {}
    const originalCreateElement = document.createElement
    document.createElement = function (tagName) {
      const el = originalCreateElement.call(this, tagName)
      if (tagName.toLowerCase() === 'iframe') {
        el.addEventListener('load', () => {
          if (el.contentWindow) el.contentWindow.print = () => {}
        })
      }
      return el
    }
  })
  await login(page)
  // 单一 POS 入口内切到 Mayor
  await page.locator('[data-testid="nav-pos"]').click();
  await page.locator('[data-testid="pos-mode-switch"] button', { hasText: 'MAYOR' }).click();
  const view = page.locator('[data-testid="pos-wholesale-view"]')
  await expect(view).toBeVisible({ timeout: 10_000 })
  await expect(view.locator('[data-testid="pos-client-btn"]')).toBeVisible({ timeout: 10_000 })

  // 选择有账期的 Mayorista 客户
  await view.locator('[data-testid="pos-client-btn"]').click()
  await page
    .locator('[data-testid^="pos-client-item-"]')
    .filter({ hasText: FIXTURE_CLIENT })
    .first()
    .click()
  await expect(view.locator('[data-testid="pos-client-btn"]')).toContainText(FIXTURE_CLIENT)

  // 加购固定测试商品
  const searchInput = view.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill(PRODUCT_OEM)
  await searchInput.press('Enter')
  await expect(view.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(PRODUCT_OEM)

  // 提交并等待 A4 PDF 在新窗口加载
  const popupPromise = page.waitForEvent('popup', { timeout: 15_000 })
  const orderPromise = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST' && res.status() === 200,
    { timeout: 15_000 },
  )
  const pdfPromise = page.waitForResponse(
    (res) => res.url().includes('/api/quotations/download/') && res.status() === 200,
    { timeout: 15_000 },
  )
  await view.locator('[data-testid="pos-open-checkout"]').click()
  const [popup, orderRes, pdfRes] = await Promise.all([popupPromise, orderPromise, pdfPromise])
  expect(orderRes.status()).toBe(200)
  expect(pdfRes.headers()['content-type']).toContain('application/pdf')

  const frameSrc = popup.locator('iframe').first()
  await expect(frameSrc).toBeAttached({ timeout: 10_000 })
  await expect.poll(async () => frameSrc.getAttribute('src'), { timeout: 10_000 }).toMatch(/^blob:/)
  await popup.close()

  // Mayor 历史：只允许 A4，80mm 热敏入口必须不存在
  await view.locator('[data-testid="pos-history-btn"]').click()
  await expect(page.locator('[data-testid="pos-history-modal"]')).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-preview-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-preview-thermal-btn"]')).toHaveCount(0)
  await expect(page.locator('[data-testid="pos-reprint-thermal-btn"]')).toHaveCount(0)
})

test('Mayor 现结：现金全额收款后订单为 PAID 且仍走 MY 单号', async ({ page }) => {
  await page.addInitScript(() => {
    window.print = () => {}
    const originalCreateElement = document.createElement
    document.createElement = function (tagName) {
      const el = originalCreateElement.call(this, tagName)
      if (tagName.toLowerCase() === 'iframe') {
        el.addEventListener('load', () => {
          if (el.contentWindow) el.contentWindow.print = () => {}
        })
      }
      return el
    }
  })
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await page.locator('[data-testid="pos-mode-switch"] button', { hasText: 'MAYOR' }).click()
  const view = page.locator('[data-testid="pos-wholesale-view"]')
  await expect(view).toBeVisible({ timeout: 10_000 })

  await view.locator('[data-testid="pos-client-btn"]').click()
  await page
    .locator('[data-testid^="pos-client-item-"]')
    .filter({ hasText: FIXTURE_CLIENT })
    .first()
    .click()

  const searchInput = view.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill(PRODUCT_OEM)
  await searchInput.press('Enter')
  await expect(view.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(PRODUCT_OEM)

  await view.locator('button', { hasText: 'Contado' }).click()
  const popupPromise = page.waitForEvent('popup', { timeout: 15_000 })
  const orderPromise = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST' && res.status() === 200,
    { timeout: 15_000 },
  )
  await view.locator('[data-testid="pos-open-checkout"]').click()
  const cashInput = page.locator('[data-testid="pay-cash-usd"]')
  await expect(cashInput).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-checkout-btn"]')).toBeEnabled({ timeout: 10_000 })
  await page.locator('[data-testid="pos-checkout-btn"]').click()

  const [popup, orderRes] = await Promise.all([popupPromise, orderPromise])
  const order = await orderRes.json()
  expect(order.sale_mode).toBe('mayor')
  expect(order.order_no.startsWith('MY-')).toBeTruthy()
  expect(order.payment_status).toBe('PAID')
  expect(order.paid_amount_usd).toBe(order.total_usd)
  expect(order.igtf_amount_usd).toBeGreaterThan(0)
  await popup.close()
})
