import { test, expect } from '@playwright/test';

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };

const SECTIONS = [
  ['purchases', 'Compras'],
  ['cartera', 'Cartera'],
  ['summary', 'Resumen'],
];

const ALL_TABS = [
  ['summary', 'Resumen'],
  ['sales', 'Ventas'],
  ['sales_book', 'Libro de Ventas'],
  ['purchases_book', 'Libro de Compras'],
  ['vat_summary', 'Resumen IVA'],
  ['purchases', 'Compras'],
  ['cartera', 'Cartera'],
];

async function login(page, account) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(account.user);
  await inputs.nth(1).fill(account.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-reports"]')).toBeVisible();
  await page.click('[data-testid="nav-reports"]');
  await expect(page.locator('[data-testid="report-tab-sales"]')).toBeVisible();
}

async function exportCurrent(page, name) {
  await page.getByRole('button', { name: 'Exportar actual', exact: true }).click();
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: 'Exportar', exact: true }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(new RegExp(name === 'summary' ? 'summary' : name, 'i'));
  const path = await download.path();
  expect(path).toBeTruthy();
}

async function expectNoJson(page) {
  const body = await page.locator('body').innerText();
  expect(body).not.toContain('{"es"');
  expect(body).not.toContain('[object Object]');
  expect(body).not.toContain('undefined');
}

async function visibleDialog(page) {
  await page.waitForTimeout(400);
  const base = page.locator('.erp-modal-content:visible');
  if (await base.count()) return base.last();
  return page.locator('.fixed.inset-0:visible').last();
}

async function closeModal(page, dialog) {
  await dialog.getByRole('button', { name: 'Cerrar' }).first().click();
  await expect(page.locator('.erp-modal-content:visible')).toHaveCount(0);
}

test.describe('Reportes 精简模块筛选、钻取与导出', () => {
  test('Ventas：销售员行钻取到商品明细并导出', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="report-tab-sales"]');
    await page.click('[data-testid="report-subtab-sellers"]');
    await expect(page.locator('table tbody tr').first()).toBeVisible();
    const body = await page.locator('body').innerText();
    expect(body).toContain('Todos los vendedores');
    await page.locator('table tbody tr').first().click();
    await expect(page.locator('body')).toContainText('Transacciones por producto');
    await expect(page.locator('table tbody tr').first()).toBeVisible();
    await exportCurrent(page, 'sales');
  });

  test('Libro de Ventas：发票行、RIF 列与 XLSX 导出', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="report-tab-sales_book"]');
    await expect(page.locator('[data-testid="report-tab-sales_book"]')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('table tbody tr').first()).toBeVisible();
    await expect(page.locator('table')).toContainText('RIF / C.I.');
    await expect(page.locator('table')).toContainText('E2E Cliente Reportes');
    await exportCurrent(page, 'sales_book');
  });

  test('Resumen IVA：销售与采购 IVA 按月汇总并导出', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="report-tab-vat_summary"]');
    await expect(page.locator('[data-testid="report-tab-vat_summary"]')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('table')).toContainText('IVA Ventas (USD)');
    await expect(page.locator('table')).toContainText('IVA Compras (USD)');
    await expect(page.locator('table tbody tr').first()).toBeVisible();
    await exportCurrent(page, 'vat_summary');
  });

  test('Libro de Compras：IVA、供应商 RIF 与 XLSX 导出', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="report-tab-purchases_book"]');
    await expect(page.locator('[data-testid="report-tab-purchases_book"]')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('table')).toContainText('FAC-E2E-001');
    await expect(page.locator('table')).toContainText('E2E Proveedor Reportes');
    await expect(page.locator('table')).toContainText('J-40123456-7');
    await expect(page.locator('table')).toContainText('IVA (USD)');
    await exportCurrent(page, 'purchases_book');
  });

  test('其余报表：采购与往来账筛选、行钻取弹窗、导出正常', async ({ page }) => {
    await login(page, ADMIN);
    const drill = {
      purchases: /Detalle de orden de compra/,
      cartera: /Estado de cuenta histórico/,
    };

    for (const [section] of SECTIONS) {
      await page.click(`[data-testid="report-tab-${section}"]`);
      await page.waitForTimeout(500);
      await expectNoJson(page);
      if (section === 'summary') {
        await exportCurrent(page, 'summary');
        const rows = page.locator('table tbody tr');
        await expect(rows.first()).toBeVisible();
        continue;
      }

      const rows = page.locator('table tbody tr');
      await expect(rows.first()).toBeVisible();
      await expect(rows.first()).not.toContainText('Sin registros');
      await rows.first().click();
      const dialog = await visibleDialog(page);
      await expect(dialog).toBeVisible();
      const text = await dialog.innerText();
      expect(text.trim().length).toBeGreaterThan(0);
      if (drill[section]) expect(text).toMatch(drill[section]);
      await closeModal(page, dialog);
      await exportCurrent(page, section === 'cartera' ? 'clients' : section);
    }
  });

  test('Cartera：应收账款与应付账款两个子页签均可钻取', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="report-tab-cartera"]');
    await expect(page.locator('[data-testid="report-subtab-clients"]')).toBeVisible();
    await expect(page.locator('[data-testid="report-subtab-suppliers"]')).toBeVisible();

    await page.click('[data-testid="report-subtab-clients"]');
    await page.locator('table tbody tr').first().click();
    let dialog = await visibleDialog(page);
    await expect(dialog).toContainText('Estado de cuenta histórico');
    await closeModal(page, dialog);

    await page.click('[data-testid="report-subtab-suppliers"]');
    await page.locator('table tbody tr').first().click();
    dialog = await visibleDialog(page);
    await expect(dialog).toContainText(/Documentos pendientes|Detalle/i);
    await closeModal(page, dialog);
  });

  test('西/中/英切换：7 个一级页签标签与筛选无 JSON 泄漏', async ({ page }) => {
    await login(page, ADMIN);
    const TABS = {
      zh: { summary: '汇总', sales: '销售', sales_book: '销售台账', purchases_book: '采购台账', vat_summary: 'IVA 汇总', purchases: '采购', cartera: '往来账' },
      en: { summary: 'Summary', sales: 'Sales', sales_book: 'Sales Book', purchases_book: 'Purchases Book', vat_summary: 'VAT Summary', purchases: 'Purchases', cartera: 'Receivables / Payables' },
    };
    for (const lang of ['zh', 'en']) {
      await page.click(`[data-testid="lang-${lang}"]`);
      for (const [section] of ALL_TABS) {
        await page.click(`[data-testid="report-tab-${section}"]`);
        await page.waitForTimeout(300);
        await expect(page.locator(`[data-testid="report-tab-${section}"]`)).toContainText(TABS[lang][section]);
        await expectNoJson(page);
      }
    }
  });

});
