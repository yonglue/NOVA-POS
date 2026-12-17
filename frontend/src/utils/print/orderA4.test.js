import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({
  apiFetch: vi.fn(),
  readApiError: vi.fn(async () => "api error"),
}));

import { apiFetch } from "../api";
import { printOrPreviewOrderA4 } from "./orderA4";

const pdfBlob = () => new Blob(["%PDF-1.4"], { type: "application/pdf" });

describe("printOrPreviewOrderA4 desktop shell", () => {
  beforeEach(() => {
    window.pywebview = {};
    window.print = vi.fn();
    apiFetch.mockResolvedValue({ ok: true, blob: async () => pdfBlob() });
    document.body.innerHTML = "";
  });

  afterEach(() => {
    delete window.pywebview;
    document.body.innerHTML = "";
    vi.clearAllMocks();
  });

  it("uses the silent print agent and never opens a print dialog on success", async () => {
    const agent = vi.fn(async () => true);
    const handled = await printOrPreviewOrderA4(532, {
      source: "order",
      filename: "Pedido_532.pdf",
      printViaAgent: agent,
    });
    expect(handled).toBe(true);
    expect(agent).toHaveBeenCalledTimes(1);
    expect(document.querySelector("iframe")).toBeNull();
    expect(window.print).not.toHaveBeenCalled();
  });

  it("throws when the agent fails instead of falling back to window.print()", async () => {
    const agent = vi.fn(async () => {
      throw new Error("Agente de impresión no disponible");
    });
    await expect(
      printOrPreviewOrderA4(532, {
        source: "order",
        filename: "Pedido_532.pdf",
        printViaAgent: agent,
      }),
    ).rejects.toThrow("Agente de impresión no disponible");
    expect(document.querySelector("iframe")).toBeNull();
    expect(window.print).not.toHaveBeenCalled();
  });
});
