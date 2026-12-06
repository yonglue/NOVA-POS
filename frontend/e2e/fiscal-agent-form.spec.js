import { test, expect } from '@playwright/test';

/**
 * P2 前端缺口回补：终端配置页能选 Agent（网络代理）并填地址/密钥/被代理机型。
 * 后端 /api/fiscal/agents/test 由 tests/test_fiscal_agent.py 覆盖，这里只验证界面切换。
 */

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };

async function login(page) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-backup"]')).toBeVisible();
}

test('terminal fiscal: 选 agent 后换成地址/密钥/机型，串口字段消失', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-backup"]');
  await page.getByRole('tab', { name: 'Terminal fiscal' }).click();

  const card = page.locator('[data-testid="terminal-main-card"]');
  await expect(card).toBeVisible();

  const driverSelect = card.locator('select').first();

  // 串口机型：有串口输入，没有代理地址
  await driverSelect.selectOption('pp9');
  await expect(card.getByText('Puerto serial', { exact: true })).toBeVisible();
  await expect(card.getByText('Dirección del agente', { exact: true })).toHaveCount(0);

  // Agent 机型：串口让位给地址 + 密钥 + 被代理机型
  await driverSelect.selectOption('agent');
  await expect(card.getByText('Dirección del agente', { exact: true })).toBeVisible();
  await expect(card.getByText('Clave del agente', { exact: true })).toBeVisible();
  await expect(card.getByText('Máquina detrás del agente', { exact: true })).toBeVisible();
  await expect(card.getByText('Puerto serial', { exact: true })).toHaveCount(0);

  // 切完机型旧探测作废：没测过就不许保存
  await expect(card.getByRole('button', { name: 'Guardar terminal' })).toBeDisabled();

  await page.screenshot({ path: '/tmp/fiscal-agent-form.png', fullPage: true });
  expect(errors).toEqual([]);
});
