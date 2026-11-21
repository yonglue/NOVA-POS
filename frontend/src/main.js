import { createApp } from "vue";
import "./style.css";
import App from "./App.vue";
import { localize } from "./composables/useI18n";
import { useLicense } from "./composables/useLicense";

// 直接挂载 App
const app = createApp(App);

// License 只读期：所有标记为 data-license-write 的按钮统一拦截并提示。
// 导出/打印/查询/改密码/备份触发等白名单按钮不标记。
const { readOnly, openReadOnlyNotice } = useLicense();
document.addEventListener(
  "click",
  (event) => {
    if (!readOnly.value) return;
    const target = event.target?.closest?.("[data-license-write]");
    if (!target) return;
    event.preventDefault();
    event.stopPropagation();
    openReadOnlyNotice();
  },
  true,
);
// 兼容历史模板中的硬编码西班牙语文案：$tv("文案") 按当前语言翻译
app.config.globalProperties.$tv = (text) => localize(text);
app.mount("#app");

// 注册 Service Worker (PWA 离线支持)
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // 开发环境或没有 https 时静默失败即可
    });
  });
}
