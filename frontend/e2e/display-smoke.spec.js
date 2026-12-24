import { test, expect } from './fixtures';

/**
 * 客户副屏：不登录、不加载主界面，靠 BroadcastChannel 收主屏推送。
 * 这里不起后端（副屏本身不发请求），只验证渲染与消息处理。
 */

async function broadcast(page, payload) {
  await page.evaluate((data) => {
    const channel = new BroadcastChannel("nova-pos-display");
    channel.postMessage(data);
    channel.close();
  }, payload);
}

test('pantalla del cliente: bienvenida, carrito y gracias', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (err) => errors.push(String(err)));

  await page.goto('/?display=1', { waitUntil: 'networkidle' });

  // 没有登录页、没有侧栏，只有客显
  await expect(page.getByText('Pantalla del cliente')).toBeVisible();
  await expect(page.getByText('Bienvenido')).toBeVisible();
  await expect(page.getByText('Total a pagar')).toBeVisible();
  await expect(page.locator('[data-testid="nav-expenses"]')).toHaveCount(0);

  // 主屏推来一单
  await broadcast(page, {
    mode: 'cart',
    items: [
      { name: 'Harina PAN 1kg', quantity: 2, lineTotalUsd: 3.2 },
      { name: 'Producto Vatel 1 unidad', quantity: 1, lineTotalUsd: 4.75 },
    ],
    totalUsd: 7.95,
    totalBs: 7446.66,
    bcvRate: 936.75,
    customerName: 'E2E Cliente',
  });

  await expect(page.getByText('Harina PAN 1kg')).toBeVisible();
  await expect(page.getByText('Producto Vatel 1 unidad')).toBeVisible();
  await expect(page.getByText('$7,95')).toBeVisible();
  await expect(page.getByText('E2E Cliente')).toBeVisible();
  await page.screenshot({ path: '/tmp/display-cart.png' });

  // 结账道谢 + 找零
  await broadcast(page, {
    mode: 'thanks',
    totalUsd: 7.95,
    totalBs: 7446.66,
    bcvRate: 936.75,
    changeUsd: 2.05,
    changeBs: 1920.34,
  });
  await expect(page.getByText('¡Pago recibido!')).toBeVisible();
  await expect(page.getByText('$2,05')).toBeVisible();
  await page.screenshot({ path: '/tmp/display-thanks.png' });

  expect(errors, errors.join('\n')).toEqual([]);
});
