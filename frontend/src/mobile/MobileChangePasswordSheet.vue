<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Cambiar Contraseña')"
    body-class="p-4"
    :before-close="requestClose"
    @close="handleClose"
  >
    <form id="mobile-change-password-form" class="space-y-3" @submit.prevent="submit">
      <p class="-mt-1 text-xs text-muted">{{ $tv("Actualiza tu clave de acceso") }}</p>

      <p
        v-if="!isMobileOnline"
        data-testid="change-password-offline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span>{{ $tv("Sin conexión: cambiar la contraseña requiere conexión.") }}</span>
      </p>

      <div>
        <label for="mobile-old-password" class="mb-1.5 block text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Contraseña Actual") }}
        </label>
        <div class="relative">
          <Lock :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            id="mobile-old-password"
            v-model="form.old_password"
            :type="showOld ? 'text' : 'password'"
            autocomplete="current-password"
            class="h-11 w-full rounded-xl border border-line bg-surface pl-10 pr-12 text-sm text-primary outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/15"
          />
          <button
            type="button"
            class="absolute right-0.5 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full text-muted active:bg-surface-muted"
            :aria-label="showOld ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showOld = !showOld"
          >
            <EyeOff v-if="showOld" :size="18" />
            <Eye v-else :size="18" />
          </button>
        </div>
      </div>

      <div>
        <label for="mobile-new-password" class="mb-1.5 block text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Nueva Contraseña") }}
        </label>
        <div class="relative">
          <KeyRound :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            id="mobile-new-password"
            v-model="form.new_password"
            :type="showNew ? 'text' : 'password'"
            autocomplete="new-password"
            :placeholder="$tv('Mínimo 8 caracteres')"
            class="h-11 w-full rounded-xl border border-line bg-surface pl-10 pr-12 text-sm text-primary outline-none transition-colors placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/15"
          />
          <button
            type="button"
            class="absolute right-0.5 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full text-muted active:bg-surface-muted"
            :aria-label="showNew ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showNew = !showNew"
          >
            <EyeOff v-if="showNew" :size="18" />
            <Eye v-else :size="18" />
          </button>
        </div>
      </div>

      <div>
        <label for="mobile-confirm-password" class="mb-1.5 block text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Confirmar nueva contraseña") }}
        </label>
        <div class="relative">
          <KeyRound :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            id="mobile-confirm-password"
            v-model="form.confirm_password"
            :type="showConfirm ? 'text' : 'password'"
            autocomplete="new-password"
            :placeholder="$tv('Repite la nueva contraseña')"
            class="h-11 w-full rounded-xl border border-line bg-surface pl-10 pr-12 text-sm text-primary outline-none transition-colors placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/15"
          />
          <button
            type="button"
            class="absolute right-0.5 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full text-muted active:bg-surface-muted"
            :aria-label="showConfirm ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showConfirm = !showConfirm"
          >
            <EyeOff v-if="showConfirm" :size="18" />
            <Eye v-else :size="18" />
          </button>
        </div>
      </div>
    </form>

    <template #footer>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block :disabled="isSubmitting" @click="handleCloseClick">
          {{ $tv("Cancelar") }}
        </MobileButton>
        <MobileButton
          type="submit"
          form="mobile-change-password-form"
          block
          :disabled="isSubmitting || !isMobileOnline"
        >
          <Loader2 v-if="isSubmitting" :size="16" class="animate-spin" />
          {{ $tv("Guardar") }}
        </MobileButton>
      </div>
    </template>

    <MobileConfirmDialog
      :visible="confirmDiscard"
      :title="$tv('Cambios sin guardar')"
      :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Descartar')"
      danger
      @cancel="confirmDiscard = false"
      @confirm="confirmDiscardClose"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from "vue";
import { Eye, EyeOff, KeyRound, Loader2, Lock, WifiOff } from "lucide-vue-next";
import { apiFetch, clearAuthStorage, readApiError } from "../utils/api";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { isMobileOnline } from "./offline";
import MobileButton from "./ui/MobileButton.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close"]);

const { showToast } = useNotifications();
const isSubmitting = ref(false);
const showOld = ref(false);
const showNew = ref(false);
const showConfirm = ref(false);
const form = ref({ old_password: "", new_password: "", confirm_password: "" });
const confirmDiscard = ref(false);
let reloadTimer = null;

const isDirty = computed(() => Object.values(form.value).some((value) => Boolean(value)));

const clearReloadTimer = () => {
  if (reloadTimer) {
    clearTimeout(reloadTimer);
    reloadTimer = null;
  }
};

const requestClose = () => {
  if (isSubmitting.value) return false;
  if (isDirty.value) {
    confirmDiscard.value = true;
    return false;
  }
  return true;
};

const handleClose = () => {
  if (isSubmitting.value) return;
  emit("close");
};

const handleCloseClick = () => {
  if (requestClose() === false) return;
  emit("close");
};

const confirmDiscardClose = () => {
  confirmDiscard.value = false;
  form.value = { old_password: "", new_password: "", confirm_password: "" };
  emit("close");
};

watch(
  () => props.open,
  (open) => {
    if (open) {
      clearReloadTimer();
      isSubmitting.value = false;
      confirmDiscard.value = false;
      showOld.value = false;
      showNew.value = false;
      showConfirm.value = false;
      form.value = { old_password: "", new_password: "", confirm_password: "" };
    }
  },
);

const submit = async () => {
  if (isSubmitting.value) return;
  if (!isMobileOnline.value) {
    return showToast(localize("Sin conexión: cambiar la contraseña requiere conexión."), "error");
  }
  if (!form.value.old_password) {
    return showToast(localize("Ingresa tu contraseña actual"), "error");
  }
  if (form.value.new_password.length < 8) {
    return showToast(localize("La nueva contraseña debe tener al menos 8 caracteres"), "error");
  }
  if (form.value.new_password !== form.value.confirm_password) {
    return showToast(localize("Las contraseñas no coinciden"), "error");
  }

  isSubmitting.value = true;
  try {
    const res = await apiFetch("/api/auth/password", {
      method: "PUT",
      body: JSON.stringify({
        old_password: form.value.old_password,
        new_password: form.value.new_password,
      }),
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(localize("Contraseña actualizada. Iniciando sesión de nuevo..."), "success");
    emit("close");
    clearReloadTimer();
    reloadTimer = setTimeout(() => {
      reloadTimer = null;
      clearAuthStorage();
      window.location.reload();
    }, 1500);
  } catch (error) {
    showToast(localize("Error de conexión de red"), "error");
  } finally {
    isSubmitting.value = false;
  }
};

onUnmounted(clearReloadTimer);
</script>