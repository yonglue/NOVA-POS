// frontend/e2e/app-smoke.spec.js
import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS

if (!PASSWORD) {
  throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')
}

// 提取公共的登录逻辑，避免每个 test 里重复写
async function login(page) {
  await page.goto('/')
  
  // 强制清空本地存储，防止残留 Token 直接跳过登录
  await page.evaluate(() => localStorage.clear())
  await page.reload()

  const passwordInput = page.locator('input[type="password"]')
  await expect(passwordInput).toBeVisible({ timeout: 10_000 })
  
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await passwordInput.fill(PASSWORD)
  await page.locator('form button[type="submit"]').click()

  await expect(page.locator('input[type="password"]')).toHaveCount(0, { timeout: 10_000 })
  await expect(page.locator('nav')).toBeVisible({ timeout: 5_000 })
}

test('admin 登录后进入主界面', async ({ page }) => {
  await login(page)
})

// 侧边栏激活态 class：跨版本兼容
// 老版本 bg-blue-600（实心蓝），新版本 bg-blue-50/80（浅蓝）+ text-blue-700（深蓝文字）
// 用宽松正则同时兼容，避免主题升级反复修测试
const ACTIVE_CLASS_RE = /(?:bg-blue-(?:600|50\/80)|bg-accent)/

test('侧边栏能切换 tab 且激活状态正确', async ({ page }) => {
  await login(page)

  // 初始应该在 Dashboard
  const dashboardBtn = page.locator('[data-testid="nav-dashboard"]')
  await expect(dashboardBtn).toHaveClass(ACTIVE_CLASS_RE)

  // 切到商品库存 (Parts)
  const partsBtn = page.locator('[data-testid="nav-parts"]')
  await partsBtn.click()

  await expect(partsBtn).toHaveClass(ACTIVE_CLASS_RE)
  await expect(dashboardBtn).not.toHaveClass(ACTIVE_CLASS_RE)

  // 切到客户与账本 (Clients)
  const clientsBtn = page.locator('[data-testid="nav-clients"]')
  await clientsBtn.click()
  await expect(clientsBtn).toHaveClass(ACTIVE_CLASS_RE)
  await expect(partsBtn).not.toHaveClass(ACTIVE_CLASS_RE)
})

test('主题能在 light / dark 间切换', async ({ page }) => {
  await login(page)

  // ThemeSwitcher 现在是 light / dark / system 三段控件，直接点对应段位
  await page.locator('[data-testid="theme-dark"]').click()
  await expect(page.locator('html')).toHaveClass(/dark/)

  await page.locator('[data-testid="theme-light"]').click()
  await expect(page.locator('html')).not.toHaveClass(/dark/)
})



test('Nómina 加载周期与薪资档案页签且无运行时异常', async ({ page }) => {
  const runtimeErrors = []
  page.on('pageerror', (error) => runtimeErrors.push(error.message))
  await login(page)

  await page.locator('[data-testid="nav-payroll"]').click()
  await expect(page.locator('[data-testid="payroll-tab-periods"]')).toBeVisible()
  await expect(page.locator('[data-testid="payroll-create-btn"]')).toBeVisible()

  await page.locator('[data-testid="payroll-create-btn"]').click()
  await expect(page.getByText('Empleados a incluir', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: /Cancelar|Cancel/i }).last().click()

  await page.locator('[data-testid="payroll-tab-profiles"]').click()
  await expect(page.getByText('Perfiles salariales', { exact: true }).first()).toBeVisible()

  await page.waitForTimeout(600)
  expect(runtimeErrors).toEqual([])
})

test('Nómina 建期弹窗可勾选员工', async ({ page }) => {
  const runtimeErrors = []
  page.on('pageerror', (error) => runtimeErrors.push(error.message))
  await login(page)

  // 建两个员工并配置薪资，验证建期弹窗按日期列出并默认全选。
  const seeded = await page.evaluate(async () => {
    const token = localStorage.getItem('tostiyk_token')
    const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }
    const api = async (path, method = 'GET', body) => {
      const res = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined })
      if (!res.ok) throw new Error(`${method} ${path} -> ${res.status}`)
      return res.json()
    }
    const existing = await api('/api/staff')
    const ensure = async (username) => {
      let match = existing.find((item) => item.username === username)
      if (!match) {
        await api('/api/staff', 'POST', {
          username,
          role: 'staff',
          permissions: [],
          password: 'E2ePayroll#1',
        })
        const fresh = await api('/api/staff')
        match = fresh.find((item) => item.username === username)
      }
      if (!match?.id) throw new Error(`No se pudo crear ${username}`)
      return match.id
    }
    const ids = [await ensure('e2e_pay_select_1'), await ensure('e2e_pay_select_2')]
    for (const [index, staffId] of ids.entries()) {
      await api(`/api/payroll/profiles/${staffId}`, 'PUT', {
        salary_type: 'MONTHLY',
        base_salary: 100 + index * 50,
        currency: 'USD',
        pay_frequency: 'MONTHLY',
        payment_method: 'TRANSFERENCIA',
        is_active: true,
        effective_from: '2026-01-01',
        effective_to: null,
      })
    }
    return ids
  })

  await page.locator('[data-testid="nav-payroll"]').click()
  await page.locator('[data-testid="payroll-create-btn"]').click()
  for (const id of seeded) {
    await expect(page.locator(`[data-testid="payroll-select-${id}"]`)).toBeVisible()
  }
  await expect(page.getByText('2 / 2 seleccionados', { exact: true })).toBeVisible()
  await page.locator(`[data-testid="payroll-select-${seeded[0]}"] input[type="checkbox"]`).uncheck()
  await expect(page.getByText('1 / 2 seleccionados', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: /Cancelar|Cancel/i }).last().click()

  await page.locator('[data-testid="payroll-tab-profiles"]').click()
  await page.locator('[data-testid="payroll-manage-employees"]').click()
  await expect(page.locator('[data-testid="user-create-btn"]')).toBeVisible()

  await page.waitForTimeout(400)
  expect(runtimeErrors).toEqual([])
})
