import { defineConfig, devices } from '@playwright/test';

process.env.PW_API_BASE = 'http://127.0.0.1:8010';
process.env.PW_ADMIN_USER = 'e2e_report_admin';
process.env.PW_ADMIN_PASS = 'E2eReportAdmin2026';
process.env.PW_E2E_DEVICE_FILE = '/tmp/tos-erp-reportes-e2e-device.json';
const backendPython = process.env.PW_BACKEND_PYTHON || '.venv/bin/python';

export default defineConfig({
  globalSetup: './e2e/reportes-global-setup.js',
  testDir: './e2e',
  testMatch: ["gastos-procurement-smoke.spec.js", "modal-shell-smoke.spec.js", "reports-batch3-smoke.spec.js", "batch4-data-layer-smoke.spec.js", "display-smoke.spec.js", "display-link.spec.js", "fiscal-agent-form.spec.js", "contabilidad-withholdings.spec.js"],
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 8_000 },
  outputDir: '/tmp/tos-erp-reportes-e2e-artifacts',
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:5180',
    serviceWorkers: 'block',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: `cd .. && rm -f /tmp/tos-erp-reportes-e2e.db && TK_DATABASE_URL=sqlite:////tmp/tos-erp-reportes-e2e.db TK_AUTO_CREATE_TABLES=1 TK_ADMIN_USER=e2e_report_admin TK_ADMIN_PASSWORD=E2eReportAdmin2026 TK_JWT_SECRET=e2e-report-secret TK_MASTER_PIN=E2E1234 ${backendPython} -m uvicorn app.main:app --host 127.0.0.1 --port 8010`,
      url: 'http://127.0.0.1:8010/api/health',
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: 'PW_API_BASE=http://127.0.0.1:8010 PW_HTTP=1 npm run dev -- --port 5180 --strictPort',
      url: 'http://localhost:5180',
      reuseExistingServer: false,
      timeout: 90_000,
    },
  ],
});
