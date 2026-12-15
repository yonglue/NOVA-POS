<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Cambiar Contraseña')"
    size="sm"
    body-class="p-0"
    @update:visible="visible = $event"
  >
    <template #header>
      <div>
        <h3 class="text-lg font-bold text-primary">{{ $tv("Cambiar Contraseña") }}</h3>
        <p class="text-xs text-muted mt-0.5">{{ $tv('Actualiza tu clave de acceso') }}</p>
      </div>
    </template>

    <form id="chgpwd-form" class="p-6 flex flex-col gap-4" @submit.prevent="submit">
      <div>
        <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Contraseña Actual") }}</label>
        <div class="relative">
          <Lock :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            v-model="form.old_password"
            :type="showOld ? 'text' : 'password'"
            autocomplete="current-password"
            class="w-full h-[34px] pl-9 pr-10 bg-surface-raised border border-line rounded-md text-sm outline-none focus:border-accent"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-primary"
            :aria-label="showOld ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showOld = !showOld"
          >
            <EyeOff v-if="showOld" :size="15" />
            <Eye v-else :size="15" />
          </button>
        </div>
      </div>

      <div>
        <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Nueva Contraseña") }}</label>
        <div class="relative">
          <KeyRound :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            v-model="form.new_password"
            :type="showNew ? 'text' : 'password'"
            autocomplete="new-password"
            :placeholder="$tv('Mínimo 8 caracteres')"
            class="w-full h-[34px] pl-9 pr-10 bg-surface-raised border border-line rounded-md text-sm outline-none focus:border-accent"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-primary"
            :aria-label="showNew ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showNew = !showNew"
          >
            <EyeOff v-if="showNew" :size="15" />
            <Eye v-else :size="15" />
          </button>
        </div>
      </div>

      <div>
        <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Confirmar nueva contraseña") }}</label>
        <div class="relative">
          <KeyRound :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            v-model="form.confirm_password"
            :type="showConfirm ? 'text' : 'password'"
            autocomplete="new-password"
            :placeholder="$tv('Repite la nueva contraseña')"
            class="w-full h-[34px] pl-9 pr-10 bg-surface-raised border border-line rounded-md text-sm outline-none focus:border-accent"
          />
          <button
            type="button"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-primary"
            :aria-label="showConfirm ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
            @click="showConfirm = !showConfirm"
          >
            <EyeOff v-if="showConfirm" :size="15" />
            <Eye v-else :size="15" />
          </button>
        </div>
      </div>
    </form>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton type="button" variant="secondary" size="md" @click="close">{{ $tv('Cancelar') }}</AppButton>
        <AppButton type="submit" form="chgpwd-form" variant="primary" size="md" :loading="isSubmitting">{{ $tv("Guardar") }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import { useI18n } from "../composables/useI18n";
const { t } = useI18n();
import { ref, computed } from 'vue'
import { Lock, KeyRound, Eye, EyeOff } from 'lucide-vue-next'
import { apiFetch, readApiError, clearAuthStorage } from '../utils/api'
import { useNotifications } from '../composables/useNotifications'

const props = defineProps({ modelValue: Boolean })
const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const { showToast } = useNotifications()
const isSubmitting = ref(false)
const showOld = ref(false)
const showNew = ref(false)
const showConfirm = ref(false)
const form = ref({ old_password: '', new_password: '', confirm_password: '' })

const close = () => {
  visible.value = false
  showOld.value = false
  showNew.value = false
  showConfirm.value = false
  setTimeout(() => { form.value = { old_password: '', new_password: '', confirm_password: '' } }, 300)
}

const submit = async () => {
  if (!form.value.old_password) return showToast(t.changePassword.enterCurrent, 'error')
  if (form.value.new_password.length < 8) return showToast(t.changePassword.tooShort, 'error')
  if (form.value.new_password !== form.value.confirm_password) return showToast(t.changePassword.mismatch, 'error')
  
  isSubmitting.value = true
  try {
    const res = await apiFetch('/api/auth/password', {
      method: 'PUT',
      body: JSON.stringify({
        old_password: form.value.old_password,
        new_password: form.value.new_password
      })
    })
    if (res.ok) {
      showToast(t.changePassword.success, 'success')
      close()
      setTimeout(() => {
        clearAuthStorage()
        window.location.reload()
      }, 1500)
    } else {
      showToast(await readApiError(res), 'error')
    }
  } catch (e) {
    showToast(t.common_extra.networkError, 'error')
  } finally {
    isSubmitting.value = false
  }
}
</script>

<style scoped>
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
.slide-up-enter-active { transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-up-leave-active { transition: transform 0.2s ease-in; }
.slide-up-enter-from, .slide-up-leave-to { transform: translateY(100%); }
@media (min-width: 768px) {
  .slide-up-enter-from, .slide-up-leave-to { transform: translateY(20px); opacity: 0; }
}
</style>
