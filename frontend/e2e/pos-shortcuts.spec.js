import { test, expect } from './fixtures'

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

async function createFiscalOrder(page, request) {
  const token = await page.evaluate(
    () => localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || '',
  )
  const headers = { Authorization: `Bearer ${token}` }
  const clientsRes = await request.get('/api/clients', { headers })
  expect(clientsRes.ok()).toBeTruthy()
  const clients = await clientsRes.json()
  const client = clients.find((row) => row.name === 'elias') || clients[0]
  expect(client).toBeTruthy()

  const orderRes = await request.post('/api/pos/orders', {
    headers,
    data: {
      client_name: client.name,
      client_id: client.id,
      document_kind: 'FISCAL_INVOICE',
      client_rif: client.rif_or_cedula,
      payment_method: 'Cash_USD',
      sale_mode: 'detal',
      payment_splits: { cashUsd: 79.31 },
      igtf_amount: 2.31,
      items: [
        {
          oem: FIXTURE_OEM,
          name: 'TEST PART',
          brand: 'GENERAL',
          quantity: 1,
          price: 77,
          unit_code: 'base',
        },
      ],
    },
  })
  expect(orderRes.ok()).toBeTruthy()
  const order = await orderRes.json()
  return { order, headers }
}

async function seedFiscalInvoice(page, request) {
  const { order, headers } = await createFiscalOrder(page, request)
  const invoiceRes = await request.post(`/api/fiscal/orders/${order.order_id}/invoice`, { headers })
  expect(invoiceRes.ok()).toBeTruthy()
  return invoiceRes.json()
}

test('Detal 单价只读，F4 不会出现改价输入', async ({ page }) => {
  await openPosWithOneLine(page)
  // P3 简化后 Detal 只有 Normal 价，单价列不可编辑；F4 是 Mayor 的改价键。
  await expect(page.locator('[data-testid="cart-table"] tbody tr input[step="0.01"]')).toHaveCount(0)
  await page.keyboard.press('F4')
  await expect(page.locator('[data-testid="cart-table"] tbody tr input[step="0.01"]')).toHaveCount(0)
})

test('F8 有货挂单、空车打开挂单池', async ({ page }) => {
  await openPosWithOneLine(page)
  const before = await page.evaluate(async () => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
    const res = await fetch('/api/held-orders', { headers: { Authorization: `Bearer ${token}` } })
    const data = await res.json().catch(() => null)
    return Array.isArray(data) ? data.length : 0
  })
  await page.keyboard.press('F8')
  // 挂单后购物车清空，挂单池角标 +1（不假设测试库从空挂单池开始）
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
  // 角标是按钮的兄弟节点，断言要落在父容器上
  await expect(page.locator('[data-testid="pos-recall-btn"]').locator('..')).toContainText(String(before + 1))

  await page.keyboard.press('F8')
  await expect(page.getByRole('dialog').first()).toBeVisible()
})

test('F8 的键盘自动重复事件被忽略：不会重复挂单，也不会弹挂单池', async ({ page }) => {
  await openPosWithOneLine(page)
  const repeat = () =>
    page.evaluate(() => {
      for (let i = 0; i < 3; i += 1) {
        window.dispatchEvent(
          new KeyboardEvent('keydown', { key: 'F8', repeat: true, bubbles: true, cancelable: true }),
        )
      }
    })
  const heldCount = () =>
    page.evaluate(async () => {
      const token =
        localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
      const res = await fetch('/api/held-orders?sale_mode=detal', {
        headers: { Authorization: `Bearer ${token}` },
      })
      const data = await res.json().catch(() => null)
      return Array.isArray(data) ? data.length : -1
    })

  const before = await heldCount()

  // 只收到重复事件（相当于长按但第一次被吞掉）：车不能动，也不能开窗
  await repeat()
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(1)
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(await heldCount()).toBe(before)

  // 正常按下成功挂单后，重复事件不应把清空的车再当成「空车取单」
  await page.keyboard.press('F8')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
  await repeat()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(await heldCount()).toBe(before + 1)
})

