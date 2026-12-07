import { test, expect } from '@playwright/test';

/**
 * 第 4 批冒烟：开支作废链路 + 审计详情显示变更前后。
 * 后端逻辑由 tests/test_batch4_data_layer.py 覆盖，这里只验证界面上点得通。
 */

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };

async function login(page) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-expenses"]')).toBeVisible();
}

test('gastos: anular pide motivo y saca el gasto de la lista', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-expenses"]');

  const description = `Gasto a anular ${Date.now()}`;
  await page.getByRole('button', { name: 'Registrar gasto' }).first().click();
  await page.locator('[data-testid="expense-description"]').fill(description);
  await page.locator('[data-testid="expense-amount"]').fill('18');
  await page.locator('[data-testid="expense-save"]').click();
  await expect(page.getByText(description)).toBeVisible();

  // 行内作废按钮
  const row = page.locator('tr', { hasText: description });
  await row.locator('button[data-testid^="void-expense-"]').click();

  // 弹窗要求写原因：空原因时确认按钮不可点
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: 'Anular gasto' })).toBeVisible();
  const confirm = dialog.locator('[data-testid="expense-void-confirm"]');
  await expect(confirm).toBeDisabled();

  await dialog.locator('[data-testid="expense-void-reason"]').fill('Cargado dos veces');
  await expect(confirm).toBeEnabled();
  await confirm.click();

  // 列表里应该看不到了（默认只返回有效记录）
  await expect(page.getByText(description)).toHaveCount(0);
  expect(errors, errors.join('\n')).toEqual([]);
});

test('auditoria: la fila de anulación abre detalle con antes/después', async ({ page }) => {
  await login(page);

  // 先造一条作废记录
  await page.click('[data-testid="nav-expenses"]');
  const description = `Gasto auditoría ${Date.now()}`;
  await page.getByRole('button', { name: 'Registrar gasto' }).first().click();
  await page.locator('[data-testid="expense-description"]').fill(description);
  await page.locator('[data-testid="expense-amount"]').fill('7');
  await page.locator('[data-testid="expense-save"]').click();
  await expect(page.getByText(description)).toBeVisible();

  const row = page.locator('tr', { hasText: description });
  await row.locator('button[data-testid^="void-expense-"]').click();
  const dialog = page.getByRole('dialog');
  await dialog.locator('[data-testid="expense-void-reason"]').fill('Prueba de auditoría');
  await dialog.locator('[data-testid="expense-void-confirm"]').click();
  await expect(page.getByText(description)).toHaveCount(0);

  // 审计页：最新一条就是刚才的作废
  await page.click('[data-testid="nav-audit_logs"]');
  await expect(page.locator('[data-testid^="audit-open-"]').first()).toBeVisible();
  await page.locator('[data-testid^="audit-open-"]').first().click();

  const drawer = page.getByRole('dialog');
  await expect(drawer.getByRole('heading', { name: 'Detalle de auditoría' })).toBeVisible();
  // 变更前后表头与字段
  await expect(drawer.getByText('Antes', { exact: true })).toBeVisible();
  await expect(drawer.getByText('Después', { exact: true })).toBeVisible();
  await expect(drawer.getByText('voided', { exact: true })).toBeVisible();
  await expect(drawer.getByText('true', { exact: true })).toBeVisible();
});
