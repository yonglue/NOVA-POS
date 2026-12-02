import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test('POS 内部销售：不计 IGTF，现金按货款全额提交', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()

  const searchInput = page.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill('TK-12345')
  await searchInput.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText('TEST PART')
  await page.waitForTimeout(1500)

  await page.locator('[data-testid="pos-open-checkout"]').click()
  // 内部销售不是财政发票，IGTF 行不显示，金额为 0。
  await expect(page.locator('[data-testid="pos-igtf-input"]')).toHaveCount(0)

  // 货款 77.00，现金美元实收 77.00，无 IGTF。
  await page.locator('input[data-channel="cardPos"]').fill('0')
  await page.locator('[data-testid="pay-cash-usd"]').fill('77.00')
  await page.locator('[data-testid="pay-cash-usd"]').press('Tab')

  const requestPromise = page.waitForRequest(
    (req) => req.url().includes('/api/pos/orders') && req.method() === 'POST',
  )
  const responsePromise = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST',
  )
  await page.locator('[data-testid="pos-checkout-btn"]').click()

  const request = await requestPromise
  const body = request.postDataJSON()
  expect(body.igtf_amount).toBe(0)

  const response = await responsePromise
  expect(response.status()).toBe(200)
  const data = await response.json()
  expect(data.igtf_amount_usd).toBe(0)
  expect(data.total_usd).toBe(77.0)
})
