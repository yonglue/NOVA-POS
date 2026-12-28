import { ref, onMounted, onUnmounted } from "vue";
import { isMobileLayout } from "../utils/layout";

/**
 * 应用外壳状态：移动端布局检测、右上角退出菜单与桌面窗口尺寸控制。
 */
export function useAppShell({ onLogout }) {
  const isMobile = ref(isMobileLayout());
  const updateIsMobile = () => {
    isMobile.value = isMobileLayout();
  };
  onMounted(() => {
    window.addEventListener("resize", updateIsMobile);
    // 桌面桥可能比首帧晚注入：注入后再算一次，避免桌面壳被误判成移动端
    window.addEventListener("pywebviewready", updateIsMobile);
  });
  onUnmounted(() => {
    window.removeEventListener("resize", updateIsMobile);
    window.removeEventListener("pywebviewready", updateIsMobile);
  });

  /* 右上角菜单：退出软件只在桌面窗口（pywebview 注入 window.pywebview）时出现 */
  const appMenuOpen = ref(false);
  const canQuitApp = ref(false);
  const closeAppMenu = () => {
    appMenuOpen.value = false;
  };
  const onMenuLogout = () => {
    closeAppMenu();
    onLogout?.();
  };
  const onMenuQuit = async () => {
    closeAppMenu();
    try {
      await window.pywebview?.api?.quit_app();
    } catch (e) {
      window.close();
    }
  };
  const probeTimers = [];
  onMounted(() => {
    // pywebview 的桥可能比首帧晚注入，探测三次足够覆盖
    const probe = () => {
      canQuitApp.value = Boolean(window.pywebview?.api?.quit_app);
    };
    probe();
    probeTimers.push(setTimeout(probe, 800));
    probeTimers.push(setTimeout(probe, 2500));
    document.addEventListener("click", closeAppMenu);
  });
  onUnmounted(() => {
    probeTimers.forEach((timer) => clearTimeout(timer));
    document.removeEventListener("click", closeAppMenu);
  });

  // 桌面窗口：登录页只有一张卡片那么大，登录成功后再铺满屏幕。
  // 桌面桥的 api 是 pywebview 注入完成后才有的；直接 ?. 调用会在注入前
  // 静默失效（build.4 就是登录后没铺满）。这里按 100ms 轮询等它就绪。
  const callDesktopApi = async (name) => {
    for (let i = 0; i < 40; i += 1) {
      const api = window.pywebview?.api;
      if (api && typeof api[name] === "function") {
        try {
          await api[name]();
        } catch (e) {
          // 忽略单次失败，窗口尺寸不是关键路径
        }
        return true;
      }
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return false;
  };

  const maximizeDesktopWindow = () => callDesktopApi("maximize_window");

  // 退出登录：桌面窗口收回登录卡片大小，否则登录页会摊在一整块大屏上
  const restoreLoginWindow = () => callDesktopApi("restore_login_window");

  return {
    isMobile,
    appMenuOpen,
    canQuitApp,
    closeAppMenu,
    onMenuLogout,
    onMenuQuit,
    maximizeDesktopWindow,
    restoreLoginWindow,
  };
}
