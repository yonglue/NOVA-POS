// Detal 简化回归：价格只读、Tarifa/Stock 列隐藏；Mayor 仍保留改价与 Tarifa。
import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const OEM = 'TK-12345'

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
  await search.fill(OEM)
  await search.press('Enter')
  await expect(
    page.locator('[data-testid="cart-table"] tbody tr').first(),
  ).toContainText(OEM)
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
    await search.fill(OEM)
    await search.press('Enter')
    await expect(
      page.locator('[data-testid="cart-table"] tbody tr').first(),
    ).toContainText(OEM)
  }

  const table = page.locator('[data-testid="cart-table"]')
  await expect(table.locator('thead')).toContainText('Tarifa', { timeout: 8000 })
  await expect(table.locator('tbody input[type="number"]')).toHaveCount(2)
})
