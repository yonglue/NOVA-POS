<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="visible" class="fixed inset-0 z-[200] flex items-end md:items-center justify-center bg-black/60 backdrop-blur-sm" @click.self="close">
        <Transition name="slide-up" appear>
          <div class="bg-surface w-full md:max-w-md rounded-t-3xl md:rounded-2xl shadow-2xl flex flex-col pb-[calc(env(safe-area-inset-bottom)+16px)] md:pb-0 overflow-hidden">
            
            <!-- 头部 -->
            <div class="px-5 py-4 border-b border-line flex justify-between items-center shrink-0">
              <div>
                <h3 class="text-lg font-bold text-primary">{{ $tv("Cambiar Contraseña") }}</h3>
                <p class="text-xs text-muted mt-0.5">{{ $tv('Actualiza tu clave de acceso') }}</p>
              </div>
              <button @click="close" class="p-2 bg-surface-raised rounded-full text-muted active:scale-90 transition-transform">
                <X :size="18" />
              </button>
            </div>

            <!-- 表单 -->
            <form class="p-5 flex flex-col gap-4" @submit.prevent="submit">
              <div>
                <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Contraseña Actual") }}</label>
                <div class="relative">
                  <Lock :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                  <input
                    v-model="form.old_password"
                    type="password"
                    autocomplete="current-password"
                    class="w-full pl-9 pr-4 py-2.5 bg-surface-raised border border-line rounded-xl text-sm outline-none focus:border-accent"
                  />
                </div>
              </div>
              
              <div>
                <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Nueva Contraseña") }}</label>
                <div class="relative">
                  <KeyRound :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                  <input
                    v-model="form.new_password"
                    type="password"
                    autocomplete="new-password"
                    :placeholder="$tv('Mínimo 8 caracteres')"
                    class="w-full pl-9 pr-4 py-2.5 bg-surface-raised border border-line rounded-xl text-sm outline-none focus:border-accent"
                  />
                </div>
              </div>

              <div>
                <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Confirmar Nueva Contraseña") }}</label>
                <div class="relative">
                  <KeyRound :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                  <input
                    v-model="form.confirm_password"
                    type="password"
                    autocomplete="new-password"
                    class="w-full pl-9 pr-4 py-2.5 bg-surface-raised border border-line rounded-xl text-sm outline-none focus:border-accent"
                  />
                </div>
              </div>

              <!-- 底部按钮 -->
              <div class="pt-2 flex gap-3">
                <button type="button" @click="close" class="flex-1 py-3 bg-surface-muted text-secondary font-bold rounded-xl active:scale-95 transition-transform"> {{ $tv('Cancelar') }} </button>
                <button type="submit" :disabled="isSubmitting" class="flex-1 py-3 bg-accent text-white font-bold rounded-xl active:scale-95 transition-transform disabled:opacity-50 flex justify-center items-center">
                  <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
                  <span v-else>{{ $tv("Guardar") }}</span>
                </button>
              </div>
            </form>
          </div>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
const { t } = useI18n();
import { ref, computed } from 'vue'
import { X, Lock, KeyRound } from 'lucide-vue-next'
import { apiFetch, readApiError } from '../utils/api'
import { useNotifications } from '../composables/useNotifications'

const props = defineProps({ modelValue: Boolean })
const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const { showToast } = useNotifications()
const isSubmitting = ref(false)
const form = ref({ old_password: '', new_password: '', confirm_password: '' })

const close = () => {
  visible.value = false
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
        localStorage.removeItem('tostiyk_token')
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
