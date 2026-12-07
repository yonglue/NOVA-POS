import { test, expect } from '@playwright/test'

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

test('Mayorista 客户加购自动走 mayorista_price（$60 而非 $100）', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()

  // 1. 打开客户选择弹窗 → 选 E2E-MAYORISTA
  await page.locator('[data-testid="pos-client-btn"]').click()
  await page.locator('[data-testid^="pos-client-item-"]').filter({ hasText: FIXTURE_CLIENT }).first().click()
  await expect(page.locator('[data-testid="pos-client-btn"]')).toContainText(FIXTURE_CLIENT)

  // 2. 搜索并加购 FIXTURE_OEM
  const searchInput = page.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill(FIXTURE_OEM)
  // 等待下拉列表的结果出现（通常 PC 端会有下拉框）
  await page.waitForTimeout(1000) 
  // 直接模拟用户点击第一条搜索结果，而不是按回车（更贴近真实操作，避免快捷键绑定失效）
  const firstResult = page.locator('[data-testid="pos-scan-results"] button').first()
  if (await firstResult.count() > 0) {
      await firstResult.click()
  } else {
      await searchInput.press('Enter')
  }
  await page.waitForTimeout(1000) // 等待加购完成渲染

  // 3. 断言子总额 = USD 60.00（mayorista_price），非 USD 100.00
  const firstRow = page.locator('[data-testid="cart-table"] tbody tr').first()
  await expect(firstRow).toContainText(FIXTURE_OEM)
  await expect(firstRow).toContainText(usdAmount(60))
  await expect(firstRow).not.toContainText(usdAmount(100))
})

test('POS 新建 Mayorista 客户后立即按 mayorista_price 计价', async ({ page }) => {
  const clientName = `E2E NUEVO MAY ${Date.now()}`
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()

  await page.locator('[data-testid="pos-client-btn"]').click()
  const clientSearch = page.locator('input[placeholder*="Buscar"]')
  await clientSearch.fill(clientName)
  await clientSearch.press('Enter')

  await expect(page.getByRole('heading', { name: 'Crear cliente' })).toBeVisible()
  // 4.12 客户档位已统一为 Normal / Mayor 1 / Mayor 2 / Mayor 3。
  const typeSelect = page.locator('select').filter({
    has: page.locator('option', { hasText: 'Mayor 1' }),
  })
  await typeSelect.selectOption({ label: 'Mayor 1' })
  await page.locator('button').filter({ hasText: /Guardar|保存|Save/ }).last().click()

  await expect(page.locator('[data-testid="pos-client-btn"]')).toContainText(clientName)

  const searchInput = page.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill(FIXTURE_OEM)
  await page.waitForTimeout(800)
  const firstResult = page.locator('[data-testid="pos-scan-results"] button').first()
  if (await firstResult.count()) await firstResult.click()
  else await searchInput.press('Enter')

  const firstRow = page.locator('[data-testid="cart-table"] tbody tr').first()
  await expect(firstRow).toContainText(FIXTURE_OEM)
  await expect(firstRow).toContainText(usdAmount(60))
  await expect(firstRow).not.toContainText(usdAmount(100))
})

test('POS 加购后再换 Mayorista 客户，购物车按新档价重算', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()

  const searchInput = page.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill(FIXTURE_OEM)
  await page.waitForTimeout(800)
  const firstResult = page.locator('[data-testid="pos-scan-results"] button').first()
  if (await firstResult.count()) await firstResult.click()
  else await searchInput.press('Enter')

  const firstRow = page.locator('[data-testid="cart-table"] tbody tr').first()
  await expect(firstRow).toContainText(usdAmount(100))

  await page.locator('[data-testid="pos-client-btn"]').click()
  await page.locator('[data-testid^="pos-client-item-"]').filter({ hasText: FIXTURE_CLIENT }).first().click()
  await expect(page.locator('[data-testid="pos-client-btn"]')).toContainText(FIXTURE_CLIENT)
  await expect(firstRow).toContainText(usdAmount(60))
  await expect(firstRow).not.toContainText(usdAmount(100))
})
