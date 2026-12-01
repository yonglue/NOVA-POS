import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test('打印代理离线时自动降级到浏览器打印，不阻断收银', async ({ page }) => {
  await page.addInitScript(() => {
    window.__iframePrints = 0
    // 模拟 print-agent 未启动：连接立即失败，确保走 usePosPrint 的降级分支。
    class OfflineWebSocket {
      static CONNECTING = 0
      static OPEN = 1
      static CLOSING = 2
      static CLOSED = 3
      constructor() {
        this.readyState = 0
        this.listeners = {}
        setTimeout(() => {
          this.readyState = 3
          ;(this.listeners.close || []).forEach((fn) => fn())
          if (this.onclose) this.onclose()
        }, 20)
      }
      addEventListener(type, fn) {
        ;(this.listeners[type] ||= []).push(fn)
      }
      removeEventListener() {}
      send() {}
    }
    window.WebSocket = OfflineWebSocket

    const originalCreateElement = document.createElement
    document.createElement = function (tagName) {
      const el = originalCreateElement.call(this, tagName)
      if (String(tagName).toLowerCase() === 'iframe') {
        el.addEventListener('load', () => {
          if (el.contentWindow) {
            el.contentWindow.print = () => { window.__iframePrints += 1 }
          }
        })
      }
      return el
    }
  })

  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  const searchInput = page.locator('[data-testid="pos-search-input"]')
  await searchInput.fill('TK-12345')
  await searchInput.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText('TK-12345')

  await page.locator('[data-testid="pos-open-checkout"]').click()
  await page.locator('input[data-channel="cardPos"]').fill('0')
  await page.locator('[data-testid="pay-cash-usd"]').fill('100')
  await page.locator('[data-testid="pay-cash-usd"]').press('Tab')

  const orderResponse = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST' && res.status() === 200,
    { timeout: 20_000 },
  )
  await page.locator('[data-testid="pos-checkout-btn"]').click()
  await orderResponse

  // 代理离线会等待 ensureConnection 超时后降级；只断言最终 iframe.print 被调用。
  await expect.poll(() => page.evaluate(() => window.__iframePrints), { timeout: 20_000 }).toBeGreaterThan(0)
})
