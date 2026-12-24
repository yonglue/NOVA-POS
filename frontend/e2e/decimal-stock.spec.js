// 小数库存 UI 回归：Litro 单位允许小数，商品表单/详情/列表都按 3 位小数展示与保存。
import { test, expect } from './fixtures';

const USERNAME = process.env.PW_ADMIN_USER || 'admin';
const PASSWORD = process.env.PW_ADMIN_PASS;
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS');

const API_BASE = process.env.PW_API_BASE || 'http://127.0.0.1:8000';
const UNIT_NAME = 'LitroE2E';
const FIXTURE_CODE = 'TK-DECIMAL-E2E';
const POS_CODE = 'TK-DECIMAL-POS';

async function login(page) {
  await page.goto('/');
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.reload();
  await page.locator('input[type="password"]').fill(PASSWORD);
  await page.locator('form input:not([type="password"])').first().fill(USERNAME);
  await page.locator('form button[type="submit"]').click();
  await expect(page.locator('nav')).toBeVisible();
}

async function resetFixture(request, headers, part, { stock, minStock }) {
  const res = await request.put(`${API_BASE}/api/parts/${part.id}/json`, {
    headers,
    data: {
      code: part.code,
      name: part.name,
      brand: part.brand || 'GENERAL',
      category: part.category || 'Test',
      stock,
      expected_stock: part.stock,
      price: String(part.price),
      cost_price: String(part.cost_price ?? 0),
      tax_rate: String(part.tax_rate ?? 0.16),
      bin_location: part.bin_location || '',
      cross_references: part.cross_references || '',
      base_unit: part.base_unit,
      packaging_unit: part.packaging_unit || null,
      packaging_qty: part.packaging_qty || null,
      min_stock: minStock,
      max_stock: part.max_stock ?? 99,
    },
  });
  expect(res.ok()).toBeTruthy();
}

async function bindCurrentDevice(request, headers) {
  const devicesRes = await request.get(`${API_BASE}/api/pos/devices`, { headers });
  expect(devicesRes.ok()).toBeTruthy();
  const body = await devicesRes.json();
  for (const device of body.devices || []) {
    if (device.status !== 'PENDING') continue;
    const bound = await request.post(
      `${API_BASE}/api/pos/devices/${device.device_id}/bind`,
      { headers, data: { register_code: `E2E-${device.device_id}` } },
    );
    expect(bound.ok()).toBeTruthy();
  }
}

test.beforeAll(async ({ request }) => {
  const loginRes = await request.post(`${API_BASE}/api/auth/login`, {
    data: { username: USERNAME, password: PASSWORD },
  });
  expect(loginRes.ok()).toBeTruthy();
  const { access_token } = await loginRes.json();
  const headers = { Authorization: `Bearer ${access_token}` };

  const unitsRes = await request.get(`${API_BASE}/api/units`, { headers });
  expect(unitsRes.ok()).toBeTruthy();
  const units = await unitsRes.json();
  if (!units.some((unit) => unit.name === UNIT_NAME)) {
    const created = await request.post(`${API_BASE}/api/units`, {
      headers,
      data: { name: UNIT_NAME, allows_decimal: true },
    });
    expect(created.ok()).toBeTruthy();
  }

  const parts = await (await request.get(`${API_BASE}/api/parts`, { headers })).json();
  if (!parts.some((part) => part.code === FIXTURE_CODE)) {
    const created = await request.post(`${API_BASE}/api/parts/json`, {
      headers,
      data: {
        code: FIXTURE_CODE,
        name: 'Producto decimal E2E',
        brand: 'GENERAL',
        category: 'Test',
        stock: 10.5,
        price: '2.00',
        cost_price: '1.00',
        tax_rate: '0.16',
        base_unit: UNIT_NAME,
        packaging_unit: UNIT_NAME,
        packaging_qty: 1,
        min_stock: 1.25,
        max_stock: 99,
      },
    });
    expect(created.ok()).toBeTruthy();
  }

  if (!parts.some((part) => part.code === POS_CODE)) {
    const created = await request.post(`${API_BASE}/api/parts/json`, {
      headers,
      data: {
        code: POS_CODE,
        name: 'Producto POS decimal E2E',
        brand: 'GENERAL',
        category: 'Test',
        stock: 10.5,
        price: '2.00',
        cost_price: '1.00',
        tax_rate: '0.16',
        base_unit: UNIT_NAME,
        min_stock: 1,
        max_stock: 99,
      },
    });
    expect(created.ok()).toBeTruthy();
  }

  const refreshed = await (await request.get(`${API_BASE}/api/parts`, { headers })).json();
  const formPart = refreshed.find((part) => part.code === FIXTURE_CODE);
  const posPart = refreshed.find((part) => part.code === POS_CODE);
  await resetFixture(request, headers, formPart, { stock: 10.5, minStock: 1.25 });
  await resetFixture(request, headers, posPart, { stock: 10.5, minStock: 1 });
});

