import { createApp, h } from "vue";
import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import "./style.css";
import App from "./App.vue";
import AppErrorBoundary from "./components/AppErrorBoundary.vue";
import { localize, getLanguage, loadPhrasebook } from "./composables/useI18n";
import { useLicense } from "./composables/useLicense";
import { useNotifications } from "./composables/useNotifications";
import { installMobileZoomLock } from "./mobile/zoomLock";

// 客显窗口：不加载主界面、不要求登录，只跑一个只读大屏。
// 用独立入口而不是在 App.vue 里 v-if，是因为副屏不该拉起整个后台
// （侧栏、许可证轮询、Service Worker 注册都不需要）。
const isDisplay = new URLSearchParams(window.location.search).get("display") === "1";

// 当前语言的词库 JSON 先加载完再挂载，避免首屏先闪一下西语原文。
// loadPhrasebook 内部会吞掉加载失败并回退原文，不会阻塞启动。
if (isDisplay) {
  Promise.all([
    import("./display/CustomerDisplayView.vue"),
    loadPhrasebook(getLanguage()),
  ]).then(([{ default: CustomerDisplayView }]) => {
    const displayApp = createApp(CustomerDisplayView);
    displayApp.config.globalProperties.$tv = (text) => localize(text);
    displayApp.mount("#app");
  });
} else {
  loadPhrasebook(getLanguage()).then(() => mountMainApp());
}

function mountMainApp() {
  // 移动端登录页与登录后的页面都禁止页面缩放；桌面安装壳由 isMobileLayout 排除。
  installMobileZoomLock();
  document.title = "NOVA POS";
  // 以错误边界作为根节点：任何子树渲染异常都显示可恢复的兜底页，而不是白屏。
  const Root = {
    name: "AppRoot",
    render: () => h(AppErrorBoundary, null, { default: () => h(App) }),
  };
  const app = createApp(Root);
  app.config.errorHandler = (err, _instance, info) => {
    console.error("[Vue errorHandler]", info, err);
  };
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 5 * 60_000,
        refetchOnWindowFocus: false,
        retry: 1,
      },
    },
  });
  app.use(VueQueryPlugin, { queryClient });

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
  // 兼容历史模板中的硬编码西班牙语文案：$tv(key) 按当前语言翻译
  app.config.globalProperties.$tv = (text) => localize(text);
  app.mount("#app");

  // 注册 Service Worker (PWA 离线支持)
  // mountMainApp 在词库 JSON 异步加载完成后才执行，此时 window 的 load 事件通常已经触发；
  // 只监听 load 会导致生产环境永远不注册 SW，所以已加载完就直接注册。
  if (import.meta.env.PROD && "serviceWorker" in navigator) {
    const { showToast } = useNotifications();
    const hadController = Boolean(navigator.serviceWorker.controller);
    let updateNotified = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (!hadController || updateNotified) return;
      updateNotified = true;
      showToast(localize("Nueva versión disponible. Recargue la página para actualizar."), "info");
    });
    const registerServiceWorker = () => {
      navigator.serviceWorker
        .register("/sw.js")
        .then((registration) => {
          registration.addEventListener("updatefound", () => {
            const installing = registration.installing;
            if (!installing) return;
            installing.addEventListener("statechange", () => {
              if (installing.state === "installed" && navigator.serviceWorker.controller && !updateNotified) {
                updateNotified = true;
                showToast(localize("Nueva versión disponible. Recargue la página para actualizar."), "info");
              }
            });
          });
        })
        .catch(() => {
          // 开发环境或没有 https 时静默失败即可
        });
    };
    if (document.readyState === "complete") {
      registerServiceWorker();
    } else {
      window.addEventListener("load", registerServiceWorker, { once: true });
    }
  } else if ("serviceWorker" in navigator) {
    // 开发环境清掉旧版 PWA 留下的 TOS 缓存/Service Worker，避免 5173 继续显示旧品牌。
    navigator.serviceWorker.getRegistrations()
      .then((registrations) => registrations.forEach((registration) => registration.unregister()))
      .catch(() => {});
    if ("caches" in window) {
      caches.keys()
        .then((keys) => keys
          .filter((key) => key.startsWith("tos-erp-") || key.startsWith("nova-pos-"))
          .forEach((key) => caches.delete(key)))
        .catch(() => {});
    }
  }
}
