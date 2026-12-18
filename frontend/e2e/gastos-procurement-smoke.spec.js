import { test, expect } from './fixtures';

/**
 * 第 2 批 C/D 冒烟：Gastos 的 X1–X8 与采购页 P1–P4 是否有运行时错误。
 * 只验证「能看见、能填、能存、能读回」，不验证每个像素。
 */

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };

async function login(page) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-reports"]')).toBeVisible();
}

test('gastos: resumen, origen, fecha, tasa y borrador', async ({ page }) => {
  const errors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text());
  });
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-expenses"]');

  // X1：四格汇总卡
  const summary = page.locator('[data-testid="expenses-summary"]');
  await expect(summary).toBeVisible();
  await expect(summary.getByText('Total del período')).toBeVisible();
  await expect(summary.getByText('Efectivo USD', { exact: true })).toBeVisible();
  await expect(summary.getByText('Efectivo Bs', { exact: true })).toBeVisible();
  await expect(summary.getByText('Pago electrónico', { exact: true })).toBeVisible();

  // X2：两个筛选
  await expect(page.locator('select[aria-label="Filtrar por categoría"]')).toBeVisible();
  await expect(page.locator('select[aria-label="Filtrar por método de pago"]')).toBeVisible();

  await page.getByRole('button', { name: 'Registrar gasto' }).first().click();
  await expect(page.getByRole('heading', { name: /nuevo gasto/i })).toBeVisible();

  // X6：日期字段默认当天
  const dateInput = page.locator('[data-testid="expense-date"]');
  await expect(dateInput).toHaveValue(/^\d{4}-\d{2}-\d{2}$/);

  await page.locator('[data-testid="expense-description"]').fill('Prueba E2E de gasto');
  await page.locator('[data-testid="expense-amount"]').fill('40');

  // X5：切 VES 才出现汇率块与折 USD 预览
  await expect(page.getByText('Tasa de Cambio (Bs/$)')).toHaveCount(0);
  await page.locator('[data-testid="expense-currency"]').selectOption('VES');
  await expect(page.getByText('Tasa de Cambio (Bs/$)')).toBeVisible();
  await expect(page.getByText('Equivale a')).toBeVisible();
  await page.locator('[data-testid="expense-rate"]').fill('40');

  // X7：抽屉归属勾选框默认不勾
  const payFromShift = page.locator('[data-testid="expense-pay-from-shift"]');
  await expect(payFromShift).not.toBeChecked();
  await payFromShift.check();

  // X8：凭证区默认折叠，展开后能填
  await expect(page.getByText('Comprobante y datos de respaldo')).toBeVisible();
  await expect(page.locator('[data-testid="expense-receipt-upload"]')).toHaveCount(0);
  await page.getByText('Comprobante y datos de respaldo').click();
  await expect(page.locator('[data-testid="expense-receipt-upload"]')).toBeVisible();

  await page.locator('[data-testid="expense-save"]').click();

  // 存完回到列表：行出现，且 Origen 列给出了归属判断。
  // e2e 库里的 admin 没开班，所以即使勾了「从抽屉付」也只能落到公司账户 ——
  // 这是有意的降级，勾选真能挂班次由 pytest 的 test_pay_from_shift_links_open_shift 覆盖。
  await expect(page.getByText('Prueba E2E de gasto')).toBeVisible();
  await expect(page.getByText('Cuenta de la empresa').first()).toBeVisible();

  expect(errors, errors.join('\n')).toEqual([]);
});

test('compra: detalle abre como modal centrado y cierra con ESC', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-procurement"]');
  await page.getByRole('tab', { name: 'Historial' }).click();

  const row = page.locator('tbody tr').filter({ hasText: 'E2E-PO-001' }).first();
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: 'Detalle' }).click();

  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText('E2E-PO-001').first()).toBeVisible();
  await expect(dialog.getByText('Proveedor', { exact: true })).toBeVisible();

  const box = await dialog.boundingBox();
  expect(box.width).toBeLessThanOrEqual(1366 - 32);

  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  expect(errors, errors.join('\n')).toEqual([]);
});

