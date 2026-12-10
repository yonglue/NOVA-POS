import { test, expect } from './fixtures';
import { FULL_ACCESS_PERMISSION_KEYS, ROLE_TEMPLATES } from '../src/utils/staffPermissions.js';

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

async function openUsers(page) {
  await page.locator('[data-testid="nav-backup"]').click();
  await page.getByRole('tab', { name: 'Usuarios', exact: true }).click();
  await expect(page.locator('[data-testid="user-create-btn"]')).toBeVisible();
}

async function staffToken(page) {
  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'));
  expect(token).toBeTruthy();
  return token;
}

async function createViaApi(request, token, data) {
  const res = await request.post('/api/staff', {
    headers: { Authorization: `Bearer ${token}` },
    data,
  });
  expect(res.ok(), await res.text()).toBeTruthy();
  return res.json();
}

async function staffByUsername(request, token, username) {
  const res = await request.get('/api/staff', {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(res.ok(), await res.text()).toBeTruthy();
  const payload = await res.json();
  const rows = Array.isArray(payload) ? payload : payload.data ?? payload.items ?? [];
  return rows.find((row) => row.username === username);
}

test('管理员：权限矩阵 45 项、岗位模板、保存与单权限撤销', async ({ page, request }) => {
  await login(page, ADMIN_USER, ADMIN_PASS);
  const token = await staffToken(page);
  await openUsers(page);

  const username = `perm_matrix_${Date.now()}`;
  const password = 'MatrixPass2026';
  await page.locator('[data-testid="user-create-btn"]').click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.locator('[data-testid="user-perm-count"]')).toHaveText(
    `${ROLE_TEMPLATES.staff.length} / ${FULL_ACCESS_PERMISSION_KEYS.length}`,
  );

  await page.locator('[data-testid="user-role-select"]').getByRole('button').click();
  await page.getByRole('option', { name: 'Cajero', exact: true }).click();
  await expect(page.locator('[data-testid="user-perm-count"]')).toHaveText(
    `${ROLE_TEMPLATES.cashier.length} / ${FULL_ACCESS_PERMISSION_KEYS.length}`,
  );

  await page.locator('[data-testid="user-username-input"]').fill(username);
  await page.locator('[data-testid="user-password-input"]').fill(password);
  await page.locator('[data-testid="user-password-confirm"]').fill(password);

  const [created] = await Promise.all([
    page.waitForResponse(
      (res) => res.url().endsWith('/api/staff') && res.request().method() === 'POST',
    ),
    page.locator('[data-testid="user-save-btn"]').click(),
  ]);
  expect(created.status()).toBe(200);
  await expect(page.getByRole("dialog")).toBeHidden();

  const row = await staffByUsername(request, token, username);
  expect(row).toBeTruthy();
  expect([...row.permissions].sort()).toEqual([...ROLE_TEMPLATES.cashier].sort());

  // 编辑时取消一个动作权限，后端只保存剩余权限。
  await page.locator(`[data-testid="user-row-${row.id}"]`).click();
  await page.locator('[data-testid="user-edit-btn"]').click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.locator('[data-testid="user-perm-pos-checkout"]').uncheck();
  const [updated] = await Promise.all([
    page.waitForResponse(
      (res) =>
        res.url().endsWith(`/api/staff/${row.id}`) &&
        res.request().method() === 'PUT',
    ),
    page.locator('[data-testid="user-save-btn"]').click(),
  ]);
  expect(updated.status()).toBe(200);

  const saved = await staffByUsername(request, token, username);
  expect(saved.permissions).not.toContain('pos:checkout');
  expect(saved.permissions).toContain('clients:edit');

  await request.delete(`/api/staff/${row.id}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
});

test('店长：clients:manage 可发放 clients:edit，但不能发放未持有的成本权限', async ({
  page,
  request,
}) => {
  await login(page, ADMIN_USER, ADMIN_PASS);
  const adminToken = await staffToken(page);

  const managerPerms = ROLE_TEMPLATES.manager.filter(
    (key) =>
      !['data:cost_view', 'payroll:pay', 'clients:edit'].includes(key),
  );
  const managerName = `mgr_perm_${Date.now()}`;
  const managerPass = 'ManagerPerm2026';
  const manager = await createViaApi(request, adminToken, {
    username: managerName,
    password: managerPass,
    full_name: 'Gerente Permisos',
    role: 'manager',
    permissions: managerPerms,
  });
  expect(managerPerms).toContain('users:manage');
  expect(managerPerms).toContain('clients:manage');
  expect(managerPerms).not.toContain('clients:edit');
  expect(managerPerms).not.toContain('data:cost_view');

  await login(page, managerName, managerPass);
  await openUsers(page);

  // 收银员模板自带 clients:edit；店长只有 clients:manage，必须靠隐含权限通过。
  const cashierName = `cashier_implied_${Date.now()}`;
  await page.locator('[data-testid="user-create-btn"]').click();
  await page.locator('[data-testid="user-role-select"]').getByRole('button').click();
  await page.getByRole('option', { name: 'Cajero', exact: true }).click();
  await page.locator('[data-testid="user-username-input"]').fill(cashierName);
  await page.locator('[data-testid="user-password-input"]').fill('CashierPass2026');
  await page.locator('[data-testid="user-password-confirm"]').fill('CashierPass2026');
  const [allowed] = await Promise.all([
    page.waitForResponse(
      (res) => res.url().endsWith('/api/staff') && res.request().method() === 'POST',
    ),
    page.locator('[data-testid="user-save-btn"]').click(),
  ]);
  expect(allowed.status()).toBe(200);
  await expect(page.getByRole("dialog")).toBeHidden();

  const cashier = await staffByUsername(request, adminToken, cashierName);
  expect(cashier).toBeTruthy();
  expect(cashier.permissions).toContain('clients:edit');

  // 越权勾选成本权限：后端必须 403，弹窗保持打开，不产生账号。
  const deniedName = `cashier_denied_${Date.now()}`;
  await page.locator('[data-testid="user-create-btn"]').click();
  await page.locator('[data-testid="user-role-select"]').getByRole('button').click();
  await page.getByRole('option', { name: 'Cajero', exact: true }).click();
  await page.locator('[data-testid="user-username-input"]').fill(deniedName);
  await page.locator('[data-testid="user-password-input"]').fill('DeniedPass2026');
  await page.locator('[data-testid="user-password-confirm"]').fill('DeniedPass2026');
  await page.locator('[data-testid="user-perm-search"]').fill('costos');
  await page.locator('[data-testid="user-perm-data-cost_view"]').check();
  const [denied] = await Promise.all([
    page.waitForResponse(
      (res) => res.url().endsWith('/api/staff') && res.request().method() === 'POST',
    ),
    page.locator('[data-testid="user-save-btn"]').click(),
  ]);
  expect(denied.status()).toBe(403);
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(await staffByUsername(request, adminToken, deniedName)).toBeUndefined();

  await request.delete(`/api/staff/${cashier.id}`, {
    headers: { Authorization: `Bearer ${adminToken}` },
  });
  await request.delete(`/api/staff/${manager.id}`, {
    headers: { Authorization: `Bearer ${adminToken}` },
  });
});
