import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  globalSetup: './e2e/global-setup.js',
  testDir: './e2e',
  testIgnore: '**/reportes-cashier.spec.js',
  fullyParallel: false,
  workers: 1,
  retries: 1,  // 允许 1 次重试：消除偶发 flaky（两次都失败才算真失败）
  reporter: [['list'], ['html', { open: 'never' }]],
  timeout: 45_000,
  expect: { timeout: 5_000 },
  use: {
    // 换到 5175，避开开发时占用的 5173
    baseURL: 'http://localhost:5175',
    // 🌟 阻断 Service Worker：SW 会绕过 page.route/context.route 直接发起网络请求，
    // 导致 E2E 里所有 route 拦截（断网模拟、离线入队等）失效。
    // Playwright 官方推荐：需要 hermetic 网络拦截的测试必须在 config 层阻断 SW。
    serviceWorkers: 'block',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
  // 注意：本配置只负责启动前端。跑 E2E 前请确保后端已在 127.0.0.1:8001 运行。
  webServer: {
    command: 'PW_HTTP=1 npm run dev -- --port 5175 --strictPort',
    url: 'http://localhost:5175',
    // 必须 false：复用旧 dev 服务会丢失 PW_HTTP=1 环境变量，导致 mock 不生效
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
