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
}

test.describe('移动端主流程 (iPhone 14 Pro 模拟)', () => {
  test.use({ viewport: { width: 393, height: 852 }, isMobile: true, hasTouch: true })

  test.beforeEach(async ({ page }) => {
    await login(page)
    await expect(page.locator('nav')).toBeVisible({ timeout: 10000 })
  })

  test('底部业务 Tab 切换与深色模式', async ({ page }) => {
    await page.locator('[data-testid="mobile-tab-products"]').click()
    await expect(page.getByPlaceholder(/Buscar código/i)).toBeVisible()

    await page.locator('[data-testid="mobile-tab-transactions"]').click()
    await expect(page.getByText(/Todos/).first()).toBeVisible()

    // 报表不是独立 Tab，直接并入首页
    await page.locator('[data-testid="mobile-tab-home"]').click()
    await expect(page.getByText(/Ventas netas/i).first()).toBeVisible()
    await expect(page.getByRole('button', { name: 'Hoy', exact: true })).toBeVisible()
    await expect(page.locator('[data-testid="mobile-tab-reports"]')).toHaveCount(0)

    // 客户 Tab 保留，但只读
    await page.locator('[data-testid="mobile-tab-clients"]').click()
    await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()
    await expect(page.locator('[data-testid="btn-add-client"]')).toHaveCount(0)
    await expect(page.getByText(/Cobrar Pedido/i)).toHaveCount(0)

    await page.locator('[data-testid="mobile-tab-home"]').click()
    await page.locator('[data-testid="btn-mobile-profile"]').click()

    const html = page.locator('html')
    await expect(html).not.toHaveClass(/dark/)
    await page.locator('[data-testid="mobile-theme-toggle"]').click()
    await expect(html).toHaveClass(/dark/)
  })

  test('产品详情页滑入与手势返回', async ({ page }) => {
    await page.locator('[data-testid="mobile-tab-products"]').click()

    const searchInput = page.getByPlaceholder(/Buscar código|Buscar/i)
    await expect(searchInput).toBeVisible({ timeout: 10000 })
    await searchInput.fill('TK-12345')
    await page.waitForTimeout(1500)

    const testCard = page.locator('[data-testid="part-card"]').filter({ hasText: 'TK-12345' }).first()
    await expect(testCard).toBeVisible({ timeout: 10000 })
    await testCard.click()

    const backBtn = page.locator('header button').first()
    await expect(backBtn).toBeVisible({ timeout: 5000 })
    await backBtn.click()
    await expect(searchInput).toBeVisible()
  })
})
