import { test, expect } from './fixtures';
import { FULL_ACCESS_PERMISSION_KEYS } from '../src/utils/staffPermissions.js';

const ADMIN_USER = process.env.PW_ADMIN_USER || 'admin';
const ADMIN_PASS = process.env.PW_ADMIN_PASS;
if (!ADMIN_PASS) throw new Error('缺少环境变量 PW_ADMIN_PASS');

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
  await expect(page.locator('nav')).toBeVisible({ timeout: 15_000 });
}

test('Sistema：Usuarios / Exportación 右栏是教程，终端列表与主卡同宽', async ({ page, request }) => {
  await login(page, ADMIN_USER, ADMIN_PASS);
  // 该用例只验证布局，先确保 Usuarios 至少有一行，避免依赖其他用例留下的数据。
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  const created = await request.post('/api/staff', {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      username: `layout_${Date.now()}`,
      password: 'LayoutUser2026',
      full_name: 'Layout User',
      role: 'staff',
      permissions: [],
    },
  });
  expect(created.ok()).toBeTruthy();
  await page.locator('[data-testid="nav-backup"]').click();

  await page.getByRole('tab', { name: 'Usuarios', exact: true }).click();
  await expect(page.locator('[data-testid="users-guide"]')).toBeVisible();
  const firstRow = page.locator('tbody tr').first();
  await expect(firstRow).toBeVisible();
  await firstRow.click();
  await expect(page.locator('[data-testid="user-detail-panel"]')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('[data-testid="user-detail-panel"]')).toBeHidden();

  await page.getByRole('tab', { name: 'Exportación', exact: true }).click();
  await expect(page.locator('[data-testid="export-guide"]')).toBeVisible();

  await page.getByRole('tab', { name: 'Terminal fiscal', exact: true }).click();
  const main = await page.locator('[data-testid="terminal-main-card"]').boundingBox();
  const list = await page.locator('[data-testid="terminal-list-card"]').boundingBox();
  expect(main).not.toBeNull();
  expect(list).not.toBeNull();
  if (!main || !list) return;
  expect(Math.abs(main.width - list.width)).toBeLessThanOrEqual(1);
});

test('N1：权限全开的 staff 账号登录后默认进主页', async ({ page, request }) => {
  await login(page, ADMIN_USER, ADMIN_PASS);
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  expect(token).toBeTruthy();

  const username = `full_access_${Date.now()}`;
  const password = 'FullAccess2026';
  const created = await request.post('/api/staff', {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      username,
      password,
      full_name: 'Full Access Landing',
      role: 'staff',
      permissions: [...FULL_ACCESS_PERMISSION_KEYS],
    },
  });
  expect(created.ok()).toBeTruthy();

  await login(page, username, password);
  const dashboardNav = page.locator('[data-testid="nav-dashboard"]');
  await expect(dashboardNav).toBeVisible();
  await expect(dashboardNav).toHaveClass(/bg-accent/);
  await expect(page.locator('[data-testid="dashboard-no-access"]')).toHaveCount(0);
});
