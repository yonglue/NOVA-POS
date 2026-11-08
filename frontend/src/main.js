import { createApp } from "vue";
import "./style.css";
import App from "./App.vue";
import { localize } from "./composables/useI18n";

// 直接挂载 App
const app = createApp(App);
// 兼容历史模板中的硬编码西班牙语文案：$tv("文案") 按当前语言翻译
app.config.globalProperties.$tv = (text) => localize(text);
app.mount("#app");

// 注册 Service Worker (PWA 离线支持)
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // 开发环境或没有 https 时静默失败即可
    });
  });
}
