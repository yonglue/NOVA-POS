import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const FIXTURE_OEM = 'TK-MAYOR-E2E'
const FIXTURE_CLIENT = 'E2E-MAYORISTA'
const usdAmount = (value) => new RegExp(`(?:\\$\\s*)?\\b${value}[,.]00\\b`)

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

async function openPos(page, mode = 'detal') {
  await page.locator('[data-testid="nav-pos"]').click()
  if (mode === 'mayor') {
    await page
      .getByTestId('pos-mode-switch')
      .locator('button')
      .filter({ hasText: 'Mayor' })
      .click()
    const clearAndSwitch = page.getByRole('button', { name: 'Vaciar y cambiar' })
    if (await clearAndSwitch.isVisible().catch(() => false)) {
      await clearAndSwitch.click()
    }
    await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()
  }
}

async function selectFixtureClient(page) {
  await page.locator('[data-testid="pos-client-btn"]').click()
  await page
    .locator('[data-testid^="pos-client-item-"]')
    .filter({ hasText: FIXTURE_CLIENT })
    .first()
    .click()
  await expect(page.locator('[data-testid="pos-client-btn"]')).toContainText(FIXTURE_CLIENT)
}

async function addFixturePart(page) {
  const searchInput = page.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill(FIXTURE_OEM)
  await page.waitForTimeout(800)
  const firstResult = page.locator('[data-testid="pos-scan-results"] button').first()
  if (await firstResult.count()) await firstResult.click()
  else await searchInput.press('Enter')
  const firstRow = page.locator('[data-testid="cart-table"] tbody tr').first()
  await expect(firstRow).toContainText(FIXTURE_OEM)
  return firstRow
}

test.beforeAll(async ({ request }) => {
  // 1. 拿 token
  const loginRes = await request.post(`${API_BASE}/api/auth/login`, {
    data: { username: USERNAME, password: PASSWORD }
  })
  expect(loginRes.ok()).toBeTruthy()
  const { access_token } = await loginRes.json()
  const headers = { Authorization: `Bearer ${access_token}` }

  // 2. 幂等造商品（price=100, taller=80, mayorista=60）
  const parts = await (await request.get(`${API_BASE}/api/parts`, { headers })).json()
  if (!parts.find(p => p.oem === FIXTURE_OEM)) {
    const r = await request.post(`${API_BASE}/api/parts/json`, {
      headers,
      data: {
        oem: FIXTURE_OEM, name: 'E2E MAYORISTA PRICE',
        brand: 'GENERAL', category: '未分类',
        stock: 999, price: '100.00',
        taller_price: '80.00', mayorista_price: '60.00',
        cost_price: '40.00', tax_rate: '0.16'
      }
    })
    expect(r.ok()).toBeTruthy()
  }

  // 3. 幂等造 Mayorista 客户
  const clients = await (await request.get(`${API_BASE}/api/clients`, { headers })).json()
  if (!clients.find(c => c.name === FIXTURE_CLIENT)) {
    const r = await request.post(`${API_BASE}/api/clients`, {
      headers,
      data: { name: FIXTURE_CLIENT, client_type: 'Mayorista', phone: '+584140000099' }
    })
    expect(r.ok()).toBeTruthy()
  }
})

test('Detal：Mayorista 客户仍然按 Normal 计价（$100）', async ({ page }) => {
  await login(page)
  await openPos(page, 'detal')
  await selectFixtureClient(page)
  const firstRow = await addFixturePart(page)

  // Detal 不参与客户档位；即使客户是 Mayorista，也只能用 Normal。
  await expect(firstRow).toContainText(usdAmount(100))
  await expect(firstRow).not.toContainText(usdAmount(60))
})

test('Mayor：Mayorista 客户自动走 mayorista_price（$60 而非 $100）', async ({ page }) => {
  await login(page)
  await openPos(page, 'mayor')
  await selectFixtureClient(page)
  const firstRow = await addFixturePart(page)

  await expect(firstRow).toContainText(usdAmount(60))
  await expect(firstRow).not.toContainText(usdAmount(100))
})

test('Mayor：新建 Mayorista 客户后立即按 mayorista_price 计价', async ({ page }) => {
  const clientName = `E2E NUEVO MAY ${Date.now()}`
  await login(page)
  await openPos(page, 'mayor')

  await page.locator('[data-testid="pos-client-btn"]').click()
  const clientSearch = page.locator('input[placeholder*="Buscar"]')
  await clientSearch.fill(clientName)
  await clientSearch.press('Enter')

  await expect(page.getByRole('heading', { name: 'Crear cliente' })).toBeVisible()
  const typeSelect = page.locator('select').filter({
    has: page.locator('option', { hasText: 'Mayor 1' }),
  })
  await typeSelect.selectOption({ label: 'Mayor 1' })
  await page.locator('button').filter({ hasText: /Guardar|保存|Save/ }).last().click()

  await expect(page.locator('[data-testid="pos-client-btn"]')).toContainText(clientName)
  const firstRow = await addFixturePart(page)

  await expect(firstRow).toContainText(usdAmount(60))
  await expect(firstRow).not.toContainText(usdAmount(100))
})

test('Mayor：加购后再换 Mayorista 客户，购物车按新档价重算', async ({ page }) => {
  await login(page)
  await openPos(page, 'mayor')

  const firstRow = await addFixturePart(page)
  await expect(firstRow).toContainText(usdAmount(100))

  await selectFixtureClient(page)
  await expect(firstRow).toContainText(usdAmount(60))
  await expect(firstRow).not.toContainText(usdAmount(100))
})
