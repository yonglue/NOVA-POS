import { test, expect } from '@playwright/test'

test.use({ viewport: { width: 390, height: 844 } })

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible({ timeout: 10000 })
}

test('ListEndHint 空态展示', async ({ page }) => {
  await login(page)

  // 进 Clients 页
  await page.locator('nav button').filter({ hasText: 'Clientes' }).click()
  await page.waitForTimeout(1000)

  // 搜索一个绝对不存在的词，触发空态
  await page.locator('input[placeholder*="Buscar"]').fill('__no_such_client_xyz__')
  await page.waitForTimeout(1000)

  // 断言：空态提示必须出现
  await expect(page.locator('text=Aquí no hay nada :(')).toBeVisible()
})
