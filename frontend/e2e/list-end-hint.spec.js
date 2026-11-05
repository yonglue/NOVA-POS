import { test, expect } from '@playwright/test'

test.use({ viewport: { width: 390, height: 844 } })

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => localStorage.clear())
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible({ timeout: 10000 })
}

test('ListEndHint 空态 + 到底态', async ({ page }) => {
  await login(page)

  // 进 Clients 页
  await page.locator('nav button').filter({ hasText: 'Clientes' }).click()
  await page.waitForTimeout(1000)

  // ── 1. 空态：搜不存在的词 → 显示 "Aquí no hay nada :(" ──
  await page.locator('input[placeholder*="Buscar"]').fill('__no_such_client_xyz__')
  await page.waitForTimeout(500)
  await expect(page.locator('text=Aquí no hay nada :(')).toBeVisible()

  // ── 2. 到底态：清空搜索 + 滚 sentinel 进视口 → 显示 "No hay más :(" ──
  await page.locator('input[placeholder*="Buscar"]').fill('')
  await page.waitForTimeout(500)

  const sentinel = page.locator('[data-testid="list-end-sentinel"]').first()
  await sentinel.waitFor({ state: 'attached', timeout: 5000 })
  await sentinel.scrollIntoViewIfNeeded()
  await page.waitForTimeout(1000)

  await expect(page.locator('text=No hay más :(')).toBeVisible()

  // ── 3. 深色模式下同样显示 ──
  await page.evaluate(() => document.documentElement.classList.add('dark'))
  await page.waitForTimeout(300)
  await expect(page.locator('text=No hay más :(')).toBeVisible()
})
