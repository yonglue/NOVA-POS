import { beforeEach, describe, expect, it, vi } from "vitest";

const stores = vi.hoisted(() => ({
  snapshots: new Map(),
  payments: new Map(),
  meta: new Map(),
}));

const apiFetchMock = vi.hoisted(() => vi.fn());
const readApiErrorMock = vi.hoisted(() => vi.fn());

vi.mock("../utils/api", () => ({
  apiFetch: apiFetchMock,
  readApiError: readApiErrorMock,
}));
vi.mock("../composables/useI18n", () => ({
  localize: (value) => value,
}));
vi.mock("../offline/db", () => ({
  getOfflineScope: vi.fn(() => "test-scope"),
  putMeta: vi.fn(async (key, value) => {
    stores.meta.set(key, value);
  }),
  getMeta: vi.fn(async (key) => stores.meta.get(key) || ""),
  putMobileSnapshot: vi.fn(async (key, data) => {
    stores.snapshots.set(key, { key, data, updated_at: "2026-12-19T00:00:00.000Z" });
  }),
  getMobileSnapshot: vi.fn(async (key) => stores.snapshots.get(key) || null),
  putMobilePayment: vi.fn(async (item) => {
    stores.payments.set(item.request_id, { ...item });
  }),
  getAllMobilePayments: vi.fn(async () => Array.from(stores.payments.values())),
  deleteMobilePayment: vi.fn(async (requestId) => {
    stores.payments.delete(requestId);
  }),
}));

import { putMobileSnapshot as putMobileSnapshotMock } from "../offline/db";
import {
  fetchMobileCached,
  flushMobilePayments,
  isMobileDataStale,
  isMobileOnline,
  mobileOfflineState,
  queueMobilePayment,
  retryFailedMobilePayments,
} from "./offline";

function jsonResponse(status, data) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  };
}

describe("fetchMobileCached 离线快照", () => {
  beforeEach(() => {
    stores.snapshots.clear();
    apiFetchMock.mockReset();
    mobileOfflineState.browserOnline = true;
    mobileOfflineState.networkDown = false;
  });

  it("在线成功写入快照，请求失败回退最近快照但设备仍视为在线", async () => {
    apiFetchMock.mockResolvedValueOnce(jsonResponse(200, { total: 2 }));
    const online = await fetchMobileCached("/api/dashboard?x=1");
    expect(online).toMatchObject({ ok: true, data: { total: 2 }, fromCache: false });
    expect(stores.snapshots.has("/api/dashboard?x=1::store=default")).toBe(true);
    expect(isMobileDataStale.value).toBe(false);

    apiFetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    const offline = await fetchMobileCached("/api/dashboard?x=1");
    expect(offline).toMatchObject({
      ok: true,
      data: { total: 2 },
      fromCache: true,
      cachedAt: "2026-12-19T00:00:00.000Z",
    });
    expect(mobileOfflineState.networkDown).toBe(true);
    // 设备在线状态只跟浏览器网络事件走，慢请求/临时失败不应禁用保存按钮。
    expect(isMobileOnline.value).toBe(true);
    expect(isMobileDataStale.value).toBe(true);
  });

  it("设备离线状态与缓存陈旧状态分开计算", () => {
    mobileOfflineState.browserOnline = false;
    expect(isMobileOnline.value).toBe(false);
    expect(isMobileDataStale.value).toBe(true);
    mobileOfflineState.browserOnline = true;
    expect(isMobileOnline.value).toBe(true);
    expect(isMobileDataStale.value).toBe(false);
  });

  it("5xx 且存在快照时回退快照，不把设备标为离线", async () => {
    stores.snapshots.set("/api/products::store=default", {
      key: "/api/products::store=default",
      data: { items: [1] },
      updated_at: "2026-12-18T00:00:00.000Z",
    });
    apiFetchMock.mockResolvedValueOnce(jsonResponse(503, { detail: "down" }));
    const result = await fetchMobileCached("/api/products");
    expect(result).toMatchObject({
      ok: true,
      data: { items: [1] },
      fromCache: true,
      cachedAt: "2026-12-18T00:00:00.000Z",
      serverStatus: 503,
    });
    expect(mobileOfflineState.networkDown).toBe(true);
    expect(isMobileOnline.value).toBe(true);
    expect(isMobileDataStale.value).toBe(true);
  });

  it("其他接口成功不会清除已回退快照的数据陈旧状态，同路径成功后恢复", async () => {
    stores.snapshots.set("/api/clients/paginated?page=1::store=default", {
      key: "/api/clients/paginated?page=1::store=default",
      data: { items: [1] },
      updated_at: "2026-12-18T00:00:00.000Z",
    });
    apiFetchMock.mockResolvedValueOnce(jsonResponse(503, { detail: "down" }));
    const cached = await fetchMobileCached("/api/clients/paginated?page=1");
    expect(cached.fromCache).toBe(true);
    expect(isMobileDataStale.value).toBe(true);

    // 并行接口成功（如收款权限检查）不应冲掉刚出现的缓存过期提示
    apiFetchMock.mockResolvedValueOnce(jsonResponse(200, { can_write: true }));
    const access = await fetchMobileCached("/api/mobile/payments/access");
    expect(access.ok).toBe(true);
    expect(mobileOfflineState.networkDown).toBe(true);
    expect(isMobileDataStale.value).toBe(true);

    // 同一接口（忽略 query 变化）重新成功后才清除提示
    apiFetchMock.mockResolvedValueOnce(jsonResponse(200, { items: [1, 2] }));
    const fresh = await fetchMobileCached("/api/clients/paginated?page=1&q=");
    expect(fresh.fromCache).toBe(false);
    expect(mobileOfflineState.networkDown).toBe(false);
    expect(isMobileDataStale.value).toBe(false);
  });

  it("5xx 且无快照时返回失败响应", async () => {
    apiFetchMock.mockResolvedValueOnce(jsonResponse(500, { detail: "boom" }));
    const result = await fetchMobileCached("/api/no-cache");
    expect(result.ok).toBe(false);
    expect(result.status).toBe(500);
  });

  it("快照写入 IndexedDB 变慢时不阻塞页面数据返回", async () => {
    let releaseSnapshot;
    putMobileSnapshotMock.mockImplementationOnce(
      () => new Promise((resolve) => { releaseSnapshot = resolve; }),
    );
    apiFetchMock.mockResolvedValueOnce(jsonResponse(200, { items: [1, 2, 3] }));
    const result = await fetchMobileCached("/api/products/paginated?page=1");
    expect(result).toMatchObject({ ok: true, data: { items: [1, 2, 3] }, fromCache: false });
    expect(releaseSnapshot).toBeTypeOf("function");
    releaseSnapshot();
  });

  it("4xx 不缓存也不回退旧快照", async () => {
    stores.snapshots.set("/api/secret::store=default", {
      key: "/api/secret::store=default",
      data: { old: true },
      updated_at: "2026-12-18T00:00:00.000Z",
    });
    apiFetchMock.mockResolvedValueOnce(jsonResponse(403, { detail: "denied" }));
    const result = await fetchMobileCached("/api/secret");
    expect(result.ok).toBe(false);
    expect(result.status).toBe(403);
    expect(result.data).toBeUndefined();
  });

  it("无快照时网络异常向上抛出", async () => {
    apiFetchMock.mockRejectedValueOnce(new TypeError("offline"));
    await expect(fetchMobileCached("/api/new")).rejects.toThrow("offline");
  });
});

