// @ts-check
// 桌面壳（pywebview/WebView2）不能 window.open：about:blank 会被交给
// Windows ShellExecute，弹出“需要使用新应用打开此 about 链接”。
// 所有 PDF 打印统一走这里：桌面用隐藏 iframe，浏览器保留新标签页。

export const isDesktopShell = () =>
  typeof window !== "undefined" &&
  (Boolean(window.pywebview) ||
    Boolean(window.chrome && window.chrome.webview) ||
    /WebView2/i.test(navigator.userAgent || ""));

const downloadUrl = (url, filename) => {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename || "documento.pdf";
  link.click();
};

const blobToBase64 = (blob) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("No se pudo leer el archivo."));
    reader.onload = () => resolve(String(reader.result || "").split(",")[1] || "");
    reader.readAsDataURL(blob);
  });

/**
 * 保存 PDF 到本地。
 *
 * 桌面壳（WebView2）不支持浏览器下载，<a download> 点了没有任何反应；
 * 所以桌面环境走启动器桥的「另存为」对话框（api.save_file）。
 * 返回 false 表示用户取消或保存失败。
 */
export const saveBlob = async (blob, filename = "documento.pdf") => {
  const api = typeof window !== "undefined" ? window.pywebview?.api : null;
  if (api?.save_file) {
    try {
      return Boolean(await api.save_file(filename, await blobToBase64(blob)));
    } catch (_) {
      return false;
    }
  }
  const url = URL.createObjectURL(blob);
  downloadUrl(url, filename);
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
  return true;
};

/** 桌面壳：隐藏 iframe 渲染并调打印，不经过系统壳。 */
export const printPdfInDesktop = (url) => {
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
  }, 1000);
  setTimeout(() => frame.remove(), 5 * 60_000);
};

/**
 * 展示/打印一个 PDF url。
 * win：浏览器里提前同步打开的空白窗口（保住用户手势，避免弹窗被拦）。
 * 返回是否有可用的展示容器。
 */
export const presentPdf = (url, { filename = "documento.pdf", win = null } = {}) => {
  if (isDesktopShell()) {
    printPdfInDesktop(url);
    return true;
  }
  if (win && !win.closed) {
    win.location.href = url;
    return true;
  }
  const opened = window.open(url, "_blank");
  if (!opened) {
    downloadUrl(url, filename);
    return false;
  }
  return true;
};
