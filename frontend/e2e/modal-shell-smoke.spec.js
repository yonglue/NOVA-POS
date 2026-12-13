import { test, expect } from './fixtures';

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };

async function login(page) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-reports"]')).toBeVisible();
}

test('clientes: importación abre en modal centrado y cierra con ESC', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-clients"]');
  await page.getByRole('button', { name: 'Importar Clientes' }).click();

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: 'Importar Clientes' })).toBeVisible();
  await expect(dialog.getByText('Carga segura')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Vista previa' })).toBeVisible();

  const box = await dialog.boundingBox();
  expect(box.x).toBeGreaterThan(80);
  expect(box.width).toBeLessThan(1000);
  await expect(dialog.locator('footer').getByRole('button', { name: 'Cerrar' })).toBeVisible();

  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(errors, errors.join('\n')).toEqual([]);
});

test('usuarios: detalle abre en modal centrado y cierra con ESC', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);
  await page.click('[data-testid="nav-backup"]');
  await page.getByRole('tab', { name: 'Usuarios', exact: true }).click();

  const firstRow = page.locator('[data-testid^="user-row-"]').first();
  await expect(firstRow).toBeVisible();
  await firstRow.click();

  const panel = page.locator('[data-testid="user-detail-panel"]');
  await expect(panel).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Detalle de la cuenta' })).toBeVisible();

  const box = await panel.boundingBox();
  expect(box.x).toBeGreaterThan(40);
  expect(box.width).toBeLessThan(1200);
  expect(Math.abs(box.x + box.width / 2 - page.viewportSize().width / 2)).toBeLessThanOrEqual(2);

  await page.keyboard.press('Escape');
  await expect(panel).toBeHidden();
  expect(errors, errors.join('\n')).toEqual([]);
});

test('proveedores: importación usa el mismo modal y no deja el pie fuera de pantalla', async ({ page }) => {
  await login(page);
  await page.click('[data-testid="nav-procurement"]');
  await page.getByRole('tab', { name: 'Proveedores' }).click();
  await page.getByRole('button', { name: 'Importar Proveedores' }).click();

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: 'Importar Proveedores' })).toBeVisible();
  const footer = dialog.locator('footer');
  await expect(footer.getByRole('button', { name: 'Cerrar' })).toBeVisible();

  const box = await dialog.boundingBox();
  const footerBox = await footer.boundingBox();
  expect(box.y + box.height).toBeLessThanOrEqual(page.viewportSize().height);
  expect(footerBox.y + footerBox.height).toBeLessThanOrEqual(box.y + box.height + 1);

  await footer.getByRole('button', { name: 'Cerrar' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});


test('caja: autorización de cierre usa modal centrado, enfoca la clave y cierra con ESC', async ({ page, request }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));
  // Esta prueba valida el shell del modal, no el binding del equipo: el backend
  // de smoke no siembra un terminal y la caja rechazaría el GET por DEVICE_NOT_BOUND.
  // El gate del POS también debe quedar cerrado para poder navegar a Caja.
  await page.route('**/api/**', async (route) => {
    if (route.request().url().includes('/api/pos/device/enroll')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          device_id: 'DEV-E2E-CAJA-SHELL',
          status: 'BOUND',
          register_code: 'caja-e2e',
          hostname: 'Playwright',
          os_name: 'Linux',
          app_version: 'e2e',
        }),
      });
    }
    const headers = { ...route.request().headers() };
    delete headers['x-device-id'];
    delete headers['x-install-id'];
    await route.continue({ headers });
  });

  await login(page);
  const adminToken = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  const username = `cash_auth_${Date.now()}`;
  const password = 'CashAuth2026';
  const staff = await request.post('/api/staff', {
    headers: { Authorization: `Bearer ${adminToken}` },
    data: {
      username,
      password,
      full_name: 'Cash Auth Smoke',
      role: 'staff',
      permissions: ['pos:access', 'pos:checkout', 'shift:report'],
    },
  });
  expect(staff.ok()).toBeTruthy();
  const auth = await request.post('/api/auth/login', { data: { username, password } });
  expect(auth.ok()).toBeTruthy();
  const token = (await auth.json()).access_token;
  const shift = await request.post('/api/pos/shifts/open', {
    headers: { Authorization: `Bearer ${token}` },
    data: { opening_float_usd: 0, opening_float_bs: 0, notes: 'Modal smoke' },
  });
  expect(shift.ok()).toBeTruthy();

  await page.goto('/');
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.reload();
  await page.locator('input[type="password"]').fill(password);
  await page.locator('form input:not([type="password"])').first().fill(username);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await page.waitForTimeout(800);
  const exitPos = page.locator('[data-testid="pos-exit-btn"]');
  if (await exitPos.count()) {
    await exitPos.click();
    await page.getByRole('button', { name: /Salir de detal/i }).click();
  }
  await page.locator('[data-testid="nav-cash_register"]').click();
  // 无流水的渠道默认折叠，且不填即按 0 计，直接数有流水的
  await expect(page.locator('[data-testid="shift-close-panel"]')).toBeVisible();

  for (const key of ['usd', 'bs', 'cardPos', 'biopago', 'pagoMovil', 'transfer', 'zelle', 'usdt']) {
    const input = page.locator(`[data-testid="daily-cash-actual-${key}"]`);
    if (await input.count()) await input.fill('0');
  }
  const reason = page.locator('[data-testid="daily-cash-difference-reason"]');
  if (await reason.count()) await reason.fill('Modal smoke');
  const close = page.locator('[data-testid="daily-cash-close-btn"]');
  await expect(close).toHaveText('Cerrar con autorización');
  await expect(close).toBeEnabled();
  await close.click();

  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', { name: 'Autorización de cierre' })).toBeVisible();
  await expect(page.getByTestId('cash-auth-modal')).toBeVisible();
  await expect(page.getByTestId('cash-auth-password')).toBeFocused();

  const box = await dialog.boundingBox();
  expect(box.width).toBeLessThan(700);
  expect(Math.abs(box.x + box.width / 2 - page.viewportSize().width / 2)).toBeLessThanOrEqual(2);

  await page.keyboard.press('Escape');
  await expect(page.getByTestId('cash-auth-modal')).toBeHidden();
  expect(errors, errors.join('\n')).toEqual([]);
});
