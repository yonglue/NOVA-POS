<template>
  <div class="min-h-full bg-surface-raised pb-8">
    <header class="px-5 pt-6 pb-6">
      <div class="flex items-start gap-2">
        <button @click="backHome" class="-ml-2 shrink-0 rounded-full p-2 text-muted active:scale-90" aria-label="Volver">
          <ArrowLeft :size="20" />
        </button>
        <div class="min-w-0">
          <h1 class="flex items-center gap-2 text-2xl font-black text-primary">
            <Settings :size="22" class="shrink-0 text-accent" />
            <span>{{ labels.title }}</span>
          </h1>
          <p class="mt-1 text-xs text-muted">{{ labels.subtitle }}</p>
        </div>
      </div>
    </header>

    <!-- 用户信息卡片 -->
    <section class="px-5 mb-6">
      <div class="bg-surface rounded-xl p-4 border border-line flex items-center gap-4 shadow-sm">
        <div class="w-14 h-14 rounded-xl bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-black text-xl shadow-sm">
          {{ userInitial }}
        </div>
        <div>
          <h2 class="text-base font-bold text-primary">
            {{ currentUserObj?.username || labels.unknown }}
          </h2>
          <p class="text-[11px] font-bold text-accent uppercase tracking-wider mt-0.5">
            {{ roleLabel }}
          </p>
        </div>
      </div>
    </section>

    <!-- 偏好设置 -->
    <section class="px-5 mb-6">
      <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider mb-2 ml-1">
        {{ labels.preferences }}
      </h3>
      <div class="bg-surface rounded-xl border border-line overflow-hidden">
        <!-- 深色模式开关 -->
        <div class="flex items-center justify-between p-4 border-b border-line">
          <div class="flex items-center gap-3">
            <div class="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center text-accent">
              <Moon v-if="isDark" :size="16" />
              <Sun v-else :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{ labels.darkMode }}</span>
          </div>
          <button
            @click="setTheme(isDark ? 'light' : 'dark')"
            class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 focus:outline-none"
            :class="isDark ? 'bg-accent' : 'bg-surface-muted'"
          >
            <span
              class="inline-block h-5 w-5 transform rounded-full bg-surface transition-transform duration-200 shadow-sm"
              :class="isDark ? 'translate-x-[22px]' : 'translate-x-[2px]'"
            />
          </button>
        </div>

        <!-- 语言 -->
        <div class="p-4 border-b border-line">
          <div class="flex items-center gap-3 mb-2">
            <div class="w-8 h-8 rounded-lg bg-surface-muted flex items-center justify-center text-secondary">
              <Globe :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{ $tv("Idioma") }}</span>
          </div>
          <div class="grid grid-cols-3 gap-2">
            <button
              v-for="l in langs"
              :key="l.value"
              @click="setLanguage(l.value)"
              class="py-2 rounded-lg text-xs font-bold transition-colors"
              :class="currentLang === l.value ? 'bg-accent text-white' : 'bg-surface-muted text-secondary'"
            >
              {{ l.label }}
            </button>
          </div>
        </div>

        <!-- 修改密码 -->
        <div @click="showChangePwd = true" class="flex items-center justify-between p-4 active:bg-surface-muted transition-colors cursor-pointer">
          <div class="flex items-center gap-3">
            <div class="w-8 h-8 rounded-lg bg-surface-muted flex items-center justify-center text-secondary">
              <KeyRound :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{ $tv("Cambiar Contraseña") }}</span>
          </div>
          <ChevronRight :size="16" class="text-muted" />
        </div>
      </div>
    </section>

    <!-- 退出登录 -->
    <section class="px-5 mt-4">
      <button
        @click="handleLogout"
        class="w-full py-4 bg-surface rounded-xl border border-danger/20 flex items-center justify-center gap-2 text-danger font-bold text-sm shadow-sm active:scale-[0.98] transition-transform"
      >
        <LogOut :size="18" />
        {{ labels.logout }}
      </button>
    </section>

    <!-- 系统版本（移入根 div 内，避免多根节点） -->
    <div class="px-5 mt-8 text-center">
      <p class="text-[10px] text-muted font-mono">
        TOS ERP · v{{ serverVersion }}
        <span v-if="buildDate"> · {{ buildDate }}</span>
      </p>
    </div>

    <!-- 修改密码弹窗 -->
    <ChangePasswordModal v-model="showChangePwd" />
  </div>
</template>

<script setup>
import { computed, ref, defineAsyncComponent } from "vue";
import { ArrowLeft, Moon, Sun, LogOut, Settings, KeyRound, ChevronRight, Globe } from "lucide-vue-next";
import { useI18n, localizeReactive } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme";
import { useAppVersion } from "../composables/useAppVersion";
import { useAuth } from "../composables/useAuth";
const ChangePasswordModal = defineAsyncComponent(() => import("../components/ChangePasswordModal.vue"));

// 临时硬编码文案（下一步接入 useI18n 后统一替换为 t.xxx）
const labels = localizeReactive({
  title: "Mi Perfil",
  subtitle: "Preferencias y cuenta",
  preferences: "Preferencias",
  darkMode: "Modo Oscuro",
  logout: "Cerrar Sesión",
  unknown: "Desconocido",
  staff: "Empleado",
  superAdmin: "Superadministrador",
  admin: "Administrador",
  manager: "Gerente",
  cashier: "Cajero",
  warehouse: "Almacén",
  accountant: "Contador",
})

const { isDark, setTheme } = useTheme();
const { currentUserObj, handleLogout } = useAuth();

const userInitial = computed(() =>
  (currentUserObj.value?.username || "U").charAt(0).toUpperCase(),
);

const backHome = () => {
  window.dispatchEvent(new CustomEvent("switch-mobile-tab", { detail: "home" }));
};

const roleLabel = computed(() => {
  const role = currentUserObj.value?.role;
  const map = {
    super_admin: labels.superAdmin,
    admin: labels.admin,
    manager: labels.manager,
    cashier: labels.cashier,
    warehouse: labels.warehouse,
    accountant: labels.accountant,
  };
  return map[role] || labels.staff;
});

const { currentLang, setLanguage } = useI18n();

const langs = [
  { value: "es", label: "Español" },
  { value: "zh", label: "中文" },
  { value: "en", label: "English" },
];

const { serverVersion, buildDate, check } = useAppVersion();

const refresh = () => check();
defineExpose({ refresh });

const showChangePwd = ref(false);
</script>