test('proveedor: detalle, edición y aviso de cambios sin guardar', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-procurement"]');
  await page.getByRole('tab', { name: 'Proveedores' }).click();

  const row = page.locator('tbody tr').filter({ hasText: 'E2E Proveedor Reportes' }).first();
  await expect(row).toBeVisible();
  await row.getByText('E2E Proveedor Reportes').click();

  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText('E2E Proveedor Reportes').first()).toBeVisible();
  await expect(dialog.locator('footer').getByRole('button', { name: 'Cerrar' })).toBeVisible();

  await dialog.getByRole('button', { name: 'Editar' }).click();
  await expect(dialog.getByRole('heading', { name: /editar proveedor/i })).toBeVisible();
  await dialog.locator('input').first().fill('E2E Proveedor Reportes Editado');
  await page.keyboard.press('Escape');

  await expect(page.getByRole('heading', { name: 'Cambios sin guardar' })).toBeVisible();
  await page.getByRole('button', { name: 'Salir sin guardar' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(errors, errors.join('\n')).toEqual([]);
});

test('proveedor: alta cierra el modal sin pedir descartar cambios', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-procurement"]');
  await page.getByRole('tab', { name: 'Proveedores' }).click();
  await page.getByRole('button', { name: 'Nuevo Proveedor' }).click();

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: /nuevo proveedor/i })).toBeVisible();
  await dialog.locator('input').first().fill('E2E Proveedor Alta Modal');
  await dialog.getByRole('button', { name: 'Guardar' }).click();

  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByText('E2E Proveedor Alta Modal').first()).toBeVisible();
  expect(errors, errors.join('\n')).toEqual([]);
});

test('proveedor: pago abre en modal y cancelar vuelve al detalle', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-procurement"]');
  await page.getByRole('tab', { name: 'Proveedores' }).click();

  const row = page.locator('tbody tr').filter({ hasText: 'E2E Proveedor Reportes' }).first();
  await row.getByText('E2E Proveedor Reportes').click();

  const dialog = page.getByRole('dialog');
  await dialog.locator('footer').getByRole('button', { name: 'Pagar' }).click();
  await expect(dialog.getByRole('heading', { name: /pago a proveedor/i })).toBeVisible();
  await expect(dialog.getByText('E2E-PO-001')).toBeVisible();

  await dialog.getByRole('button', { name: 'Cancelar' }).click();
  await expect(dialog.getByRole('heading', { name: 'E2E Proveedor Reportes' })).toBeVisible();
  await dialog.getByRole('button', { name: 'Cerrar' }).last().click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(errors, errors.join('\n')).toEqual([]);
});

test('proveedores: resumen de deuda y filtro', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-procurement"]');
  await page.getByRole('tab', { name: 'Proveedores' }).click().catch(async () => {
    await page.getByText('Proveedores', { exact: true }).first().click();
  });

  // P3：三格应付汇总
  await expect(page.getByText('Total por pagar')).toBeVisible();
  await expect(page.getByText('Proveedores con deuda')).toBeVisible();
  await expect(page.getByText('Vencido', { exact: true })).toBeVisible();

  const filter = page.locator('[data-testid="filter-suppliers-with-debt"]');
  await expect(filter).toBeVisible();
  await filter.click();
  await expect(filter).toHaveAttribute('aria-pressed', 'true');
  await filter.click();
  await expect(filter).toHaveAttribute('aria-pressed', 'false');

  // P1/P2：订单列表区分到货与付款，且能行内发起付款
  await page.getByRole('tab', { name: 'Órdenes de compra' }).click();
  await expect(page.getByRole('columnheader', { name: 'Entrega' })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'Pago' })).toBeVisible();

  // 种子里的采购单可能已收货，Pendientes 为空时去 Historial 找
  const payBtn = page.locator('[data-testid="btn-pay-order"]').first();
  if ((await payBtn.count()) === 0) {
    await page.getByRole('tab', { name: 'Historial' }).click();
  }
  await expect(page.getByText('Sin pagar').first()).toBeVisible();
  await expect(payBtn).toBeVisible();
  await expect(page.getByText(/Saldo \$/).first()).toBeVisible();

  await payBtn.click();
  await expect(page.getByRole('heading', { name: /pago al proveedor/i })).toBeVisible();
  await expect(page.getByText('Deuda total')).toBeVisible();
  await expect(page.getByText('Saldo de esta orden')).toBeVisible();


  expect(errors, errors.join('\n')).toEqual([]);
});
