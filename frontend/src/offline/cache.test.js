import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearOfflineCache,
  fetchJsonWithCache,
  getOfflineCacheAt,
  loadOfflineCache,
  saveOfflineCache,
} from "./cache";

describe("offline/cache", () => {
  beforeEach(() => {
    clearOfflineCache();
  });

  it("保存后可读取并以作用域隔离", () => {
    saveOfflineCache("partes", [{ id: 1 }]);
    expect(loadOfflineCache("partes")).toEqual([{ id: 1 }]);
    expect(typeof getOfflineCacheAt("partes")).toBe("number");
    expect(loadOfflineCache("missing")).toBeNull();
  });

  it("clearOfflineCache 只清指定 key 或当前前缀", () => {
    saveOfflineCache("a", 1);
    saveOfflineCache("b", 2);
    clearOfflineCache(["a"]);
    expect(loadOfflineCache("a")).toBeNull();
    expect(loadOfflineCache("b")).toBe(2);
    clearOfflineCache();
    expect(loadOfflineCache("b")).toBeNull();
  });

  it("联网成功写入快照，异常时回退快照", async () => {
    const okFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ rate: 100 }),
    });
    const fresh = await fetchJsonWithCache(okFetch, "/api/rate", "rate");
    expect(fresh).toEqual({ rate: 100 });
    expect(loadOfflineCache("rate")).toEqual({ rate: 100 });

    const failFetch = vi.fn().mockRejectedValue(new Error("offline"));
    const fallback = await fetchJsonWithCache(failFetch, "/api/rate", "rate");
    expect(fallback).toEqual({ rate: 100 });

    // 非 2xx 也不覆盖已有快照
    const badFetch = vi.fn().mockResolvedValue({ ok: false, json: async () => ({}) });
    const kept = await fetchJsonWithCache(badFetch, "/api/rate", "rate");
    expect(kept).toEqual({ rate: 100 });
  });

  it("损坏的快照返回 null 不抛错", () => {
    localStorage.setItem(
      `novapos_offline_cache_v1:${window.location.origin}:broken`,
      "{not-json",
    );
    expect(loadOfflineCache("broken")).toBeNull();
  });
});