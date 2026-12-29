
import fs from 'node:fs'
import path from 'node:path'

// 固定安装实例：同一 E2E 库反复跑时始终复用同一台测试设备。
const E2E_INSTALL_ID = 'inst-e2e-main-000000000001'

const fetchWithTimeout = async (url, options = {}, timeout = 5000) => {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetch(url, { ...options, signal: controller.signal });
    clearTimeout(id);
    return response;
  } catch (error) {
    clearTimeout(id);
    if (error.name === 'AbortError') throw new Error(`请求超时 (5s): ${url}`);
    throw error;
  }
};

export default async function globalSetup() {
  console.log('\n [GlobalSetup] 开始重置测试数据...')
  const API_BASE = process.env.PW_API_BASE
  const ADMIN_USER = process.env.PW_ADMIN_USER || 'admin'
  const ADMIN_PASS = process.env.PW_ADMIN_PASS
if (!API_BASE) throw new Error('❌ 缺少环境变量 PW_API_BASE，拒绝在真实库上注入测试数据！')
if (!ADMIN_PASS) throw new Error('❌ 缺少环境变量 PW_ADMIN_PASS，拒绝运行测试！')

  // 1. 尝试 setup（admin 已存在会返回 4xx，忽略）
  try {
    const setupRes = await fetch(`${API_BASE}/api/auth/setup`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: ADMIN_USER, password: ADMIN_PASS })
    })
    console.log(`[GlobalSetup] admin setup 状态: ${setupRes.status}（已存在属正常）`)
  } catch (e) {
    console.log(`[GlobalSetup] admin setup 跳过: ${e.message}`)
  }

  // 2. 登录必须成功，否则 throw
  const loginRes = await fetch(`${API_BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: ADMIN_USER, password: ADMIN_PASS })
  })
  if (!loginRes.ok) {
    const text = await loginRes.text()
    throw new Error(`[GlobalSetup] 登录失败 HTTP ${loginRes.status}（确认 PW_ADMIN_PASS 与后端一致）: ${text}`)
  }
  const { access_token: token } = await loginRes.json()
  if (!token) throw new Error('[GlobalSetup] 登录成功但没拿到 token')
  console.log('[GlobalSetup] admin 登录成功')

  // 2b. 绑定一台固定的 E2E 设备。
  // 浏览器每次清 localStorage 后都会用同一个 install_id 重新注册；
  // 这里先把它绑定好，fixture 再把 device_id 注入每个页面，避免所有
  // POS/收款写请求 403 DEVICE_NOT_BOUND。
  const deviceFile = process.env.PW_E2E_DEVICE_FILE
  if (!deviceFile) throw new Error('[GlobalSetup] 缺少 PW_E2E_DEVICE_FILE')
  const enrollRes = await fetch(`${API_BASE}/api/pos/device/enroll`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      install_id: E2E_INSTALL_ID,
      hostname: 'Playwright E2E',
      os_name: 'Linux',
      app_version: 'e2e',
    }),
  })
  if (!enrollRes.ok) {
    throw new Error(`[GlobalSetup] 设备注册失败 HTTP ${enrollRes.status}: ${await enrollRes.text()}`)
  }
  const enrolledDevice = await enrollRes.json()
  const registerCode = `caja-e2e-${enrolledDevice.device_id.slice(-6).toLowerCase()}`
  const bindRes = await fetch(
    `${API_BASE}/api/pos/devices/${encodeURIComponent(enrolledDevice.device_id)}/bind`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ register_code: registerCode }),
    },
  )
  if (!bindRes.ok) {
    throw new Error(`[GlobalSetup] 设备绑定失败 HTTP ${bindRes.status}: ${await bindRes.text()}`)
  }
  fs.mkdirSync(path.dirname(deviceFile), { recursive: true })
  fs.writeFileSync(
    deviceFile,
    JSON.stringify({
      install_id: E2E_INSTALL_ID,
      device_id: enrolledDevice.device_id,
      register_code: registerCode,
    }),
  )
  console.log(`[GlobalSetup] E2E 设备已绑定 #${enrolledDevice.device_id} → ${registerCode}`)

  // 3. 4.12.0 起所有收银写操作都要求本班次已点钞开班；
  // E2E 直接调接口开一个 0 备用金班次，避免每个 POS 用例各自点开班。
  const shiftRes = await fetch(`${API_BASE}/api/pos/shifts/open`, {
    method: 'POST',
    headers: { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ opening_float_usd: 0, opening_float_bs: 0, notes: 'E2E global shift' })
  })
  if (!shiftRes.ok) {
    throw new Error(`[GlobalSetup] 开班失败 HTTP ${shiftRes.status}: ${await shiftRes.text()}`)
  }
  const shiftBody = await shiftRes.json()
  console.log(`[GlobalSetup] admin 班次已就绪 #${shiftBody.shift?.id ?? shiftBody.id ?? '?'}`)

  // 4. 商品 TK-12345 用 import_parts upsert（可重入，新商品带初始库存 999）
  // 表头必须是当前通用导入模板（西语标准列）；英文旧表头会被后端 400 拒绝。
  const csv = [
    'Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD),Costo (USD),Ubicación,Referencia cruzada',
    'TK-12345,E2E Product,GENERAL,未分类,999,77.00,50.00,A-1,'
  ].join('\n')
  const formData = new FormData()
  formData.append('file', new Blob([csv], { type: 'text/csv' }), 'e2e-fixture.csv')
  const partRes = await fetch(`${API_BASE}/api/import/parts`, {
    method: 'POST',
    headers: { 'Authorization': `Bearer ${token}` },
    body: formData
  })
  if (!partRes.ok) {
    if (partRes.status === 409) {
      console.log('[GlobalSetup] ⚠️ 商品 TK-12345 已存在 (HTTP 409)，跳过重复注入')
    } else {
      const text = await partRes.text()
      throw new Error(`[GlobalSetup] 商品注入失败 HTTP ${partRes.status}: ${text}`)
    }
  } else {
    console.log('[GlobalSetup] 商品 TK-12345 已 upsert（stock=999）')
  }

  // 5. 客户 elias（幂等：存在则跳过）
  const checkRes = await fetch(`${API_BASE}/api/clients`, {
    headers: { 'Authorization': `Bearer ${token}` }
  })
  let clientExists = false
  if (checkRes.ok) {
    try {
      const data = await checkRes.json()
      const clients = Array.isArray(data) ? data : (data.items || data.data || [])
      clientExists = clients.some(c => c && c.name === 'elias')
    } catch { /* 格式不对就当不存在 */ }
  }
  if (clientExists) {
    console.log('[GlobalSetup] 客户 elias 已存在，跳过')
  } else {
    const clientRes = await fetch(`${API_BASE}/api/clients`, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: 'elias', phone: '+584140000000', rif_or_cedula: 'V-12345678' })
    })
    if (!clientRes.ok) {
      const text = await clientRes.text()
      throw new Error(`[GlobalSetup] 客户创建失败 HTTP ${clientRes.status}: ${text}`)
    }
    console.log('[GlobalSetup] 客户 elias 已创建')
  }

    // 6. 批量生成入库流水（确保分页测试有 2 页以上数据）
  console.log('⏳ [GlobalSetup] 正在生成分页测试流水...')
  
  // 先查询 TK-12345 的 part_id
  const partsRes = await fetchWithTimeout(`${API_BASE}/api/parts`, {
    headers: { 'Authorization': `Bearer ${token}` }
  })
  const partsData = await partsRes.json()
  const parts = Array.isArray(partsData) ? partsData : (partsData.items || partsData.data || [])
  const tkPart = parts.find(p => p.code === 'TK-12345')
  
  if (!tkPart) {
    console.warn('[GlobalSetup] 没找到 TK-12345，无法生成流水')
  } else {
    // 兼容不同的字段命名
    const pId = tkPart.id || tkPart.part_id || tkPart.ID
    if (!pId) {
      console.error('[GlobalSetup] 商品找不到 ID 字段，原始数据:', tkPart)
    } else {
      for (let i = 0; i < 25; i++) {
        const stockRes = await fetchWithTimeout(`${API_BASE}/api/inventory/stock-in`, {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ items: [{ part_id: pId, quantity: 1 }] })
        })
        if (!stockRes.ok) {
          const errData = await stockRes.json().catch(() => ({}))
          console.error(`[GlobalSetup] 流水报错 ${stockRes.status}:`, errData)
        }
      }
      console.log('[GlobalSetup] 分页流水注入完毕')
    }
  }

  console.log('[GlobalSetup] 测试数据准备完毕\n')
}
