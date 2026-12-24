// frontend/e2e/parts-edit.spec.js
// 验证 PartsView 的编辑抽屉：销售毛利率显示、保存后回到 read 视图。
// 覆盖 PartEditForm 的双向绑定与 savePart。
import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
const FIXTURE_CODE = 'TK-EDIT-E2E'
const FIXTURE_KB_CODE = 'TK-KB-E2E'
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
  for (const code of [FIXTURE_CODE, FIXTURE_KB_CODE]) {
    if (parts.find((p) => p.code === code)) continue
    const r = await request.post(`${API_BASE}/api/parts/json`, {
      headers,
      data: {
        code,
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

test('编辑商品：销售毛利率只读展示 + 保存生效', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()

  // 1) 先搜索，防止数据被分页挤出第一页
  await page.locator('[data-testid="parts-search"]').fill(FIXTURE_CODE)
  await page.waitForTimeout(500)

  // 2) 打开商品抽屉
  await page.locator(`[data-testid="part-row-${FIXTURE_CODE}"]`).first().click()

  // 2) 进入编辑模式
  await page.locator('[data-testid="part-edit-btn"]').click()

  // 3) 改编码（带时间戳，避免和 fixture 本身冲突）
  const newCode = `${FIXTURE_CODE}-${Date.now()}`
  await page.locator('[data-testid="part-input-code"]').fill(newCode)

  // 4) 成本 70、售价 100 → 销售毛利率应为 30.0%
  await page.locator('[data-testid="part-input-cost"]').fill(String(FIXTURE_COST))
  await page.locator('[data-testid="part-input-price"]').fill(String(FIXTURE_PRICE))
  await page.locator('[data-testid="part-input-price"]').press('Tab')
  await page.waitForTimeout(300)

  await expect(page.locator('[data-testid="part-input-price-margin"]')).toHaveValue('30.0')

  // 5) 保存
  await page.locator('[data-testid="part-save-btn"]').click()

  // 6) 保存后回到 read 视图，新编码 出现在页面上
  await expect(page.locator('body')).toContainText(newCode, { timeout: 5000 })
})

test('编辑商品：上下键跳格 + 最后一格回车自动保存', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.locator('[data-testid="parts-search"]').fill(FIXTURE_KB_CODE)
  await page.waitForTimeout(500)
  await page.locator(`[data-testid="part-row-${FIXTURE_KB_CODE}"]`).first().click()
  await page.locator('[data-testid="part-edit-btn"]').click()

  const newCode = `${FIXTURE_KB_CODE}-${Date.now()}`
  await page.locator('[data-testid="part-input-code"]').fill(newCode)

  // 普通文本框：ArrowDown 跳到下一个字段
  await page.locator('[data-testid="part-input-bin"]').fill('K-01')
  await page.locator('[data-testid="part-input-bin"]').press('ArrowDown')
  await expect(page.locator('[data-testid="part-input-min-stock"]')).toBeFocused()

  // 最后一格回车：自动点保存，回到 read 视图。
  // 当前表单最后一个可编辑 input 是 Punto de reposición（IVA 是 BaseSelect 按钮）。
  await page.locator('[data-testid="part-input-min-stock"]').fill('99')
  await page.locator('[data-testid="part-input-min-stock"]').press('Enter')
  await expect(page.locator('[data-testid="part-input-code"]')).toHaveCount(0, {
    timeout: 5000,
  })
  await expect(page.locator('body')).toContainText(newCode, { timeout: 5000 })
})

test('新建商品：下拉打开后方向键可在面板内移动并回车选择', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.getByRole('button', { name: 'Nuevo producto' }).click()

  const iva = page.getByTestId('part-iva-select')
  await iva.locator('button').first().click()
  const options = iva.locator('li[role="option"]')
  await expect(options.first()).toBeVisible()
  const targetLabel = (await options.nth(1).innerText()).trim()

  // 模拟焦点不在 trigger/search 上：面板打开期间仍应响应方向键。
  await page.evaluate(() => document.activeElement?.blur())
  await page.keyboard.press('ArrowDown')
  await expect(options.nth(1)).toHaveClass(/bg-surface-muted/)
  await page.keyboard.press('Enter')

  await expect(iva.locator('button').first()).toContainText(targetLabel)
})
