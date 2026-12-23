import { test, expect } from './fixtures';

/**
 * 第 3 批冒烟：报表（T1/T3/T5/T6）与分段控件两端渐变。
 */

const ADMIN = { user: 'e2e_report_admin', pass: 'E2eReportAdmin2026' };

async function login(page) {
  await page.goto('/', { waitUntil: 'networkidle' });
  const inputs = page.locator('form input');
  await inputs.nth(0).fill(ADMIN.user);
  await inputs.nth(1).fill(ADMIN.pass);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await expect(page.locator('[data-testid="nav-reports"]')).toBeVisible();
  await page.click('[data-testid="nav-reports"]');
  await expect(page.locator('[data-testid="report-tab-sales"]')).toBeVisible();
}

test('reportes: nombres de exportación, mes completo y cartera', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await login(page);

  // T1：两个导出按钮分工明确
  await expect(page.getByRole('button', { name: 'Exportar paquete' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Exportar vista' })).toBeVisible();

  // T3：统一日期控件提供「Mes anterior」整月预设，点击后铺满整月
  await page.locator('[data-testid="report-date-range"]').click();
  // 日历里“上个月”翻页按钮（aria-label=Mes anterior）与预设文字按钮同名；
  // 预设按钮有可见文字，用 hasText 区分。
  const fullMonth = page
    .getByRole('dialog')
    .getByRole('button', { name: 'Mes anterior', exact: true })
    .filter({ hasText: 'Mes anterior' });
  await expect(fullMonth).toBeVisible();
  await fullMonth.click();

  // 控件按 DD/MM/YYYY 显示，从 aria-label 读原始区间更稳
  const label = await page.locator('[data-testid="report-date-range"]').getAttribute('aria-label');
  const m = /(\d{2})\/(\d{2})\/(\d{4})\s*→\s*(\d{2})\/(\d{2})\/(\d{4})/.exec(label || '');
  expect(m, `no pude leer el rango: ${label}`).not.toBeNull();
  // DD/MM/YYYY：m[1]=día, m[2]=mes, m[3]=año
  expect(m[1]).toBe('01');
  expect(m[5]).toBe(m[2]); // 同一个月
  expect(m[6]).toBe(m[3]);
  // 月末只能是 28/29/30/31，具体看当月
  expect([28, 29, 30, 31]).toContain(Number(m[4]));

  // T5/T6：Cartera 说明欠款是实时余额
  await page.locator('[data-testid="report-tab-cartera"]').click();
  await expect(page.getByText(/saldo en vivo/i)).toBeVisible();

  expect(errors, errors.join('\n')).toEqual([]);
});

test('segmented: 两端渐变只在真的溢出时出现', async ({ page }) => {
  await login(page);

  // 报表主 tab 在宽屏下不溢出：两侧都不该有渐变
  await expect(page.locator('[data-testid="seg-edge-start"]')).toHaveCount(0);
  await expect(page.locator('[data-testid="seg-edge-end"]')).toHaveCount(0);

  // 把控件所在容器压窄，模拟窄屏/侧栏展开时的溢出
  const tablist = page.locator('[role="tablist"]').first();
  const host = tablist.locator('xpath=..');
  await host.evaluate((el) => {
    el.style.width = '260px';
  });

  // 起始位置：只有右侧提示，滚到最右后交换
  await expect(page.locator('[data-testid="seg-edge-end"]')).toHaveCount(1);
  await expect(page.locator('[data-testid="seg-edge-start"]')).toHaveCount(0);

  await tablist.evaluate((el) => {
    el.scrollLeft = el.scrollWidth;
  });
  await expect(page.locator('[data-testid="seg-edge-start"]')).toHaveCount(1);
  await expect(page.locator('[data-testid="seg-edge-end"]')).toHaveCount(0);
});
