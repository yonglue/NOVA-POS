import { test, expect } from './fixtures'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS')

const SKU = 'TK-12345'

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

async function apiGet(page, url) {
  return page.evaluate(async (path) => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
    const res = await fetch(path, { headers: { Authorization: `Bearer ${token}` } })
    return { ok: res.ok, status: res.status, body: await res.json().catch(() => null) }
  }, url)
}

async function apiPost(page, url, payload) {
  return page.evaluate(async ({ path, data }) => {
    const token = localStorage.getItem('tostiyk_token') || sessionStorage.getItem('tostiyk_token') || ''
    const res = await fetch(path, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
    return { ok: res.ok, status: res.status, body: await res.json().catch(() => null) }
  }, { path: url, data: payload })
}

async function stockOf(page, code = SKU) {
  const res = await apiGet(page, `/api/parts/search?q=${encodeURIComponent(code)}`)
  const rows = Array.isArray(res.body) ? res.body : []
  const part = rows.find((row) => row.code === code)
  if (!part) throw new Error(`No se encontró ${code}`)
  return Number(part.stock)
}

function formatVeStamp(value) {
  const raw = String(value || '').trim()
  if (!raw) return '—'
  const iso = raw.includes('T') ? raw : raw.replace(' ', 'T')
  const hasZone = /Z$|[+-]\d{2}:?\d{2}$/.test(iso)
  const parsed = new Date(hasZone ? iso : `${iso}Z`)
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Caracas',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(parsed)
  const pick = (type) => parts.find((part) => part.type === type)?.value || ''
  return `${pick('year')}-${pick('month')}-${pick('day')} ${pick('hour')}:${pick('minute')}`
}

async function openInventory(page) {
  await page.locator('[data-testid="nav-parts"]').click()
  await expect(page.locator('[data-testid="product-inventory-tab-products"]')).toBeVisible()
}

test('Inventario: entrada individual actualiza stock y Kardex', async ({ page }) => {
  await login(page)
  await openInventory(page)
  const before = await stockOf(page)

  await page.locator('[data-testid="product-inventory-tab-ledger"]').click()
  await page.locator('[data-testid="inventory-ledger-tab-individual"]').click()
  await expect(page.locator('[data-testid="inventory-individual-product"]')).toBeVisible()

  await page.locator('[data-testid="inventory-individual-product"]').fill(SKU)
  await page.getByRole('button', { name: new RegExp(SKU) }).first().click()
  await page.locator('[data-testid="inventory-individual-direction-in"]').click()
  await page.locator('[data-testid="inventory-individual-quantity"]').fill('2')
  await page.locator('[data-testid="inventory-individual-submit"]').click()

  await expect.poll(() => stockOf(page)).toBe(before + 2)
  const tx = await apiGet(page, `/api/inventory/transactions?q=${SKU}&limit=10`)
  const row = (tx.body?.items || []).find(
    (item) => item.quantity === 2 && item.kind === 'in',
  )
  expect(row).toBeTruthy()
  expect(row.balance_after).toBe(before + 2)
})

test('POS: venta descuenta stock y deja salida en Kardex', async ({ page }) => {
  await login(page)
  await page.locator('[data-testid="nav-pos"]').click()
  const before = await stockOf(page)

  const scan = page.locator('[data-testid="pos-scan-input"]')
  await scan.fill(SKU)
  await scan.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText(SKU)
  await page.keyboard.press('F12')
  await expect(page.locator('[data-testid="cart-table"] tbody tr')).toHaveCount(0, { timeout: 15000 })

  await expect.poll(() => stockOf(page)).toBe(before - 1)
  const tx = await apiGet(page, `/api/inventory/transactions?q=${SKU}&limit=10`)
  const row = (tx.body?.items || []).find((item) => item.kind === 'sale')
  expect(row).toBeTruthy()
  expect(row.balance_after).toBe(before - 1)
})

test('Inventario: conteo físico ajusta al valor real y registra ajuste', async ({ page }) => {
  await login(page)
  await openInventory(page)
  const before = await stockOf(page)
  const counted = before - 1

  await page.locator('[data-testid="product-inventory-tab-audit"]').click()
  const row = page.locator('[data-testid="audit-table-scroll"] tbody tr').first()
  await row.locator('input[type="text"]').first().fill(SKU)
  await page.waitForTimeout(500)
  await page.locator('[data-testid="audit-table-scroll"] li').first().click()
  await row.locator('input[type="number"]').fill(String(counted))
  await row.locator('input[type="text"]').last().fill('E2E conteo físico')
  await page.getByRole('button', { name: /Confirmar y Enviar Resultados/ }).click()

  await expect(page.locator('[data-testid="audit-last-result"]')).toBeVisible({ timeout: 15000 })
  await expect.poll(() => stockOf(page)).toBe(counted)
  const tx = await apiGet(page, `/api/inventory/transactions?q=${SKU}&limit=10`)
  const adjust = (tx.body?.items || []).find(
    (item) => item.kind === 'adjust' && item.type === 'OUT' && item.quantity === 1,
  )
  expect(adjust).toBeTruthy()
  expect(adjust.balance_after).toBe(counted)
})

test('Entradas y salidas: por lote acepta 0.5 Litro y actualiza Kardex', async ({ page }) => {
  await login(page)
  const code = `TK-BATCH-${Date.now()}`

  const units = await apiGet(page, '/api/units')
  if (!(units.body || []).some((unit) => unit.name === 'LitroBatchE2E')) {
    const unit = await apiPost(page, '/api/units', {
      name: 'LitroBatchE2E',
      allows_decimal: true,
    })
    expect(unit.ok).toBeTruthy()
  }

  const created = await apiPost(page, '/api/parts/json', {
    code,
    name: 'Producto batch decimal E2E',
    brand: 'GENERAL',
    category: 'Test',
    stock: 10.5,
    price: '2.00',
    cost_price: '1.00',
    tax_rate: '0.16',
    base_unit: 'LitroBatchE2E',
    packaging_qty: 1,
    min_stock: 1,
    max_stock: 99,
  })
  expect(created.ok).toBeTruthy()

  await openInventory(page)
  await page.locator('[data-testid="product-inventory-tab-ledger"]').click()
  await expect(page.locator('[data-testid="inventory-ledger-tab-batch"]')).toBeVisible()

  const row = page.locator('tbody tr').first()
  await row.locator('input[type="text"]').first().fill(code)
  await page.waitForTimeout(500)
  await row.locator('li').first().click()

  const qtyInput = row.locator('input[type="number"]').first()
  await qtyInput.fill('0.5')
  await expect(qtyInput).toHaveValue('0.5')
  await page.getByRole('button', { name: /Confirmar entrada/ }).click()

  await expect.poll(() => stockOf(page, code)).toBe(11)
  const tx = await apiGet(page, `/api/inventory/transactions?q=${code}&limit=10`)
  const rowTx = (tx.body?.items || []).find(
    (item) => item.kind === 'in' && item.quantity === 0.5,
  )
  expect(rowTx).toBeTruthy()
  expect(rowTx.balance_after).toBe(11)
})

test('Compras: recibir una orden suma stock y deja entrada en Kardex', async ({ page }) => {
  await login(page)
  const before = await stockOf(page)

  const suppliersRes = await apiGet(page, '/api/suppliers')
  const suppliers = Array.isArray(suppliersRes.body) ? suppliersRes.body : []
  const supplier = suppliers[0]
    || (await apiPost(page, '/api/suppliers', { name: 'E2E Inventario Proveedor' })).body
  expect(supplier?.id).toBeTruthy()

  const poRes = await apiPost(page, '/api/purchase-orders', {
    supplier_id: supplier.id,
    supplier_name: supplier.name,
    items: [
      { code: SKU, name: 'E2E Product', brand: 'GENERAL', quantity: 10, unit_price: 50 },
    ],
  })
  expect(poRes.ok).toBeTruthy()
  const poNo = poRes.body?.po_no
  expect(poNo).toBeTruthy()

  await page.locator('[data-testid="nav-procurement"]').click()
  const poRow = page.locator('tbody tr').filter({ hasText: poNo })
  await expect(poRow).toBeVisible({ timeout: 10000 })
  await poRow.locator('[data-testid="btn-receive-order"]').click()
  await page.locator('[data-testid="btn-confirm-receive"]').click()

  await expect.poll(() => stockOf(page)).toBe(before + 10)
  const tx = await apiGet(page, `/api/inventory/transactions?q=${SKU}&limit=10`)
  const purchase = (tx.body?.items || []).find(
    (item) => item.kind === 'purchase' && item.quantity === 10,
  )
  expect(purchase).toBeTruthy()
  expect(purchase.balance_after).toBe(before + 10)
})

test('Inventario: conflicto de stock obliga a recontar y no pisa la venta', async ({ page }) => {
  await login(page)
  await openInventory(page)
  const before = await stockOf(page)
  const firstCount = before - 1

  await page.locator('[data-testid="product-inventory-tab-audit"]').click()
  const row = page.locator('[data-testid="audit-table-scroll"] tbody tr').first()
  await row.locator('input[type="text"]').first().fill(SKU)
  await page.waitForTimeout(500)
  await page.locator('[data-testid="audit-table-scroll"] li').first().click()
  await row.locator('input[type="number"]').fill(String(firstCount))
  await row.locator('input[type="text"]').last().fill('E2E conteo antes de venta')

  // 盘点开始后、提交前发生一笔并发出库：系统库存变成 before-1。
  const concurrentOut = await apiPost(page, '/api/transactions', {
    type: 'OUT',
    part_code: SKU,
    part_name: 'E2E Product',
    quantity: 1,
    unit_price: 10,
    customer_or_supplier: 'E2E conflicto de stock',
  })
  expect(concurrentOut.ok).toBeTruthy()
  await expect.poll(() => stockOf(page)).toBe(before - 1)

  await page.getByRole('button', { name: /Confirmar y Enviar Resultados/ }).click()

  // 不能把旧的实际数 9 当成新的 9 直接提交；必须清空并要求重盘。
  await expect(page.locator('[data-testid="audit-last-result"]')).toHaveCount(0)
  await expect(row.locator('input[type="number"]')).toHaveValue('')
  await expect(page.getByText(/vuelva a contar/i)).toBeVisible({ timeout: 5000 })
  expect(await stockOf(page)).toBe(before - 1)

  // 重新盘点：实际应为 before-2，提交后才允许调整。
  await row.locator('input[type="number"]').fill(String(before - 2))
  await row.locator('input[type="text"]').last().fill('E2E reconteo tras conflicto')
  await page.getByRole('button', { name: /Confirmar y Enviar Resultados/ }).click()

  await expect(page.locator('[data-testid="audit-last-result"]')).toBeVisible({ timeout: 15000 })
  await expect.poll(() => stockOf(page)).toBe(before - 2)
})

test('Historial: timestamp se muestra en hora de Caracas', async ({ page }) => {
  await login(page)
  const latest = await apiGet(page, `/api/inventory/transactions?q=${SKU}&limit=1`)
  const item = (latest.body?.items || [])[0]
  expect(item?.timestamp).toBeTruthy()
  const expectedLocal = formatVeStamp(item.timestamp)

  await openInventory(page)
  await page.locator('[data-testid="product-inventory-tab-history"]').click()
  const search = page.getByPlaceholder('Buscar producto u operación')
  await search.fill(SKU)
  await search.press('Enter')
  const row = page.locator('tbody tr').first()
  await expect(row).toBeVisible({ timeout: 10000 })
  await expect(row).toContainText(expectedLocal)
})
