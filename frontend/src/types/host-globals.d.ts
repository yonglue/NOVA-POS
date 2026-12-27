/**
 * 桌面壳（pywebview / WebView2）与旧浏览器注入的非标准全局属性。
 * 仅供 tsc / @ts-check 类型检查使用，不参与打包。
 */
export {};

declare global {
  interface Window {
    /** pywebview 桌面壳注入的桥接对象（存在即桌面安装包） */
    pywebview?: {
      /** 启动器暴露给页面的桥方法；具体方法名由 pywebview 运行时注入 */
      api?: {
        quit_app?: () => Promise<unknown> | unknown;
        save_file?: (filename: string, data: string) => Promise<unknown> | unknown;
        [key: string]: any;
      };
    };
    /** WebView2 / Chromium 内核注入，桌面壳首帧判定依赖 window.chrome.webview */
    chrome?: { webview?: unknown };
    /** Safari 旧版带前缀的 AudioContext */
    webkitAudioContext?: typeof AudioContext;
  }
}
