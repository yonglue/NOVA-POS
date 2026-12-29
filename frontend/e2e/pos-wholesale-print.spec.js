import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const FIXTURE_CLIENT = 'E2E-MAYOR-PRINT'
const PRODUCT_CODE = 'TK-12345'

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
  // Mayor 不显示逾期应收和 Cierre；F7 也不应再弹出任何东西
  await expect(view.locator('[data-testid="pos-overdue-btn"]')).toHaveCount(0)
  await expect(view.locator('[data-testid="pos-shift-btn"]')).toHaveCount(0)
  await page.keyboard.press('F7')
  await expect(page.getByRole('dialog')).toHaveCount(0)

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
  await searchInput.fill(PRODUCT_CODE)
  await searchInput.press('Enter')
  await expect(view.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(PRODUCT_CODE)

  // 打开收款弹窗后确认订单；浏览器（未连接 A4 静默打印代理）下不弹新窗口，
  // 改为在页内弹出 Control Interno 样张预览（GET /api/quotations/control-interno/preview/{id}）。
  await view.locator('[data-testid="pos-open-checkout"]').click()
  const checkoutButton = page.locator('[data-testid="mayor-checkout-btn"]')
  await expect(checkoutButton).toBeVisible()
  const orderPromise = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST' && res.status() === 200,
    { timeout: 15_000 },
  )
  const previewPromise = page.waitForResponse(
    (res) => res.url().includes('/api/quotations/control-interno/preview/') && res.status() === 200,
    { timeout: 15_000 },
  )
  await checkoutButton.click()
  const [orderRes, previewRes] = await Promise.all([orderPromise, previewPromise])
  expect(orderRes.status()).toBe(200)
  expect(previewRes.status()).toBe(200)
  const order = await orderRes.json()
  const preview = await previewRes.json()
  expect(preview.order_id).toBe(order.order_id)
  expect(Array.isArray(preview.pages) && preview.pages.length).toBeGreaterThan(0)

  const previewDialog = page.getByRole('dialog', { name: `Pedido ${order.order_no}` })
  await expect(previewDialog).toBeVisible({ timeout: 10_000 })
  const previewImage = previewDialog.locator('img').first()
  await expect(previewImage).toBeVisible({ timeout: 10_000 })
  await expect
    .poll(async () => previewImage.getAttribute('src'), { timeout: 10_000 })
    .toMatch(/^data:image\//)
  await previewDialog.getByRole('button', { name: 'Cerrar', exact: true }).last().click()
  await expect(previewDialog).toHaveCount(0)

  // Mayor 历史：A4 与 80mm 热敏两个入口都在
  await view.locator('[data-testid="pos-history-btn"]').click()
  await expect(page.locator('[data-testid="pos-history-modal"]')).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-preview-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-reprint-a4-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-preview-thermal-btn"]').first()).toBeVisible({ timeout: 10_000 })
  await expect(page.locator('[data-testid="pos-reprint-thermal-btn"]').first()).toBeVisible({ timeout: 10_000 })
})

test('Mayor Cotizar 生成报价单并清空当前批发单', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await page
    .locator('[data-testid="pos-mode-switch"]')
    .getByRole('button', { name: 'Mayor' })
    .click()

  const view = page.locator('[data-testid="pos-wholesale-view"]')
  await expect(view).toBeVisible({ timeout: 10_000 })
  const quoteButton = view.locator('[data-testid="pos-mayor-quote-btn"]')
  await expect(quoteButton).toBeVisible()
  await expect(quoteButton).toBeDisabled()

  await view.locator('[data-testid="pos-client-btn"]').click()
  await page
    .locator('[data-testid^="pos-client-item-"]')
    .filter({ hasText: FIXTURE_CLIENT })
    .first()
    .click()
  await expect(view.locator('[data-testid="pos-client-btn"]')).toContainText(FIXTURE_CLIENT)

  const scanInput = view.locator('[data-testid="pos-scan-input"]')
  await scanInput.fill(PRODUCT_CODE)
  await scanInput.press('Enter')
  await expect(view.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(PRODUCT_CODE)
  await expect(quoteButton).toBeEnabled()

  const quotePromise = page.waitForResponse(
    (res) =>
      res.url().includes('/api/quotations/generate') &&
      res.request().method() === 'POST' &&
      res.status() === 200,
    { timeout: 15_000 },
  )
  await quoteButton.click()
  const quoteResponse = await quotePromise
  const payload = quoteResponse.request().postDataJSON()
  expect(payload.sale_mode).toBe('mayor')
  expect(payload.client_id).toBeTruthy()
  expect(payload.items?.[0]?.unit_code).toBe('base')

  // 报价成功后批发购物车清空，不会落到 Detal。
  await expect(view.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, {
    timeout: 15_000,
  })

  // 打印结果必须明确告知“这是报价，不是税票”，避免被误解为已开票。
  const quoteDialog = page.getByRole('dialog')
  await expect(
    quoteDialog.getByText('No es una factura fiscal. No descuenta stock ni genera IVA.'),
  ).toBeVisible({ timeout: 15_000 })
  await quoteDialog.getByRole('button', { name: 'Cerrar', exact: true }).last().click()
  await expect(quoteDialog).toHaveCount(0)
})

