<template>
<div class="space-y-5">
  <div class="grid grid-cols-1 items-stretch gap-5 xl:grid-cols-12">
    <!-- 左栏：公司基本资料 -->
    <section class="flex h-full min-w-0 flex-col rounded-xl border border-line bg-surface p-6 shadow-sm space-y-5 xl:col-span-7">
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-warning/10 text-warning">
          <Building2 :size="20" />
        </div>
        <div class="min-w-0">
          <h3 class="text-base font-bold text-primary">{{ tExt.settingsTitle }}</h3>
          <p class="mt-0.5 text-xs text-muted">{{ $tv("Datos fiscales y de contacto impresos en documentos y recibos.") }}</p>
        </div>
      </div>

      <!-- 顶部：Logo + 公司名称 + RIF -->
      <div class="flex flex-col gap-5 rounded-xl border border-line bg-surface-raised p-4 sm:flex-row sm:items-start">
        <div class="flex flex-col items-center gap-2 sm:w-40 sm:shrink-0">
          <div class="flex h-20 w-full items-center justify-center overflow-hidden rounded-lg border border-line bg-surface">
            <img v-if="settings.logo_url" :src="apiUrl(settings.logo_url)" :alt="$tv('Logo de la tienda')" class="h-full w-full object-contain p-2" />
            <Building2 v-else :size="28" class="text-muted" />
          </div>
          <div class="flex flex-wrap items-center justify-center gap-1.5">
            <input ref="logoInput" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="$emit('upload-logo', $event)" />
            <AppButton variant="secondary" size="sm" :loading="isUploadingLogo" @click="logoInput?.click()">
              {{ $tv("Subir logo") }}
            </AppButton>
            <AppButton v-if="settings.logo_url" variant="ghost" size="sm" @click="$emit('remove-logo')">
              {{ $tv("Eliminar logo") }}
            </AppButton>
          </div>
          <p class="text-center text-[11px] leading-snug text-muted">
            {{ $tv("PNG, JPG o WebP · máximo 2 MB · se recomienda fondo transparente.") }}
          </p>
        </div>
        <div class="min-w-0 flex-1 space-y-4">
          <div>
            <label class="mb-1.5 block text-xs font-bold text-muted">{{ tExt.labelCompanyName }}</label>
            <input v-model="settings.company_name" data-testid="system-company-name" type="text" :placeholder="$tv('Ej: Abastos El Sol, C.A.')" class="w-full rounded-xl border border-line bg-surface px-4 py-2.5 text-sm font-semibold outline-none transition-colors focus:border-accent" />
          </div>
          <div>
            <label class="mb-1.5 block text-xs font-bold text-muted">{{ tExt.labelRif }}</label>
            <input v-model="settings.rif" type="text" placeholder="J-31234567-8" class="w-full rounded-xl border border-line bg-surface px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
          </div>
        </div>
      </div>

      <!-- 联系方式与地址 -->
      <div class="grid flex-1 grid-cols-1 content-start gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1.5 block text-xs font-bold text-muted">{{ tExt.labelPhone }}</label>
          <input v-model="settings.phone" type="text" placeholder="+58 212-0000000" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
        </div>
        <div>
          <label class="mb-1.5 block text-xs font-bold text-muted">{{ tExt.labelIssuerPhone }}</label>
          <input v-model="settings.issuer_phone" type="text" placeholder="+58 412-0000000" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
        </div>
        <div class="sm:col-span-2">
          <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Correo de la empresa") }}</label>
          <input v-model="settings.email" type="email" placeholder="ventas@empresa.com" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
        </div>
        <div class="sm:col-span-2">
          <label class="mb-1.5 block text-xs font-bold text-muted">{{ tExt.labelAddress }}</label>
          <textarea v-model="settings.address" rows="3" :placeholder="$tv('Calle / Sector / Ciudad')" class="w-full resize-none rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm leading-relaxed outline-none transition-colors focus:border-accent" />
        </div>
      </div>
    </section>

    <!-- 右栏：管控模式 + 安全阈值 -->
    <div class="min-w-0 space-y-5 xl:col-span-5">
      <!-- 收银管控模式 -->
      <section class="rounded-xl border border-line bg-surface p-5 shadow-sm space-y-3" data-testid="cash-control-mode-card">
        <h4 class="text-sm font-black text-primary">{{ $tv("Modo de control de caja") }}</h4>
        <div class="grid grid-cols-1 gap-2.5">
          <label
            class="flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition-colors"
            :class="settings.cash_control_mode === 'simple' ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised'"
          >
            <input v-model="settings.cash_control_mode" type="radio" value="simple" data-testid="cash-mode-simple" class="mt-0.5 shrink-0" />
            <span class="min-w-0">
              <span class="block text-sm font-bold text-primary">{{ $tv("Modo simple") }}</span>
              <span class="mt-0.5 block text-xs leading-relaxed text-muted">{{ $tv("No exige abrir caja ni vincular el equipo. Ideal para tienda familiar.") }}</span>
            </span>
          </label>
          <label
            class="flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition-colors"
            :class="settings.cash_control_mode !== 'simple' ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised'"
          >
            <input v-model="settings.cash_control_mode" type="radio" value="strict" data-testid="cash-mode-strict" class="mt-0.5 shrink-0" />
            <span class="min-w-0">
              <span class="block text-sm font-bold text-primary">{{ $tv("Control interno") }}</span>
              <span class="mt-0.5 block text-xs leading-relaxed text-muted">{{ $tv("Exige abrir/cerrar caja y equipo vinculado. Para cajeros con entrega de turno.") }}</span>
            </span>
          </label>
        </div>
      </section>

      <!-- 客户账期与信用额度总开关 -->
      <section class="rounded-xl border border-line bg-surface p-5 shadow-sm space-y-3" data-testid="client-credit-control-card">
        <h4 class="text-sm font-black text-primary">{{ $tv("Control de plazo y límite de clientes") }}</h4>
        <div class="grid grid-cols-1 gap-2.5">
          <label
            class="flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition-colors"
            :class="settings.client_credit_control_enabled ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised'"
          >
            <input v-model="settings.client_credit_control_enabled" type="radio" :value="true" data-testid="credit-control-on" class="mt-0.5 shrink-0" />
            <span class="min-w-0">
              <span class="block text-sm font-bold text-primary">{{ $tv("Activado") }}</span>
              <span class="mt-0.5 block text-xs leading-relaxed text-muted">{{ $tv("Controla plazo y límite según cada cliente (0 = sin límite ni vencimiento).") }}</span>
            </span>
          </label>
          <label
            class="flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition-colors"
            :class="!settings.client_credit_control_enabled ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised'"
          >
            <input v-model="settings.client_credit_control_enabled" type="radio" :value="false" data-testid="credit-control-off" class="mt-0.5 shrink-0" />
            <span class="min-w-0">
              <span class="block text-sm font-bold text-primary">{{ $tv("Desactivado") }}</span>
              <span class="mt-0.5 block text-xs leading-relaxed text-muted">{{ $tv("Permite fiado en Mayor sin límite de crédito ni plazo de vencimiento.") }}</span>
            </span>
          </label>
        </div>
      </section>

      <!-- 安全阈值 -->
      <section class="rounded-xl border border-line bg-surface p-5 shadow-sm space-y-3">
        <h4 class="text-sm font-black text-primary">{{ $tv("Seguridad operativa") }}</h4>
        <div class="grid grid-cols-1 items-end gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1.5 block text-xs font-bold leading-snug text-muted">{{ $tv("Alerta de precio de compra (%)") }}</label>
            <input v-model.number="settings.purchase_price_alert_pct" type="number" min="0" step="1" placeholder="10" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
          </div>
          <div>
            <label class="mb-1.5 block text-xs font-bold leading-snug text-muted">{{ $tv("Autorización admin precio (%)") }}</label>
            <input v-model.number="settings.purchase_price_admin_pct" type="number" min="0" step="1" placeholder="25" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
          </div>
        </div>
      </section>
    </div>
  </div>

  <!-- 底部操作栏 -->
  <div class="flex items-center justify-end rounded-xl border border-line bg-surface px-5 py-3.5 shadow-sm">
    <AppButton variant="primary" size="md" data-testid="system-save-company" :icon="Save" write-action @click="$emit('save')">
      {{ tExt.btnSaveSettings }}
    </AppButton>
  </div>
</div>
</template>

<script setup>
import { ref } from "vue";
import { Building2, Save } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { apiUrl } from "../../utils/api";

const settings = defineModel("settings", { type: Object, required: true });
const logoInput = ref(null);

defineProps({
  tExt: { type: Object, required: true },
  isUploadingLogo: { type: Boolean, default: false },
});

defineEmits(["upload-logo", "remove-logo", "save"]);
</script>
