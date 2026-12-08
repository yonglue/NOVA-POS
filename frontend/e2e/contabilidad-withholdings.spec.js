import { test, expect } from '@playwright/test';

/**
 * PR7 代扣凭证 UI 冒烟：不依赖真机税控，只验证 Contabilidad 页面能加载、
 * 能显示 API 的凭证列表，并打开手工/导入两个弹窗。
 */
const API = process.env.PW_API_BASE || 'http://127.0.0.1:8010';
const ADMIN = {
  user: process.env.PW_ADMIN_USER || 'e2e_report_admin',
  pass: process.env.PW_ADMIN_PASS || 'E2eReportAdmin2026',
};

async function apiToken(request) {
  const response = await request.post(`${API}/api/auth/login`, {
    data: { username: ADMIN.user, password: ADMIN.pass },
  });
  expect(response.ok()).toBeTruthy();
  return (await response.json()).access_token;
}

async function login(page) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-accounting"]')).toBeVisible();
}

test.beforeAll(async ({ request }) => {
  const token = await apiToken(request);
  const headers = { Authorization: `Bearer ${token}` };
  const profile = await request.put(`${API}/api/accounting/tax-profile`, {
    headers,
    data: {
      legal_name: 'NOVA E2E, C.A.',
      rif: 'J-12345678-9',
      taxpayer_type: 'ORDINARY',
      period_frequency: 'MONTHLY',
      tax_start_date: '2026-01-01',
      default_aliquot: 16,
    },
  });
  expect(profile.ok()).toBeTruthy();

  const withholding = await request.post(`${API}/api/accounting/withholdings`, {
    headers,
    data: {
      direction: 'PURCHASES',
      agent_rif: 'J-12345678-9',
      agent_name: 'NOVA E2E, C.A.',
      subject_rif: 'J-98765432-1',
      subject_name: 'Proveedor E2E',
      base_bs: 1600,
      iva_bs: 160,
      retencion_pct: 75,
      certificate_no: 'RET-E2E-0001',
      certificate_date: '2026-12-08',
      period_start: '2026-12-01',
      period_end: '2026-12-31',
      status: 'RECEIVED',
    },
  });
  expect(withholding.ok()).toBeTruthy();
});

test('contabilidad: retenciones列表与手工/导入弹窗', async ({ page }) => {
  const errors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text());
  });
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-accounting"]');
  await expect(page.locator('[data-testid="accounting-view"]')).toBeVisible();

  await page.locator('[data-testid="accounting-book-tab-vat"]').click();
  const panel = page.locator('[data-testid="withholdings-panel"]');
  await expect(panel).toBeVisible();
  await expect(panel.getByText('RET-E2E-0001')).toBeVisible();
  await expect(panel.getByText('Proveedor E2E')).toBeVisible();

  await page.locator('[data-testid="withholdings-filter-purchases"]').click();
  await expect(panel.getByText('RET-E2E-0001')).toBeVisible();

  await page.locator('[data-testid="withholdings-create-btn"]').click();
  await expect(page.getByRole('heading', { name: 'Registrar retención' })).toBeVisible();
  await page.getByRole('button', { name: 'Cancelar' }).last().click();

  await page.locator('[data-testid="withholdings-import-btn"]').click();
  await expect(page.getByRole('heading', { name: 'Importar retenciones' })).toBeVisible();
  await page.getByRole('button', { name: 'Cancelar' }).last().click();

  await panel.scrollIntoViewIfNeeded();
  await panel.screenshot({ path: '/tmp/contabilidad_withholdings.png' });
  expect(errors, errors.join('\n')).toEqual([]);
});
