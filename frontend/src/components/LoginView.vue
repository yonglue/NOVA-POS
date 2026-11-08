<template>
  <div
    class="h-[100dvh] w-full overflow-y-auto flex bg-surface-raised dark:bg-[#0b1120] transition-colors duration-300 relative selection:bg-accent/30"
  >
    <div
      class="fixed -top-32 -left-32 w-[500px] h-[500px] bg-accent/20 dark:bg-accent/10 rounded-full blur-[120px] pointer-events-none animate-pulse-slow"
    ></div>
    <div
      class="fixed -bottom-32 -right-32 w-[500px] h-[500px] bg-indigo-500/20 dark:bg-indigo-500/10 rounded-full blur-[120px] pointer-events-none animate-pulse-slow"
      style="animation-delay: 2s"
    ></div>

    <div class="fixed top-6 right-6 z-50">
      <button
        @click="toggleThemeWithTransition($event)"
        class="w-11 h-11 rounded-xl flex items-center justify-center backdrop-blur-md border border-line/80 bg-surface/80 dark:bg-slate-800/60 shadow-sm hover:scale-105 active:scale-95 transition-all duration-300"
      >
        <Sun v-if="isDark" :size="20" class="text-amber-400" />
        <Moon v-else :size="20" class="text-indigo-500" />
      </button>
    </div>

    <div
      class="hidden lg:flex w-1/2 h-full flex-col justify-center items-center z-10 relative"
    >
      <div
        class="w-24 h-24 rounded-[2rem] bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-sm mb-8 animate-float"
      >
        <Cpu :size="48" />
      </div>
      <h1
        class="text-5xl font-black text-primary tracking-tighter bg-clip-text text-transparent bg-gradient-to-r from-slate-800 to-slate-500 dark:from-white dark:to-slate-400"
      >
        TOS ERP
      </h1>
      <p
        class="text-muted mt-5 max-w-md text-center leading-relaxed text-lg font-medium"
      >
        {{ "Sistema ERP Multimoneda Multisector." }}<br /><span
          class="text-sm"
          >{{ $tv('Inventario, Caja y Finanzas en un solo lugar.') }}</span
        >
      </p>

      <div class="grid grid-cols-3 gap-3 mt-8 w-full max-w-[400px] px-2">
        <!-- 1. Multi-Tienda -->
        <div class="flex flex-col items-center justify-center gap-2 px-2 py-3 rounded-xl bg-white/40 dark:bg-white/5 border border-white/60 dark:border-white/10 backdrop-blur-sm transition-transform hover:-translate-y-0.5">
          <Store :size="20" class="text-indigo-500 shrink-0" />
          <span class="text-[11px] sm:text-xs font-bold text-secondary text-center leading-tight">{{ "Multi-Tienda" }}</span>
        </div>

        <!-- 2. On line -->
        <div class="flex flex-col items-center justify-center gap-2 px-2 py-3 rounded-xl bg-white/40 dark:bg-white/5 border border-white/60 dark:border-white/10 backdrop-blur-sm transition-transform hover:-translate-y-0.5">
          <Globe :size="20" class="text-sky-500 shrink-0" />
          <span class="text-[11px] sm:text-xs font-bold text-secondary text-center leading-tight">{{ "On line" }}</span>
        </div>

        <!-- 3. Inventario -->
        <div class="flex flex-col items-center justify-center gap-2 px-2 py-3 rounded-xl bg-white/40 dark:bg-white/5 border border-white/60 dark:border-white/10 backdrop-blur-sm transition-transform hover:-translate-y-0.5">
          <Package :size="20" class="text-blue-500 shrink-0" />
          <span class="text-[11px] sm:text-xs font-bold text-secondary text-center leading-tight">{{ $tv('Inventario') }}</span>
        </div>

        <!-- 4. POS -->
        <div class="flex flex-col items-center justify-center gap-2 px-2 py-3 rounded-xl bg-white/40 dark:bg-white/5 border border-white/60 dark:border-white/10 backdrop-blur-sm transition-transform hover:-translate-y-0.5">
          <ShoppingCart :size="20" class="text-emerald-500 shrink-0" />
          <span class="text-[11px] sm:text-xs font-bold text-secondary text-center leading-tight">{{ "Caja y POS" }}</span>
        </div>

        <!-- 5. Reportes -->
        <div class="flex flex-col items-center justify-center gap-2 px-2 py-3 rounded-xl bg-white/40 dark:bg-white/5 border border-white/60 dark:border-white/10 backdrop-blur-sm transition-transform hover:-translate-y-0.5">
          <BarChart3 :size="20" class="text-amber-500 shrink-0" />
          <span class="text-[11px] sm:text-xs font-bold text-secondary text-center leading-tight">{{ "Reportes" }}</span>
        </div>

        <!-- 6. Nómina -->
        <div class="flex flex-col items-center justify-center gap-2 px-2 py-3 rounded-xl bg-white/40 dark:bg-white/5 border border-white/60 dark:border-white/10 backdrop-blur-sm transition-transform hover:-translate-y-0.5">
          <Users :size="20" class="text-violet-500 shrink-0" />
          <span class="text-[11px] sm:text-xs font-bold text-secondary text-center leading-tight">{{ $tv('Nómina') }}</span>
        </div>
      </div>
    </div>

    <div
      class="w-full lg:w-1/2 min-h-full flex flex-col items-center justify-center p-6 z-10"
    >
      <div
        class="w-full max-w-md bg-surface/70 /60 backdrop-blur-2xl border border-white/60 /50 rounded-xl shadow-2xl p-7 sm:p-9 transition-all duration-500"
      >
        <div class="lg:hidden flex flex-col items-center mb-8">
          <div
            class="w-16 h-16 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white shadow-lg mb-4"
          >
            <Cpu :size="32" />
          </div>
          <h1 class="text-2xl font-black text-primary">TOS ERP</h1>
        </div>

        <div
          v-if="isChecking"
          class="py-16 flex flex-col items-center text-muted"
        >
          <div
            class="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin mb-4"
          ></div>
          <span class="text-xs font-mono">{{ "Comprobando estado..." }}</span>
        </div>

        <div v-else-if="needsSetup">
          <div class="mb-7">
            <h2 class="text-2xl font-black text-accent dark:text-accent dark:text-accent">
              {{ "Bienvenido" }}
            </h2>
            <p class="text-xs text-muted mt-1.5">
              {{ "Primer inicio. Configure su super administrador." }}
            </p>
          </div>
          <form @submit.prevent="handleSetupWrapper" class="space-y-5">
            <div>
              <label
                class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2"
                >{{ $tv('Usuario Admin') }}</label
              >
              <input
                ref="setupUsernameRef"
                v-model="setupForm.username"
                type="text"
                :class="[
                  'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 text-sm outline-none transition-all duration-300 ',
                  hasSetupUsernameError
                    ? 'input-error border-rose-500 ring-rose-500/10 animate-shake'
                    : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                ]"
                :placeholder="'Usar admin por defecto'"
                @input="
                  hasSetupUsernameError = false;
                  setupError = '';
                "
              />
            </div>
            <div>
              <label
                class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2"
                >{{ $tv('Configurar contraseña') }}</label
              >
              <input
                ref="setupPasswordRef"
                v-model="setupForm.password"
                type="password"
                :class="[
                  'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 text-sm outline-none transition-all duration-300 ',
                  hasSetupPasswordError
                    ? 'input-error border-rose-500 ring-rose-500/10 animate-shake'
                    : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                ]"
                :placeholder="$tv('Ingrese contraseña fuerte')"
                @input="
                  hasSetupPasswordError = false;
                  setupError = '';
                "
              />
            </div>
            <button
              type="submit"
              :disabled="isSubmittingSetup"
              class="w-full py-3.5 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-bold text-sm shadow-xl transition-all active:scale-[0.98]"
            >
              {{
                isSubmittingSetup
                  ? "Inicializando..."
                  : $tv('Completar configuración e iniciar sesión')
              }}
            </button>
          </form>
        </div>

        <div v-else>
          <div class="mb-7 sm:mb-9">
            <h2 class="text-2xl font-black text-primary">{{ "Bienvenido" }}</h2>
            <p class="text-xs sm:text-sm text-muted mt-1.5 font-medium">
              {{ $tv('Ingrese sus credenciales') }}
            </p>
          </div>
          <form @submit.prevent="handleLoginWrapper" class="space-y-5">
            <div>
              <label
                class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2"
                >{{ $tv('Usuario Admin') }}</label
              >
              <input
                ref="usernameInputRef"
                v-model="loginForm.username"
                type="text"
                :class="[
                  'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 text-sm outline-none transition-all duration-300 ',
                  hasUsernameError
                    ? 'input-error border-rose-500 ring-rose-500/10 animate-shake'
                    : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                ]"
                @input="
                  hasUsernameError = false;
                  loginError = '';
                "
              />
            </div>
            <div>
              <label
                class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2"
                >{{ $tv('Contraseña') }}</label
              >
              <div class="relative">
                <input
                  ref="passwordInputRef"
                  v-model="loginForm.password"
                  :type="showLoginPassword ? 'text' : 'password'"
                  :class="[
                    'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 pr-11 text-sm outline-none transition-all duration-300',
                    hasPasswordError
                      ? 'input-error border-rose-500 ring-2 ring-rose-500/10 animate-shake'
                      : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                  ]"
                  @input="
                    hasPasswordError = false;
                    loginError = '';
                  "
                />
                <button
                  type="button"
                  @click="showLoginPassword = !showLoginPassword"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-accent transition-colors"
                  tabindex="-1"
                >
                  <EyeOff v-if="showLoginPassword" :size="16" />
                  <Eye v-else :size="16" />
                </button>
              </div>
            </div>
            <div class="flex items-center justify-end pt-1">
              <button
                type="button"
                @click="openResetModal"
                class="text-xs text-accent hover:text-accent-hover font-bold transition-colors"
              >
                {{ $tv('¿Olvidó su contraseña?') }}
              </button>
            </div>
            <button
              type="submit"
              :disabled="isLoggingIn"
              class="w-full py-3.5 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-bold text-sm shadow-xl transition-all active:scale-[0.98] disabled:opacity-70 disabled:cursor-not-allowed flex items-center justify-center gap-2"
            >
              <div
                v-if="isLoggingIn"
                class="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin"
              ></div>
              <span>{{ isLoggingIn ? "Iniciando..." : $tv('Iniciar Sesión') }}</span>
            </button>
            <div class="mt-6 pt-5 border-t border-line/50 text-center">
              <p class="text-[10px] text-muted/70 font-mono tracking-wider">
                © 2026 TOS ERP · Multimoneda · v1.0
              </p>
            </div>
          </form>
        </div>
      </div>
    </div>
  </div>

    <!-- 🌟 忘记密码弹窗 -->
    <Teleport to="body">
      <div v-if="resetModalVisible" class="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
        <div class="relative w-full max-w-[420px] bg-surface rounded-2xl shadow-2xl border border-line p-7 sm:p-8">
          <!-- 关闭按钮 -->
          <button
            @click="resetModalVisible = false"
            class="absolute top-4 right-4 p-1.5 text-muted hover:text-primary hover:bg-surface-muted rounded-lg transition-colors"
          >
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
          </button>

          <!-- 头部 -->
          <div class="mb-6 pr-8">
            <h3 class="text-xl font-black text-primary tracking-tight mb-2">{{ $tv("Recuperar contraseña") }}</h3>
            <p class="text-sm text-muted leading-relaxed"> {{ $tv('Ingresa el PIN de seguridad para restablecer la contraseña del usuario') }} <strong class="text-primary">"admin"</strong>.
            </p>
          </div>

          <!-- 表单区 -->
          <div class="space-y-4">
            <div>
              <label class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2">{{ $tv('PIN de Seguridad') }}</label>
              <input
                v-model="resetPinInput"
                type="password"
                placeholder="••••••••"
                @keydown.enter="submitResetPassword"
                class="w-full bg-surface-raised border border-line rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-accent/20 focus:border-accent transition-all"
              />
            </div>

            <div v-if="resetMessage" class="px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-400 text-xs font-bold flex items-start gap-2">
              <span class="text-base leading-none shrink-0">✓</span>
              <span>{{ resetMessage }}</span>
            </div>
            <div v-if="loginError" class="px-4 py-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 text-xs font-bold flex items-start gap-2">
              <span class="text-base leading-none shrink-0">⚠</span>
              <span>{{ loginError }}</span>
            </div>
          </div>

          <!-- 底部操作 -->
          <div class="flex gap-3 mt-8">
            <button
              @click="resetModalVisible = false"
              class="flex-1 py-3 bg-surface-raised hover:bg-surface-muted text-secondary rounded-xl font-bold text-sm transition-colors"
            > {{ $tv('Cancelar') }} </button>
            <button
              @click="submitResetPassword"
              :disabled="isSubmittingReset"
              class="flex-1 py-3 bg-rose-600 hover:bg-rose-700 text-white rounded-xl font-bold text-sm shadow-lg transition-colors disabled:opacity-70 disabled:cursor-not-allowed flex items-center justify-center gap-2"
            >
              <div v-if="isSubmittingReset" class="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin"></div>
              <span>{{ isSubmittingReset ? "Procesando..." : "Restablecer" }}</span>
            </button>
          </div>

          <!-- 底部备注 -->
          <p class="text-[11px] text-muted/60 text-center mt-4 leading-relaxed">
            Para otros usuarios, contacta al administrador.
          </p>
        </div>
      </div>
    </Teleport>

