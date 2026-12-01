// frontend/e2e/offline-queue.spec.js
// 直接 page.evaluate 调 offline/db.js，验证 IndexedDB 底层语义。
// 不登录、不动 UI，纯底层单测。
import { test, expect } from '@playwright/test'

test.describe('离线队列 (IndexedDB 底层)', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/')
    await page.evaluate(async () => {
      const mod = await import('/src/offline/db.js')
      await mod.clearAll()
    })
  })

  test('putOrder + getAllOrders + getOrderCount', async ({ page }) => {
    const result = await page.evaluate(async () => {
      const mod = await import('/src/offline/db.js')
      await mod.putOrder({ local_id: 'L1', total_usd: 10 })
      await mod.putOrder({ local_id: 'L2', total_usd: 20 })
      const count = await mod.getOrderCount()
      const all = await mod.getAllOrders()
      return {
        count,
        keys: all.map((o) => o.local_id).sort(),
      }
    })
    expect(result.count).toBe(2)
    expect(result.keys).toEqual(['L1', 'L2'])
  })

  test('deleteOrder 减少数量', async ({ page }) => {
    const result = await page.evaluate(async () => {
      const mod = await import('/src/offline/db.js')
      await mod.putOrder({ local_id: 'L1' })
      await mod.putOrder({ local_id: 'L2' })
      await mod.putOrder({ local_id: 'L3' })
      await mod.deleteOrder('L2')
      const all = await mod.getAllOrders()
      return all.map((o) => o.local_id).sort()
    })
    expect(result).toEqual(['L1', 'L3'])
  })

  test('clearFailedOrders 只删除带 sync_error 的死信', async ({ page }) => {
    const result = await page.evaluate(async () => {
      const db = await import('/src/offline/db.js')
      const { useOfflineQueue } = await import('/src/composables/useOfflineQueue.js')
      await db.putOrder({ local_id: 'FAILED', sync_error: 'HTTP 422' })
      await db.putOrder({ local_id: 'PENDING' })

      const queue = useOfflineQueue()
      await queue.refreshCount()
      const countsBefore = {
        pending: queue.pendingCount.value,
        failed: queue.failedCount.value,
      }
      const removed = await queue.clearFailedOrders()
      const remaining = (await db.getAllOrders()).map((order) => order.local_id)
      return {
        countsBefore,
        removed,
        countsAfter: {
          pending: queue.pendingCount.value,
          failed: queue.failedCount.value,
        },
        remaining,
      }
    })

    expect(result.countsBefore).toEqual({ pending: 2, failed: 1 })
    expect(result.removed).toBe(1)
    expect(result.countsAfter).toEqual({ pending: 1, failed: 0 })
    expect(result.remaining).toEqual(['PENDING'])
  })

  test('clearOrders + clearAll', async ({ page }) => {
    const result = await page.evaluate(async () => {
      const mod = await import('/src/offline/db.js')
      await mod.putOrder({ local_id: 'L1' })
      await mod.putOrder({ local_id: 'L2' })
      await mod.putMeta('last_sync_at', 'X')
      await mod.clearOrders()
      const afterClearOrders = await mod.getOrderCount()
      await mod.putMeta('k2', 'v2')
      await mod.clearAll()
      const all = await mod.getAllOrders()
      const meta = await mod.getMeta('k2')
      return { afterClearOrders, allLen: all.length, meta }
    })
    expect(result.afterClearOrders).toBe(0)
    expect(result.allLen).toBe(0)
    expect(result.meta).toBeUndefined()
  })

  test('不同登录账号的离线队列与商品缓存互相隔离', async ({ page }) => {
    const result = await page.evaluate(async () => {
      const db = await import('/src/offline/db.js')
      const setUser = (username, role = 'cashier') => {
        sessionStorage.setItem(
          'tostiyk_current_user',
          JSON.stringify({ username, role, permissions: [] }),
        )
      }

      setUser('cashier-a')
      const nameA = db.getOfflineDBName()
      await db.clearAll()
      await db.putOrder({ local_id: 'A-1' })
      await db.putParts([{ id: 1, name: 'A-ONLY' }])

      setUser('cashier-b')
      const nameB = db.getOfflineDBName()
      const bOrdersBefore = (await db.getAllOrders()).length
      const bPartsBefore = (await db.getAllParts()).length
      await db.clearAll()
      await db.putOrder({ local_id: 'B-1' })
      const bCount = await db.getOrderCount()

      setUser('cashier-a')
      const aCount = await db.getOrderCount()
      const aParts = (await db.getAllParts()).length

      return {
        nameA,
        nameB,
        bOrdersBefore,
        bPartsBefore,
        bCount,
        aCount,
        aParts,
      }
    })

    expect(result.nameA).not.toBe(result.nameB)
    expect(result.bOrdersBefore).toBe(0)
    expect(result.bPartsBefore).toBe(0)
    expect(result.bCount).toBe(1)
    expect(result.aCount).toBe(1)
    expect(result.aParts).toBe(1)

    // 清理两个账号的库，避免影响后续用例
    await page.evaluate(async () => {
      const db = await import('/src/offline/db.js')
      const setUser = (username, role = 'cashier') => {
        sessionStorage.setItem(
          'tostiyk_current_user',
          JSON.stringify({ username, role, permissions: [] }),
        )
      }
      setUser('cashier-a')
      await db.clearAll()
      setUser('cashier-b')
      await db.clearAll()
      sessionStorage.removeItem('tostiyk_current_user')
      await db.closeDB()
    })
  })

  test('旧版全局 IndexedDB 被清理', async ({ page }) => {
    const result = await page.evaluate(async () => {
      const legacyName = 'tostiyk_offline'
      await new Promise((resolve, reject) => {
        const req = indexedDB.open(legacyName, 1)
        req.onupgradeneeded = (evt) => {
          const db = evt.target.result
          if (!db.objectStoreNames.contains('pending_orders')) {
            db.createObjectStore('pending_orders', { keyPath: 'local_id' })
              .put({ local_id: 'LEGACY-1' })
          }
        }
        req.onsuccess = () => {
          req.result.close()
          resolve()
        }
        req.onerror = () => reject(req.error)
      })

      const db = await import('/src/offline/db.js')
      await db.purgeLegacyDB()
      if (!indexedDB.databases) return null
      const names = (await indexedDB.databases()).map((item) => item.name)
      return { exists: names.includes(legacyName) }
    })

    expect(result).not.toBeNull()
    expect(result.exists).toBe(false)
  })
})
