import { test, expect } from '@playwright/test';

/**
 * 主屏 → 副屏真实联动：POS 里点 Pantalla 真的开出第二个窗口，
 * 加一件商品，副屏自己收到并渲染（走 BroadcastChannel，同一浏览器上下文）。
 */
test('pos → pantalla: abrir ventana y ver el artículo', async ({ page, context }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill('e2e_report_admin');
  await inputs.nth(1).fill('E2eReportAdmin2026');
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await page.locator('[data-testid="nav-pos"]').waitFor({ state: 'visible' });
  await page.waitForTimeout(3000);
  await page.click('[data-testid="nav-pos"]');
  await page.waitForTimeout(2000);

  const popupPromise = context.waitForEvent('page');
  await page.click('[data-testid="pos-display-btn"]');
  const display = await popupPromise;
  await display.waitForLoadState('domcontentloaded');

  expect(display.url()).toContain('display=1');
  await expect(display.getByText('Pantalla del cliente')).toBeVisible();
  await expect(display.getByText('Bienvenido')).toBeVisible();

  // 主屏扫一件商品
  const scan = page.locator('input[placeholder*="Escanee"]');
  await scan.fill('E2E-RPT-001');
  await scan.press('Enter');

  await expect(page.getByText('E2E PART').first()).toBeVisible();
  // 副屏应当自己收到这一单，不用任何手动广播
  await expect(display.getByText('E2E PART')).toBeVisible();
  await expect(display.getByText('$10,00').first()).toBeVisible();
  await display.screenshot({ path: '/tmp/display-live.png' });
});
