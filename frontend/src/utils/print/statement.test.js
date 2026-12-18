import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
import { printStatement } from "./statement";

describe("printStatement", () => {
  beforeEach(() => {
    document.body.innerHTML = `
      <div id="app"></div>
      <div id="statement-print-template"><div class="sp-title">Estado de Cuenta</div></div>
    `;
    vi.stubGlobal("requestAnimationFrame", (cb) => cb());
    window.print = vi.fn();
  });

  afterEach(() => {
    document.body.className = "";
    document.body.innerHTML = "";
    vi.unstubAllGlobals();
  });

  it("copies the print template to a body-level root and cleans up after printing", () => {
    printStatement();

    const root = document.getElementById("statement-print-root");
    expect(root).not.toBeNull();
    expect(root.querySelector(".sp-title")?.textContent).toBe("Estado de Cuenta");
    expect(document.body.classList.contains("statement-printing")).toBe(true);
    expect(window.print).toHaveBeenCalledTimes(1);

    window.dispatchEvent(new Event("afterprint"));
    expect(document.getElementById("statement-print-root")).toBeNull();
    expect(document.body.classList.contains("statement-printing")).toBe(false);
  });
});
