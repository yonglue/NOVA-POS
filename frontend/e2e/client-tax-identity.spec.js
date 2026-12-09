import { test, expect } from '@playwright/test'

const USERNAME = process.env.PW_ADMIN_USER || 'admin'
const PASSWORD = process.env.PW_ADMIN_PASS
if (!PASSWORD) throw new Error('缺少环境变量 PW_ADMIN_PASS，请先 export PW_ADMIN_PASS=<admin密码>')

async function login(page) {
  await page.goto('/')
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload()
  await page.locator('input[type="password"]').fill(PASSWORD)
  await page.locator('form input:not([type="password"])').first().fill(USERNAME)
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('nav')).toBeVisible()
}

test('客户税务身份可从新建到编辑保存，SPE 清空日期，细分身份保留', async ({ page }) => {
  const marker = `TAX_UI_${Date.now()}`
  await login(page)

  await page.locator('[data-testid="nav-clients"]').click()
  await expect(page.locator('[data-testid="search-clients"]')).toBeVisible()

  await page.getByRole('button', { name: 'Nuevo cliente' }).first().click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()

  await dialog.locator('input').first().fill(marker)
  await dialog.getByRole('button', { name: 'No agente / Consumidor final' }).click()
  await page.getByRole('option', { name: 'Especial (SPE)' }).click()
  await dialog.locator('input[placeholder="12345678-9"]').fill('J-12345678-9')
  await dialog.locator('input[type="date"]').fill('2027-12-31')
  await dialog.getByRole('button', { name: 'Crear Cliente' }).click()
  await expect(dialog).toBeHidden({ timeout: 10000 })

  await page.locator('[data-testid="search-clients"]').fill(marker)
  const row = page.locator('tbody tr').filter({ hasText: marker })
  await expect(row).toHaveCount(1)
  await expect(row).toContainText('Contribuyente especial')

  const token = await page.evaluate(() => sessionStorage.getItem('tostiyk_token'))
  const apiBase = process.env.PW_API_BASE || 'http://127.0.0.1:8000'
  const clients = await (await fetch(`${apiBase}/api/clients?search=${encodeURIComponent(marker)}`, {
    headers: { Authorization: `Bearer ${token}` },
  })).json()
  const created = (Array.isArray(clients) ? clients : clients.items || []).find((c) => c.name === marker)
  expect(created).toBeTruthy()
  expect(created.tax_agent_type).toBe('SPE')
  expect(created.spe_valid_until).toBe('2027-12-31')
  expect(created.is_special_taxpayer).toBe(true)

  await row.click()
  await page.getByRole('button', { name: 'Editar' }).click()
  const editDialog = page.getByRole('dialog')
  await expect(editDialog).toBeVisible()
  await expect(editDialog.locator('input[type="date"]')).toHaveValue('2027-12-31')
  await editDialog.getByRole('button', { name: 'Especial (SPE)' }).click()
  await page.getByRole('option', { name: 'Ente público' }).click()
  await expect(editDialog.locator('input[type="date"]')).toHaveCount(0)
  await editDialog.getByRole('button', { name: 'Guardar cambios' }).click()
  await expect(editDialog).toBeHidden({ timeout: 10000 })

  const edited = await (await fetch(`${apiBase}/api/clients?search=${encodeURIComponent(marker)}`, {
    headers: { Authorization: `Bearer ${token}` },
  })).json()
  const updated = (Array.isArray(edited) ? edited : edited.items || []).find((c) => c.name === marker)
  expect(updated.tax_agent_type).toBe('STATE')
  expect(updated.spe_valid_until).toBeNull()
  expect(updated.is_special_taxpayer).toBe(true)
})
