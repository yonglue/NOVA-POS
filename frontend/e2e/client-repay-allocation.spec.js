import { test, expect } from '@playwright/test'

const PASSWORD = process.env.PW_ADMIN_PASS
const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8011'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill('admin')
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test('收款按手改的分配冲抵，多收当场退现', async ({ page, request }) => {
  await login(page)
  const repaymentRequests = []
  page.on('request', (request) => {
    if (request.url().endsWith('/api/clients/repay')) {
      repaymentRequests.push(request.postDataJSON())
    }
  })
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const headers = { Authorization: `Bearer ${token}` }
  const name = `CLIENTE ASIGNACION ${Date.now()}`

  const created = await request.post(`${API_BASE}/api/clients`, {
    headers, data: { name, debt: 0 },
  })
  expect(created.ok()).toBeTruthy()
  const clientId = (await created.json()).id

  for (const qty of [1, 1]) {
    const order = await request.post(`${API_BASE}/api/pos/orders`, {
      headers,
      data: {
        client_name: name,
        client_id: clientId,
        payment_method: 'Fiado',
        sale_mode: 'mayor',
        bcv_rate: 934.2954,
        items: [{ oem: 'TK-12345', name: 'TEST PART', brand: 'GENERAL', quantity: qty, price: '77' }],
      },
    })
    expect(order.ok()).toBeTruthy()
  }

  await page.locator('[data-testid="nav-clients"]').click()
  await expect(page.locator('tbody')).toBeVisible({ timeout: 10000 })
  await page.locator('input[placeholder*="Buscar"]').first().fill(name)
  await page.waitForTimeout(900)
  await page.locator('tbody tr').filter({ hasText: name }).click()
  await page.getByTestId('btn-open-repay').first().click()

  const allocRows = page.locator('[data-testid^="input-alloc-"]')
  await expect(allocRows).toHaveCount(2, { timeout: 10000 })
  // 默认按全部欠款收：两张单各冲 77，合计 154
  await expect(allocRows.nth(0)).toHaveValue('77')
  await expect(allocRows.nth(1)).toHaveValue('77')

  // 换成美元，故意收 200：冲满 154，多出来的 46 要退现
  await page.getByRole('tab', { name: 'USD', exact: false }).click()
  const amount = page.getByTestId('input-repay-amount')
  await amount.fill('200')
  await amount.dispatchEvent('input')
  await expect(page.getByText('Vuelto', { exact: true })).toBeVisible()
  await expect(page.getByText('$46,00', { exact: true })).toBeVisible()

  // 手改：第一张只冲 20 → 合计 97，找零变成 103
  await allocRows.nth(0).fill('20')
  await allocRows.nth(0).dispatchEvent('change')
  await expect(page.getByText('$103,00', { exact: true })).toBeVisible()

  await page.getByTestId('btn-repay-submit').dispatchEvent('click')
  await expect(page.getByText(/Cobro exitoso/)).toBeVisible({ timeout: 10000 })
  expect(repaymentRequests[0].payment_method).toBe('CASH_USD')

  const statement = await request.get(
    `${API_BASE}/api/clients/${clientId}/statement-data`,
    { headers },
  )
  expect(statement.ok()).toBeTruthy()
  const data = await statement.json()
  const payment = data.transactions.find((tx) => tx.type === 'CLIENT_REPAYMENT')
  expect(payment).toBeTruthy()
  expect(payment.amount_usd).toBeCloseTo(200, 2)
  expect(payment.balance_change_usd).toBeCloseTo(-97, 2)

  await page.getByTestId('btn-open-repay').first().click()
  await page.getByTestId('btn-toggle-mixed').click()
  await page.getByRole('button', { name: 'Efectivo Bs.' }).click()
  await page.getByRole('option', { name: 'Efectivo USD' }).click()
  await page.getByTestId('input-repay-split-0').fill('57')
  await page.getByTestId('btn-repay-submit').click()
  await expect.poll(() => repaymentRequests.length).toBe(2)
  expect(repaymentRequests[1].splits[0].method).toBe(
    repaymentRequests[0].payment_method,
  )
})
