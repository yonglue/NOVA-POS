import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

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

test.describe('全站列表搜索真实联动测试', () => {
  test.beforeAll(async ({ request }) => {
    const loginRes = await request.post(`${API_BASE}/api/auth/login`, { data: { username: USERNAME, password: PASSWORD } })
    const token = (await loginRes.json()).access_token
    const headers = { Authorization: `Bearer ${token}` }

    const clients = await (await request.get(`${API_BASE}/api/clients`, { headers })).json()
    if (!clients.find(c => c.name === 'ZZ_Cliente_Filtro')) {
      const cRes = await request.post(`${API_BASE}/api/clients`, { headers, data: { name: 'ZZ_Cliente_Filtro', phone: '04141234567', rif_or_cedula: 'V-12345678' } })
      if (!cRes.ok()) throw new Error(`❌ 客户注入失败: ${await cRes.text()}`)
    }

    const sups = await (await request.get(`${API_BASE}/api/suppliers`, { headers })).json()
    if (!sups.find(s => s.name === 'ZZ_Proveedor_Filtro')) {
      const sRes = await request.post(`${API_BASE}/api/suppliers`, { headers, data: { name: 'ZZ_Proveedor_Filtro', contact_person: 'Filtro', phone: '04149876543' } })
      if (!sRes.ok()) throw new Error(`❌ 供应商注入失败: ${await sRes.text()}`)
    }

    // 注入开销数据用于搜索测试
    const eRes = await request.post(`${API_BASE}/api/expenses`, { 
      headers, 
      data: { 
        description: 'ZZ_Gasto_Filtro', 
        amount: 10, 
        expense_date: new Date().toISOString().slice(0, 10), 
        category: 'Test' 
      } 
    })
    if (!eRes.ok()) throw new Error(`❌ 开销注入失败: ${await eRes.text()}`)

    const exps = await (await request.get(`${API_BASE}/api/expenses`, { headers })).json()
    if (!exps.find(e => e.description === 'ZZ_Gasto_Filtro')) {
      const eRes = await request.post(`${API_BASE}/api/expenses`, { headers, data: { category: 'Test', description: 'ZZ_Gasto_Filtro', amount: 100, currency: 'USD' } })
      if (!eRes.ok()) throw new Error(`❌ 开销注入失败: ${await eRes.text()}`)
    }
  })

  test.beforeEach(async ({ page }) => {
    await login(page)
    await page.reload()
    await expect(page.locator('nav')).toBeVisible()
  })

  test('客户页：搜索能精准过滤', async ({ page }) => {
    await page.locator('[data-testid="nav-clients"]').click()
    await page.waitForTimeout(1000) 
    
    // 使用正确的西班牙语占位符
    const searchInput = page.getByPlaceholder(/Buscar cliente/i)
    await searchInput.fill('ZZ_Cliente')
    await page.waitForTimeout(500)

    const firstRow = page.locator('table tbody tr').first()
    await expect(firstRow).toContainText('ZZ_Cliente_Filtro')
  })

  test('采购页-供应商 Tab：搜索能精准过滤', async ({ page }) => {
    await page.locator('[data-testid="nav-procurement"]').click()
    await page.waitForTimeout(1000)
    
    await page.locator('[data-testid="tab-suppliers"]').click()
    await page.waitForTimeout(500)

    // 直接使用我们在 Vue 里专门打上的 data-testid，避免双输入框歧义
    const searchInput = page.locator('[data-testid="search-procurement"]')
    await searchInput.fill('ZZ_Proveedor')
    await page.waitForTimeout(500)

    const firstRow = page.locator('table tbody tr').first()
    await expect(firstRow).toContainText('ZZ_Proveedor_Filtro')
  })

  test('开销页：搜索能精准过滤', async ({ page }) => {
    await page.locator('button', { hasText: 'Gastos' }).first().click()
    await page.waitForTimeout(1000)
    
    // 使用正确的西班牙语占位符
    const searchInput = page.getByPlaceholder(/Buscar gasto/i)
    await searchInput.fill('ZZ_Gasto')
    await page.waitForTimeout(500)

    const firstRow = page.locator('table tbody tr').first()
    await expect(firstRow).toContainText('ZZ_Gasto_Filtro')
  })
})
