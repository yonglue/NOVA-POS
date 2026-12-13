import os from 'node:os';
import path from 'node:path';

import { defineConfig, devices } from '@playwright/test';

process.env.PW_API_BASE = 'http://127.0.0.1:8011';
process.env.PW_E2E_DEVICE_FILE = path.join(os.tmpdir(), 'tos-erp-playwright-main-local-device.json');
process.env.PW_ADMIN_USER = 'admin';
process.env.PW_ADMIN_PASS = 'E2eMainAdmin2026';
const backendPython = process.env.PW_BACKEND_PYTHON || '.venv/bin/python';

export default defineConfig({
  globalSetup: './e2e/global-setup.js',
  testDir: './e2e',
  // 这些用例有独立测试库/独立后端，必须走 smoke/reportes 配置。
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
  retries: 1,
  timeout: 45_000,
  expect: { timeout: 5_000 },
  outputDir: '/tmp/tos-erp-main-e2e-artifacts',
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:5176',
    serviceWorkers: 'block',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: `cd .. && rm -f /tmp/tos-erp-main-e2e.db && TK_DATABASE_URL=sqlite:////tmp/tos-erp-main-e2e.db TK_AUTO_CREATE_TABLES=1 TK_ADMIN_USER=admin TK_ADMIN_PASSWORD=E2eMainAdmin2026 TK_JWT_SECRET=e2e-main-secret TK_MASTER_PIN=E2E1234 ${backendPython} -m uvicorn app.main:app --host 127.0.0.1 --port 8011`,
      url: 'http://127.0.0.1:8011/api/health',
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: 'PW_API_BASE=http://127.0.0.1:8011 PW_HTTP=1 npm run dev -- --port 5176 --strictPort',
      url: 'http://localhost:5176',
      reuseExistingServer: false,
      timeout: 90_000,
    },
  ],
});
