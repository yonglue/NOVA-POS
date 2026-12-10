import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test.describe('库存历史合并视图', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
    await page.locator('[data-testid="nav-parts"]').click()
    await page.locator('[data-testid="product-inventory-tab-history"]').click()
    await expect(page.locator('table')).toBeVisible()
  })

  test('筛选、导出与分页入口渲染正确', async ({ page }) => {
    await expect(page.getByRole('button', { name: 'Exportar Excel' })).toBeVisible()
    // 历史页不再放“Nuevo movimiento”跳转，避免和 Cargar y descargar 重复。
    await expect(page.getByRole('button', { name: 'Nuevo movimiento' })).toHaveCount(0)
    // 只有超过一页时才渲染翻页控件；一页数据时不应该强行要求存在。
    if (await page.locator('[data-testid="tx-page-next"]').count()) {
      await expect(page.locator('[data-testid="tx-page-next"]')).toBeVisible()
    }
  })

  test('切到"Salidas"后表格不再出现入库类型', async ({ page }) => {
    await page.locator('button:has-text("Salidas")').first().click()
    await page.waitForTimeout(800)

    const tableText = await page.locator('table').innerText()
    if (!tableText.includes('No se encontraron registros')) {
      expect(tableText).not.toMatch(/Entrada manual|Compra|Ingreso rápido|Devolución/i)
    }
  })

  test('翻页功能：点下一页数据变化（仅当有 2+ 页）', async ({ page }) => {
    const nextBtn = page.locator('[data-testid="tx-page-next"]')

    if (!(await nextBtn.isVisible()) || await nextBtn.isDisabled()) {
      return
    }

    const indicator = page.locator('[data-testid="tx-page-indicator"]')
    await expect(indicator).toBeVisible()
    const beforeText = await indicator.innerText()

    await nextBtn.click()
    await page.waitForTimeout(1000)

    const afterText = await indicator.innerText()
    expect(afterText).not.toBe(beforeText)

    await page.locator('[data-testid="tx-page-prev"]').click()
    await page.waitForTimeout(1000)

    const backText = await indicator.innerText()
    expect(backText).toBe(beforeText)
  })

  test('Configuración 只留两个主数据页；Ajustes de precios 是一级 tab', async ({ page }) => {
    await page.locator('[data-testid="product-inventory-tab-configuracion"]').click()

    await expect(page.locator('[data-testid="inventory-config-tab-categories"]')).toBeVisible()
    await expect(page.locator('[data-testid="inventory-config-tab-units"]')).toBeVisible()
    await expect(page.locator('[data-testid="inventory-config-tab-price-adjust"]')).toHaveCount(0)

    await page.locator('[data-testid="product-inventory-tab-price-adjust"]').click()
    await expect(page.getByText('Modificar Selección')).toBeVisible()
  })

  test('Cargar y descargar 只有 Por lote / Individual，盘点页只做盘点', async ({ page }) => {
    await page.locator('[data-testid="product-inventory-tab-ledger"]').click()

    await expect(page.locator('[data-testid="inventory-ledger-tab-batch"]')).toBeVisible()
    await expect(page.locator('[data-testid="inventory-ledger-tab-individual"]')).toBeVisible()
    await expect(page.locator('[data-testid="inventory-ledger-tab-batch"]')).toHaveAttribute('aria-selected', 'true')

    await page.locator('[data-testid="inventory-ledger-tab-individual"]').click()
    await expect(page.locator('[data-testid="inventory-individual-product"]')).toBeVisible()
    await expect(page.locator('[data-testid="inventory-individual-direction-out"]')).toBeVisible()

    await page.locator('[data-testid="product-inventory-tab-audit"]').click()
    await expect(page.locator('[data-testid="inventory-audit-count-only"]')).toBeVisible()
  })
})
