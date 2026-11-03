import { createApp } from "vue";
import "./style.css";
import App from "./App.vue";

// 直接挂载 App
createApp(App).mount("#app");

// 注册 Service Worker (PWA 离线支持)
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // 开发环境或没有 https 时静默失败即可
    });
  });
}
