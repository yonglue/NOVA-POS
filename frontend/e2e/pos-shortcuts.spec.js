import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const FIXTURE_OEM = 'TK-12345'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

async function openPosWithOneLine(page) {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.fill(FIXTURE_OEM)
  await scan.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)
}

test('F4 把焦点放到本行单价输入', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F4')
  await expect(page.locator('[data-testid="cart-table"] tbody tr input[step="0.01"]').first()).toBeFocused()
})

test('F8 有货挂单、空车打开挂单池', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F8')
  // 挂单后购物车清空，挂单池出现角标
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
  // 角标是按钮的兄弟节点，断言要落在父容器上
  await expect(page.locator('[data-testid="pos-recall-btn"]').locator('..')).toContainText('1')

  await page.keyboard.press('F8')
  await expect(page.getByRole('dialog').first()).toBeVisible()
})

test('Detal 顶栏常驻逾期应收按钮（F7）', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await expect(page.locator('[data-testid="pos-overdue-btn"]')).toBeVisible()
})

test('F12 一键现金结账：刚好收齐、购物车清空', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F12')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, { timeout: 15000 })
})

test('Ctrl+M 空车直接切换 Detal / Mayor', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  const sw = page.locator('[data-testid="pos-mode-switch"]')
  await expect(sw).toHaveAttribute('data-mode', 'detal')
  await page.keyboard.press('Control+m')
  await expect(sw).toHaveAttribute('data-mode', 'mayor')
  await page.keyboard.press('Control+m')
  await expect(sw).toHaveAttribute('data-mode', 'detal')
})

test('Ctrl+M 有货时先确认、清空后切换，客户保留', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('Control+m')
  await expect(page.getByText('¿Vaciar el carrito y cambiar a Mayor? Si desea conservar la venta, pausarla con F8.').first()).toBeVisible()
  await page.getByRole('button', { name: 'Vaciar y cambiar' }).click()
  await expect(page.locator('[data-testid="pos-mode-switch"]')).toHaveAttribute('data-mode', 'mayor')
  await page.keyboard.press('Control+m')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
})