</template>

<script setup>
import { readApiError } from "../utils/api";
import { ref, onMounted, computed } from "vue";
import { Cpu, Moon, Rocket, Sun, Eye, EyeOff, Package, ShoppingCart, BarChart3, Users, Store, Globe } from "lucide-vue-next";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { useI18n } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme";

const {
  loginForm,
  loginError,
  handleLogin,
  checkSetupStatus,
  initializeSystem,
  resetModalVisible,
  resetPinInput,
  resetMessage,
  isSubmittingReset,
  openResetModal,
  submitResetPassword,
} = useAuth();
const { showToast } = useNotifications();
const { t } = useI18n();
const { isDark, toggleThemeWithTransition } = useTheme();

const isChecking = ref(true);
const needsSetup = ref(false);
const showLoginPassword = ref(false);
const isLoggingIn = ref(false);
const setupForm = ref({ username: "admin", password: "" });
const setupError = ref("");
const isSubmittingSetup = ref(false);

const hasUsernameError = ref(false);
const hasPasswordError = ref(false);
const hasSetupUsernameError = ref(false);
const hasSetupPasswordError = ref(false);

const usernameInputRef = ref(null);
const passwordInputRef = ref(null);
const setupUsernameRef = ref(null);
const setupPasswordRef = ref(null);

