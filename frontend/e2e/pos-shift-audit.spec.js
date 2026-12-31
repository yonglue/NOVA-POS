import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
const FIXTURE_CODE = 'TK-12345'
// global-setup 里 import_parts 的目录价就是 77.00；按目录价卖，避免触发改价审批。
const FIXTURE_PRICE = 77

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

async function token(page) {
  return page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
}

test('班次审计：关闭的班次能打开三方对照，且不出现改动按钮', async ({ page }) => {
  await login(page)
  const adminAuth = { Authorization: `Bearer ${await token(page)}` }

  // 用一次性收银员自己开班结班，避免和历史用例留下的开班状态互相干扰。
  const cashier = `audit_e2e_${Date.now()}`
  const cashierPass = 'AuditE2E2026'
  const created = await page.request.post('/api/staff', {
    headers: adminAuth,
    data: {
      username: cashier,
      password: cashierPass,
      full_name: 'Audit E2E',
      role: 'cashier',
      permissions: ['pos:access', 'pos:checkout', 'shift:manage', 'parts:view', 'clients:view'],
    },
  })
  expect(created.ok()).toBeTruthy()

  const cashierLogin = await page.request.post('/api/auth/login', {
    data: { username: cashier, password: cashierPass },
  })
  expect(cashierLogin.ok()).toBeTruthy()
  const cashierAuth = { Authorization: `Bearer ${(await cashierLogin.json()).access_token}` }

  // 4.12 起收银写操作必须已有 OPEN 班次；GET cash-close 不再代开班。
  const opened = await page.request.post('/api/pos/shifts/open', {
    headers: cashierAuth,
    data: { opening_float_usd: 0, opening_float_bs: 0, notes: 'E2E auditoría' },
  })
  expect(opened.ok()).toBeTruthy()
  const sale = await page.request.post('/api/pos/orders', {
    headers: cashierAuth,
    data: {
      client_name: 'Consumidor final',
      payment_method: 'Cash_USD',
      payment_splits: { cashUsd: FIXTURE_PRICE, cardPos: 0, pagoMovil: 0, cashBs: 0 },
      request_id: `e2e-audit-${Date.now()}`,
      items: [{ code: FIXTURE_CODE, name: 'E2E Product', brand: 'E2E', quantity: 1, price: FIXTURE_PRICE }],
    },
  })
  expect(sale.ok()).toBeTruthy()
  const closed = await page.request.post('/api/pos/cash-close/close', {
    headers: cashierAuth,
    data: { actual_cash_usd: FIXTURE_PRICE, actual_cash_bs: 0, notes: 'E2E auditoría' },
  })
  expect(closed.ok()).toBeTruthy()
  const shiftId = (await closed.json()).shift?.id

  await page.locator('[data-testid="nav-cash_register"]').click()
  await page.getByRole('tab', { name: /Gaveta/ }).click().catch(async () => {
    await page.getByText('Gaveta', { exact: true }).click()
  })

  await page.getByRole('tab', { name: /Cajas del turno/ }).click()
  await expect(page.locator('[data-testid="cash-ledger-shifts"]')).toBeVisible()

  const auditBtn = page.locator('[data-testid="shift-audit-btn"]').first()
  await expect(auditBtn).toBeVisible({ timeout: 15000 })
  await auditBtn.click()

  const dialog = page.locator('.erp-modal-content').first()
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('Hallazgos')
  await expect(dialog).toContainText('Canales')
  await expect(dialog).toContainText('Atribución de documentos')
  // 只读：审计弹层里不出现关账/保存一类动作
  await expect(dialog.getByRole('button', { name: /Cerrar caja|Guardar|Confirmar/ })).toHaveCount(0)

  if (shiftId) await expect(dialog).toContainText(`#${shiftId}`)
})
