import { test, expect } from '@playwright/test'

test.use({ viewport: { width: 390, height: 844 } })

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000'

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

test('编辑客户核心测试', async ({ page, request }) => {
  const testClientName = `TestEdit_${Date.now()}`
  
  // 1. 登录
  await login(page)
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))

  // 2. 用 API 先造一个客户，避免 UI 输入带来的干扰
  const createRes = await request.post(`${API_BASE}/api/clients`, {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      name: testClientName, phone: '04141234567', rif_or_cedula: 'J-12345678-9',
      client_type: 'Taller', credit_limit: 1000, payment_terms: 30,
      client_code: 'TEST-001', store_name: 'Test Store' // 🌟 补齐所有非空字段
    }
  })
  if (!createRes.ok()) {
    throw new Error(`创建客户失败: ${await createRes.text()}`)
  }

  // 3. 进客户页面
  await page.locator('nav button').filter({ hasText: 'Clientes' }).click()
  await expect(page.locator('text=Total por cobrar').first()).toBeVisible()

  // 4. 搜到并点开详情
  await page.locator('button').filter({ hasText: 'Todos' }).click()
  await page.waitForTimeout(1000)
  await page.locator('input[placeholder*="Buscar"]').fill(testClientName)
  await page.waitForTimeout(1500)
  
  const card = page.locator('div[data-testid="client-card"]').filter({ hasText: testClientName }).first()
  await expect(card).toBeVisible({ timeout: 5000 })
  await card.click()

  // 等待详情页抽屉动画滑出并渲染完成
  await expect(page.locator('text=Deuda actual')).toBeVisible({ timeout: 5000 })

  // 5. 进详情页，验证电话是 04141234567
  await expect(page.getByTestId('client-phone-display')).toHaveText('04141234567')

  // 6. 点击编辑按钮
  await page.getByTestId('btn-edit-client').click()
  await expect(page.locator('h2').filter({ hasText: 'Editar Cliente' })).toBeVisible()

  // 7. 修改电话号码并保存
  await page.getByTestId('input-client-phone').fill('04149998888')
  await page.getByTestId('btn-save-client').click()

  // 8. 等待 UI 回显
  await page.waitForTimeout(2000)

  // 9. 验证 UI 确实显示了新电话
  await expect(page.getByTestId('client-phone-display')).toHaveText('04149998888')
})
