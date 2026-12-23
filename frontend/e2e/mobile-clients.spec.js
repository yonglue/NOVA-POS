import { test, expect } from './fixtures'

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

test('移动端客户模块保留但只读', async ({ page }) => {
  await login(page)

  await expect(page.locator('[data-testid="mobile-tab-clients"]')).toBeVisible()
  await expect(page.locator('[data-testid="mobile-tab-purchases"]')).toHaveCount(0)
  await expect(page.locator('[data-testid="mobile-tab-reports"]')).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-clients"]').click()
  await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()
  await expect(page.locator('[data-testid="btn-add-client"]')).toHaveCount(0)
  await expect(page.locator('[data-license-write]')).toHaveCount(0)

  const firstClient = page.locator('[data-testid="client-card"]').first()
  await expect(firstClient).toBeVisible()
  await firstClient.click()
  await expect(page.getByText(/Detalles del cliente/i).first()).toBeVisible()
  await expect(page.getByText(/Deuda actual/i).first()).toBeVisible()
  await expect(page.locator('[data-testid="btn-edit-client"]')).toHaveCount(0)
  await expect(page.locator('[data-license-write]')).toHaveCount(0)

  await page
    .getByRole('dialog', { name: 'Detalles del cliente' })
    .getByRole('button', { name: 'Volver' })
    .click()
  await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()
  await page.locator('[data-testid="mobile-tab-products"]').click()
  await expect(page.getByPlaceholder(/Buscar código/i)).toBeVisible()
  await expect(page.getByText(/Nuevo Producto/i)).toHaveCount(0)
  await expect(page.locator('[data-license-write]')).toHaveCount(0)
  await expect(page.locator('[data-testid="btn-edit-price"]')).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-transactions"]').click()
  await expect(page.getByText(/Ventas del período/i).first()).toBeVisible()
  await expect(page.locator('[data-license-write]')).toHaveCount(0)
  await expect(page.getByText(/Cobrar Pedido/i)).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-home"]').click()
  await expect(page.getByTestId('sales-without-tax')).toBeVisible()
  await expect(page.getByTestId('sales-with-tax')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Hoy', exact: true })).toBeVisible()
})