test('Mayor Cotizar 不选择客户也能生成报价', async ({ page, request }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await page
    .locator('[data-testid="pos-mode-switch"]')
    .getByRole('button', { name: 'Mayor' })
    .click()

  const view = page.locator('[data-testid="pos-wholesale-view"]')
  await expect(view).toBeVisible({ timeout: 10_000 })
  const quoteButton = view.locator('[data-testid="pos-mayor-quote-btn"]')
  await expect(quoteButton).toBeVisible()
  await expect(quoteButton).toBeDisabled()

  const scanInput = view.locator('[data-testid="pos-scan-input"]')
  await scanInput.fill(PRODUCT_CODE)
  await scanInput.press('Enter')
  await expect(view.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(PRODUCT_CODE)

  // 未选客户时只能报价，不能直接 Facturar。
  await expect(view.locator('[data-testid="pos-client-btn"]')).toBeVisible()
  await expect(quoteButton).toBeEnabled()
  await expect(view.locator('[data-testid="pos-open-checkout"]')).toBeDisabled()

  const quotePromise = page.waitForResponse(
    (res) =>
      res.url().includes('/api/quotations/generate') &&
      res.request().method() === 'POST' &&
      res.status() === 200,
    { timeout: 15_000 },
  )
  await quoteButton.click()
  const quoteResponse = await quotePromise
  const payload = quoteResponse.request().postDataJSON()
  const quote = await quoteResponse.json()
  try {
    expect(payload.client_id).toBeNull()
    expect(payload.client_name).toBe('Cliente General')
    expect(payload.sale_mode).toBe('mayor')
    await expect(view.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, {
      timeout: 15_000,
    })
  } finally {
    const loginRes = await request.post(`${API_BASE}/api/auth/login`, {
      data: { username: USERNAME, password: PASSWORD },
    })
    if (loginRes.ok()) {
      const { access_token } = await loginRes.json()
      await request.delete(`${API_BASE}/api/quotations/${quote.quotation_id}`, {
        headers: { Authorization: `Bearer ${access_token}` },
      })
    }
  }
})

test('报价列表 Cargar a Mayor 只回到 Mayor 并恢复购物车', async ({ page, request }) => {
  const loginRes = await request.post(`${API_BASE}/api/auth/login`, {
    data: { username: USERNAME, password: PASSWORD },
  })
  expect(loginRes.ok()).toBeTruthy()
  const { access_token } = await loginRes.json()
  const headers = { Authorization: `Bearer ${access_token}` }
  const clients = await (await request.get(`${API_BASE}/api/clients`, { headers })).json()
  const client = clients.find((c) => c.name === FIXTURE_CLIENT)
  expect(client).toBeTruthy()

  const quoteRes = await request.post(`${API_BASE}/api/quotations/generate`, {
    headers,
    data: {
      client_id: client.id,
      client_name: FIXTURE_CLIENT,
      lang: 'es',
      sale_mode: 'mayor',
      items: [
        {
          code: PRODUCT_CODE,
          name: 'E2E Product',
          brand: 'GENERAL',
          quantity: 1,
          price: 77,
          unit_code: 'base',
          base_quantity: 1,
          base_price: 77,
          packaging_price: 0,
          packaging_qty: 1,
          price_tier: 'Mayor 1',
          tier_manual: true,
        },
      ],
    },
  })
  expect(quoteRes.ok()).toBeTruthy()
  const quote = await quoteRes.json()
  try {
    await login(page)
    await page.locator('[data-testid="nav-quotations"]').click()
    await expect(page.locator('[data-testid="quotation-tab-pending"]')).toBeVisible()
    const row = page.locator('tbody tr').filter({ hasText: quote.quotation_no })
    await expect(row).toBeVisible({ timeout: 10_000 })
    await row.locator('[data-testid="quotation-load-mayor-btn"]').click()

    const view = page.locator('[data-testid="pos-wholesale-view"]')
    await expect(view).toBeVisible({ timeout: 10_000 })
    await expect(view.locator('[data-testid="pos-client-btn"]')).toContainText(FIXTURE_CLIENT)
    await expect(view.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(PRODUCT_CODE)
    // 旧 Detal 支付面板不应出现；报价载入必须停在 Mayor。
    await expect(page.locator('[data-testid="pos-payment-panel"]')).toHaveCount(0)

    // 从报价载入后直接在 Mayor 结算，报价应回写 converted_order_id。
    await view.locator('[data-testid="pos-open-checkout"]').click()
    const checkoutButton = page.locator('[data-testid="mayor-checkout-btn"]')
    await expect(checkoutButton).toBeVisible()
    const orderPromise = page.waitForResponse(
      (res) =>
        res.url().includes('/api/pos/orders') &&
        res.request().method() === 'POST' &&
        res.status() === 200,
      { timeout: 15_000 },
    )
    await checkoutButton.click()
    expect((await orderPromise).status()).toBe(200)

    await expect
      .poll(
        async () => {
          const listRes = await request.get(`${API_BASE}/api/quotations`, { headers })
          if (!listRes.ok()) return null
          const rows = await listRes.json()
          return rows.find((row) => row.id === quote.quotation_id)?.converted_order_id || null
        },
        { timeout: 15_000 },
      )
      .toBeTruthy()
  } finally {
    if (quote.quotation_id) {
      await request.delete(`${API_BASE}/api/quotations/${quote.quotation_id}`, { headers })
    }
  }
})
