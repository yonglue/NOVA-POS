import os from 'node:os'
import path from 'node:path'

import { defineConfig, devices } from '@playwright/test'

// global-setup 会把固定测试设备写入这个文件；fixtures.js 再把它注入每个页面。
process.env.PW_E2E_DEVICE_FILE = path.join(os.tmpdir(), 'tos-erp-playwright-main-device.json')

export default defineConfig({
  globalSetup: './e2e/global-setup.js',
  testDir: './e2e',
  // 这些用例有独立测试库/独立后端，走 playwright.smoke.config.js 或
  // playwright.reportes.config.js；不能混进主套件，否则测试账号与种子数据都不存在。
  testIgnore: [
    '**/reportes-cashier.spec.js',
    '**/batch4-data-layer-smoke.spec.js',
    '**/display-link.spec.js',
    '**/display-smoke.spec.js',
    '**/fiscal-agent-form.spec.js',
    '**/gastos-procurement-smoke.spec.js',
    '**/reports-batch3-smoke.spec.js',
    '**/modal-shell-smoke.spec.js',
  ],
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
  // 注意：本配置只负责启动前端。跑 E2E 前请确保后端已在 127.0.0.1:8011 运行。
  webServer: {
    command: 'PW_HTTP=1 npm run dev -- --port 5175 --strictPort',
    url: 'http://localhost:5175',
    // 必须 false：复用旧 dev 服务会丢失 PW_HTTP=1 环境变量，导致 mock 不生效
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
