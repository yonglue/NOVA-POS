import { test, expect } from '@playwright/test';
const PASS = process.env.PW_ADMIN_PASS;

async function login(page, user, pass) {
  await page.goto('/');
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.reload();
  await page.locator('input[type="password"]').fill(pass);
  await page.locator('form input:not([type="password"])').first().fill(user);
  await page.locator('form button[type="submit"]').click();
}

test('收银员用管理员密码授权关账', async ({ page, request }) => {
  await login(page, 'admin', PASS);
  await expect(page.locator('nav')).toBeVisible();
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  const created = await request.post('/api/staff', {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      username: 'cajero_auth_e2e', password: 'CajeroAuth2026', full_name: 'Cajero Auth E2E', role: 'cashier',
      permissions: ['pos:access','pos:checkout','pos:hold','parts:view','clients:view','fiado:pay','fiscal:internal_sale'],
    },
  });
  expect(created.ok()).toBeTruthy();
  await login(page, 'cajero_auth_e2e', 'CajeroAuth2026');
  await expect(page.locator('[data-testid="pos-shift-btn"]')).toBeVisible();
  await page.locator('[data-testid="pos-shift-btn"]').click();
  for (const key of ['usd', 'bs', 'cardPos', 'biopago', 'pagoMovil']) {
    await page.locator(`[data-testid="daily-cash-actual-${key}"]`).fill('0');
  }
  await page.getByText('Cerrar con autorización', { exact: true }).click();
  const input = page.locator('[data-testid="shift-auth-password"]');
  await expect(input).toBeVisible();
  await input.fill(PASS);
  expect(await input.inputValue()).toBe(PASS);
  await page.locator('[data-testid="shift-auth-submit"]').click();
  await expect(page.getByText('Cierre de caja guardado', { exact: true })).toBeVisible({ timeout: 15000 });
});
