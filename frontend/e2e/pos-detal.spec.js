// Detal 简化回归：价格只读、Tarifa/Stock 列隐藏；Mayor 仍保留改价与 Tarifa。
import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const SKU = 'TK-12345'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

async function bindCurrentDevice(request, headers) {
  const devicesRes = await request.get(`${API_BASE}/api/pos/devices`, { headers })
  expect(devicesRes.ok()).toBeTruthy()
  const body = await devicesRes.json()
  for (const device of body.devices || []) {
    if (device.status !== 'PENDING') continue
    const bound = await request.post(
      `${API_BASE}/api/pos/devices/${device.device_id}/bind`,
      { headers, data: { register_code: `E2E-${device.device_id}` } },
    )
    expect(bound.ok()).toBeTruthy()
  }
}

async function addFixture(page) {
  await page.locator('[data-testid="nav-pos"]').click()
  const search = page.locator('[data-testid="pos-scan-input"]')
  await search.fill(SKU)
  await search.press('Enter')
  await expect(
    page.locator('[data-testid="cart-table"] tbody tr').first(),
  ).toContainText(SKU)
}

test('Detal：价格只读，表头没有 Tarifa 和 Stock', async ({ page, request }) => {
  await login(page)
  const auth = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  await bindCurrentDevice(request, { Authorization: `Bearer ${auth}` })
  await page.reload()
  await addFixture(page)

  const table = page.locator('[data-testid="cart-table"]')
  const header = await table.locator('thead').innerText()
  expect(header).not.toContain('Tarifa')
  expect(header).not.toContain('Stock')
  await expect(table.locator('tbody input[type="number"]')).toHaveCount(1)
})

test('Mayor：保留改价输入和 Tarifa 列', async ({ page, request }) => {
  await login(page)
  const auth = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  await bindCurrentDevice(request, { Authorization: `Bearer ${auth}` })
  await page.reload()
  await addFixture(page)
  await page.getByTestId('pos-mode-switch').locator('button').filter({ hasText: 'Mayor' }).click()
  const clearAndSwitch = page.getByRole('button', { name: 'Vaciar y cambiar' })
  if (await clearAndSwitch.isVisible().catch(() => false)) {
    await clearAndSwitch.click()
    await page.waitForTimeout(500)
    const search = page.locator('[data-testid="pos-scan-input"]')
    await search.fill(SKU)
    await search.press('Enter')
    await expect(
      page.locator('[data-testid="cart-table"] tbody tr').first(),
    ).toContainText(SKU)
  }

  const table = page.locator('[data-testid="cart-table"]')
  await expect(table.locator('thead')).toContainText('Tarifa', { timeout: 8000 })
  await expect(table.locator('tbody input[type="number"]')).toHaveCount(2)
})

async function createHeld(request, headers, { saleMode, clientName }) {
  const res = await request.post(`${API_BASE}/api/held-orders`, {
    headers,
    data: {
      client_name: clientName,
      payment_method: 'Pago_Mixto',
      sale_mode: saleMode,
      sales_channel: saleMode,
      items: [{
        code: SKU,
        name: 'E2E Product',
        brand: 'GENERAL',
        quantity: 1,
        price: '77.00',
        unit_code: 'base',
      }],
    },
  })
  expect(res.ok(), await res.text()).toBeTruthy()
  const body = await res.json()
  return body.held_order.id
}

test('挂单池：Detal 与 Mayor 互不可见、互不可取', async ({ page, request }) => {
  await login(page)
  const auth = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const headers = { Authorization: `Bearer ${auth}` }
  await bindCurrentDevice(request, headers)

  const stamp = Date.now()
  const detalName = `E2E Detal ${stamp}`
  const mayorName = `E2E Mayor ${stamp}`
  let detalId
  let mayorId
  try {
    detalId = await createHeld(request, headers, { saleMode: 'detal', clientName: detalName })
    mayorId = await createHeld(request, headers, { saleMode: 'mayor', clientName: mayorName })

    const detalRequest = page.waitForRequest(
      (req) => req.url().includes('/api/held-orders') && req.url().includes('sale_mode=detal'),
    )
    await page.locator('[data-testid="nav-pos"]').click()
    await detalRequest
    await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()
    await page.keyboard.press('F8')
    await expect(page.getByText(detalName)).toBeVisible()
    await expect(page.getByText(mayorName)).toHaveCount(0)
    await page.keyboard.press('Escape')

    const mayorRequest = page.waitForRequest(
      (req) => req.url().includes('/api/held-orders') && req.url().includes('sale_mode=mayor'),
    )
    await page.getByTestId('pos-mode-switch').locator('button').filter({ hasText: 'Mayor' }).click()
    // WholesaleOrderView 已改为异步组件：等 Mayor 视图挂载后 F8 才有监听器
    await expect(page.getByTestId('pos-wholesale-view')).toBeVisible()
    await mayorRequest
    await page.keyboard.press('F8')
    await expect(page.getByText(mayorName)).toBeVisible()
    await expect(page.getByText(detalName)).toHaveCount(0)
  } finally {
    for (const id of [detalId, mayorId]) {
      if (id) await request.delete(`${API_BASE}/api/held-orders/${id}`, { headers })
    }
  }
})
