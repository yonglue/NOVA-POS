<template>
<div v-if="activeTab === 'seguridad'" class="grid gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
  <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
    <div class="flex items-center gap-3 border-b border-line pb-4">
      <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
        <KeyRound :size="20" />
      </div>
      <div>
        <h3 class="font-bold text-primary text-base">{{ $tv("Cambiar Contraseña") }}</h3>
        <p class="text-xs text-muted mt-0.5">{{ $tv("Actualiza tu clave de acceso de forma segura") }}</p>
      </div>
    </div>

    <div class="grid items-start gap-4 md:grid-cols-2">
      <div class="md:col-span-2">
        <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Contraseña Actual") }}</label>
        <div class="relative">
          <input
            v-model="oldPassword"
            :type="showOld ? 'text' : 'password'"
            autocomplete="current-password"
            class="w-full bg-surface-raised border border-line rounded-xl px-4 pr-11 py-3 text-sm outline-none focus:border-accent font-semibold transition-colors"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
            :aria-label="showOld ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showOld = !showOld"
          >
            <EyeOff v-if="showOld" :size="16" />
            <Eye v-else :size="16" />
          </button>
        </div>
      </div>
      <div>
        <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Nueva Contraseña") }}</label>
        <div class="relative">
          <input
            v-model="newPassword"
            :type="showNew ? 'text' : 'password'"
            autocomplete="new-password"
            :placeholder="$tv('Mínimo 8 caracteres')"
            class="w-full bg-surface-raised border border-line rounded-xl px-4 pr-11 py-3 text-sm outline-none focus:border-accent font-semibold transition-colors"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
            :aria-label="showNew ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showNew = !showNew"
          >
            <EyeOff v-if="showNew" :size="16" />
            <Eye v-else :size="16" />
          </button>
        </div>
        <p class="mt-1.5 text-[11px] text-muted">{{ $tv("Mínimo 8 caracteres. Debe coincidir con la confirmación.") }}</p>
      </div>
      <div>
        <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Confirmar nueva contraseña") }}</label>
        <div class="relative">
          <input
            v-model="confirmPassword"
            :type="showConfirm ? 'text' : 'password'"
            autocomplete="new-password"
            :placeholder="$tv('Repite la nueva contraseña')"
            class="w-full bg-surface-raised border rounded-xl px-4 pr-11 py-3 text-sm outline-none font-semibold transition-colors"
            :class="pwdConfirmError ? 'border-danger focus:border-danger' : 'border-line focus:border-accent'"
            @blur="emit('confirm-blur')"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
            :aria-label="showConfirm ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showConfirm = !showConfirm"
          >
            <EyeOff v-if="showConfirm" :size="16" />
            <Eye v-else :size="16" />
          </button>
        </div>
        <p class="mt-1.5 min-h-[16px] text-[11px] font-semibold" :class="pwdConfirmError ? 'text-danger' : 'text-muted'">
          {{ pwdConfirmError || $tv('Debe coincidir con la nueva contraseña.') }}
        </p>
      </div>
    </div>

    <div class="flex justify-end pt-4 border-t border-line">
      <AppButton variant="primary" size="md" :loading="isChangingPwd" :disabled="!canChangePassword" :icon="Save" @click="emit('save')">
        {{ isChangingPwd ? $tv('Guardando...') : $tv('Guardar Contraseña') }}
      </AppButton>
    </div>
  </div>

  <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
    <h3 class="font-bold text-primary text-base">{{ $tv("Recomendaciones de seguridad") }}</h3>
    <ul class="space-y-3 text-xs leading-relaxed text-muted">
      <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("Use al menos 8 caracteres con letras y números.") }}</span></li>
      <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("No comparta la contraseña de administrador.") }}</span></li>
      <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("Cambie la clave si sospecha un acceso no autorizado.") }}</span></li>
    </ul>
    <div class="rounded-lg border border-warning/20 bg-warning/10 p-4 text-xs text-warning leading-relaxed">
      {{ $tv("Al guardar, la sesión se cerrará para aplicar la nueva clave.") }}
    </div>
  </div>
</div>
</template>

<script setup>
import { KeyRound, Eye, EyeOff, Save } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

defineProps({
  pwdConfirmError: { type: String, default: "" },
  isChangingPwd: { type: Boolean, default: false },
  canChangePassword: { type: Boolean, default: false },
});

const emit = defineEmits(["confirm-blur", "save"]);

const oldPassword = defineModel("oldPassword", { type: String, default: "" });
const newPassword = defineModel("newPassword", { type: String, default: "" });
const confirmPassword = defineModel("confirmPassword", { type: String, default: "" });
const showOld = defineModel("showOld", { type: Boolean, default: false });
const showNew = defineModel("showNew", { type: Boolean, default: false });
const showConfirm = defineModel("showConfirm", { type: Boolean, default: false });
</script>
