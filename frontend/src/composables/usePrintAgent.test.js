import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

class FakeWebSocket {
  static OPEN = 1;
  static CONNECTING = 0;
  static CLOSED = 3;
  constructor(url) {
    this.url = url;
    this.readyState = 0;
    this.listeners = {};
    this.sent = [];
    FakeWebSocket.instances.push(this);
    queueMicrotask(() => {
      this.readyState = 1;
      this.onopen?.();
      (this.listeners.open || []).forEach((fn) => fn());
    });
  }
  addEventListener(type, fn) {
    (this.listeners[type] ||= []).push(fn);
  }
  removeEventListener(type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter((x) => x !== fn);
  }
  send(raw) {
    this.sent.push(JSON.parse(raw));
  }
  close() {
    this.readyState = 3;
    this.onclose?.();
  }
}

FakeWebSocket.instances = [];

describe("usePrintAgent timeout handling", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.resetModules();
    FakeWebSocket.instances = [];
    globalThis.WebSocket = FakeWebSocket;
  });
  afterEach(() => {
    vi.useRealTimers();
    delete globalThis.WebSocket;
  });

  it("previous job timer no longer rejects a job queued after its success", async () => {
    const { usePrintAgent } = await import("./usePrintAgent.js");
    const agent = usePrintAgent();

    const p1 = agent.printReceipt({ job: 1 });
    await vi.advanceTimersByTimeAsync(0);
    const ws = FakeWebSocket.instances[0];
    expect(ws).toBeTruthy();
    expect(ws.sent.some((m) => m.type === "print")).toBe(true);

    await vi.advanceTimersByTimeAsync(5000);
    ws.onmessage({ data: JSON.stringify({ type: "print_result", success: true }) });
    await expect(p1).resolves.toBe(true);

    const p2 = agent.printReceipt({ job: 2 });
    await vi.advanceTimersByTimeAsync(1);
    expect(ws.sent.filter((m) => m.type === "print").length).toBe(2);
    let p2Settled = false;
    p2.then(() => { p2Settled = true; }, () => { p2Settled = true; });

    // 到 p1 原来那 10 秒超时点了：p1 已成功，旧计时器必须已清理，不能拒绝 p2。
    await vi.advanceTimersByTimeAsync(5000);
    await Promise.resolve();
    expect(p2Settled).toBe(false);

    ws.onmessage({ data: JSON.stringify({ type: "print_result", success: true }) });
    await expect(p2).resolves.toBe(true);
    ws.close();
  });
});
