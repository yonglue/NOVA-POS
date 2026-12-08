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

test('Mayor 确认单默认只出 A4，历史两个入口都在', async ({ page }) => {
  await page.addInitScript(() => {
    // 本用例验证“无 A4 Agent”场景：屏蔽真实 WebSocket，避免本机代理把 A4 静默打走，
    // 导致后续断言看不到 popup。Agent 静默打印路径由 print-agent 的 status/错误码覆盖。
    class NoAgentWebSocket {
      constructor() {
        this.readyState = 3
        setTimeout(() => {
          this.onerror?.({})
          this.onclose?.({})
        }, 0)
      }
      addEventListener(type, cb) {
        if (type === 'close' || type === 'error') setTimeout(() => cb({}), 0)
      }
      send() {}
      close() {}
    }
    NoAgentWebSocket.CONNECTING = 0
    NoAgentWebSocket.OPEN = 1
    NoAgentWebSocket.CLOSING = 2
    NoAgentWebSocket.CLOSED = 3
    const NativeWebSocket = window.WebSocket
    function GuardedWebSocket(url, protocols) {
      if (String(url).includes('127.0.0.1:8899')) return new NoAgentWebSocket()
      return new NativeWebSocket(url, protocols)
    }
    GuardedWebSocket.prototype = NativeWebSocket.prototype
    Object.assign(GuardedWebSocket, {
      CONNECTING: 0,
      OPEN: 1,
      CLOSING: 2,
      CLOSED: 3,
    })
    window.WebSocket = GuardedWebSocket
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

  // 打开收款弹窗后确认订单；批发单必须在新窗口加载 A4 PDF
  await view.locator('[data-testid="pos-open-checkout"]').click()
  const checkoutButton = page.locator('[data-testid="mayor-checkout-btn"]')
  await expect(checkoutButton).toBeVisible()
  const popupPromise = page.waitForEvent('popup', { timeout: 15_000 })
  const orderPromise = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST' && res.status() === 200,
    { timeout: 15_000 },
  )
  const pdfPromise = page.waitForResponse(
    (res) => res.url().includes('/api/quotations/download/') && res.status() === 200,
    { timeout: 15_000 },
  )
  await checkoutButton.click()
  const [popup, orderRes, pdfRes] = await Promise.all([popupPromise, orderPromise, pdfPromise])
  expect(orderRes.status()).toBe(200)
  expect(pdfRes.headers()['content-type']).toContain('application/pdf')

  const frameSrc = popup.locator('iframe').first()
  await expect(frameSrc).toBeAttached({ timeout: 10_000 })
  await expect.poll(async () => frameSrc.getAttribute('src'), { timeout: 10_000 }).toMatch(/^blob:/)
  await popup.close()

  // Mayor 历史：A4 与 80mm 热敏两个入口都在
  await view.locator('[data-testid="pos-history-btn"]').click()
  await expect(page.locator('[data-testid="pos-history-modal"]')).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-preview-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-reprint-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-preview-thermal-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-reprint-thermal-btn"]').first()).toBeVisible({ timeout: 10_000 })
})