describe("离线收款队列幂等补传", () => {
  beforeEach(() => {
    stores.payments.clear();
    stores.meta.clear();
    apiFetchMock.mockReset();
    readApiErrorMock.mockReset();
    mobileOfflineState.browserOnline = true;
    mobileOfflineState.networkDown = false;
    mobileOfflineState.syncing = false;
    mobileOfflineState.pendingCount = 0;
    mobileOfflineState.failedCount = 0;
  });

  it("入队后用同一个 request_id 补传并删除本地记录", async () => {
    const payload = {
      request_id: "pay-req-1",
      client_id: 7,
      amount: 25,
      currency: "USD",
      payment_method: "EFECTIVO",
    };
    await queueMobilePayment(payload, { clientName: "Ana" });
    expect(mobileOfflineState.pendingCount).toBe(1);

    apiFetchMock.mockImplementationOnce(async (url, options) => {
      expect(url).toBe("/api/mobile/payments");
      expect(options.method).toBe("POST");
      expect(JSON.parse(options.body)).toEqual(payload);
      return jsonResponse(200, { status: "OK", receipt_no: "R-1" });
    });
    const result = await flushMobilePayments();
    expect(result).toMatchObject({ synced: 1, failed: 0 });
    expect(stores.payments.size).toBe(0);
    expect(mobileOfflineState.pendingCount).toBe(0);
    expect(mobileOfflineState.lastSyncAt).toBeTruthy();
  });

  it("4xx 记录错误并跳过自动重试，手动重试仍用原 request_id", async () => {
    const payload = { request_id: "pay-req-2", client_id: 8, amount: 10 };
    await queueMobilePayment(payload);

    readApiErrorMock.mockResolvedValueOnce("Cliente bloqueado");
    apiFetchMock.mockResolvedValueOnce(jsonResponse(409, { detail: "blocked" }));
    const first = await flushMobilePayments();
    expect(first).toMatchObject({ synced: 0, failed: 1 });
    expect(stores.payments.get("pay-req-2").sync_error).toBe("Cliente bloqueado");
    expect(mobileOfflineState.failedCount).toBe(1);

    // 默认 flush 跳过失败项，不重复请求服务器
    const skipped = await flushMobilePayments();
    expect(skipped).toMatchObject({ synced: 0, failed: 0 });
    expect(apiFetchMock).toHaveBeenCalledTimes(1);

    let retriedBody = null;
    apiFetchMock.mockImplementationOnce(async (_url, options) => {
      retriedBody = JSON.parse(options.body);
      return jsonResponse(200, { status: "OK" });
    });
    const retried = await retryFailedMobilePayments();
    expect(retried).toMatchObject({ synced: 1, failed: 0 });
    expect(retriedBody.request_id).toBe("pay-req-2");
    expect(stores.payments.size).toBe(0);
  });

  it("5xx 或网络中断时停止本轮并保留队列待下次重试", async () => {
    await queueMobilePayment({ request_id: "pay-req-3", client_id: 9, amount: 5 });
    apiFetchMock.mockResolvedValueOnce(jsonResponse(503, { detail: "down" }));
    const result = await flushMobilePayments();
    expect(result).toMatchObject({ synced: 0, stopped: true });
    expect(stores.payments.has("pay-req-3")).toBe(true);
    expect(mobileOfflineState.pendingCount).toBe(1);
  });

  it("浏览器离线时直接跳过且不发请求", async () => {
    await queueMobilePayment({ request_id: "pay-req-4", client_id: 9, amount: 5 });
    mobileOfflineState.browserOnline = false;
    const result = await flushMobilePayments();
    expect(result).toMatchObject({ offline: true });
    expect(apiFetchMock).not.toHaveBeenCalled();
  });
});