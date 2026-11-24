import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const FIXTURE_OEM = 'TK-BARCODE-E2E'
const FIXTURE_BARCODE = '2001234567899'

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
    data: { username: USERNAME, password: PASSWORD }
  })
  expect(loginRes.ok()).toBeTruthy()
  const { access_token } = await loginRes.json()
  const headers = { Authorization: `Bearer ${access_token}` }

  // 幂等造商品（price=50, 带 barcode）
  const parts = await (await request.get(`${API_BASE}/api/parts`, { headers })).json()
  if (!parts.find(p => p.oem === FIXTURE_OEM)) {
    const r = await request.post(`${API_BASE}/api/parts/json`, {
      headers,
      data: {
        oem: FIXTURE_OEM, name: 'E2E BARCODE SCAN',
        brand: 'GENERAL', category: '未分类',
        stock: 999, price: '50.00',
        cost_price: '20.00', tax_rate: '0.16',
        barcode: FIXTURE_BARCODE
      }
    })
    expect(r.ok()).toBeTruthy()
  }
})

test('POS 搜索框扫码枪输入 EAN-13 自动加购', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()

  // 1. 在搜索框输入 barcode（模拟扫码枪）
  const searchInput = page.locator('[data-testid="pos-search-input"]')
  await searchInput.fill(FIXTURE_BARCODE)
  await searchInput.press('Enter')

  // 2. 断言购物车出现了该商品
  const firstRow = page.locator('[data-testid="cart-table"] tbody tr').first()
  await expect(firstRow).toContainText(FIXTURE_OEM)
})
