import { test, expect } from './fixtures';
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
  // retry 会复用同一个测试库，员工已存在时不能再断言 201。
  expect(created.ok() || created.status() === 400).toBeTruthy();
  await login(page, 'cajero_auth_e2e', 'CajeroAuth2026');
  // 收银员进入的是 POS 单页模式，没有侧栏 nav；等 Cierre 按钮出现即可。
  await expect(page.locator('[data-testid="pos-shift-btn"]')).toBeVisible();

  const cashierToken = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  const opened = await request.post('/api/pos/shifts/open', {
    headers: { Authorization: `Bearer ${cashierToken}` },
    data: { opening_float_usd: 0, opening_float_bs: 0, notes: 'E2E cierre con autorización' },
  });
  expect(opened.ok()).toBeTruthy();
  await page.reload();
  await expect(page.locator('[data-testid="pos-shift-btn"]')).toBeVisible();
  await page.locator('[data-testid="pos-shift-btn"]').click();
  // 非税控模式下 Cierre Z 先打开「Flujo diario」，需从其中进入 Arqueo / Cierre 才到 Cierre de caja。
  const flowDialog = page.getByRole('dialog', { name: 'Flujo diario' });
  await expect(flowDialog.getByRole('heading', { name: 'Flujo diario' })).toBeVisible();
  await flowDialog.getByRole('button', { name: 'Arqueo / Cierre' }).click();
  const shiftDialog = page.getByRole('dialog', { name: 'Cierre de caja' });
  await expect(shiftDialog.getByRole('heading', { name: 'Cierre de caja' })).toBeVisible();
  for (const key of ['usd', 'bs', 'cardPos', 'biopago', 'pagoMovil']) {
    const input = shiftDialog.locator(`[data-testid="daily-cash-actual-${key}"]`);
    if (await input.count()) await input.fill('0');
  }
  await shiftDialog.getByText('Cerrar con autorización', { exact: true }).click();
  const input = shiftDialog.locator('[data-testid="shift-auth-password"]');
  await expect(input).toBeVisible();
  await input.fill(PASS);
  expect(await input.inputValue()).toBe(PASS);
  await shiftDialog.locator('[data-testid="shift-auth-submit"]').click();
  await expect(page.getByText('Cierre de caja guardado', { exact: true })).toBeVisible({ timeout: 15000 });
});
