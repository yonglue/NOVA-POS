import { apiFetch, readApiError } from "../api";
import { isDesktopShell } from "./pdf";

const downloadBlob = (url, filename) => {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename || "documento.pdf";
  link.click();
};

/**
 * 打开/打印销售 A4（订单或报价单）。
 *
 * - 桌面壳：隐藏 iframe 直接调打印，不经过系统壳。
 * - 浏览器：优先使用调用方提前打开的窗口，避免 await 后被弹窗拦截；
 *   没有窗口时再尝试打开，失败则下载 PDF。
 *
 * 返回 true 表示已经交给打印/预览容器。
 */
export async function printOrPreviewOrderA4(
  recordId,
  {
    source = "order",
    win = null,
    filename = "documento.pdf",
    printViaAgent = null,
    previewOnly = false,
  } = {},
) {
  const id = Number(recordId);
  if (!Number.isInteger(id) || id <= 0) {
    throw new Error("No se pudo identificar el documento.");
  }

  const desktop = isDesktopShell();
  let target = desktop ? null : win;

  // 浏览器预览/打印兜底都需要一个窗口来接住用户手势；agent 直接打印时不需要。
  if (!desktop && !target && (!printViaAgent || previewOnly)) {
    target = window.open("about:blank", "_blank");
  }
  if (target) {
    try {
      target.document.title = "Cargando PDF...";
      target.document.body.textContent = "Cargando PDF...";
    } catch (_) {
      /* about:blank 跨域限制时忽略 */
    }
  }

  try {
    const res = await apiFetch(
      `/api/quotations/download/${id}?source=${source}`,
    );
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();

    // 优先走本地 Print Agent：A4 由系统 PDF 打印机静默出纸，不打开浏览器标签。
    if (!previewOnly && printViaAgent) {
      try {
        const printed = await printViaAgent(blob, filename);
        if (printed) {
          if (target && !target.closed) target.close();
          return true;
        }
      } catch (err) {
        console.warn("A4 静默打印失败，降级为浏览器预览:", err);
      }
    }

    const url = URL.createObjectURL(blob);

    // 桌面壳没有 window.open；预览仍走隐藏 iframe 打印，避免打开系统浏览器。
    if (desktop) {
      const frame = document.createElement("iframe");
      frame.style.cssText =
        "position:fixed;left:-10px;top:-10px;width:1px;height:1px;opacity:0;border:0";
      frame.src = url;
      document.body.appendChild(frame);
      setTimeout(() => {
        try {
          frame.contentWindow.focus();
          frame.contentWindow.print();
        } catch (_) {
          /* 打印被拒时保留 iframe 让用户手动处理 */
        }
        setTimeout(() => {
          frame.remove();
          URL.revokeObjectURL(url);
        }, 120000);
      }, 1200);
      return true;
    }

    if (!target || target.closed) {
      // Agent 失败或调用方没预开窗口时，最后再尝试一次；被拦截就下载 PDF。
      target = window.open("about:blank", "_blank");
    }
    if (!target || target.closed) {
      downloadBlob(url, filename);
      setTimeout(() => URL.revokeObjectURL(url), 120000);
      return false;
    }

    // 直接在 about:blank 里挂 iframe：比跨进程导航 blob: 更稳，
    // 也不会停在“Cargando PDF...”。
    const frame = target.document.createElement("iframe");
    frame.title = "Vista previa A4";
    frame.style.cssText = "width:100%;height:100vh;border:0;display:block";
    target.document.body.style.margin = "0";
    target.document.body.replaceChildren(frame);
    frame.src = url;
    setTimeout(() => URL.revokeObjectURL(url), 5 * 60_000);
    return true;
  } catch (err) {
    if (target && !target.closed) target.close();
    throw err;
  }
}
