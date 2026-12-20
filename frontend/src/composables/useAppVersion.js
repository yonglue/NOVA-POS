// src/composables/useAppVersion.js
//
// 局域网多机场景：客户端 PWA 打开时检查服务器版本号。
// 若与 localStorage 记录的最后已见版本不同 → 触发"有新版本"提示。
// 首次安装（lastSeen 为空）静默记录，不提示。

import { ref, onMounted, onUnmounted } from "vue";
import { apiFetch } from "../utils/api";

const VERSION_KEY = "tostiyk_last_version";

export function useAppVersion() {
  const serverVersion = ref("");
  const buildDate = ref("");
  const updateAvailable = ref(false);
  const checking = ref(false);

  const check = async () => {
    if (checking.value) return;
    checking.value = true;
    try {
      const res = await apiFetch("/api/system/version", { silent: true });
      if (!res || !res.ok) return;
      const data = await res.json();
      const v = data.version || "";
      const d = data.build_date || "";
      if (!v) return;

      serverVersion.value = v;
      buildDate.value = d;

      const lastSeen = localStorage.getItem(VERSION_KEY);
      if (!lastSeen) {
        // 首次安装 → 静默记录，不弹提示
        localStorage.setItem(VERSION_KEY, v);
      } else if (lastSeen !== v) {
        updateAvailable.value = true;
      }
    } catch (e) {
      // 静默失败：网络异常或后端未启动时不打扰用户
    } finally {
      checking.value = false;
    }
  };

  const dismiss = () => {
    if (serverVersion.value) {
      localStorage.setItem(VERSION_KEY, serverVersion.value);
    }
    updateAvailable.value = false;
  };

  const reload = () => {
    dismiss();
    if (typeof window !== "undefined") window.location.reload();
  };

  // 页面切回前台时也检查一次（PWA 切换焦点场景）
  const onVisibility = () => {
    if (document.visibilityState === "visible") check();
  };

  onMounted(() => {
    check();
    document.addEventListener("visibilitychange", onVisibility);
  });
  onUnmounted(() => {
    document.removeEventListener("visibilitychange", onVisibility);
  });

  return {
    serverVersion,
    buildDate,
    updateAvailable,
    checking,
    check,
    dismiss,
    reload,
  };
}
