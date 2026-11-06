import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => localStorage.clear())
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test.describe('进销存流水分页', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
    await page.locator('[data-testid="nav-transactions"]').click()
  })

  test('分页条与顶部统计渲染正确', async ({ page }) => {
    await expect(page.locator('[data-testid="tx-total"]')).toBeVisible()
    await expect(page.locator('[data-testid="tx-sum-out"]')).toBeVisible()
    await expect(page.locator('[data-testid="tx-sum-in"]')).toBeVisible()
    // 3 个 tab
    await expect(page.locator('[data-testid="tx-tab-all"]')).toBeVisible()
    await expect(page.locator('[data-testid="tx-tab-out"]')).toBeVisible()
    await expect(page.locator('[data-testid="tx-tab-in"]')).toBeVisible()
    // 分页条
    await expect(page.locator('[data-testid="tx-page-next"]')).toBeVisible()
  })

  test('切到"出库"tab 后表格只剩 OUT/REFUND', async ({ page }) => {
    await page.locator('[data-testid="tx-tab-out"]').click()
    await page.waitForTimeout(800)

    const rows = page.locator('table tbody tr')
    const count = await rows.count()
    expect(count).toBeGreaterThan(0)

    // 每一行的类型列（第 5 列，从 0 开始数的话是第 4 个 td）应该是 SALIDA 或 DEVOLUCION
    for (let i = 0; i < count; i++) {
      const typeText = await rows.nth(i).locator('td').nth(4).innerText()
      expect(['SALIDA', 'REEMBOLSO', 'DEVOLUCION']).toContain(typeText.trim())
    }
  })

  test('翻页功能：点下一页数据变化（仅当有 2+ 页）', async ({ page }) => {
    const nextBtn = page.locator('[data-testid="tx-page-next"]')
    
    // 防御性判断：如果只有 1 页，直接跳过
    if (!(await nextBtn.isVisible()) || await nextBtn.isDisabled()) {
      return
    }

    const indicator = page.locator('[data-testid="tx-page-indicator"]')
    await expect(indicator).toBeVisible() // 确保分页文本渲染完毕
    const beforeText = await indicator.innerText()

    await nextBtn.click()
    await page.waitForTimeout(1000)
    
    const afterText = await indicator.innerText()
    expect(afterText).not.toBe(beforeText)

    await page.locator('[data-testid="tx-page-prev"]').click()
    await page.waitForTimeout(1000)
    
    const backText = await indicator.innerText()
    expect(backText).toBe(beforeText)
  })})
