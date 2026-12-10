import { test, expect } from './fixtures';

const ADMIN = {
  user: process.env.PW_ADMIN_USER || 'admin',
  pass: process.env.PW_ADMIN_PASS,
};
if (!ADMIN.pass) throw new Error('缺少环境变量 PW_ADMIN_PASS');

test('登录后 /pos 深链直接落在收银台，不被默认 Resumen 覆盖', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/pos', { waitUntil: 'networkidle' });

  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();

  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible({
    timeout: 10_000,
  });
  await expect(page).toHaveURL(/\/pos\/?$/);
  await expect(page.locator('[data-testid="nav-reports"]')).toHaveCount(0);
});
