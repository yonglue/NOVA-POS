import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8011'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => {
    localStorage.clear()
    sessionStorage.clear()
  })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

function formatMoney(value) {
  const n = Number(value) || 0
  return `$${n.toLocaleString('es-VE', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}

async function todayCaracas(page) {
  return page.evaluate(() =>
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/Caracas',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date()),
  )
}

async function getSummary(request, headers, date) {
  const res = await request.get(
    `${API_BASE}/api/reports/center/summary?start_date=${date}&end_date=${date}&lang=es`,
    { headers },
  )
  expect(res.ok()).toBeTruthy()
  return (await res.json()).summary
}

test.describe('Finanzas 跨模块集成', () => {
  test('POS 销售与部分退款后，财务 KPI 与每日对账同时按净额显示', async ({
    page,
    request,
  }) => {
    await login(page)
    const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
    const headers = { Authorization: `Bearer ${token}` }
    const today = await todayCaracas(page)
    const before = await getSummary(request, headers, today)

    const saleRes = await request.post(`${API_BASE}/api/pos/orders`, {
      headers,
      data: {
        client_name: 'E2E FINANZAS',
        payment_method: 'Cash_USD',
        items: [
          {
            code: 'TK-12345',
            name: 'E2E Product',
            brand: 'GENERAL',
            quantity: 2,
            price: '77',
          },
        ],
      },
    })
    expect(saleRes.ok()).toBeTruthy()
    const sale = await saleRes.json()

    const listRes = await request.get(
      `${API_BASE}/api/pos/orders?q=${encodeURIComponent(sale.order_no)}&limit=20`,
      { headers },
    )
    expect(listRes.ok()).toBeTruthy()
    const order = (await listRes.json()).find(
      (row) => row.orderId === sale.order_no,
    )
    expect(order).toBeTruthy()
    expect(order.items.length).toBeGreaterThan(0)

    const refundRes = await request.post(
      `${API_BASE}/api/pos/orders/${order.dbId}/refund`,
      {
        headers,
        data: {
          refund_method: 'Pago_Movil',
          items: [{ order_item_id: order.items[0].item_id, quantity: 1 }],
        },
      },
    )
    expect(refundRes.ok()).toBeTruthy()
    expect((await refundRes.json()).order_status).toBe('COMPLETED')

    const after = await getSummary(request, headers, today)
    expect(after.revenue_net - before.revenue_net).toBeCloseTo(
      Number(sale.base_amount_usd) / 2,
      2,
    )
    expect(after.collected - before.collected).toBeCloseTo(
      Number(sale.total_usd) / 2,
      2,
    )

    const [summaryResponse] = await Promise.all([
      page.waitForResponse(
        (res) =>
          res.url().includes('/api/reports/center/summary') &&
          res.request().method() === 'GET' &&
          res.status() === 200,
      ),
      page.getByTestId('nav-financial').click(),
    ])
    expect(summaryResponse.ok()).toBeTruthy()

    // 默认区间是「本月 1 日 → 今天」，每月 21 号以后今天会落在第 2 页；
    // 先切到「Hoy」预设，保证「每日利润对账」只显示今天这一行。
    const dailyResponse = page.waitForResponse(
      (res) =>
        res.url().includes('/api/reports/center/financial-daily') &&
        res.request().method() === 'GET' &&
        res.status() === 200,
    )
    await page.getByTestId('financial-date-range').click()
    await page.getByRole('dialog').getByRole('button', { name: 'Hoy', exact: true }).click()
    await dailyResponse

    await expect(page.getByTestId('total-revenue')).toHaveText(
      formatMoney(after.revenue_net),
      { timeout: 10000 },
    )
    await expect(page.getByTestId('total-cost')).toHaveText(
      formatMoney(after.cost),
    )
    await expect(page.getByTestId('total-expenses')).toHaveText(
      formatMoney(after.operating_expenses),
    )
    await expect(page.getByTestId('total-payroll')).toHaveText(
      formatMoney(after.payroll),
    )

    const todayRow = page
      .getByTestId('daily-audit')
      .locator('tbody tr')
      .filter({ hasText: today })
    await expect(todayRow.first()).toBeVisible({ timeout: 10000 })
    await expect(todayRow.first()).toContainText(formatMoney(after.revenue_net))
    await expect(page.getByTestId('payment-breakdown')).toBeVisible()
  })

  test('费用页新增支出会进入财务 KPI 和报表汇总', async ({
    page,
    request,
  }) => {
    await login(page)
    const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
    const headers = { Authorization: `Bearer ${token}` }
    const today = await todayCaracas(page)
    const description = `E2E FINANZAS GASTO ${Date.now()}`
    const amount = 37.5

    try {
      const before = await getSummary(request, headers, today)

      await page.getByTestId('nav-expenses').click()
      await expect(page.getByTestId('new-expense')).toBeVisible()
      const createResponse = page.waitForResponse(
        (res) =>
          res.url().endsWith('/api/expenses') &&
          res.request().method() === 'POST' &&
          res.status() === 200,
      )
      await page.getByTestId('new-expense').click()
      await page.getByTestId('expense-description').fill(description)
      await page.getByTestId('expense-category').selectOption('Varios')
      await page.getByTestId('expense-amount').fill(String(amount))
      await page.getByTestId('expense-payment-method').selectOption('Cash_USD')
      await page.getByTestId('expense-save').click()
      expect((await createResponse).ok()).toBeTruthy()

      await page.getByTestId('search-expenses').fill(description)
      await expect(page.getByText(description).first()).toBeVisible({
        timeout: 10000,
      })

      const after = await getSummary(request, headers, today)
      expect(after.operating_expenses - before.operating_expenses).toBeCloseTo(
        amount,
        2,
      )

      const [summaryResponse] = await Promise.all([
        page.waitForResponse(
          (res) =>
            res.url().includes('/api/reports/center/summary') &&
            res.request().method() === 'GET' &&
            res.status() === 200,
        ),
        page.getByTestId('nav-financial').click(),
      ])
      expect(summaryResponse.ok()).toBeTruthy()
      await expect(page.getByTestId('total-expenses')).toHaveText(
        formatMoney(after.operating_expenses),
      )

      const [reportSummary] = await Promise.all([
        page.waitForResponse(
          (res) =>
            res.url().includes('/api/reports/center/summary') &&
            res.request().method() === 'GET' &&
            res.status() === 200,
        ),
        page.getByTestId('nav-reports').click(),
      ])
      expect(reportSummary.ok()).toBeTruthy()
      await expect(
        page.getByText(`Gastos del período: ${formatMoney(after.expenses)}`),
      ).toBeVisible({ timeout: 10000 })
    } finally {
      const list = await request.get(
        `${API_BASE}/api/expenses?start_date=${today}&end_date=${today}&include_voided=true`,
        { headers },
      )
      if (list.ok()) {
        const rows = await list.json()
        const expense = rows.find((row) => row.description === description)
        if (expense) {
          await request.delete(`${API_BASE}/api/expenses/${expense.id}`, {
            headers,
          })
        }
      }
    }
  })
})