onMounted(async () => {
  needsSetup.value = await checkSetupStatus();
  isChecking.value = false;
});

const handleLoginWrapper = async () => {
  hasUsernameError.value = false;
  hasPasswordError.value = false;
  try {
    if (!loginForm.value?.username?.trim()) {
      hasUsernameError.value = true;
      if (usernameInputRef.value) usernameInputRef.value.focus();
      return;
    }
    if (!loginForm.value?.password) {
      hasPasswordError.value = true;
      if (passwordInputRef.value) passwordInputRef.value.focus();
      return;
    }
    isLoggingIn.value = true;
    await handleLogin();
    if (loginError.value) {
      hasPasswordError.value = true;
      loginForm.value.password = "";
      if (passwordInputRef.value) passwordInputRef.value.focus();
    }
  } catch (err) {
    hasPasswordError.value = true;
  } finally {
    isLoggingIn.value = false;
  }
};

const handleSetupWrapper = async () => {
  hasSetupUsernameError.value = false;
  hasSetupPasswordError.value = false;
  setupError.value = "";
  try {
    if (!setupForm.value?.username?.trim()) {
      hasSetupUsernameError.value = true;
      if (setupUsernameRef.value) setupUsernameRef.value.focus();
      return;
    }
    if (setupForm.value?.password?.length < 4) {
      hasSetupPasswordError.value = true;
      if (setupPasswordRef.value) setupPasswordRef.value.focus();
      return;
    }
    isSubmittingSetup.value = true;
    const res = await initializeSystem(
      setupForm.value.username,
      setupForm.value.password,
    );
    if (res.ok) {
      showToast(t.value.common.initSuccess);
      needsSetup.value = false;
      loginForm.value.username = setupForm.value.username;
    } else {
      setupError.value = await readApiError(res);
      hasSetupPasswordError.value = true;
    }
  } catch (err) {
    hasSetupPasswordError.value = true;
  } finally {
    isSubmittingSetup.value = false;
  }
};
</script>

<style scoped>
.animate-shake {
  animation: shake 0.4s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}
@keyframes shake {
  0%,
  100% {
    transform: translateX(0);
  }
  20%,
  60% {
    transform: translateX(-6px);
  }
  40%,
  80% {
    transform: translateX(6px);
  }
}
.animate-float {
  animation: float 6s ease-in-out infinite;
}
@keyframes float {
  0%,
  100% {
    transform: translateY(0px);
  }
  50% {
    transform: translateY(-10px);
  }
}
.animate-pulse-slow {
  animation: pulseSlow 8s ease-in-out infinite;
}
@keyframes pulseSlow {
  0%,
  100% {
    opacity: 0.6;
    transform: scale(1);
  }
  50% {
    opacity: 1;
    transform: scale(1.1);
  }
}
.input-error {
  border-color: #f43f5e !important;
}
</style>
