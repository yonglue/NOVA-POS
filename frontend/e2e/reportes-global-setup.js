import fs from 'node:fs';
import path from 'node:path';

const API = process.env.PW_API_BASE || 'http://127.0.0.1:8010';
const ADMIN = 'e2e_report_admin';
const ADMIN_PASS = 'E2eReportAdmin2026';
const CASHIER = 'e2e_report_cashier';
const CASHIER_PASS = 'E2eCashier2026';
const CASHIER2 = 'e2e_report_cashier2';
const CASHIER2_PASS = 'E2eCashier2_2026';
const CASHIER3 = 'e2e_report_cashier3';
const CASHIER3_PASS = 'E2eCashier3_2026';
const CASHIER4 = 'e2e_report_cashier4';
const CASHIER4_PASS = 'E2eCashier4_2026';
const MANAGER = 'e2e_shift_manager';
const MANAGER_PASS = 'E2eShiftManager2026';
const SKU = 'E2E-RPT-001';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function waitHealth() {
  for (let i = 0; i < 60; i += 1) {
    try {
      const r = await fetch(`${API}/api/health`);
      if (r.ok) return;
    } catch { /* retry */ }
    await sleep(500);
  }
  throw new Error(`后端未就绪: ${API}`);
}
async function jsonFetch(path, { method = 'GET', token, body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* keep text */ }
  if (!res.ok) throw new Error(`${method} ${path} -> ${res.status}: ${text.slice(0, 300)}`);
  return data;
}
async function login(username, password) {
  const r = await fetch(`${API}/api/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  if (!r.ok) throw new Error(`登录失败 ${username}: ${await r.text()}`);
  return (await r.json()).access_token;
}

export default async function globalSetup() {
  console.log('\n[Reportes E2E] 等待独立后端...');
  await waitHealth();
  console.log('[Reportes E2E] 创建管理员与收银员');
  try {
    await jsonFetch('/api/auth/setup', { method: 'POST', body: { username: ADMIN, password: ADMIN_PASS } });
  } catch (e) {
    if (!String(e.message).includes('400')) throw e;
  }
  const adminToken = await login(ADMIN, ADMIN_PASS);
  const deviceFile = process.env.PW_E2E_DEVICE_FILE;
  if (!deviceFile) throw new Error('缺少 PW_E2E_DEVICE_FILE');

  const installId = 'inst-e2e-reportes-000000000001';
  const enroll = await jsonFetch('/api/pos/device/enroll', {
    method: 'POST',
    token: adminToken,
    body: {
      install_id: installId,
      hostname: 'Playwright Reportes',
      os_name: 'Linux',
      app_version: 'e2e',
    },
  });
  const registerCode = `caja-e2e-${String(enroll.device_id).slice(-6).toLowerCase()}`;
  await jsonFetch(`/api/pos/devices/${encodeURIComponent(enroll.device_id)}/bind`, {
    method: 'POST',
    token: adminToken,
    body: { register_code: registerCode.trim() },
  });
  await fs.promises.mkdir(path.dirname(deviceFile), { recursive: true });
  await fs.promises.writeFile(
    deviceFile,
    JSON.stringify({
      install_id: installId,
      device_id: enroll.device_id,
      register_code: registerCode.trim(),
    }),
  );

  try {
    await jsonFetch('/api/pos/shifts/open', {
      method: 'POST',
      token: adminToken,
      body: { opening_float_usd: 0, opening_float_bs: 0, notes: 'E2E report admin shift' },
    });
  } catch (e) {
    if (!String(e.message).includes('400') && !String(e.message).includes('409')) throw e;
  }

  // 本套用例走普通 POS 报表账，不测税控开票；新建库默认开启税控模式，
  // 会拒绝非 fiscal 的 POS 单。先显式关闭，保证 fixture 可落单。
  const settings = await jsonFetch('/api/settings', { token: adminToken });
  await jsonFetch('/api/settings', {
    method: 'POST', token: adminToken,
    body: { ...settings, fiscal_mode_enabled: false },
  });

  for (const [username, password] of [[CASHIER, CASHIER_PASS], [CASHIER2, CASHIER2_PASS], [CASHIER3, CASHIER3_PASS], [CASHIER4, CASHIER4_PASS]]) {
    try {
      await jsonFetch('/api/staff', {
        method: 'POST', token: adminToken,
        body: { username, password, role: 'staff', permissions: ['pos:access', 'pos:checkout'] },
      });
    } catch (e) {
      if (!String(e.message).includes('400')) throw e;
    }
  }

  // 只有代管权限、没有报表只读权限的经理，验证 Caja 导航可独立进入
  try {
    await jsonFetch('/api/staff', {
      method: 'POST', token: adminToken,
      body: { username: MANAGER, password: MANAGER_PASS, role: 'manager', permissions: ['shift:manage'] },
    });
  } catch (e) {
    if (!String(e.message).includes('400')) throw e;
  }

  // 商品：用 CSV 导入，保证库存与成本字段齐全
  const csv = ['Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD),Costo (USD),Ubicación,Referencia cruzada', `${SKU},E2E Product,E2E,未分类,50,10.00,5.00,A-E2E,`].join('\n');
  const fd = new FormData();
  fd.append('file', new Blob([csv], { type: 'text/csv' }), 'reportes-e2e.csv');
  const partRes = await fetch(`${API}/api/import/parts`, {
    method: 'POST', headers: { Authorization: `Bearer ${adminToken}` }, body: fd,
  });
  if (!partRes.ok && partRes.status !== 409) throw new Error(`商品注入失败 ${partRes.status}: ${await partRes.text()}`);

  const parts = await jsonFetch('/api/parts', { token: adminToken });
  const part = (Array.isArray(parts) ? parts : parts.items || []).find((x) => x.code === SKU);
  if (!part) throw new Error('找不到 E2E 商品');

  // 客户
  let client = null;
  try {
    client = await jsonFetch('/api/clients', {
      method: 'POST', token: adminToken,
      body: { name: 'E2E Cliente Reportes', phone: '+584140000001', rif_or_cedula: 'V-20345678' },
    });
  } catch (e) {
    if (!String(e.message).includes('400')) throw e;
    const clients = await jsonFetch('/api/clients', { token: adminToken });
    client = (Array.isArray(clients) ? clients : clients.items || []).find((x) => x.name === 'E2E Cliente Reportes');
  }

  // 供应商先落 RIF，采购台账才能带出税号。
  try {
    await jsonFetch('/api/suppliers', {
      method: 'POST', token: adminToken,
      body: { name: 'E2E Proveedor Reportes', rif_or_cedula: 'J-40123456-7' },
    });
  } catch (e) {
    if (!String(e.message).includes('400')) throw e;
  }

  // 采购单 + 全量收货，制造采购/供应商应付/库存流水
  const po = await jsonFetch('/api/purchase-orders', {
    method: 'POST', token: adminToken,
    body: {
      supplier_name: 'E2E Proveedor Reportes',
      po_no: 'E2E-PO-001',
      supplier_invoice_no: 'FAC-E2E-001',
      payment_terms_days: 30,
      iva_amount_usd: 8,
      items: [{ code: SKU, name: 'E2E Product', brand: 'E2E', quantity: 10, unit_price: 5 }],
    },
  });
  await jsonFetch(`/api/purchase-orders/${po.po_id}/receive`, { method: 'POST', token: adminToken, body: {} });

  // 收银员开班
  const cashierToken = await login(CASHIER, CASHIER_PASS);
  await jsonFetch('/api/pos/shifts/open', {
    method: 'POST', token: cashierToken,
    body: { opening_float_usd: 0, opening_float_bs: 0, notes: 'E2E report shift' },
  });

  // 赊账单（客户欠款）+ 现金单（班次流水）
  await jsonFetch('/api/pos/orders', {
    method: 'POST', token: cashierToken,
    body: {
      client_id: client.id, client_name: client.name, payment_method: 'Fiado', sale_mode: 'mayor',
      request_id: 'e2e-report-credit-001',
      items: [{ code: SKU, name: 'E2E Product', brand: 'E2E', quantity: 2, price: 10 }],
    },
  });
  await jsonFetch('/api/pos/orders', {
    method: 'POST', token: cashierToken,
    body: {
      client_name: 'Consumidor final', payment_method: 'Cash_USD',
      // 内部销售不计 IGTF（fiscal_mode 已在上面显式关闭），按货款实收即可。
      payment_splits: { cashUsd: 10, cardPos: 0, pagoMovil: 0, cashBs: 0 },
      request_id: 'e2e-report-cash-001',
      items: [{ code: SKU, name: 'E2E Product', brand: 'E2E', quantity: 1, price: 10 }],
    },
  });

  // 支出归到当前班次
  await jsonFetch('/api/expenses', {
    method: 'POST', token: adminToken,
    body: { category: 'E2E', description: 'E2E report expense', amount: 1, currency: 'USD', payment_method: 'Cash_USD', created_by: ADMIN },
  });

  // 关班，保证本人历史、差异与流水都有数据
  await jsonFetch('/api/pos/shifts/current/close', {
    method: 'POST', token: cashierToken,
    body: {
      actual_cash_usd: 9, actual_cash_bs: 0, actual_card_pos_bs: 0,
      actual_pago_movil_bs: 0, actual_transfer_bs: 0, actual_zelle_usd: 0,
      actual_usdt_usd: 0, authorized_by: ADMIN, auth_mode: 'password', authorization: ADMIN_PASS,
      difference_reason: 'E2E caja difference', notes: 'E2E close',
    },
  });

  // 第二个收银员保持自己的 OPEN 钱箱，验证并发开班互不覆盖
  const cashier2Token = await login(CASHIER2, CASHIER2_PASS);
  await jsonFetch('/api/pos/shifts/open', {
    method: 'POST', token: cashier2Token,
    body: { opening_float_usd: 5, opening_float_bs: 0, notes: 'E2E second cashier shift' },
  });

  console.log(`[Reportes E2E] 种子完成: part=${part.id}, client=${client.id}, po=${po.po_id}`);
}
