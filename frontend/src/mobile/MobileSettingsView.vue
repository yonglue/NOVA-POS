<template>
  <div class="min-h-full bg-surface-raised pb-24">
    <header class="px-5 pt-8 pb-6">
      <h1 class="text-2xl font-black text-primary flex items-center gap-2">
        <Settings :size="22" class="text-accent dark:text-accent shrink-0" />
        <span>{{ "Mi Perfil" }}</span>
      </h1>
      <p class="text-xs text-muted mt-1">{{ "Preferencias y cuenta" }}</p>
    </header>

    <!-- 用户信息卡片 -->
    <section class="px-5 mb-6">
      <div
        class="bg-surface rounded-xl p-5 border border-line flex items-center gap-4 shadow-sm"
      >
        <div
          class="w-14 h-14 rounded-xl bg-gradient-to-tr from-blue-500 to-indigo-600 flex items-center justify-center text-white font-black text-xl shadow-sm"
        >
          {{ userInitial }}
        </div>
        <div>
          <h2 class="text-base font-bold text-primary">
            {{ currentUserObj.username || "Unknown" }}
          </h2>
          <p
            class="text-[11px] font-bold text-accent dark:text-accent dark:text-accent uppercase tracking-wider mt-0.5"
          >
            {{ currentUserObj.role || "Staff" }}
          </p>
        </div>
      </div>
    </section>

    <!-- 偏好设置列表 -->
    <section class="px-5 mb-6">
      <h3
        class="text-[11px] font-bold text-muted uppercase tracking-wider mb-2 ml-1"
      >
        {{ "Preferencias" }}
      </h3>
      <div class="bg-surface rounded-xl border border-line overflow-hidden">
        <!-- 深色模式 -->
        <div
          class="flex items-center justify-between p-4 border-b border-slate-50 /60"
        >
          <div class="flex items-center gap-3">
            <div
              class="w-8 h-8 rounded-lg bg-indigo-50 dark:bg-indigo-950/30 dark:bg-indigo-950/30 /30 flex items-center justify-center text-indigo-600 dark:text-indigo-400 dark:text-indigo-400"
            >
              <Moon v-if="isDark" :size="16" />
              <Sun v-else :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{
              "Modo Oscuro"
            }}</span>
          </div>
          <button
            @click="setTheme(isDark ? 'light' : 'dark')"
            class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 focus:outline-none"
            :class="isDark ? 'bg-accent' : 'bg-slate-200 '"
          >
            <span
              class="inline-block h-5 w-5 transform rounded-full bg-surface transition-transform duration-200 shadow-sm"
              :class="isDark ? 'translate-x-[22px]' : 'translate-x-[2px]'"
            />
          </button>
        </div>
      </div>
    </section>

    <!-- 退出登录按钮 -->
    <section class="px-5 mt-4">
      <button
        @click="handleLogout"
        class="w-full py-4 bg-surface rounded-xl border border-rose-100 /30 flex items-center justify-center gap-2 text-rose-600 dark:text-rose-400 dark:text-rose-400 font-bold text-sm shadow-sm active:scale-[0.98] transition-transform"
      >
        <LogOut :size="18" />
        {{ "Cerrar Sesión" }}
      </button>
    </section>
  </div>

  <!-- 系统版本显示 -->
  <div class="px-5 mt-8 mb-4 text-center">
    <p class="text-[10px] text-muted font-mono">
      TOS ERP · v{{ serverVersion }}
      <span v-if="buildDate"> · {{ buildDate }}</span>
    </p>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import { Moon, Sun, LogOut, ChevronRight, Settings } from "lucide-vue-next";
import { useTheme } from "../composables/useTheme";
import { useI18n } from "../composables/useI18n";
import { useAppVersion } from "../composables/useAppVersion";
import { useAuth } from "../composables/useAuth";

const { isDark, setTheme } = useTheme();
const { currentUserObj, handleLogout } = useAuth();

const userInitial = computed(() =>
  (currentUserObj.value?.username || "U").charAt(0).toUpperCase(),
);

const { serverVersion, buildDate } = useAppVersion();
</script>

<style scoped>
/* 遮罩淡入淡出 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

/* 底部面板上滑动画 */
.slide-up-enter-active,
.slide-up-leave-active {
  transition: transform 0.3s cubic-bezier(0.25, 1, 0.5, 1);
}
.slide-up-enter-from,
.slide-up-leave-to {
  transform: translateY(100%);
}
</style>
