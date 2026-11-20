// src/composables/useTheme.js
import { ref, computed, watch } from "vue";

const STORAGE_KEY = "tostiyk_theme";
const theme = ref(localStorage.getItem(STORAGE_KEY) || "system");
let mediaQuery = null;
let initialized = false;

const systemPrefersDark = ref(false);

function updateSystemPref() {
  if (typeof window !== "undefined" && window.matchMedia) {
    systemPrefersDark.value = window.matchMedia(
      "(prefers-color-scheme: dark)",
    ).matches;
  }
}

function resolveDark(mode) {
  return mode === "dark" || (mode === "system" && systemPrefersDark.value);
}

function applyTheme(mode = theme.value) {
  if (typeof document === "undefined") return;
  const isDark = resolveDark(mode);
  const root = document.documentElement;
  root.classList.toggle("dark", isDark);
  root.style.colorScheme = isDark ? "dark" : "light";
}

function initTheme() {
  if (initialized || typeof window === "undefined") return;
  initialized = true;

  updateSystemPref();
  applyTheme();

  mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
  const handler = (e) => {
    systemPrefersDark.value = e.matches;
    if (theme.value === "system") applyTheme();
  };
  // 兼容老浏览器
  if (mediaQuery.addEventListener)
    mediaQuery.addEventListener("change", handler);
  else if (mediaQuery.addListener) mediaQuery.addListener(handler);

  watch(theme, () => {
    localStorage.setItem(STORAGE_KEY, theme.value);
    applyTheme();
  });
}

export function useTheme() {
  initTheme();

  const isDark = computed(
    () =>
      theme.value === "dark" ||
      (theme.value === "system" && systemPrefersDark.value),
  );
  const resolvedTheme = computed(() => (isDark.value ? "dark" : "light"));

  const setTheme = (next) => {
    if (!["light", "dark", "system"].includes(next)) return;
    theme.value = next;
  };

  const cycleTheme = () => {
    const order = ["light", "dark", "system"];
    const i = order.indexOf(theme.value);
    setTheme(order[(i + 1) % order.length]);
  };

  /**
   * 主题切换：
   * - 支持 View Transition 的浏览器，从点击位置做圆形揭示动画
   * - 不支持 / 减少动态偏好时，直接切换，保证可用性
   */
  const setThemeWithTransition = (next, event) => {
    if (!["light", "dark", "system"].includes(next)) return;
    const nextIsDark = resolveDark(next);
    const reduceMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    if (
      nextIsDark === isDark.value ||
      reduceMotion ||
      typeof document === "undefined" ||
      typeof document.startViewTransition !== "function"
    ) {
      setTheme(next);
      return;
    }

    const target = event?.currentTarget || event?.target;
    const rect = target?.getBoundingClientRect?.();
    const x = event?.clientX ?? (rect ? rect.left + rect.width / 2 : window.innerWidth - 40);
    const y = event?.clientY ?? (rect ? rect.top + rect.height / 2 : 32);
    const radius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y),
    );

    const root = document.documentElement;
    root.style.setProperty("--theme-reveal-x", `${x}px`);
    root.style.setProperty("--theme-reveal-y", `${y}px`);
    root.style.setProperty("--theme-reveal-r", `${Math.ceil(radius)}px`);

    try {
      const transition = document.startViewTransition(() => {
        theme.value = next;
        localStorage.setItem(STORAGE_KEY, next);
        applyTheme(next);
      });
      transition.finished.finally(() => {
        root.style.removeProperty("--theme-reveal-x");
        root.style.removeProperty("--theme-reveal-y");
        root.style.removeProperty("--theme-reveal-r");
      });
      return transition;
    } catch {
      setTheme(next);
    }
  };

  const toggleThemeWithTransition = (event) => {
    const order = ["light", "dark", "system"];
    const i = order.indexOf(theme.value);
    setThemeWithTransition(order[(i + 1) % order.length], event);
  };
  return {
    theme,
    isDark,
    resolvedTheme,
    setTheme,
    setThemeWithTransition,
    cycleTheme,
    toggleThemeWithTransition,
  };
}

// 防止内存泄漏：组件卸载时清理监听器
