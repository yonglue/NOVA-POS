import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cachePrintTemplateRecord,
  clearPrintTemplateCache,
  readPrintTemplateLayout,
  refreshPrintTemplate,
} from "./usePrintTemplate";

const customRecord = {
  source: "custom",
  version: 2,
  body: { schema: 1, blocks: [{ type: "header", enabled: true, options: {} }] },
};
const builtinRecord = {
  source: "builtin",
  version: null,
  body: { schema: 1, blocks: [] },
};

beforeEach(() => {
  clearPrintTemplateCache();
  localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("usePrintTemplate cache", () => {
  it("returns a layout only for custom templates", () => {
    cachePrintTemplateRecord("sales_receipt", "thermal80", "html", customRecord);
    expect(readPrintTemplateLayout("sales_receipt", "thermal80", "html")).toEqual(customRecord.body);

    cachePrintTemplateRecord("sales_receipt", "thermal58", "html", builtinRecord);
    expect(readPrintTemplateLayout("sales_receipt", "thermal58", "html")).toBeNull();
  });

  it("persists custom layout across memory resets via localStorage", async () => {
    const fetchMock = vi.fn(async () =>
      new Response(JSON.stringify(customRecord), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const layout = await refreshPrintTemplate("sales_receipt", "thermal80", "escpos", { force: true });
    expect(layout).toEqual(customRecord.body);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(String(fetchMock.mock.calls[0][0])).toContain("/api/print-templates/sales_receipt/thermal80/escpos");

    // 第二次在缓存有效期内不再请求
    await refreshPrintTemplate("sales_receipt", "thermal80", "escpos");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(readPrintTemplateLayout("sales_receipt", "thermal80", "escpos")).toEqual(customRecord.body);
  });

  it("keeps the cached layout when refresh fails", async () => {
    cachePrintTemplateRecord("label", "label", "html", customRecord);
    vi.stubGlobal("fetch", vi.fn(async () => new Response("boom", { status: 500 })));

    const layout = await refreshPrintTemplate("label", "label", "html", { force: true });
    expect(layout).toEqual(customRecord.body);
  });

  it("returns null when nothing is cached and the server is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("offline"); }));
    const layout = await refreshPrintTemplate("quotation", "a4", "pdf", { force: true });
    expect(layout).toBeNull();
  });

  it("syncs html and escpos cache for thermal receipts (shared backend template)", async () => {
    cachePrintTemplateRecord("sales_receipt", "thermal80", "html", customRecord);
    expect(readPrintTemplateLayout("sales_receipt", "thermal80", "escpos")).toEqual(customRecord.body);

    // 其他单据/纸张不共享：label html 不会写到 escpos
    cachePrintTemplateRecord("label", "label", "html", customRecord);
    expect(readPrintTemplateLayout("label", "label", "escpos")).toBeNull();

    // 保存新版式后强制刷新 html，escpos 实打立即拿到新 body，而不是旧缓存
    const nextRecord = {
      source: "custom",
      version: 3,
      body: { schema: 1, blocks: [{ type: "header", enabled: true, options: { show_rif: false } }] },
    };
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(nextRecord), { status: 200 })));
    const refreshed = await refreshPrintTemplate("sales_receipt", "thermal80", "html", { force: true });
    expect(refreshed).toEqual(nextRecord.body);
    expect(readPrintTemplateLayout("sales_receipt", "thermal80", "escpos")).toEqual(nextRecord.body);
  });
});