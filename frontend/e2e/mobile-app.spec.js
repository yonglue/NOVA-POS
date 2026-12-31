import { test, expect } from './fixtures'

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

async function systemBackToHome(page) {
  await page.evaluate(() => window.history.back())
  await expect(page.locator('[data-testid="mobile-tab-home"]')).toHaveAttribute('aria-current', 'page')
  await expect.poll(() =>
    page.evaluate(() => Boolean(window.history.state?.__novaMobileLayer)),
  ).toBe(false)
}

test.describe('移动端主流程 (iPhone 14 Pro 模拟)', () => {
  test.use({ viewport: { width: 393, height: 852 }, isMobile: true, hasTouch: true })

  test.beforeEach(async ({ page }) => {
    await login(page)
    await expect(page.locator('nav')).toBeVisible({ timeout: 10000 })
  })

  test('底部业务 Tab 切换、系统返回与深色模式', async ({ page }) => {
    // 非首页 Tab 的系统返回/浏览器返回应先回首页，而不是退出应用
    await page.locator('[data-testid="mobile-tab-products"]').click()
    await expect(page.getByPlaceholder(/Buscar código/i)).toBeVisible()
    await expect(page.locator('[data-testid="mobile-tab-products"]')).toHaveAttribute('aria-current', 'page')
    await systemBackToHome(page)

    await page.locator('[data-testid="mobile-tab-transactions"]').click()
    await expect(page.getByText(/Todos/).first()).toBeVisible()
    await systemBackToHome(page)

    // 报表不是独立 Tab，直接并入首页（新版汇总横幅：Sin IVA / Con IVA / Tasa）
    await expect(page.getByTestId('sales-without-tax')).toBeVisible()
    await expect(page.getByTestId('sales-with-tax')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Hoy', exact: true })).toBeVisible()
    await expect(page.locator('[data-testid="mobile-tab-reports"]')).toHaveCount(0)

    // 客户 Tab 保留并进入可查看/可编辑模式
    await page.locator('[data-testid="mobile-tab-clients"]').click()
    await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()
    await expect(page.locator('[data-testid="btn-add-client"]')).toHaveCount(0)
    await systemBackToHome(page)

    // Mi Perfil 的系统返回也回首页
    await page.locator('[data-testid="btn-mobile-profile"]').click()
    await expect(page.locator('[data-testid="mobile-theme-toggle"]')).toBeVisible()
    await systemBackToHome(page)

    await page.locator('[data-testid="btn-mobile-profile"]').click()
    const html = page.locator('html')
    await expect(html).not.toHaveClass(/dark/)
    await page.locator('[data-testid="mobile-theme-toggle"]').click()
    await expect(html).toHaveClass(/dark/)
  })

  test('产品详情页可查看与编辑，返回按钮和系统返回都能原路关闭', async ({ page }) => {
    await page.locator('[data-testid="mobile-tab-products"]').click()

    const searchInput = page.getByPlaceholder(/Buscar código|Buscar/i)
    await expect(searchInput).toBeVisible({ timeout: 10000 })
    await searchInput.fill('TK-12345')
    await page.waitForTimeout(1500)

    const testCard = page.locator('[data-testid="part-card"]').filter({ hasText: 'TK-12345' }).first()
    await expect(testCard).toBeVisible({ timeout: 10000 })
    await testCard.click()

    // 详情为 MobileDetailSheet 全屏弹层：标题栏返回按钮 aria-label 为 Volver
    const detail = page.getByRole('dialog', { name: 'Detalles del producto' })
    await expect(detail).toBeVisible({ timeout: 5000 })
    await detail.getByRole('button', { name: 'Volver' }).click()
    await expect(detail).toHaveCount(0)
    await expect(searchInput).toBeVisible()

    // 再次打开，校验可进入商品编辑并取消，最后用系统返回关闭详情
    await testCard.click()
    const detailAgain = page.getByRole('dialog', { name: 'Detalles del producto' })
    await expect(detailAgain).toBeVisible({ timeout: 5000 })
    await detailAgain.getByTestId('btn-mobile-edit-product').click()
    const editDialog = page.getByRole('dialog', { name: 'Editar Producto' })
    await expect(editDialog).toBeVisible({ timeout: 5000 })
    await expect(editDialog.getByTestId('edit-product-save')).toBeVisible()
    await editDialog.getByRole('button', { name: 'Cancelar', exact: true }).click()
    await expect(editDialog).toHaveCount(0)
    await expect(detailAgain).toBeVisible()

    await page.evaluate(() => window.history.back())
    await expect(detailAgain).toHaveCount(0)
    await expect(searchInput).toBeVisible()
    await expect(page.locator('[data-testid="mobile-tab-products"]')).toHaveAttribute('aria-current', 'page')
  })
})