test('挂单池纯键盘：↑↓ 选行、Enter 取回', async ({ page }) => {
  await openPosWithOneLine(page)
  // 第一下挂单，第二下开池
  await page.keyboard.press('F8')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
  await page.keyboard.press('F8')
  await expect(page.getByRole('heading', { name: /Ventas pendientes \(\d+\)/ })).toBeVisible()
  // 打开即高亮第一张，不能再有搜索框
  await expect(page.locator('[data-active="true"]')).toHaveCount(1)
  await expect(page.getByPlaceholder('Buscar N° o cliente…')).toHaveCount(0)

  await page.keyboard.press('ArrowDown')
  await page.keyboard.press('ArrowUp')
  await page.keyboard.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)
})

test('Detal 取回旧 Mayor 档挂单后按 Normal 重算', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()

  // 清掉本测试库遗留的 Detal 挂单，避免干扰取回目标。
  await page.evaluate(async () => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
    const res = await fetch('/api/held-orders?sale_mode=detal', {
      headers: { Authorization: `Bearer ${token}` },
    })
    const rows = await res.json().catch(() => [])
    for (const row of Array.isArray(rows) ? rows : []) {
      await fetch(`/api/held-orders/${row.id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
    }
  })

  // 模拟旧版本挂单：Detal 池里存着 Mayor 1 的价格档和 6 美元旧价。
  const holdNo = await page.evaluate(async () => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
    const res = await fetch('/api/held-orders', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        client_name: 'Cliente General',
        payment_method: 'Cash_USD',
        sale_mode: 'detal',
        items: [
          {
            oem: 'TK-12345',
            name: 'TEST PART',
            brand: 'GENERAL',
            quantity: 1,
            price: 6,
            price_tier: 'Mayor 1',
          },
        ],
      }),
    })
    const data = await res.json()
    return data.held_order.hold_no
  })

  await page.locator('[data-testid="pos-recall-btn"]').click()
  await expect(page.getByRole('heading', { name: /Ventas pendientes \(\d+\)/ })).toBeVisible()
  const card = page
    .getByText(holdNo)
    .locator('xpath=ancestor::div[contains(@class,"rounded-xl")]')
    .first()
  await card.getByRole('button', { name: 'Recuperar' }).click()

  const row = page.locator('[data-testid="cart-table"] tbody tr').first()
  await expect(row).toContainText(FIXTURE_OEM)
  await expect(row).toContainText('77,00')
  await expect(row).not.toContainText('6,00')
  await expect(row.locator('input[step="0.01"]')).toHaveCount(0)
})

test('点 Pendientes 只打开列表，不会挂单', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.locator('[data-testid="pos-recall-btn"]').click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByRole('heading', { name: /Ventas pendientes \(\d+\)/ })).toBeVisible()
  // 车里的货原地不动，说明这个按钮不负责挂单
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(1)
})

test('Mayor 也能 F8 挂单，并从 Pendientes 取回', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await page
    .locator('[data-testid="pos-mode-switch"]')
    .getByRole('button', { name: 'Mayor' })
    .click()
  await expect(page.locator('[data-testid="pos-wholesale-view"]')).toBeVisible()

  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.fill(FIXTURE_OEM)
  await scan.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)

  await page.keyboard.press('F8')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
  await expect(page.locator('[data-testid="pos-recall-btn"]').locator('..')).toContainText(/[1-9]/)

  await page.locator('[data-testid="pos-recall-btn"]').click()
  await expect(page.getByRole('heading', { name: /Ventas pendientes \(\d+\)/ })).toBeVisible()
  // Mayor 的池子同样是纯键盘：无搜索框、打开即高亮、Enter 取回
  await expect(page.getByPlaceholder('Buscar N° o cliente…')).toHaveCount(0)
  await expect(page.locator('[data-active="true"]')).toHaveCount(1)
  await page.keyboard.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)
})

test('Mayor 收款面板与 Detal 同版式：F1~F4 渠道、F5 币种、F8 参考号', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await page
    .locator('[data-testid="pos-mode-switch"]')
    .getByRole('button', { name: 'Mayor' })
    .click()
  await expect(page.locator('[data-testid="pos-wholesale-view"]')).toBeVisible()

  await page.keyboard.press('F3')
  await page.locator('[data-testid^="pos-client-item-"]').first().click()
  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.fill(FIXTURE_OEM)
  await scan.press('Enter')

  await page.keyboard.press('F9')
  await expect(page.locator('[data-testid="mayor-checkout-btn"]')).toBeVisible()

  for (const [key, channel] of [
    ['F1', 'cardPos'],
    ['F2', 'pagoMovil'],
    ['F3', 'cashBs'],
    ['F4', 'cashUsd'],
  ]) {
    await page.keyboard.press(key)
    await expect(page.locator(`input[data-channel="${channel}"]`)).toBeFocused()
  }

  // F5 切换展示币种（Bs → USD）
  const usdBtn = page.getByRole('button', { name: '$ USD' })
  await expect(usdBtn).not.toHaveClass(/bg-accent/)
  await page.keyboard.press('F5')
  await expect(usdBtn).toHaveClass(/bg-accent/)

  // F8 跳到参考号，失焦后内容保留
  await page.keyboard.press('F8')
  const ref = page.locator('[data-testid="mayor-pay-reference"]')
  await expect(ref).toBeFocused()
  await ref.fill('PM-778899')
  await page.keyboard.press('F1')
  await expect(ref).toHaveValue('PM-778899')

  // 面板内的功能键不冒到外层（不会弹出挂单池 / 帮助）
  await expect(page.getByRole('dialog')).toHaveCount(0)

  // 全额现金美元结账，已填的参考号应原样写进订单
  await page.keyboard.press('F4')
  await page.locator('input[data-channel="cashUsd"]').fill('77')
  await page.locator('[data-testid="mayor-checkout-btn"]').click()
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, { timeout: 15000 })

  const saved = await page.evaluate(async () => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token')
    const res = await fetch('/api/pos/orders?sale_mode=mayor&limit=20', {
      headers: { Authorization: `Bearer ${token}` },
    })
    const data = await res.json()
    const rows = Array.isArray(data) ? data : data.orders || data.items || []
    const row = rows.find((o) => o.payment_reference === 'PM-778899' || o.paymentReference === 'PM-778899')
    return row ? (row.payment_reference || row.paymentReference) : null
  })
  expect(saved).toBe('PM-778899')
})

test('Detal 不再有逾期应收入口，F7 不响应', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await expect(page.locator('[data-testid="pos-overdue-btn"]')).toHaveCount(0)
  await page.keyboard.press('F7')
  await expect(page.getByRole('dialog')).toHaveCount(0)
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

test('收款面板内 F1~F8 只服务面板，外层键位让位', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F9')
  await expect(page.getByRole('dialog', { name: 'Facturar' })).toBeVisible()

  // F2 = Pago móvil，F3 = 现金 Bs（不再触发外层的"打开客户"）
  await page.keyboard.press('F2')
  await expect(page.locator('input[data-channel="pagoMovil"]')).toBeFocused()
  // Shift+F2 = Biopago，不占用已有单键
  await page.keyboard.press('Shift+F2')
  await expect(page.locator('input[data-channel="biopago"]')).toBeFocused()
  await page.keyboard.press('F3')
  await expect(page.locator('input[data-channel="cashBs"]')).toBeFocused()
  await page.keyboard.press('F1')
  await expect(page.locator('input[data-channel="cardPos"]')).toBeFocused()
  await page.keyboard.press('F4')
  await expect(page.locator('input[data-channel="cashUsd"]')).toBeFocused()

  // F5 切显示币种（BS → USD → BS）
  const usdBtn = page.getByRole('button', { name: '$ USD' })
  await expect(usdBtn).not.toHaveClass(/bg-accent/)
  await page.keyboard.press('F5')
  await expect(usdBtn).toHaveClass(/bg-accent/)
  await page.keyboard.press('F5')
  await expect(usdBtn).not.toHaveClass(/bg-accent/)

  // F6 跳到折扣框，F8 跳到参考号
  await page.keyboard.press('F6')
  await expect(page.locator('[data-testid="pos-discount-input"]')).toBeFocused()
  await page.keyboard.press('F8')
  await expect(page.locator('[data-testid="pay-reference"]')).toBeFocused()

  // 面板内 F6/F8 不再触发外层历史/挂单
  await expect(page.getByRole('dialog')).toHaveCount(1)
})

test('结账成功遮罩：任意键跳过且不误触后台', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F12')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, { timeout: 15000 })
  // 遮罩期内按 F1：只关遮罩，不打开帮助
  await page.keyboard.press('F1')
  await expect(page.getByRole('dialog').filter({ hasText: 'F2' })).toHaveCount(0)
  // 等结账流程彻底结束
  await expect(page.locator('.erp-modal-overlay')).toHaveCount(0, { timeout: 10000 })
  // 键位恢复正常
  await page.keyboard.press('F1')
  await expect(page.getByRole('dialog').filter({ hasText: 'F2' })).toBeVisible()
})

// 没装 print agent 时结账会退回浏览器打印，隐藏 iframe 会抢走键盘焦点。
// 这条盯着「打印完焦点必须还给页面」，否则收银员每单结完都要用鼠标点一下才能再用快捷键。
test('无打印代理时结账后快捷键仍可用', async ({ page }) => {
  await page.routeWebSocket('ws://127.0.0.1:8899', (ws) => ws.close())
  await openPosWithOneLine(page)
  await page.keyboard.press('F12')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, { timeout: 15000 })
  await expect(page.locator('.erp-modal-overlay')).toHaveCount(0, { timeout: 10000 })
  await page.keyboard.press('F1')
  await expect(page.getByRole('dialog').filter({ hasText: 'F2' })).toBeVisible()
})

test('F8 空车必开挂单池窗口（含空态）', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()
  await page.waitForTimeout(300)
  await page.keyboard.press('F8')
  await expect(page.getByText(/Ventas pendientes/).first()).toBeVisible()
})

test('快捷键提示常驻可见，不依赖鼠标悬停', async ({ page }) => {
  await openPosWithOneLine(page)
  const keycap = (k) => page.locator('.pos-keycap').filter({ hasText: new RegExp(`^${k}$`) })
  // 外层：挂单/取单 F8、历史 F6、帮助 F1、客户 F3；F4 改价和 F7 逾期只在 Mayor。
  for (const k of ['F8', 'F6', 'F1', 'F3']) {
    await expect(keycap(k).first()).toBeVisible()
  }
  await expect(keycap('F4')).toHaveCount(0)
  await page.keyboard.press('F9')
  await expect(page.locator('[data-testid="pay-reference"]')).toBeVisible()
  // 面板：渠道 F1~F4、币种 F5、折扣 F6、参考号 F8
  for (const k of ['F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F8']) {
    await expect(keycap(k).last()).toBeVisible()
  }
})

test('斜杠不再是搜索快捷键，只剩 F2', async ({ page }) => {
  await openPosWithOneLine(page)
  const scan = page.locator('[data-testid="pos-scan-input"]')
  await page.locator('[data-testid="cart-table"]').click()
  await page.keyboard.press('/')
  await expect(scan).not.toBeFocused()
  await page.keyboard.press('F2')
  await expect(scan).toBeFocused()
  await scan.fill('')
  await scan.press('/')
  await expect(scan).toHaveValue('/')
})

test('F6 在 POS 打开销售历史', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F6')
  await expect(page.locator('[data-testid="pos-history-modal"]').first()).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.locator('[data-testid="pos-history-modal"]').first()).toBeHidden()
})

test('F6 在 Facturación 打开税票历史，Esc 可关', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-fiscal"]').click()
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()
  await page.locator('[data-testid="cart-table"]').click()
  await page.keyboard.press('F6')
  await expect(page.getByRole('tab', { name: 'Facturas emitidas' })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('tab', { name: 'Reporte' })).toHaveCount(0)
  await expect(page.getByPlaceholder('Buscar factura, control, pedido o cliente...')).toBeVisible()
  await expect(page.getByText('Pendientes de facturar')).toHaveCount(0)
  await expect(page.locator('[data-testid="pos-history-modal"]')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('tab', { name: 'Facturas emitidas' })).toHaveCount(0)
})

test('Facturación 的历史卡支持搜索和日期，Reporte 不再出现在 Facturas', async ({ page, request }) => {
  await login(page)
  const invoice = await seedFiscalInvoice(page, request)
  const doc = invoice.document

  await page.locator('[data-testid="nav-fiscal"]').click()
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()
  await page.locator('[data-testid="cart-table"]').click()
  await page.keyboard.press('F6')
  const card = page.locator(`[data-testid="fiscal-invoice-card-${doc.id}"]`)
  await expect(card).toBeVisible({ timeout: 10_000 })
  await expect(card).toContainText(doc.fiscal_invoice_no)
  await expect(card).toContainText(doc.fiscal_control_no)
  await expect(card).toContainText(doc.order_no)

  const search = page.getByPlaceholder('Buscar factura, control, pedido o cliente...')
  await search.fill('NO-EXISTE')
  await expect(card).toHaveCount(0)
  await expect(page.getByText('Aún no hay facturas emitidas')).toBeVisible()
  await search.fill(doc.fiscal_invoice_no)
  await expect(card).toBeVisible()
  await search.fill('elias')
  await expect(card).toBeVisible()

  await page.getByRole('button', { name: 'Hoy', exact: true }).click()
  await expect(card).toBeVisible()
  await page.getByRole('button', { name: 'Todo', exact: true }).click()
  await expect(card).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('tab', { name: 'Facturas emitidas' })).toHaveCount(0)
})

test('Cierre Z 打开 Cierre de caja；Facturación 有 Fiscal 页签，Presupuestos 没有', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-fiscal"]').click()
  const shiftButton = page.locator('[data-testid="pos-shift-btn"]')
  await expect(shiftButton).toContainText('Cierre Z')
  await shiftButton.click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('heading', { name: 'Cierre de caja' })).toBeVisible()
  await expect(dialog.getByRole('tab', { name: 'Fiscal' })).toBeVisible()
  await dialog.getByRole('tab', { name: 'Fiscal' }).click()
  await expect(dialog.getByText('Reporte X · Lectura')).toBeVisible()
  await expect(dialog.getByText('Reporte Z · Cierre del día')).toBeVisible()
  await expect(dialog.locator('[data-testid="fiscal-z-pending-warning"]')).toHaveCount(0)
  await dialog.getByRole('button', { name: 'Cerrar' }).last().click()
  await expect(dialog).toHaveCount(0)

  // 重新进桌面壳，确保侧栏回到正常展开状态后再验证 Presupuestos 的 Cierre Z。
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  await expect(shiftButton).toContainText('Cierre Z')
  await shiftButton.click()
  const shiftDialog = page.getByRole('dialog')
  await expect(shiftDialog.getByRole('heading', { name: 'Cierre de caja' })).toBeVisible()
  await expect(shiftDialog.getByRole('tab', { name: 'Fiscal' })).toHaveCount(0)
  await shiftDialog.getByRole('button', { name: 'Cerrar' }).last().click()
})

test('Por facturar 只读显示未开票订单，Cierre Z 只提示不再硬锁', async ({ page, request }) => {
  await login(page)
  const { order, headers } = await createFiscalOrder(page, request)
  try {
    await page.locator('[data-testid="nav-fiscal"]').click()
    await page.locator('[data-testid="cart-table"]').click()
    await page.keyboard.press('F6')
    await expect(page.getByRole('heading', { name: 'Facturas fiscales' })).toBeVisible()

    const pendingTab = page.getByRole('tab', { name: /Por facturar/ })
    await expect(pendingTab).toBeVisible()
    await pendingTab.click()

    const row = page.locator(`[data-testid="fiscal-pending-row-${order.order_id}"]`)
    await expect(row).toBeVisible()
    await expect(row).toContainText(order.order_no)
    await expect(row).toContainText('Pendiente')
    // 只读：不恢复 Reintentar，也不提供开票按钮。
    await expect(row.getByRole('button')).toHaveCount(0)
    await page.keyboard.press('Escape')

    await page.locator('[data-testid="pos-shift-btn"]').click()
    await page.getByRole('tab', { name: 'Fiscal' }).click()
    await expect(page.locator('[data-testid="fiscal-z-pending-warning"]')).toBeVisible()
    await expect(page.locator('[data-testid="fiscal-z-pending-warning"]')).toContainText('Hay 1 pedido pendiente de factura')
    await expect(page.locator('[data-testid="fiscal-z-pending-warning"]')).toContainText('Puede emitir el Reporte Z')
    await expect(page.getByRole('button', { name: 'Imprimir y cerrar el día' })).toBeVisible()
    await page.getByRole('dialog').getByRole('button', { name: 'Cerrar' }).last().click()
  } finally {
    // 清掉本用例的待开票单，避免影响后续用例的 Z 状态。
    await request.post(`/api/fiscal/orders/${order.order_id}/invoice`, { headers })
  }
})

test('Facturación 挂单进入 Detal 共用挂单池，弹窗同款', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-fiscal"]').click()
  const recallBtn = page.locator('[data-testid="pos-recall-btn"]')
  await expect(recallBtn).toBeVisible()

  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.fill(FIXTURE_OEM)
  await scan.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)

  await page.keyboard.press('F8')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)
  await expect(recallBtn.locator('..').locator('span.rounded-full')).toHaveText(/\d+/)

  await recallBtn.click()
  const recall = page.locator('[data-active="true"]')
  await expect(page.getByRole('heading', { name: /Ventas pendientes/ })).toBeVisible()
  await expect(recall).toHaveCount(1)
  await expect(recall).toContainText('Facturación')
  const holdNo = await recall.locator('span').first().innerText()
  await page.keyboard.press('Escape')

  // 挂单落的是 sale_mode=detal；Detal 的挂单池接口必须能看到同一张单。
  const shared = await page.evaluate(async () => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
    const res = await fetch('/api/held-orders?sale_mode=detal', {
      headers: { Authorization: `Bearer ${token}` },
    })
    return res.ok ? res.json() : []
  })
  const held = shared.find((row) => row.hold_no === holdNo)
  expect(held).toBeTruthy()
  expect(held.sales_channel).toBe('fiscal')

  // 同一张单在 Facturación 也能直接取回，证明挂单/取单是完整闭环。
  await recallBtn.click()
  await expect(page.getByRole('heading', { name: /Ventas pendientes/ })).toBeVisible()
  await page.getByRole('button', { name: 'Recuperar' }).first().click()
  await expect(page.getByRole('heading', { name: /Ventas pendientes/ })).toHaveCount(0)
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)
})

test('Facturación 里 F12 不触发快结', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-fiscal"]').click()
  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.waitFor()
  await scan.fill('TK-12345')
  await scan.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toBeVisible()

  await page.locator('[data-testid="cart-table"]').click()
  await page.keyboard.press('F12')
  await page.waitForTimeout(500)
  // 没有弹收款面板，也没有结账成功遮罩，购物车还在
  await expect(page.locator('[data-testid="pos-open-checkout"]')).toBeVisible()
  await expect(page.getByText('Facturado con éxito')).toHaveCount(0)
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toBeVisible()
})

test('Facturación Ctrl+M 静默，F8 打开与 Detal 相同的挂单池', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-fiscal"]').click()
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()
  // 税控只有 Detal 口径：没有模式切换，但有和 Detal 一样的 Pendientes。
  await expect(page.locator('[data-testid="pos-mode-switch"]')).toHaveCount(0)
  await expect(page.locator('[data-testid="pos-recall-btn"]')).toBeVisible()

  await page.locator('[data-testid="cart-table"]').click()
  // Ctrl+M 不切模式：收银台还在原处
  await page.keyboard.press('Control+m')
  await page.waitForTimeout(300)
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible()

  // F8 空车打开挂单池，而不是静默。
  await page.keyboard.press('F8')
  await expect(page.getByRole('heading', { name: /Ventas pendientes/ })).toBeVisible()
  await page.keyboard.press('Escape')

  // 帮助面板：没有 Ctrl+M 和快速现金，但有挂单 / 取单。
  await page.keyboard.press('F1')
  await expect(page.getByText('Ctrl + M')).toHaveCount(0)
  await expect(page.getByText('Pausar / recuperar venta')).toBeVisible()
  await expect(page.getByText('Cobro rápido en efectivo')).toHaveCount(0)
  await expect(page.getByText('Historial de ventas')).toBeVisible()
})

test('Sistema 的 Terminal Fiscal 里不再有 Reporte X 入口', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-backup"]').click()
  await page.locator('button[aria-selected]').filter({ hasText: /Terminal fiscal/i }).first().click()
  // 重印区在「Opciones avanzadas」折叠里
  await page.getByText('Opciones avanzadas').first().click()
  await expect(page.getByText('Reimpresión de documentos')).toBeVisible()
  // X 报告只剩 Facturación 页面一处，后台终端不再提供
  await expect(page.getByRole('button', { name: /Reporte X/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Reimprimir el último' })).toBeVisible()
})

test('Mayor F4 改价，Cambiar de modo 用回车确认', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('Control+m')
  await expect(page.getByText(/¿Vaciar el carrito y cambiar a Mayor\?/).first()).toBeVisible()
  await page.keyboard.press('Enter')
  await expect(page.locator('[data-testid="pos-mode-switch"]')).toHaveAttribute('data-mode', 'mayor')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0)

  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.fill(FIXTURE_OEM)
  await scan.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(FIXTURE_OEM)
  await page.keyboard.press('F4')
  await expect(page.locator('[data-testid="cart-table"] tbody tr input[step="0.01"]').first()).toBeFocused()
})

test('收款面板空格清空/填满后输入框立即刷新', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F9')
  await expect(page.getByRole('dialog', { name: 'Facturar' })).toBeVisible()
  await page.keyboard.press('F4')
  const cashUsd = page.locator('[data-testid="pay-cash-usd"]')
  await expect(cashUsd).toBeFocused()
  await cashUsd.fill('1')
  await page.keyboard.press('Space')
  await expect(cashUsd).toHaveValue('')
  await page.keyboard.press('Space')
  await expect(cashUsd).not.toHaveValue('')
  await expect(cashUsd).not.toHaveValue('1')
})

test('电子支付参考号选填，不填也能结账', async ({ page }) => {
  await openPosWithOneLine(page)
  await page.keyboard.press('F9')
  await expect(page.getByRole('dialog', { name: 'Facturar' })).toBeVisible()
  const checkout = page.locator('[data-testid="pos-checkout-btn"]')
  const reference = page.locator('[data-testid="pay-reference"]')
  await expect(reference).toBeVisible()
  await expect(page.locator('[data-testid="pay-reference-required"]')).toHaveCount(0)
  await expect(checkout).toBeEnabled()
  await reference.fill('PM-E2E-001')
  await expect(reference).toHaveValue('PM-E2E-001')
  await expect(checkout).toBeEnabled()
})

test('挂单池按模式隔离：Detal 看不到 Mayor 挂单，仍标注来源', async ({ page, request }) => {
  await login(page)
  const token = await page.evaluate(
    () => localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || '',
  )
  const headers = { Authorization: `Bearer ${token}` }
  const createdIds = []

  try {
    for (const [channel, clientName] of [
      ['mayor', 'Mayor cross pool'],
      ['fiscal', 'Factura cross pool'],
    ]) {
      const res = await request.post('/api/held-orders', {
        headers,
        data: {
          client_name: clientName,
          payment_method: 'Pago_Mixto',
          sale_mode: channel === 'mayor' ? 'mayor' : 'detal',
          sales_channel: channel,
          items: [{ oem: FIXTURE_OEM, name: 'Cross pool', quantity: 1, price: 10 }],
          total_amount: 10,
        },
      })
      expect(res.ok()).toBeTruthy()
      createdIds.push((await res.json()).held_order.id)
    }

    await page.locator('[data-testid="nav-pos"]').click()
    await page.locator('[data-testid="pos-recall-btn"]').click()
    const mayorRow = page.locator('[data-active]').filter({ hasText: 'Mayor cross pool' })
    const fiscalRow = page.locator('[data-active]').filter({ hasText: 'Factura cross pool' })
    await expect(mayorRow).toHaveCount(0)
    await expect(fiscalRow).toContainText('Facturación')
  } finally {
    for (const id of createdIds) {
      await request.delete(`/api/held-orders/${id}`, { headers })
    }
  }
})
