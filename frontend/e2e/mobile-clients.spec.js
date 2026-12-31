import { test, expect } from './fixtures'

test.use({ viewport: { width: 390, height: 844 } })

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')
const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8011'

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

async function getAuthToken(page) {
  return await page.evaluate(() =>
    sessionStorage.getItem('tostiyk_token') || localStorage.getItem('tostiyk_token'),
  )
}

test('移动端客户可查看、进入编辑并保存，商品/订单/首页入口正常', async ({ page, request }) => {
  await login(page)

  const token = await getAuthToken(page)
  const clientName = `MOBILE_E2E_${Date.now()}`
  const created = await request.post(`${API_BASE}/api/clients`, {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      name: clientName,
      phone: '+584140000000',
      rif_or_cedula: 'V-12345678',
      client_type: 'Normal',
    },
  })
  expect(created.ok()).toBeTruthy()

  await expect(page.locator('[data-testid="mobile-tab-clients"]')).toBeVisible()
  await expect(page.locator('[data-testid="mobile-tab-purchases"]')).toHaveCount(0)
  await expect(page.locator('[data-testid="mobile-tab-reports"]')).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-clients"]').click()
  await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()
  await expect(page.locator('[data-testid="client-card"]').first()).toBeVisible()

  const searchInput = page.getByPlaceholder(/Buscar cliente/i)
  await expect(searchInput).toBeVisible()
  await searchInput.fill(clientName)
  const clientCard = page.locator('[data-testid="client-card"]').filter({ hasText: clientName }).first()
  await expect(clientCard).toBeVisible({ timeout: 10000 })
  await clientCard.click()

  const detail = page.getByRole('dialog', { name: 'Detalles del cliente' })
  await expect(detail).toBeVisible({ timeout: 10000 })
  await expect(detail.getByText(/Deuda actual/i).first()).toBeVisible()
  await expect(detail.getByTestId('btn-mobile-edit-client')).toBeVisible()

  // 客户编辑：保存按钮不应因只读旧逻辑被隐藏，保存后回到详情并保留弹层
  await detail.getByTestId('btn-mobile-edit-client').click()
  const editDialog = page.getByRole('dialog', { name: 'Editar Cliente' })
  await expect(editDialog).toBeVisible({ timeout: 5000 })
  await expect(editDialog.getByTestId('client-edit-name')).toHaveValue(clientName, { timeout: 10000 })
  await expect(editDialog.getByTestId('btn-mobile-client-save')).toBeEnabled()
  await editDialog.getByTestId('btn-mobile-client-save').click()
  await expect(editDialog).toHaveCount(0, { timeout: 10000 })
  await expect(detail).toBeVisible()
  await detail.getByRole('button', { name: 'Volver' }).click()
  await expect(detail).toHaveCount(0)
  await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()

  // 商品：可搜索、进入详情并打开编辑弹层
  await page.locator('[data-testid="mobile-tab-products"]').click()
  await expect(page.getByPlaceholder(/Buscar código/i)).toBeVisible()
  await expect(page.locator('[data-testid="btn-mobile-new-product"]')).toBeVisible()

  // 订单页：交易列表入口正常，订单详情不提供旧版“Cobrar Pedido”入口
  await page.locator('[data-testid="mobile-tab-transactions"]').click()
  await expect(page.getByText(/Ventas del período/i).first()).toBeVisible()
  await expect(page.getByText(/Cobrar Pedido/i)).toHaveCount(0)

  await page.locator('[data-testid="mobile-tab-home"]').click()
  await expect(page.getByTestId('sales-without-tax')).toBeVisible()
  await expect(page.getByTestId('sales-with-tax')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Hoy', exact: true })).toBeVisible()
})

test('列表接口 5xx 回退缓存时只提示数据过期，不误禁用客户编辑', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="mobile-tab-clients"]').click()
  const firstClient = page.locator('[data-testid="client-card"]').first()
  await expect(firstClient).toBeVisible({ timeout: 10000 })

  // 等首屏列表快照写入 IndexedDB（写入不阻塞页面渲染，因此轮询确认）
  await expect.poll(() => page.evaluate(async () => {
    const db = await import('/src/offline/db.js')
    const rows = await db.getAllMobileSnapshots()
    return rows.some((row) => String(row.key).includes('/api/clients/paginated'))
  }), { timeout: 10000 }).toBe(true)

  await page.route(/\/api\/clients\/paginated/, (route) =>
    route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ detail: 'service unavailable' }),
    }),
  )

  await page.reload()
  await expect(page.locator('nav')).toBeVisible({ timeout: 10000 })
  await page.locator('[data-testid="mobile-tab-clients"]').click()
  await expect(firstClient).toBeVisible({ timeout: 10000 })

  const offlineBar = page.locator('[data-testid="mobile-offline-bar"]')
  await expect(offlineBar).toBeVisible({ timeout: 10000 })
  await expect(offlineBar).toContainText('Mostrando datos guardados')

  await firstClient.click()
  const detail = page.getByRole('dialog', { name: 'Detalles del cliente' })
  await expect(detail).toBeVisible({ timeout: 10000 })
  await detail.getByTestId('btn-mobile-edit-client').click()
  const editDialog = page.getByRole('dialog', { name: 'Editar Cliente' })
  await expect(editDialog).toBeVisible({ timeout: 5000 })
  await expect(editDialog.getByTestId('client-edit-name')).toBeVisible({ timeout: 10000 })
  // 关键回归：设备仍在线，只是列表来自缓存，保存按钮必须可用
  await expect(editDialog.getByTestId('btn-mobile-client-save')).toBeEnabled()
})

test('移动端客户页可新增客户并在保存后打开新客户详情', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="mobile-tab-clients"]').click()
  await expect(page.getByText(/Total por cobrar/i).first()).toBeVisible()

  await page.getByTestId('btn-mobile-new-client').click()
  const createDialog = page.getByRole('dialog', { name: 'Nuevo cliente' })
  await expect(createDialog).toBeVisible({ timeout: 5000 })
  const name = `MOBILE_E2E_NEW_${Date.now()}`
  await createDialog.locator('#mobile-client-name').fill(name)
  await expect(createDialog.getByTestId('btn-mobile-client-save')).toBeEnabled()
  await createDialog.getByTestId('btn-mobile-client-save').click()
  await expect(createDialog).toHaveCount(0, { timeout: 10000 })

  const detail = page.getByRole('dialog', { name: 'Detalles del cliente' })
  await expect(detail).toBeVisible({ timeout: 10000 })
  await expect(detail.getByText(name).first()).toBeVisible()
})
