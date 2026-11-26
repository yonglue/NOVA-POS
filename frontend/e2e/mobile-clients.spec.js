import { test, expect } from '@playwright/test'

test.use({ viewport: { width: 390, height: 844 } })

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.evaluate(() => localStorage.setItem('tostiyk_lang', 'es'))
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible({ timeout: 10000 })
}

test('移动端只读查看器不暴露客户、采购与写操作', async ({ page }) => {
  await login(page)

  await expect(page.locator('[data-testid="mobile-tab-clients"]')).toHaveCount(0)
  await expect(page.locator('[data-testid="mobile-tab-purchases"]')).toHaveCount(0)
  await expect(page.locator('[data-testid="mobile-tab-reports"]')).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-products"]').click()
  await expect(page.getByPlaceholder(/Buscar código/i)).toBeVisible()
  await expect(page.getByText(/Nuevo Producto/i)).toHaveCount(0)
  await expect(page.locator('[data-license-write]')).toHaveCount(0)
  await expect(page.locator('[data-testid="btn-edit-price"]')).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-transactions"]').click()
  await expect(page.getByText(/Ventas de Hoy/i).first()).toBeVisible()
  await expect(page.locator('[data-license-write]')).toHaveCount(0)
  await expect(page.getByText(/Cobrar Pedido/i)).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-home"]').click()
  await expect(page.getByText(/Ventas netas/i).first()).toBeVisible()
  await expect(page.getByRole('button', { name: 'Hoy', exact: true })).toBeVisible()
})
