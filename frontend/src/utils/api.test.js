import { describe, it, expect, vi, afterEach } from "vitest";
import { apiFetch } from "./api";

describe("apiFetch", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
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
});
