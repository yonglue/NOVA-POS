<template>
  <div
    class="force-light min-h-[100dvh] w-full overflow-x-hidden overflow-y-auto flex items-start justify-center bg-[#F7F9FC] p-4 py-8 md:py-4"
  >
    <!-- 无边框窗口的拖动把手：只在登录页存在，进系统后自动消失 -->
    <div
      class="fixed top-0 left-0 right-0 h-8 cursor-move z-20"
      data-testid="login-drag-bar"
      @mousedown="startWindowDrag"
    ></div>
    <!-- my-auto：空间够时上下居中（桌面 520 宽的登录窗），空间不够时
         自动边距归零、从顶部开始并可滚动，键盘弹起不会把卡片顶出视野。 -->
    <div class="w-full max-w-[420px] z-10 relative my-auto">
      <div class="mb-3 flex justify-end">
        <LanguageSwitcher />
      </div>
      <div
        class="w-full bg-surface border border-[#EAECF0] rounded-2xl px-7 py-9 sm:px-9 shadow-[0_1px_2px_rgba(16,24,40,0.05),0_18px_40px_-18px_rgba(16,24,40,0.18)]"
      >
        <!-- 登录页只留 logo，不放品牌文字 -->
        <div class="flex justify-center mb-8">
          <img
            src="/brand/nova-logo-light.svg"
            alt="NOVA POS"
            class="h-9 w-auto select-none"
            draggable="false"
          />
        </div>

      <!-- 表单操作区 -->
      <div class="w-full flex flex-col justify-center">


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
            <h2 class="text-2xl font-black text-[#101828]">
              {{ $tv("Bienvenido") }}
            </h2>
            <p class="text-xs text-[#667085] mt-1.5">
              {{ $tv("Primer inicio. Configure su super administrador.") }}
            </p>
          </div>
          <form @submit.prevent="handleSetupWrapper" class="space-y-5">
            <div>
              <label
                class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2"
                >{{ $tv('Usuario Admin') }}</label
              >
              <input
                ref="setupUsernameRef"
                v-model="setupForm.username"
                type="text"
                @keydown.enter.prevent="focusSetupPassword"
                :class="[
                  'w-full bg-[#F7F9FC] border rounded-xl px-4 py-3 text-sm text-[#101828] outline-none transition-all duration-300 placeholder:text-[#98A2B3]',
                  hasSetupUsernameError
                    ? 'input-error border-danger ring-danger animate-shake'
                    : 'border-[#EAECF0] focus:border-[#24406E] focus:ring-2 focus:ring-[#24406E]/15',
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
                class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2"
                >{{ $tv('Configurar contraseña') }}</label
              >
              <input
                ref="setupPasswordRef"
                v-model="setupForm.password"
                type="password" autocomplete="current-password"
                :class="[
                  'w-full bg-[#F7F9FC] border rounded-xl px-4 py-3 text-sm text-[#101828] outline-none transition-all duration-300 placeholder:text-[#98A2B3]',
                  hasSetupPasswordError
                    ? 'input-error border-danger ring-danger animate-shake'
                    : 'border-[#EAECF0] focus:border-[#24406E] focus:ring-2 focus:ring-[#24406E]/15',
                ]"
                :placeholder="$tv('Mín. 8 caracteres')"
                @input="
                  hasSetupPasswordError = false;
                  setupError = '';
                "
              />
            </div>
            <p
              v-if="setupError"
              class="text-xs font-semibold text-danger leading-relaxed whitespace-pre-line"
            >
              {{ setupError }}
            </p>
            <AppButton
              type="submit"
              variant="primary"
              size="lg"
              block
              :loading="isSubmittingSetup"
            >
              {{
                isSubmittingSetup
                  ? $tv("Inicializando...")
                  : $tv('Completar configuración e iniciar sesión')
              }}
            </AppButton>
          </form>
        </div>

        <div v-else>
          <div class="mb-7 sm:mb-9">
            <h2 class="text-2xl font-black text-[#101828]">{{ $tv("Bienvenido") }}</h2>
          </div>
          <form @submit.prevent="handleLoginWrapper" class="space-y-5">
            <div>
              <label
                class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2"
                >{{ $tv('Usuario Admin') }}</label
              >
              <input
                ref="usernameInputRef"
                v-model="loginForm.username" autocomplete="username"
                type="text"
                @keydown.enter.prevent="focusLoginPassword"
                :class="[
                  'w-full bg-[#F7F9FC] border rounded-xl px-4 py-3 text-sm text-[#101828] outline-none transition-all duration-300 placeholder:text-[#98A2B3]',
                  hasUsernameError
                    ? 'input-error border-danger ring-danger animate-shake'
                    : 'border-[#EAECF0] focus:border-[#24406E] focus:ring-2 focus:ring-[#24406E]/15',
                ]"
                placeholder="admin"
                @input="
                  hasUsernameError = false;
                  loginError = '';
                "
              />
            </div>
            <div>
              <label
                class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2"
                >{{ $tv('Contraseña') }}</label
              >
              <div class="relative">
                <input
                  ref="passwordInputRef"
                  v-model="loginForm.password"
                  :type="showLoginPassword ? 'text' : 'password'"
                  :class="[
                    'w-full bg-[#F7F9FC] border rounded-xl px-4 py-3 pr-11 text-sm text-[#101828] outline-none transition-all duration-300 placeholder:text-[#98A2B3]',
                    hasPasswordError
                      ? 'input-error border-danger ring-2 ring-danger animate-shake'
                      : 'border-[#EAECF0] focus:border-[#24406E] focus:ring-2 focus:ring-[#24406E]/15',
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
              {{ isLoggingIn ? $tv("Iniciando...") : $tv('Iniciar Sesión') }}
            </AppButton>
            <div class="mt-6 pt-5 border-t border-[#EAECF0] text-center">
              <p class="text-[10px] text-[#98A2B3] tracking-wider">
                © 2026<span v-if="appVersion"> · v{{ appVersion }}</span>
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
        <label class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2">{{ $tv('Usuario administrador') }}</label>
        <input
          v-model="resetUsername"
          type="text"
          autocomplete="username"
          placeholder="admin / superadmin"
          @keydown.enter.prevent="focusResetPin"
          class="w-full h-[34px] bg-surface-raised border border-line rounded-md px-3 text-sm outline-none focus:border-accent"
        />
      </div>

      <div>
        <label class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2">{{ $tv('PIN de Seguridad') }}</label>
        <input
          v-model="resetPinInput"
          ref="resetPinRef"
          type="password"
          autocomplete="current-password"
          placeholder="••••••••"
          @keydown.enter.prevent="submitResetPassword"
          class="w-full h-[34px] bg-surface-raised border border-line rounded-md px-3 text-sm outline-none focus:border-accent"
        />
      </div>

      <div>
        <label class="block text-[11px] font-bold text-[#667085] uppercase tracking-wider mb-2">{{ $tv('Nueva contraseña (opcional)') }}</label>
        <input
          v-model="resetNewPassword"
          type="password"
          autocomplete="new-password"
          :placeholder="$tv('Si se deja vacío se usa la contraseña por defecto')"
          @keydown.enter.prevent="submitResetPassword"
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
            {{ isSubmittingReset ? $tv("Procesando...") : $tv("Restablecer") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { readApiError } from "../utils/api";
import { ref, onMounted, onBeforeUnmount, computed } from "vue";
import { Rocket, Eye, EyeOff, Package, ShoppingCart, BarChart3, Users, Store, Globe, X } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import LanguageSwitcher from "./LanguageSwitcher.vue";
import BaseModal from "./ui/BaseModal.vue";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import { useI18n, localize } from "../composables/useI18n";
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
const resetPinRef = ref(null);

const focusLoginPassword = () => {
  hasUsernameError.value = false;
  passwordInputRef.value?.focus();
};

const focusSetupPassword = () => {
  hasSetupUsernameError.value = false;
  setupPasswordRef.value?.focus();
};

const focusResetPin = () => {
  resetPinRef.value?.focus();
};

// 桌面窗口无边框：没有标题栏和 X，ESC 是唯一退出入口（浏览器里无 pywebview 时无效）。
const onKeydown = (event) => {
  if (event.key !== "Escape") return;
  if (!window.pywebview?.api?.quit_app) return;
  // 忘记密码弹窗开着时，ESC 先关弹窗，别把整个程序关掉
  if (resetModalVisible.value) return;
  event.preventDefault();
  window.pywebview.api.quit_app();
};

// 无边框窗口靠顶部这条拖拽带移动，交给 Win32 自己拖
const startWindowDrag = (event) => {
  if (event.button !== 0) return;
  window.pywebview?.api?.drag_window?.();
};

onMounted(async () => {
  loadAppVersion();
  window.addEventListener("keydown", onKeydown);
  needsSetup.value = await checkSetupStatus();
  isChecking.value = false;
});

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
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
    if (setupForm.value?.password?.length < 8) {
      hasSetupPasswordError.value = true;
      setupError.value = localize("La contraseña debe tener al menos 8 caracteres.");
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
