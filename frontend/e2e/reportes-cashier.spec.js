import { test, expect } from '@playwright/test';

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };
const CASHIER = { user: 'e2e_report_cashier', pass: 'E2eCashier2026' };
const CASHIER2 = { user: 'e2e_report_cashier2', pass: 'E2eCashier2_2026' };
const CASHIER3 = { user: 'e2e_report_cashier3', pass: 'E2eCashier3_2026' };
const CASHIER4 = { user: 'e2e_report_cashier4', pass: 'E2eCashier4_2026' };
const MANAGER = { user: 'e2e_shift_manager', pass: 'E2eShiftManager2026' };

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

async function login(page, account, { pos = false } = {}) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(account.user);
  await inputs.nth(1).fill(account.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  if (pos) {
    await expect(page.locator('[data-testid="pos-shift-btn"]')).toBeVisible();
  } else {
    await expect(page.locator('[data-testid="nav-reports"]')).toBeVisible();
    await page.click('[data-testid="nav-reports"]');
    await expect(page.locator('[data-testid="report-tab-sales"]')).toBeVisible();
  }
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

async function expectModalContract(page, minWidth, maxWidth) {
  const dialog = page.locator('.erp-modal-content:visible').last();
  await expect(dialog).toBeVisible();
  await page.waitForTimeout(250);
  const dialogBox = await dialog.boundingBox();
  expect(Math.round(dialogBox.width)).toBeGreaterThanOrEqual(minWidth);
  expect(Math.round(dialogBox.width)).toBeLessThanOrEqual(maxWidth);

  const footer = dialog.locator('footer');
  const action = footer.getByRole('button').last();
  await expect(action).toBeVisible();
  const footerBox = await footer.boundingBox();
  const actionBox = await action.boundingBox();
  expect(Math.round(footerBox.x + footerBox.width - actionBox.x - actionBox.width)).toBeLessThanOrEqual(25);
  await expect(action).toHaveCSS('height', '40px');
  await expect(dialog.locator('button[aria-label="Cerrar"]')).not.toBeFocused();
  return Math.round(dialogBox.width);
}

test.describe('Reportes 精简模块筛选、钻取、导出与收银闭环', () => {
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
    await expect(dialog).toContainText(/Documentos Pendientes|Detalle/);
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

  test('收银员：只有 pos 权限也能看本人班次、逐笔流水并打印', async ({ page }) => {
    const failures = [];
    page.on('response', (res) => { if (res.status() >= 400) failures.push([res.status(), res.url()]); });
    await login(page, CASHIER, { pos: true });
    expect(await page.locator('[data-testid="nav-reports"]').count()).toBe(0);
    expect(await page.locator('text=Permiso denegado').count()).toBe(0);

    await page.click('[data-testid="pos-shift-btn"]');
    await expect(page.getByRole('tab', { name: 'Turno actual', exact: true })).toBeVisible();
    await page.getByRole('tab', { name: 'Mis turnos', exact: true }).click();
    const rows = page.locator('table').last().locator('tbody tr');
    await expect(rows).toHaveCount(1);
    await expect(rows.first()).toContainText('Cerrado');
    await rows.first().getByRole('button', { name: 'Ver flujo' }).click();
    await expect(page.locator('body')).toContainText('E2E Cliente Reportes');
    await expect(page.getByRole('button', { name: 'Imprimir flujo' })).toBeVisible();

    const pdf = page.waitForResponse((res) => res.url().includes('/flow.pdf') && res.status() === 200);
    await page.getByRole('button', { name: 'Imprimir flujo' }).click();
    await pdf;
    expect(failures.filter(([s]) => s === 403)).toEqual([]);
  });

  test('两个收银员各自开班：一人已关班，另一人仍显示自己的进行中钱箱', async ({ page }) => {
    await login(page, CASHIER2, { pos: true });
    await page.click('[data-testid="pos-shift-btn"]');
    await expect(page.locator('body')).toContainText('Caja abierta');
    await page.getByRole('tab', { name: 'Mis turnos', exact: true }).click();
    await expect(page.locator('table').last().locator('tbody tr')).toHaveCount(1);
    await expect(page.locator('table').last().locator('tbody tr').first()).toContainText('Abierto');
    await expect(page.locator('body')).not.toContainText('E2E Cliente Reportes');
  });

  test('自动开班：第一笔销售后标记备用金待补，补录前不能关班', async ({ page }) => {
    await login(page, CASHIER3, { pos: true });
    await expect(page.locator('[data-testid="pos-shift-pending-dot"]')).toHaveCount(0);

    const result = await page.evaluate(async () => {
      const token = sessionStorage.getItem('tostiyk_token');
      const res = await fetch('/api/pos/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          client_name: 'Consumidor final',
          payment_method: 'Cash_USD',
          payment_splits: { cashUsd: 10, cardPos: 0, pagoMovil: 0, cashBs: 0 },
          request_id: 'e2e-auto-open-001',
          items: [{ oem: 'E2E-RPT-001', name: 'E2E PART', brand: 'E2E', quantity: 1, price: 10 }],
        }),
      });
      return { status: res.status, body: await res.text() };
    });
    expect(result.status, result.body).toBe(200);

    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.locator('[data-testid="pos-shift-btn"]')).toBeVisible();
    await expect(page.locator('[data-testid="pos-shift-pending-dot"]')).toBeVisible();
    await page.click('[data-testid="pos-shift-btn"]');

    await expect(page.locator('[data-testid="shift-float-pending"]')).toBeVisible();
    await expect(page.locator('body')).toContainText('Caja abierta · fondo pendiente');
    await expect(page.getByRole('button', { name: 'Confirmar y cerrar caja' })).toBeDisabled();

    await page.getByRole('button', { name: 'Registrar fondo', exact: true }).click();
    await expect(page.locator('[data-testid="shift-float-pending"]')).toHaveCount(0);
    await expect(page.locator('body')).toContainText('Caja abierta');
    await expect(page.locator('[data-testid="pos-shift-pending-dot"]')).toHaveCount(0);
  });

  test('管理员代开班：只开给指定收银员，期初由管理员录入并可代关', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="nav-cash_register"]');
    const cashierSelect = page.locator('[data-testid="admin-proxy-cashier-select"]');
    await expect(cashierSelect).toBeVisible();
    const cashier4Option = cashierSelect.locator('option').filter({ hasText: CASHIER4.user });
    await cashierSelect.selectOption(await cashier4Option.getAttribute('value'));
    await page.locator('[data-testid="admin-proxy-opening-usd"]').fill('7');
    await page.locator('[data-testid="admin-proxy-opening-bs"]').fill('0');

    const openResponse = page.waitForResponse(
      (res) => res.url().includes('/api/pos/shifts/open-proxy') && res.request().method() === 'POST',
    );
    await page.click('[data-testid="admin-proxy-open-btn"]');
    const opened = await (await openResponse).json();
    expect(opened.shift.operator).toBe(CASHIER4.user);
    expect(opened.shift.opened_by).toBe(ADMIN.user);
    expect(opened.shift.opening_float_pending).toBe(false);
    expect(opened.shift.opening_float_usd).toBe(7);
    await expect(page.locator('body')).toContainText(`Turno de ${CASHIER4.user}`);

    await page.getByRole('button', { name: 'Usar sistema', exact: true }).click();
    await expect(page.locator('body')).toContainText('Cuadrado');
    const closeResponse = page.waitForResponse(
      (res) => res.url().includes(`/api/pos/shifts/${opened.shift.id}/close`) && res.request().method() === 'POST',
    );
    await page.getByRole('button', { name: /Confirmar y Cerrar Caja/i }).click();
    const closed = await (await closeResponse).json();
    expect(closed.shift.operator).toBe(CASHIER4.user);
    expect(closed.shift.closed_by).toBe(ADMIN.user);
    expect(closed.difference_usd).toBe(0);
  });

  test('管理员后台代管：选中收银员钱箱补备用金，归属人不变', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="nav-cash_register"]');
    const selector = page.locator('[data-testid="admin-open-shift-select"]');
    await expect(selector).toBeVisible();

    const cashier2Option = selector.locator('option').filter({ hasText: 'e2e_report_cashier2' });
    const cashier2Value = await cashier2Option.getAttribute('value');
    await selector.selectOption(cashier2Value);
    await expect(page.locator('body')).toContainText('Turno de e2e_report_cashier2');

    await page.locator('[data-testid="admin-shift-opening-usd"]').fill('6');
    const updateResponse = page.waitForResponse(
      (res) => res.url().includes('/opening-float') && res.request().method() === 'POST',
    );
    await page.getByRole('button', { name: 'Actualizar fondo', exact: true }).click();
    const updated = await (await updateResponse).json();
    expect(updated.shift.opening_float_usd).toBe(6);
    expect(updated.summary.summary.opening_float_usd).toBe(6);
    await expect(page.locator('body')).toContainText('Fondo actualizado');
    await expect(page.locator('body')).toContainText('Turno de e2e_report_cashier2');
    await expect(selector).toHaveValue(cashier2Value);
  });

  test('POS 弹窗合同：统一宽度、页脚右对齐、关闭按钮不抢焦点', async ({ page }) => {
    const widths = [];
    await login(page, CASHIER2, { pos: true });

    await page.click('[data-testid="pos-shift-btn"]');
    widths.push(await expectModalContract(page, 920, 1000));
    await page.keyboard.press('Escape');
    await expect(page.locator('.erp-modal-content:visible')).toHaveCount(0);

    await page.click('[data-testid="pos-history-btn"]');
    widths.push(await expectModalContract(page, 920, 1000));
    await page.keyboard.press('Escape');
    await expect(page.locator('.erp-modal-content:visible')).toHaveCount(0);

    await page.locator('button[title*="Atajos"]').click();
    widths.push(await expectModalContract(page, 920, 1000));
    await page.keyboard.press('Escape');
    await expect(page.locator('.erp-modal-content:visible')).toHaveCount(0);

    // Vencidas 只在 Mayor 批发视图出现；Detal 零售界面不应暴露应收弹窗
    await expect(page.locator('[data-testid="pos-overdue-btn"]')).toHaveCount(0);
    await page.click('[data-testid="pos-exit-btn"]');
    await page.getByRole('button', { name: 'Volver al Inicio' }).click();
    await expect(page.locator('[data-testid="nav-pos_mayor"]')).toBeVisible();
    await expect(page.locator('[data-testid="home-pos-mayor"]')).toBeVisible();
    await page.click('[data-testid="home-pos-mayor"]');
    await expect(page.locator('[data-testid="pos-wholesale-view"]')).toBeVisible();
    await page.click('[data-testid="pos-overdue-btn"]');
    widths.push(await expectModalContract(page, 920, 1000));
    expect(new Set(widths).size).toBe(1);
  });

  test('只有 shift:manage 的经理：能独立进入 Caja 并读取他人钱箱', async ({ page }) => {
    await page.goto('/', { waitUntil: 'networkidle' });
    const inputs = page.locator('form input');
    await inputs.nth(0).fill(MANAGER.user);
    await inputs.nth(1).fill(MANAGER.pass);
    await page.getByRole('button', { name: 'Iniciar Sesión' }).click();

    await expect(page.locator('[data-testid="nav-cash_register"]')).toBeVisible();
    await page.click('[data-testid="nav-cash_register"]');
    const selector = page.locator('[data-testid="admin-open-shift-select"]');
    await expect(selector).toBeVisible();
    const cashier2Option = selector.locator('option').filter({ hasText: 'e2e_report_cashier2' });
    const shiftId = await cashier2Option.getAttribute('value');
    await selector.selectOption(shiftId);
    await expect(page.locator('body')).toContainText('Turno de e2e_report_cashier2');
    await expect(page.locator('body')).toContainText('Conteo Físico');
    await expect(page.locator('body')).not.toContainText('Permiso denegado');
  });

  test('管理员后台代关：逐渠道盘点、执行人留痕、钱箱归属收银员', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="nav-cash_register"]');
    const selector = page.locator('[data-testid="admin-open-shift-select"]');
    const cashier2Option = selector.locator('option').filter({ hasText: 'e2e_report_cashier2' });
    const shiftId = await cashier2Option.getAttribute('value');
    await selector.selectOption(shiftId);
    await expect(page.locator('body')).toContainText('Turno de e2e_report_cashier2');

    // 逐渠道确认盘点；本班次无销售，用系统理论值核对，差额必须为 0。
    await page.getByRole('button', { name: 'Usar sistema', exact: true }).click();
    await expect(page.locator('body')).toContainText('Cuadrado');
    const closeResponse = page.waitForResponse(
      (res) => res.url().includes(`/api/pos/shifts/${shiftId}/close`) && res.request().method() === 'POST',
    );
    await page.getByRole('button', { name: /Confirmar y Cerrar Caja/i }).click();
    const response = await closeResponse;
    expect(response.status()).toBe(200);
    const closed = await response.json();
    expect(closed.shift.operator).toBe('e2e_report_cashier2');
    expect(closed.shift.closed_by).toBe('e2e_report_admin');
    expect(closed.difference_usd).toBe(0);

    await expect(page.locator('body')).toContainText('Acta de Cierre de Caja');
    await expect(selector.locator(`option[value="${shiftId}"]`)).toHaveCount(0);
  });

  test('日汇总 ACTA：有 OPEN 时禁止，全部关班后生成一张日汇总', async ({ page }) => {
    await login(page, ADMIN);
    await page.click('[data-testid="nav-cash_register"]');
    await page.getByRole('tab', { name: 'Cierre Diario' }).click();
    await page.locator('[data-testid="daily-close-refresh"]').click();

    await expect(page.locator('[data-testid="daily-open-warning"]')).toBeVisible();
    await expect(page.locator('[data-testid="daily-close-generate"]')).toBeDisabled();

    await page.getByRole('tab', { name: 'Caja / Turno' }).click();
    const selector = page.locator('[data-testid="admin-open-shift-select"]');
    const openOptionValues = await selector.locator('option').evaluateAll((options) =>
      options.filter((option) => !option.disabled && option.value).map((option) => option.value),
    );
    const shiftId = openOptionValues[0];
    await selector.selectOption(shiftId);
    await page.getByRole('button', { name: 'Usar sistema', exact: true }).click();
    await expect(page.locator('body')).toContainText('Cuadrado');
    const closeResponse = page.waitForResponse(
      (res) => res.url().includes(`/api/pos/shifts/${shiftId}/close`) && res.request().method() === 'POST',
    );
    await page.getByRole('button', { name: /Confirmar y Cerrar Caja/i }).click();
    expect((await closeResponse).status()).toBe(200);
    await expect(page.locator('body')).toContainText('Acta de Cierre de Caja');
    await page.locator('[role="dialog"]').getByRole('button', { name: 'Cerrar' }).click();
    await expect(page.locator('[role="dialog"]')).toHaveCount(0);

    await page.getByRole('tab', { name: 'Cierre Diario' }).click();
    await page.locator('[data-testid="daily-close-refresh"]').click();
    await expect(page.locator('[data-testid="daily-open-warning"]')).toHaveCount(0);
    const dayResponse = page.waitForResponse(
      (res) => res.url().includes('/api/pos/day-close?date=') && res.request().method() === 'POST',
    );
    await expect(page.locator('[data-testid="daily-close-generate"]')).toBeEnabled();
    await page.locator('[data-testid="daily-close-generate"]').click();
    const day = await (await dayResponse).json();
    expect(day.closed_shift_count).toBeGreaterThanOrEqual(2);
    expect(day.difference_usd).toBe(0);
    await expect(page.locator('body')).toContainText('ACTA de Cierre Diario');
  });
});
