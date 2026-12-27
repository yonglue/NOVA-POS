import fs from 'node:fs'

import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'e2e_report_admin'
const PASSWORD = process.env.PW_ADMIN_PASS || 'E2eReportAdmin2026'
const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8030'
const BASE = '/api/print-templates'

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

test('打印模板整店包：设置页导出 → 导入复核 → 确认导入', async ({ page, request }) => {
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  await login(page)

  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }

  const getDefault = async (docType) => {
    const res = await request.get(`${API_BASE}${BASE}/${docType}/a4/pdf`, { headers })
    expect(res.ok()).toBeTruthy()
    return (await res.json()).body
  }

  // 准备一份自定义模板，供导出使用
  const orderBody = await getDefault('sales_order')
  for (const block of orderBody.blocks) {
    if (block.type === 'items') block.options.rows_per_page = 17
  }
  const saveRes = await request.put(`${API_BASE}${BASE}/sales_order/a4/pdf`, {
    headers,
    data: { body: orderBody, name: 'E2E Pack', activate: true },
  })
  expect(saveRes.ok()).toBeTruthy()

  await page.locator('[data-testid="nav-backup"]').click()
  await page.getByRole('tab', { name: 'Formatos de impresión', exact: true }).click()
  await expect(page.locator('[data-testid="print-package-actions"]')).toBeVisible()
  await expect(page.locator('[data-testid="print-package-export"]')).toBeVisible()
  await expect(page.locator('[data-testid="print-package-import"]')).toBeVisible()

  // 导出下载
  const downloadPromise = page.waitForEvent('download')
  await page.locator('[data-testid="print-package-export"]').click()
  const download = await downloadPromise
  const filePath = await download.path()
  const pkg = JSON.parse(fs.readFileSync(filePath, 'utf8'))
  expect(pkg.format).toBe('nova-pos-print-template-pack')
  expect(pkg.summary.total).toBeGreaterThan(0)
  expect(pkg.templates.some((t) => t.name === 'E2E Pack' && t.status === 'active')).toBeTruthy()

  // 构造导入包：更新已有 sales_order，并新增 quotation 自定义模板
  const quotationBody = await getDefault('quotation')
  for (const block of quotationBody.blocks) {
    if (block.type === 'items') block.options.rows_per_page = 13
  }
  const importPkg = JSON.parse(JSON.stringify(pkg))
  const existing = importPkg.templates.find((t) => t.doc_type === 'sales_order' && t.status === 'active')
  existing.name = 'E2E Pack V2'
  importPkg.templates.push({
    doc_type: 'quotation',
    paper: 'a4',
    renderer: 'pdf',
    status: 'active',
    version: 1,
    name: 'E2E Cotización',
    note: 'importada',
    body: quotationBody,
  })

  const tmpFile = '/tmp/e2e-print-template-package.json'
  fs.writeFileSync(tmpFile, JSON.stringify(importPkg))
  await page.locator('[data-testid="print-package-import-input"]').setInputFiles(tmpFile)

  // 复核弹窗
  const review = page.locator('[data-testid="print-import-review"]')
  await expect(review).toBeVisible()
  await expect(review.locator('[data-testid="print-import-review-item"]')).toHaveCount(importPkg.templates.length)
  await expect(review.getByText('Nuevo', { exact: true }).first()).toBeVisible()
  await expect(review.getByText('Se actualizará', { exact: true }).first()).toBeVisible()

  const importResponse = page.waitForResponse(
    (res) => res.url().includes(`${BASE}/package`) && res.request().method() === 'POST' && !res.url().endsWith('/preview'),
  )
  await page.locator('[data-testid="print-import-review-confirm"]').click()
  const resp = await importResponse
  expect(resp.ok()).toBeTruthy()
  const result = await resp.json()
  expect(result.imported).toBe(2)
  expect(result.created).toBe(1)
  expect(result.updated).toBe(1)
  await expect(review).toBeHidden()

  // 导入后生效
  const resolved = await request.get(`${API_BASE}${BASE}/quotation/a4/pdf`, { headers })
  expect(resolved.ok()).toBeTruthy()
  const resolvedBody = await resolved.json()
  expect(resolvedBody.source).toBe('custom')
  expect(resolvedBody.name).toBe('E2E Cotización')

  expect(errors).toEqual([])
})
