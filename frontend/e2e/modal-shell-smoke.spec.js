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
  expect(footerBox.y + footerBox.height).toBeLessThanOrEqual(box.y + box.height);

  await footer.getByRole('button', { name: 'Cerrar' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});
