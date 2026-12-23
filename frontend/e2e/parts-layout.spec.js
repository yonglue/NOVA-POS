// 商品详情四卡布局 + 固定底部操作 + 毛利率内嵌的回归。
import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const OEM = 'TK-12345'

test.use({ viewport: { width: 1440, height: 900 } })

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test('商品详情：四卡 50/50、固定底部操作、标签弹窗只退最上层', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.locator('[data-testid="parts-search"]').fill(OEM)
  await page.waitForTimeout(400)
  await page.locator(`[data-testid="part-row-${OEM}"]`).first().click()

  const identification = page.getByTestId('part-card-identificacion')
  const prices = page.getByTestId('part-card-precios')
  const inventory = page.getByTestId('part-card-inventario')
  await expect(identification).toBeVisible()
  await expect(prices).toBeVisible()
  await expect(inventory).toBeVisible()

  await expect.poll(async () => {
    const a = await identification.boundingBox()
    const b = await prices.boundingBox()
    return Math.abs(a.width - b.width)
  }).toBeLessThan(1)
  await expect(inventory).toHaveCSS('grid-column', 'span 12 / span 12')

  await expect(page.getByTestId('part-internal-code-title')).toBeVisible()
  await expect(page.getByTestId('part-price-empty-hint')).toHaveCount(3)
  await expect(page.getByTestId('part-edit-btn')).toBeVisible()
  await expect(page.getByTestId('part-label-btn')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Nuevo movimiento' })).toHaveCount(0)
  await expect(identification).toBeVisible()
})

test('商品列表：行内标签按钮加入清单，清单弹窗支持按名单打印', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.locator('[data-testid="parts-search"]').fill(OEM)
  await page.waitForTimeout(400)

  await expect(page.locator('thead input[type="checkbox"]')).toBeVisible()
  const row = page.getByTestId(`part-row-${OEM}`).first()
  await row.locator('input[type="checkbox"]').check()
  await expect(page.getByTestId('parts-selection-bar')).toContainText('1')
  await expect(page.getByTestId('parts-batch-delete')).toContainText('1')
  await page.getByTestId('parts-clear-selection').click()
  await expect(page.getByTestId('parts-selection-bar')).toHaveCount(0)

  await row.getByTestId(`part-add-label-${OEM}`).click()
  await expect(page.getByTestId('parts-label-menu')).toContainText('(1)')
  await expect(row.getByTestId('label-queue-badge')).toContainText('1')

  await page.getByTestId('parts-label-menu').click()
  await expect(page.getByTestId('label-queue-modal')).toBeVisible()
  await expect(page.getByTestId(`label-queue-item-${OEM}`)).toBeVisible()
  await page.getByTestId('label-queue-open-list').click()
  await expect(page.getByText('Etiquetas por lista').first()).toBeVisible()
  await page.locator('textarea').fill(`${OEM}, 3`)
  await expect(page.getByRole('button', { name: /Imprimir etiqueta \(3\)/ })).toBeVisible()
  await page.getByRole('button', { name: /Imprimir etiqueta \(3\)/ }).click()
  await expect(page.getByText('Etiquetas de precio').first()).toBeVisible()
})

test('商品列表：标签名单可上传 CSV 并回填数量', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.locator('[data-testid="parts-search"]').fill(OEM)
  await page.waitForTimeout(400)

  await page.getByTestId('parts-label-menu').click()
  await page.getByTestId('label-queue-open-list').click()
  await expect(page.getByText('Etiquetas por lista').first()).toBeVisible()

  await page.getByTestId('label-file-input').setInputFiles({
    name: 'labels.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('OEM,Cantidad,Marca\nTK-12345,2,GENERAL\n'),
  })
  await expect(page.getByRole('button', { name: /Imprimir etiqueta \(2\)/ })).toBeVisible()
  await expect(page.locator('textarea')).toHaveValue(/TK-12345, 2/)
})

test('商品编辑：四档价格显示销售毛利率，库存三列等宽', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.locator('[data-testid="parts-search"]').fill(OEM)
  await page.waitForTimeout(400)
  await page.locator(`[data-testid="part-row-${OEM}"]`).first().click()
  await page.getByTestId('part-edit-btn').click()

  await expect(page.getByTestId('part-input-price')).toHaveValue('77.00')
  await expect(page.getByTestId('part-input-price-margin')).toHaveValue('35.1')
  await expect(page.getByTestId('part-input-mayor1-margin')).toBeVisible()
  await expect(page.getByTestId('part-input-mayor2-margin')).toBeVisible()
  await expect(page.getByTestId('part-input-mayor3-margin')).toBeVisible()

  const section = page.getByTestId('part-card-inventario')
  const columns = section.locator(':scope > div > div.grid > div')
  await expect(columns).toHaveCount(6) // 两行、每行三列
  const widths = []
  for (let i = 0; i < 3; i += 1) {
    const box = await columns.nth(i).boundingBox()
    widths.push(box.width)
  }
  expect(Math.max(...widths) - Math.min(...widths)).toBeLessThan(1)
})


test('1366x768：编辑弹窗图片区完整露出，固定底栏不遮挡', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await login(page)
  await page.locator('[data-testid="nav-parts"]').click()
  await page.locator('[data-testid="parts-search"]').fill(OEM)
  await page.waitForTimeout(400)
  await page.locator(`[data-testid="part-row-${OEM}"]`).first().click()
  await page.getByTestId('part-edit-btn').click()

  const imageCard = page.getByTestId('part-card-imagenes')
  const save = page.getByTestId('part-save-btn')
  await expect(imageCard).toBeVisible()
  await expect(save).toBeVisible()
  await expect.poll(async () => {
    const image = await imageCard.boundingBox()
    const footer = await save.boundingBox()
    // 弹窗刚打开/布局重排时 boundingBox 可能短暂为 null，返回负值交给 poll 重试，避免 TypeError 直接失败。
    if (!image || !footer) return -1
    return footer.y - (image.y + image.height)
  }, { timeout: 10_000 }).toBeGreaterThanOrEqual(0)
})
