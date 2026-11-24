import { test, expect } from '@playwright/test'

test.use({ viewport: { width: 390, height: 844 } })

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS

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

// 扫描当前页面上所有"大块白色背景"的可见元素
async function findWhiteBlocks(page) {
  return await page.evaluate(() => {
    const results = []
    const MIN_SIZE = 100
    const WHITE_THRESHOLD = 240
    const els = document.querySelectorAll('body *')
    for (const el of els) {
      const rect = el.getBoundingClientRect()
      if (rect.width < MIN_SIZE || rect.height < MIN_SIZE) continue
      if (rect.bottom < 0 || rect.top > window.innerHeight) continue
      const style = window.getComputedStyle(el)
      if (style.display === 'none' || style.visibility === 'hidden') continue
      if (parseFloat(style.opacity || '1') === 0) continue
      const bg = style.backgroundColor || ''
      const m = bg.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/)
      if (!m) continue
      const [, r, g, b, a] = m
      if (a !== undefined && parseFloat(a) < 0.5) continue
      if (+r > WHITE_THRESHOLD && +g > WHITE_THRESHOLD && +b > WHITE_THRESHOLD) {
        results.push({
          tag: el.tagName,
          cls: String(el.className || '').slice(0, 100),
          w: Math.round(rect.width),
          h: Math.round(rect.height),
          bg,
        })
      }
    }
    return results
  })
}

const TABS = [
  { key: 'home', testId: 'mobile-tab-home' },
  { key: 'products', testId: 'mobile-tab-products' },
  { key: 'purchases', testId: 'mobile-tab-purchases' },
  { key: 'orders', testId: 'mobile-tab-transactions' },
  { key: 'clients', testId: 'mobile-tab-clients' },
  { key: 'mine', testId: 'btn-mobile-profile' },
]

test('深色模式无白块 - 全部移动端页面扫描', async ({ page }) => {
  await login(page)

  await page.evaluate(() => document.documentElement.classList.add('dark'))
  await page.waitForTimeout(300)

  const failures = []

  for (const tab of TABS) {
    if (tab.key === 'mine') {
      await page.locator('[data-testid="mobile-tab-home"]').click()
      await page.waitForTimeout(500)
    }
    await page.locator(`[data-testid="${tab.testId}"]`).click()
    await page.waitForTimeout(1200)

    const whites = await findWhiteBlocks(page)
    if (whites.length > 0) {
      failures.push({ tab: tab.key, count: whites.length })
      console.log(`\n[${tab.key}] 发现 ${whites.length} 个白色大块:`)
      whites.forEach((w, i) => {
        console.log(`  ${i + 1}. <${w.tag}> ${w.w}×${w.h} ${w.bg} class="${w.cls}"`)
      })
    } else {
      console.log(`[${tab.key}] OK - 无白块`)
    }
  }

  expect(
    failures,
    `深色模式下发现白色大块：${failures.map(f => f.tab).join(', ')}（详见上方日志）`
  ).toHaveLength(0)
})
