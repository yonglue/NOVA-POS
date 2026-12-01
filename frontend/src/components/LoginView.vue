<template>
  <div class="min-h-[100dvh] w-full overflow-x-hidden overflow-y-auto relative flex items-start md:items-center justify-center bg-surface-raised dark:bg-[#0b1120] p-4 py-8 md:py-4 md:overflow-hidden"
  >
    <div
      class="fixed -top-32 -left-32 w-[500px] h-[500px] bg-accent/20 dark:bg-accent/10 rounded-full blur-[120px] pointer-events-none"
    ></div>
    <div
      class="fixed -bottom-32 -right-32 w-[500px] h-[500px] bg-accent/15 rounded-full blur-[120px] pointer-events-none"
      style="animation-delay: 2s"
    ></div>

    <div class="fixed top-6 right-6 z-50">
      <AppButton
        variant="secondary"
        size="md"
        icon-only
        class="!w-11 !h-11 rounded-lg"
        :icon="isDark ? Sun : Moon"
        :tooltip="isDark ? $tv('Modo claro') : $tv('Modo oscuro')"
        @click="toggleThemeWithTransition($event)"
      />
    </div>

    

    <div class="w-full max-w-5xl z-10 relative">
      <div class="w-full flex flex-col md:flex-row bg-surface border border-line rounded-3xl shadow-2xl overflow-hidden transition-all duration-500 md:min-h-[520px]"
      >
        
      <!-- 左侧：品牌展示区 -->
      <div class="w-full md:w-5/12 bg-gradient-to-br from-accent to-accent-hover p-10 flex flex-col justify-center items-center text-white relative">
        <div class="z-10 flex flex-col items-center text-center">
          <div class="flex items-center justify-center">
            <img
              src="/logo-mark-white.svg"
              alt="TOS"
              class="h-10 w-auto drop-shadow-[0_8px_22px_rgba(2,6,23,0.28)]"
            />
          </div>
        </div>
      </div>
      
      <!-- 右侧：表单操作区 -->
      <div class="w-full md:w-7/12 p-8 sm:p-12 flex flex-col justify-center">


        <div
          v-if="isChecking"
          class="py-16 flex flex-col items-center text-muted"
        >
          <div
            class="w-8 h-8 border-4 border-accent border-t-transparent rounded-full animate-spin mb-4"
          ></div>
          <span class="text-xs font-mono">{{ $tv("Comprobando estado...") }}</span>
        </div>

        <div v-else-if="needsSetup">
          <div class="mb-7">
            <h2 class="text-2xl font-black text-accent dark:text-accent">
              {{ $tv("Bienvenido") }}
            </h2>
            <p class="text-xs text-muted mt-1.5">
              {{ $tv("Primer inicio. Configure su super administrador.") }}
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
                  'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 text-sm outline-none transition-all duration-300',
                  hasSetupUsernameError
                    ? 'input-error border-danger ring-danger animate-shake'
                    : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                ]"
                :placeholder="$tv('Usar admin por defecto')"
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
                type="password" autocomplete="current-password"
                :class="[
                  'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 text-sm outline-none transition-all duration-300',
                  hasSetupPasswordError
                    ? 'input-error border-danger ring-danger animate-shake'
                    : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                ]"
                :placeholder="$tv('Ingrese contraseña fuerte')"
                @input="
                  hasSetupPasswordError = false;
                  setupError = '';
                "
              />
            </div>
            <AppButton
              type="submit"
              variant="primary"
              size="lg"
              block
              :loading="isSubmittingSetup"
            >
              {{
                isSubmittingSetup
                  ? "Inicializando..."
                  : $tv('Completar configuración e iniciar sesión')
              }}
            </AppButton>
          </form>
        </div>

        <div v-else>
          <div class="mb-7 sm:mb-9">
            <h2 class="text-2xl font-black text-primary">{{ $tv("Bienvenido") }}</h2>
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
                v-model="loginForm.username" autocomplete="username"
                type="text"
                :class="[
                  'w-full bg-surface-raised/70 border rounded-xl px-4 py-3 text-sm outline-none transition-all duration-300',
                  hasUsernameError
                    ? 'input-error border-danger ring-danger animate-shake'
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
                      ? 'input-error border-danger ring-2 ring-danger animate-shake'
                      : 'border-line focus:border-accent focus:ring-2 focus:ring-accent/20',
                  ]"
                  @input="
                    hasPasswordError = false;
                    loginError = '';
                  "
                />
                <span class="absolute right-2 top-1/2 -translate-y-1/2">
                  <AppButton
                    type="button"
                    variant="ghost"
                    size="xs"
                    icon-only
                    :icon="showLoginPassword ? EyeOff : Eye"
                    :tooltip="showLoginPassword ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
                    @click="showLoginPassword = !showLoginPassword"
                  />
                </span>
              </div>
            </div>
            <div class="flex items-center justify-end pt-1">
              <AppButton type="button" variant="link" size="xs" @click="openResetModal">
                {{ $tv('¿Olvidó su contraseña?') }}
              </AppButton>
            </div>
            <AppButton
              type="submit"
              variant="primary"
              size="lg"
              block
              :loading="isLoggingIn"
            >
              {{ isLoggingIn ? "Iniciando..." : $tv('Iniciar Sesión') }}
            </AppButton>
            <div class="mt-6 pt-5 border-t border-line/50 text-center">
              <p class="text-[10px] text-muted/70 font-mono tracking-wider">
                © 2026 · Multimoneda<span v-if="appVersion"> · v{{ appVersion }}</span>
              </p>
            </div>
          </form>
        </div>
      </div>
    </div>
  </div>

    <!-- 忘记密码弹窗 -->
    <BaseModal
      :visible="resetModalVisible"
      :title="$tv('Recuperar contraseña')"
      size="sm"
      panel-class="max-w-[420px]"
      body-class="p-6 space-y-5"
      @update:visible="resetModalVisible = $event"
    >
      <p class="text-xs text-muted leading-relaxed">
        {{ $tv("Ingrese el usuario administrador y el PIN de seguridad para restablecer la contraseña.") }}
      </p>

      <div>
        <label class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2">{{ $tv('Usuario administrador') }}</label>
        <input
          v-model="resetUsername"
          type="text"
          autocomplete="username"
          placeholder="admin / superadmin"
          class="w-full h-[34px] bg-surface-raised border border-line rounded-md px-3 text-sm outline-none focus:border-accent"
        />
      </div>

      <div>
        <label class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2">{{ $tv('PIN de Seguridad') }}</label>
        <input
          v-model="resetPinInput"
          type="password"
          autocomplete="current-password"
          placeholder="••••••••"
          @keydown.enter="submitResetPassword"
          class="w-full h-[34px] bg-surface-raised border border-line rounded-md px-3 text-sm outline-none focus:border-accent"
        />
      </div>

      <div>
        <label class="block text-[11px] font-bold text-muted uppercase tracking-wider mb-2">{{ $tv('Nueva contraseña (opcional)') }}</label>
        <input
          v-model="resetNewPassword"
          type="password"
          autocomplete="new-password"
          :placeholder="$tv('Si se deja vacío se usa la contraseña por defecto')"
          @keydown.enter="submitResetPassword"
          class="w-full h-[34px] bg-surface-raised border border-line rounded-md px-3 text-sm outline-none focus:border-accent"
        />
      </div>

      <div v-if="resetMessage" class="px-3 py-2 rounded-md bg-success/10 border border-success/30 text-success text-xs font-bold flex items-start gap-2">
        <span class="leading-none shrink-0">✓</span>
        <span>{{ resetMessage }}</span>
      </div>
      <div v-if="loginError" class="px-3 py-2 rounded-md bg-danger/10 border border-danger/30 text-danger text-xs font-bold flex items-start gap-2">
        <span class="leading-none shrink-0">⚠</span>
        <span>{{ loginError }}</span>
      </div>

      <p class="text-[11px] text-muted text-center leading-relaxed">
        {{ $tv("Para otros usuarios, contacta al administrador.") }}
      </p>

      <template #footer>
        <div class="flex justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="resetModalVisible = false">{{ $tv('Cancelar') }}</AppButton>
          <AppButton variant="danger" size="md" :loading="isSubmittingReset" @click="submitResetPassword">
            {{ isSubmittingReset ? "Procesando..." : "Restablecer" }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { readApiError } from "../utils/api";
import { ref, onMounted, computed } from "vue";
import { Moon, Rocket, Sun, Eye, EyeOff, Package, ShoppingCart, BarChart3, Users, Store, Globe, X } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { useI18n } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme";
import { appVersion, loadAppVersion } from "../utils/appVersion";

const {
  loginForm,
  loginError,
  handleLogin,
  checkSetupStatus,
  initializeSystem,
  resetModalVisible,
  resetPinInput,
  resetUsername,
  resetNewPassword,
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
  loadAppVersion();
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
