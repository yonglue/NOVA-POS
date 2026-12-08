import { test, expect } from '@playwright/test';

const ADMIN_USER = process.env.PW_ADMIN_USER || 'admin';
const ADMIN_PASS = process.env.PW_ADMIN_PASS;
if (!ADMIN_PASS) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>');

async function login(page, user, pass) {
  await page.goto('/');
  await page.evaluate(() => {
    localStorage.clear();
    sessionStorage.clear();
  });
  await page.reload();
  await page.locator('input[type="password"]').fill(pass);
  await page.locator('form input:not([type="password"])').first().fill(user);
  await page.locator('form button[type="submit"]').click();
  await expect(page.locator('input[type="password"]')).toHaveCount(0, { timeout: 15_000 });
}

test('会话刷新不会把收银员从 Facturación 切回 Presupuestos', async ({ page, request }) => {
  await login(page, ADMIN_USER, ADMIN_PASS);
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  expect(token).toBeTruthy();

  const username = `nav_refresh_${Date.now()}`;
  const password = 'NavRefresh2026';
  const created = await request.post('/api/staff', {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      username,
      password,
      full_name: 'Nav Refresh Cashier',
      role: 'cashier',
      permissions: [
        'pos:access',
        'pos:checkout',
        'pos:hold',
        'parts:view',
        'clients:view',
        'fiado:pay',
        'fiscal:internal_sale',
      ],
    },
  });
  expect(created.ok()).toBeTruthy();

  await login(page, username, password);

  // 收银员默认落在 pos（税控模式下显示为 Presupuestos），先退出全屏 POS。
  await expect(page.locator('[data-testid="pos-exit-btn"]')).toBeVisible();
  await page.locator('[data-testid="pos-exit-btn"]').click();
  await page.getByRole('button', { name: 'Salir de Detal' }).click();

  // N3：退出 POS 后保留 Resumen 落点，但不能再是空白页。
  await expect(page.locator('[data-testid="dashboard-no-access"]')).toBeVisible();
  await expect(page.getByText('Resumen no disponible para esta cuenta')).toBeVisible();

  // 进入 Facturación 并确认当前激活。
  const fiscalNav = page.locator('[data-testid="nav-fiscal"]');
  await expect(fiscalNav).toBeVisible();
  await fiscalNav.click();
  await expect(fiscalNav).toHaveClass(/bg-accent/);
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible();

  // 直接调用与 60 秒轮询/窗口聚焦相同的会话刷新入口。
  const refreshed = await page.evaluate(async () => {
    const { useAuth } = await import('/src/composables/useAuth.js');
    return useAuth().validateSession();
  });
  expect(refreshed).toBe(true);

  // 权限没变：必须继续停在 Facturación，不能被默认页 pos 顶走。
  await expect(fiscalNav).toBeVisible();
  await expect(fiscalNav).toHaveClass(/bg-accent/);
  await expect(page.locator('[data-testid="pos-scan-input"]')).toBeVisible();
});

test('登录账号框回车只跳到密码框，不提前触发表单报红', async ({ page }) => {
  await page.goto('/');
  await page.evaluate(() => {
    localStorage.clear();
    sessionStorage.clear();
  });
  await page.reload();

  const username = page.locator('form input:not([type="password"])').first();
  const password = page.locator('input[type="password"]').first();
  await username.fill('admin');
  await username.press('Enter');

  await expect(password).toBeFocused();
  await expect(page.locator('.input-error')).toHaveCount(0);
});

test('登录密码框回车自动提交表单', async ({ page }) => {
  await page.goto('/')
  await page.evaluate(() => {
    localStorage.clear()
    sessionStorage.clear()
  })
  await page.reload()

  await page.locator('form input:not([type="password"])').first().fill(ADMIN_USER)
  const password = page.locator('input[type="password"]').first()
  await password.fill(ADMIN_PASS)
  await password.press('Enter')

  await expect(page.locator('input[type="password"]')).toHaveCount(0, {
    timeout: 15_000,
  })
})
