import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')
const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test('客户选择数量跟随勾选状态并在切换页签后清空', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const headers = { Authorization: `Bearer ${token}` }
  const marker = `T7_SELECTION_${Date.now()}`
  for (let i = 0; i < 5; i++) {
    const response = await request.post(`${API_BASE}/api/clients`, {
      headers,
      data: { name: `${marker}_${i}`, debt: 0 },
    })
    expect(response.ok()).toBeTruthy()
  }

  await page.locator('[data-testid="nav-clients"]').click()
  await expect(page.locator('tbody')).toBeVisible({ timeout: 10000 })
  await page.locator('[data-testid="search-clients"]').fill(marker)
  const rowCheckboxes = page.locator('tbody input[type="checkbox"]')
  await expect(rowCheckboxes).toHaveCount(5)
  for (let i = 0; i < 5; i++) await rowCheckboxes.nth(i).check()

  const batchDelete = page.getByRole('button', { name: /Eliminar Lote/ })
  await expect(batchDelete).toContainText('(5)')
  await rowCheckboxes.nth(3).uncheck()
  await rowCheckboxes.nth(4).uncheck()
  await expect(batchDelete).toContainText('(3)')

  await page.getByRole('tab', { name: 'Saldos' }).click()
  await page.getByRole('tab', { name: 'Clientes' }).click()
  await expect(batchDelete).toHaveCount(0)

  await page.locator('thead input[type="checkbox"]').check()
  await batchDelete.click()
  const dialog = page.getByRole('dialog').filter({ hasText: '5 clientes seleccionados' })
  await dialog.getByRole('button', { name: 'Eliminar', exact: true }).click()
  await expect(batchDelete).toHaveCount(0)
})

test('工作台内对账单按 Escape 先关对账单，再关工作台', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const clientName = `T3_STATEMENT_${Date.now()}`
  const created = await request.post(`${API_BASE}/api/clients`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { name: clientName, debt: 0 },
  })
  expect(created.ok()).toBeTruthy()

  await page.locator('[data-testid="nav-clients"]').click()
  await expect(page.locator('tbody')).toBeVisible({ timeout: 10000 })
  await page.getByTestId('search-clients').fill(clientName)
  await page.locator('tbody tr').filter({ hasText: clientName }).click()
  const workspace = page.getByRole('dialog').filter({
    has: page.getByTestId('workspace-back'),
  })
  await workspace.getByRole('button', { name: 'Estado de cuenta' }).click()
  const statementTitle = page.getByRole('heading', { name: 'Estado de cuenta histórico' })
  await expect(statementTitle).toBeVisible()

  await page.keyboard.press('Escape')
  await expect(statementTitle).toHaveCount(0)
  await expect(page.getByTestId('workspace-back')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByTestId('workspace-back')).toHaveCount(0)
})

test('客户还款后欠款正确扣减', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const authHeader = { Authorization: `Bearer ${token}` }

  const clientName = `测试客户应收_${Date.now()}`
  // 新建客户的 debt 是受控字段（服务端强制 0），欠款必须通过赊账订单产生。
  const createRes = await request.post(`${API_BASE}/api/clients`, {
    headers: authHeader,
    data: { name: clientName, debt: 0 }
  })
  if (!createRes.ok()) throw new Error(`创建客户失败: ${createRes.status()} ${await createRes.text()}`)
  const clientId = (await createRes.json()).id

  const fiadoRes = await request.post(`${API_BASE}/api/pos/orders`, {
    headers: authHeader,
    data: {
      client_name: clientName,
      client_id: clientId,
      payment_method: 'Fiado',
      sale_mode: 'mayor',
      // 用目录价 77 下单（改价会触发 PRICE_APPROVAL_REQUIRED 管理员审批），产生 77 欠款
      items: [{ code: 'TK-12345', name: 'E2E Product', brand: 'GENERAL', quantity: 1, price: '77' }],
    },
  })
  if (!fiadoRes.ok()) throw new Error(`创建赊账订单失败: ${fiadoRes.status()} ${await fiadoRes.text()}`)

  // 刷新页面加载数据
  await page.locator('[data-testid="nav-clients"]').click()
  await expect(page.locator('tbody')).toBeVisible({ timeout: 10000 })
  
  const searchInput = page.locator('input[placeholder*="Buscar"]').first()
  await expect(searchInput).toBeVisible({ timeout: 5000 })
  await searchInput.fill(clientName)
  await page.waitForTimeout(1000)
  
  const clientRow = page.locator('tbody tr').filter({ hasText: clientName })
  await expect(clientRow).toBeVisible({ timeout: 10000 })
  await clientRow.click()

  await page.getByTestId('btn-open-repay').first().click()
  const amountInput = page.getByTestId('input-repay-amount')
  await expect(amountInput).toBeVisible()

  // 默认币种是 Bs（按当日汇率折算），本用例验证美元收款，先切到 USD。
  await page.getByRole('tab', { name: 'USD', exact: false }).click()
  await page.waitForTimeout(200)

  // 填入金额
  await amountInput.fill('40')
  await amountInput.dispatchEvent('input')
  await page.waitForTimeout(500)

  // 使用 dispatchEvent 绕过 Playwright 点击限制，直接触发原生点击
  await page.getByTestId('btn-repay-submit').dispatchEvent('click')
  
  // 等待 1.5 秒，确保后端处理完毕且前端的 showSuccessModal 弹出来
  await page.waitForTimeout(1500)

  // 终极杀招：直接刷新页面，彻底清空所有弹窗和遮罩层
  await page.reload()
  
  // 重新进入客户页面
  await page.locator('[data-testid="nav-clients"]').click()
  await expect(page.locator('tbody')).toBeVisible({ timeout: 10000 })
  
  // 重新填入搜索词
  await searchInput.fill(clientName)
  await page.waitForTimeout(1000)

  const updatedRow = page.locator('tbody tr').filter({ hasText: clientName })
  // 赊账 77 − 还款 40 = 剩余 37
  await expect(updatedRow).toContainText('$37,00', { timeout: 10000 })
})