test('Litro 商品库存按 3 位小数展示，补货线可按小数保存', async ({ page, request }) => {
  await login(page);
  await page.locator('[data-testid="nav-parts"]').click();
  await page.locator('[data-testid="parts-search"]').fill(FIXTURE_CODE);
  await page.waitForTimeout(500);
  await page.locator(`[data-testid="part-row-${FIXTURE_CODE}"]`).first().click();

  await page.locator('[data-testid="part-edit-btn"]').click();

  // 编辑态库存是只读快照，但必须保留小数；可编辑的 Punto de reposición 用小数步进。
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('10.5');
  const minStock = page.locator('[data-testid="part-input-min-stock"]');
  await expect(minStock).toHaveValue('1.25');
  await expect(minStock).toHaveAttribute('step', '0.001');
  await minStock.fill('1.75');
  await page.locator('[data-testid="part-save-btn"]').click();
  await expect(page.locator('[data-testid="part-input-min-stock"]')).toHaveCount(0, {
    timeout: 5000,
  });

  const auth = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  const parts = await (await request.get(`${API_BASE}/api/parts`, {
    headers: { Authorization: `Bearer ${auth}` },
  })).json();
  const saved = parts.find((part) => part.code === FIXTURE_CODE);
  expect(saved.stock).toBe(10.5);
  expect(saved.min_stock).toBe(1.75);
  expect(saved.base_unit_allows_decimal).toBe(true);
});


test('POS 以 0.5 Litro 结算并部分退款 0.25 Litro', async ({ page, request }) => {
  await login(page);
  const auth = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  const headers = { Authorization: `Bearer ${auth}` };
  await bindCurrentDevice(request, headers);
  await page.reload();
  await page.locator('[data-testid="nav-pos"]').click();
  const beforeList = await (await request.get(`${API_BASE}/api/parts`, { headers })).json();
  const before = beforeList.find((part) => part.code === POS_CODE);
  expect(before.base_unit_allows_decimal).toBe(true);

  const searchInput = page.locator('[data-testid="pos-scan-input"]');
  await searchInput.fill(POS_CODE);
  await searchInput.press('Enter');

  const row = page.locator('[data-testid="cart-table"] tbody tr').first();
  await expect(row).toContainText(POS_CODE);
  const qty = row.locator('input[type="number"]').first();
  await expect(qty).toHaveAttribute('step', '0.001');
  await qty.fill('0.5');
  await qty.press('Tab');

  await page.locator('[data-testid="pos-open-checkout"]').click();
  await page.locator('[data-testid="pay-cash-usd"]').fill('1.00');
  await page.locator('[data-testid="pay-cash-usd"]').press('Tab');

  const requestPromise = page.waitForRequest(
    (req) => req.url().includes('/api/pos/orders') && req.method() === 'POST',
  );
  const responsePromise = page.waitForResponse(
    (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST',
  );
  await page.locator('[data-testid="pos-checkout-btn"]').click();

  const checkoutRequest = await requestPromise;
  expect(checkoutRequest.postDataJSON().items[0].quantity).toBe(0.5);
  const checkoutResponse = await responsePromise;
  expect(checkoutResponse.status()).toBe(200);
  const checkoutData = await checkoutResponse.json();

  const afterSaleList = await (await request.get(`${API_BASE}/api/parts`, { headers })).json();
  const afterSale = afterSaleList.find((part) => part.code === POS_CODE);
  expect(afterSale.stock).toBeCloseTo(before.stock - 0.5, 4);

  // 同一笔 0.5 L 销售，从 Historial 部分退 0.25 L。
  await expect(page.locator('[data-testid="pos-checkout-success"]')).toHaveCount(0, {
    timeout: 5000,
  });
  await page.locator('[data-testid="pos-history-btn"]').click();
  const history = page.locator('[data-testid="pos-history-modal"]').first();
  await expect(history).toBeVisible();
  await history.locator('input[placeholder*="uscar"]').first().fill(checkoutData.order_no);

  const orderCard = page.locator(
    `[data-testid="pos-history-order-${checkoutData.order_id}"]`,
  );
  await expect(orderCard).toBeVisible({ timeout: 10000 });
  await orderCard.locator('[data-testid="pos-refund-btn"]').click();

  const refundQty = page.locator('[data-testid="refund-line-qty"]').first();
  await expect(refundQty).toBeVisible();
  await expect(refundQty).toHaveAttribute('step', '0.001');
  expect(Number(await refundQty.inputValue())).toBe(0.5);
  await refundQty.fill('0.25');

  const refundPromise = page.waitForResponse(
    (res) =>
      res.url().includes(`/api/pos/orders/${checkoutData.order_id}/refund`) &&
      res.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Autorizar devolución' }).click();
  const refundResponse = await refundPromise;
  expect(refundResponse.status()).toBe(200);
  await expect(page.getByText('Productos devueltos al inventario.')).toBeVisible({
    timeout: 10000,
  });

  const afterRefundList = await (await request.get(`${API_BASE}/api/parts`, { headers })).json();
  const afterRefund = afterRefundList.find((part) => part.code === POS_CODE);
  expect(afterRefund.stock).toBeCloseTo(before.stock - 0.25, 4);
});
