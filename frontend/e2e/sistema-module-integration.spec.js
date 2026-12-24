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

async function getJson(request, path, headers) {
  const res = await request.get(`${API_BASE}${path}`, { headers })
  expect(res.ok()).toBeTruthy()
  return res.json()
}

test.describe('Sistema 跨模块集成', () => {
  test('Empresa 与 Tasas BCV 保存后，报价和锁汇状态立即使用新值', async ({
    page,
    request,
  }) => {
    await login(page)
    const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
    const headers = { Authorization: `Bearer ${token}` }
    const suffix = Date.now()
    const newName = `E2E SISTEMA ${suffix}`
    const beforeSettings = await getJson(request, '/api/settings', headers)
    const beforeRate = await getJson(request, '/api/settings/bcv-rate', headers)
    const newRate = Number(beforeRate.rate) + 2.25
    let quotationNo = null

    try {
      await page.getByTestId('nav-backup').click()
      await page.getByRole('tab', { name: 'Empresa', exact: true }).click()
      const companyInput = page.getByTestId('system-company-name')
      await expect(companyInput).toHaveValue(beforeSettings.company_name)

      const saveSettings = page.waitForResponse(
        (res) =>
          res.url().endsWith('/api/settings') &&
          res.request().method() === 'POST' &&
          res.status() === 200,
      )
      await companyInput.fill(newName)
      await page.getByTestId('system-save-company').click()
      expect((await saveSettings).ok()).toBeTruthy()

      const saved = await getJson(request, '/api/settings', headers)
      expect(saved.company_name).toBe(newName)

      await page.getByRole('tab', { name: 'Tasas BCV', exact: true }).click()
      const rateInput = page.getByTestId('system-bcv-rate')
      await expect(rateInput).toBeVisible()
      const saveRate = page.waitForResponse(
        (res) =>
          res.url().endsWith('/api/settings/bcv-rate') &&
          res.request().method() === 'POST' &&
          res.status() === 200,
      )
      await rateInput.fill(String(newRate))
      await page.getByTestId('system-save-rate').click()
      const rateResponse = await saveRate
      expect(rateResponse.ok()).toBeTruthy()
      const rateBody = await rateResponse.json()
      expect(Number(rateBody.rate)).toBeCloseTo(newRate, 2)
      expect(rateBody.source).toBe('manual_override')

      // 手工保存会同时锁当天汇率；页面不能还显示“Sin bloqueo”。
      await expect(page.getByTestId('system-rate-lock')).toContainText('Bloqueada')
      const savedRate = await getJson(request, '/api/settings/bcv-rate', headers)
      expect(Number(savedRate.rate)).toBeCloseTo(newRate, 2)
      expect(savedRate.locked).toBe(true)
      expect(savedRate.lock_date).toBeTruthy()

      const quoteRes = await request.post(`${API_BASE}/api/quotations/generate`, {
        headers,
        data: {
          client_name: 'E2E SISTEMA CLIENTE',
          lang: 'es',
          items: [
            {
              code: 'E2E-SISTEMA-1',
              name: 'Servicio E2E Sistema',
              brand: 'SERVICIO',
              quantity: 2,
              price: 10,
            },
          ],
        },
      })
      expect(quoteRes.ok()).toBeTruthy()
      const quote = await quoteRes.json()
      quotationNo = quote.quotation_no
      expect(quote.pdf_url).toBeTruthy()
      // 生成接口只回 id/no/pdf_url（不再回 printData）：报价金额与锁汇汇率从历史列表核对。
      // 公司抬头已通过 /api/settings 保存后回读验证。
      const quoteList = await getJson(request, '/api/quotations', headers)
      const quoteRow = quoteList.find((item) => item.quotation_no === quotationNo)
      expect(quoteRow).toBeTruthy()
      expect(Number(quoteRow.bcv_rate)).toBeCloseTo(newRate, 2)
      expect(Number(quoteRow.total_usd)).toBeCloseTo(20, 2)
      expect(Number(quoteRow.total_bs)).toBeCloseTo(20 * newRate, 2)
    } finally {
      if (quotationNo) {
        const list = await request.get(`${API_BASE}/api/quotations`, { headers })
        if (list.ok()) {
          const rows = await list.json()
          const row = rows.find((item) => item.quotation_no === quotationNo)
          if (row) {
            await request.delete(`${API_BASE}/api/quotations/${row.id}`, { headers })
          }
        }
      }
      await request.post(`${API_BASE}/api/settings`, {
        headers,
        data: {
          company_name: beforeSettings.company_name,
          rif: beforeSettings.rif,
          address: beforeSettings.address,
          phone: beforeSettings.phone,
          issuer_phone: beforeSettings.issuer_phone,
          email: beforeSettings.email,
          purchase_price_alert_pct: beforeSettings.purchase_price_alert_pct,
          purchase_price_admin_pct: beforeSettings.purchase_price_admin_pct,
          fiscal_mode_enabled: beforeSettings.fiscal_mode_enabled,
        },
      })
      await request.post(`${API_BASE}/api/settings/bcv-rate`, {
        headers,
        data: { rate: Number(beforeRate.rate) },
      })
    }
  })

  test('Versión 页展示后端版本、局域网地址并可下载客户端图标', async ({
    page,
    request,
  }) => {
    await login(page)
    const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
    const headers = { Authorization: `Bearer ${token}` }
    const version = await getJson(request, '/api/system/version', headers)
    const lan = await getJson(request, '/api/system/lan-info', headers)

    await page.getByTestId('nav-backup').click()
    await page.getByRole('tab', { name: 'Versión', exact: true }).click()

    await expect(page.getByTestId('system-version')).toHaveText(
      `v${version.version}`,
    )
    await expect(page.getByTestId('system-build-date')).toHaveText(
      version.build_date,
    )
    await expect(page.getByTestId('system-lan-url')).toHaveText(lan.url)

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('system-download-shortcut').click(),
    ])
    expect(download.suggestedFilename()).toContain('.bat')
  })
})
