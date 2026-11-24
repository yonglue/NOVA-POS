// frontend/e2e/parts-edit.spec.js
// 验证 PartsView 的编辑抽屉：只读成本加成显示、保存后回到 read 视图。
// 覆盖 PartEditForm 的双向绑定与 savePart；按毛利率反算售价的旧链路已删除。
import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const FIXTURE_OEM = 'TK-EDIT-E2E'
const FIXTURE_COST = 70
const FIXTURE_PRICE = 100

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

  // 幂等造商品：cost=70, price=100
  const parts = await (await request.get(`${API_BASE}/api/parts`, { headers })).json()
  if (!parts.find((p) => p.oem === FIXTURE_OEM)) {
    const r = await request.post(`${API_BASE}/api/parts/json`, {
      headers,
      data: {
        oem: FIXTURE_OEM,
        name: 'E2E EDIT TEST',
        brand: 'GENERAL',
        category: '未分类',
        stock: 10,
        price: String(FIXTURE_PRICE),
        cost_price: String(FIXTURE_COST),
        tax_rate: '0.16',
      },
    })
    expect(r.ok()).toBeTruthy()
  }
})

test('编辑配件：只读成本加成 + 保存生效', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()

  // 1) 先搜索，防止数据被分页挤出第一页
  await page.locator('[data-testid="parts-search"]').fill(FIXTURE_OEM)
  await page.waitForTimeout(500)

  // 2) 打开配件抽屉
  await page.locator(`[data-testid="part-row-${FIXTURE_OEM}"]`).first().click()

  // 2) 进入编辑模式
  await page.locator('[data-testid="part-edit-btn"]').click()

  // 3) 改 OEM（带时间戳，避免和 fixture 本身冲突）
  const newOem = `${FIXTURE_OEM}-${Date.now()}`
  await page.locator('[data-testid="part-input-oem"]').fill(newOem)

  // 4) 成本 70、售价 100 → 成本加成应显示 42.9%
  await page.locator('[data-testid="part-input-cost"]').fill(String(FIXTURE_COST))
  await page.locator('[data-testid="part-input-price"]').fill(String(FIXTURE_PRICE))
  await page.locator('[data-testid="part-input-price"]').press('Tab')
  await page.waitForTimeout(300)

  await expect(page.locator('[data-testid="part-margin-display"]')).toHaveText('42.9%')

  // 5) 保存
  await page.locator('[data-testid="part-save-btn"]').click()

  // 6) 保存后回到 read 视图，新 OEM 出现在页面上
  await expect(page.locator('body')).toContainText(newOem, { timeout: 5000 })
})
