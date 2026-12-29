import { test, expect } from './fixtures'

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

test('打印代理离线时结账不阻断：提示打印失败，不再降级浏览器打印', async ({ page }) => {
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
  const searchInput = page.locator('[data-testid="pos-scan-input"]')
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

  // 4.12.9 起热敏小票只走打印代理，不再降级浏览器 iframe 打印（RAW 口经驱动重排必乱码）。
  // 代理离线时收银照常完成，只弹错误 toast，且不得调用 iframe.print。
  await expect(
    page.getByText('No se pudo imprimir en la impresora térmica. Revise el agente de impresión.'),
  ).toBeVisible({ timeout: 20_000 })
  expect(await page.evaluate(() => window.__iframePrints)).toBe(0)
})
