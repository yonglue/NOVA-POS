import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')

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

async function addItem(page) {
  const searchInput = page.locator('[data-testid="pos-scan-input"]')
  await searchInput.fill('TK-12345')
  await searchInput.press('Enter')
  await expect(page.locator('[data-testid="cart-table"] tbody tr').first()).toContainText('TEST PART')
  await page.waitForTimeout(1200)
}

function collectInvoiceCalls(page) {
  const calls = []
  page.on('request', (request) => {
    if (
      request.method() === 'POST' &&
      request.url().includes('/api/fiscal/orders/') &&
      request.url().endsWith('/invoice')
    ) {
      calls.push(request.url())
    }
  })
  return calls
}

async function fillCashUsd(page) {
  const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]')
  await expect(checkoutBtn).toBeVisible()
  const cashUsd = page.locator('[data-testid="pay-cash-usd"]')
  if (await cashUsd.isVisible()) {
    await cashUsd.fill('1000')
    await page.keyboard.press('Tab')
    await page.waitForTimeout(400)
  }
  await expect(checkoutBtn).toBeEnabled({ timeout: 10_000 })
}

async function fillCardWithReference(page) {
  const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]')
  await expect(checkoutBtn).toBeVisible()

  // 默认会把整单放进 Card POS；若被清空，用 F1 + 空格补足。
  const cardInput = page.locator('input[data-channel="cardPos"]')
  const cardValue = (await cardInput.inputValue()).trim()
  if (!cardValue || /^[0.,]*$/.test(cardValue)) {
    await cardInput.focus()
    await page.keyboard.press('Space')
    await page.waitForTimeout(300)
  }

  // 参考号选填；这里仍填一笔，验证会原样落库。
  const reference = page.locator('[data-testid="pay-reference"]')
  await expect(reference).toBeVisible()
  await reference.fill('E2E-0001')
  await expect(reference).toHaveValue('E2E-0001')

  await expect(checkoutBtn).toBeEnabled({ timeout: 10_000 })
}

test.describe('税控入口边界（v5）', () => {
  test.beforeEach(async ({ page }) => {
    await login(page)
  })

  test('Detal 结账只开内部单，不请求税控开票', async ({ page }) => {
    const invoiceCalls = collectInvoiceCalls(page)

    await page.locator('[data-testid="nav-pos"]').click()
    await addItem(page)
    await page.locator('[data-testid="pos-open-checkout"]').click()
    await fillCashUsd(page)

    const orderResponse = page.waitForResponse(
      (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST',
      { timeout: 15_000 },
    )
    await page.locator('[data-testid="pos-checkout-btn"]').click()
    const orderRes = await orderResponse
    expect(orderRes.status()).toBe(200)

    await page.waitForTimeout(800)
    expect(invoiceCalls).toHaveLength(0)
  })

  test('Facturación 缺建档客户时就地报错，不显示处理中遮罩', async ({ page }) => {
    let orderCalls = 0;
    page.on('request', (request) => {
      if (request.method() === 'POST' && request.url().includes('/api/pos/orders')) {
        orderCalls += 1;
      }
    });

    await page.locator('[data-testid="nav-fiscal"]').click();
    await addItem(page);
    await page.locator('[data-testid="pos-open-checkout"]').click();
    await fillCardWithReference(page);

    const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]');
    await checkoutBtn.click();

    const inlineError = page.locator('[data-testid="pos-checkout-error"]');
    await expect(inlineError).toBeVisible();
    await expect(inlineError).toContainText('Seleccione un cliente registrado');
    await expect(page.locator('[data-testid="pos-checkout-processing"]')).toHaveCount(0);
    await expect(page.locator('[data-testid="pos-checkout-success"]')).toHaveCount(0);
    await expect(checkoutBtn).toBeVisible();
    expect(orderCalls).toBe(0);
  });

  test('Facturación 税务汇总使用大字号', async ({ page }) => {
    await page.locator('[data-testid="nav-fiscal"]').click();
    await addItem(page);
    await page.locator('[data-testid="pos-open-checkout"]').click();

    const summary = page.locator('[data-testid="pos-fiscal-summary"]');
    await expect(summary).toBeVisible();
    const sizes = await summary.evaluate((el) => {
      const label = el.querySelector("span");
      const value = el.querySelector("span.font-mono");
      return {
        label: parseFloat(getComputedStyle(label).fontSize),
        value: parseFloat(getComputedStyle(value).fontSize),
      };
    });
    expect(sizes.label).toBeGreaterThanOrEqual(13);
    expect(sizes.value).toBeGreaterThanOrEqual(17);
  });

  test('Facturación 结账调用税控开票', async ({ page }) => {
    const invoiceCalls = collectInvoiceCalls(page)

    await page.locator('[data-testid="nav-fiscal"]').click()
    await addItem(page)

    // F3 打开客户选择器，选建档客户（税控单不再允许散客）。
    await page.keyboard.press('F3')
    await expect(page.getByRole('heading', { name: 'Seleccionar cliente' })).toBeVisible()
    await page
      .locator('[data-testid^="pos-client-item-"]')
      .filter({ hasText: 'elias' })
      .first()
      .click()
    await expect(page.getByRole('heading', { name: 'Seleccionar cliente' })).toBeHidden()

    await page.locator('[data-testid="pos-open-checkout"]').click()
    const checkoutBtn = page.locator('[data-testid="pos-checkout-btn"]')
    await expect(checkoutBtn).toBeVisible({ timeout: 10_000 })
    await fillCardWithReference(page)

    const orderResponse = page.waitForResponse(
      (res) => res.url().includes('/api/pos/orders') && res.request().method() === 'POST',
      { timeout: 15_000 },
    )
    const invoiceResponse = page.waitForResponse(
      (res) =>
        res.url().includes('/api/fiscal/orders/') &&
        res.url().endsWith('/invoice') &&
        res.request().method() === 'POST',
      { timeout: 15_000 },
    )

    await page.locator('[data-testid="pos-checkout-btn"]').click()

    const orderRes = await orderResponse
    expect(orderRes.status()).toBe(200)
    const invoiceRes = await invoiceResponse
    expect(invoiceRes.status()).toBe(200)
    expect(invoiceCalls).toHaveLength(1)
  })
})