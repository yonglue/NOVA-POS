import { describe, it, expect, vi, afterEach } from "vitest";
import {
  apiFetch,
  authStorage,
  clearAuthStorage,
  setAuthReadCacheCleaner,
  AUTH_CURRENT_USER_KEY,
  AUTH_TOKEN_KEY,
} from "./api";

describe("apiFetch", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    setAuthReadCacheCleaner(null);
    clearAuthStorage();
  });

  it("不修改调用方传入的 options，并注入 X-Request-Id", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ status: 200, ok: true });
    vi.stubGlobal("fetch", fetchMock);

    const options = {
      method: "POST",
      body: JSON.stringify({ a: 1 }),
      headers: { "X-Custom": "1" },
      silent: true,
      offline: { queueOnFail: true },
      requestId: "req-9",
    };
    const snapshot = { ...options };

    await apiFetch("/api/test", options);

    expect(options).toEqual(snapshot);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toContain("/api/test");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(options.body);
    expect(init.headers["X-Request-Id"]).toBe("req-9");
    expect(init.headers["X-Custom"]).toBe("1");
    expect(init.silent).toBeUndefined();
    expect(init.offline).toBeUndefined();
    expect(init.requestId).toBeUndefined();
  });

  it("clearAuthStorage 在移除账号信息前触发只读缓存清理钩子", () => {
    let seenUser = null;
    setAuthReadCacheCleaner(() => {
      seenUser = authStorage.getItem(AUTH_CURRENT_USER_KEY);
      return Promise.resolve();
    });
    authStorage.setItem(AUTH_TOKEN_KEY, "token-1");
    authStorage.setItem(AUTH_CURRENT_USER_KEY, JSON.stringify({ username: "ana" }));

    clearAuthStorage();

    expect(seenUser).toContain("ana");
    expect(authStorage.getItem(AUTH_CURRENT_USER_KEY)).toBeNull();
    expect(authStorage.getItem(AUTH_TOKEN_KEY)).toBeNull();
  });
});
