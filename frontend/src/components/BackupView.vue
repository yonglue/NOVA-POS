<!-- src/components/BackupView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6 relative">

    <!-- 一级 Tab：与全站一级导航共用 AppSegmented；滚动时吸顶 -->
    <div class="sticky top-0 z-30 -mx-4 -mt-4 mb-6 flex flex-wrap items-center gap-3 border-b border-line bg-surface-raised px-4 py-2 md:-mx-5 md:-mt-5 md:px-5 xl:-mx-6 xl:-mt-6 xl:px-6" data-testid="system-sticky-tabs">
      <AppSegmented
        :model-value="activeTab"
        :items="backupTabItems"
        size="md"
        :aria-label="$tv('Configuración del sistema')"
        @update:model-value="activeTab = $event"
      />
    </div>

    <!-- ==================== EMPRESA ==================== -->
    <div v-if="activeTab === 'empresa'" class="space-y-5">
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
                <input ref="logoInput" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="uploadLogo" />
                <AppButton variant="secondary" size="sm" :loading="isUploadingLogo" @click="logoInput?.click()">
                  {{ $tv("Subir logo") }}
                </AppButton>
                <AppButton v-if="settings.logo_url" variant="ghost" size="sm" @click="showLogoRemoveModal = true">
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
        <AppButton variant="primary" size="md" data-testid="system-save-company" :icon="Save" write-action @click="saveSettings">
          {{ tExt.btnSaveSettings }}
        </AppButton>
      </div>
    </div>

    <!-- ==================== USUARIOS ==================== -->
    <div v-if="activeTab === 'usuarios'" class="space-y-6">
      <UsersView embedded @navigate="emit('navigate', $event)" />
    </div>

    <!-- ==================== TASAS BCV ==================== -->
    <div
      v-if="activeTab === 'tasas'"
      class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]"
    >
      <div class="min-w-0 space-y-4">
        <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
          <div class="flex items-start gap-3 border-b border-line pb-4">
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
              <TrendingUp :size="20" />
            </div>
            <div class="min-w-0">
              <h3 class="text-base font-bold text-primary">{{ $tv("Configuración de Tasa") }}</h3>
            </div>
            <span
              data-testid="system-rate-lock"
              class="ml-auto shrink-0 rounded-md px-2 py-1 text-[10px] font-black uppercase tracking-wider"
              :class="showBillingRate ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'"
            >
              {{ showBillingRate ? $tv("Bloqueada hoy") : $tv("Sin bloqueo") }}
            </span>
          </div>

          <div class="mt-5">
            <label class="text-sm font-black text-primary">{{ tExt.rateTitle }}</label>
            <p class="mt-1 text-xs leading-relaxed text-secondary">{{ tExt.rateDesc }}</p>
            <div class="mt-3 flex items-center gap-3">
              <div class="relative flex-1">
                <span class="absolute left-4 top-1/2 -translate-y-1/2 text-sm font-bold text-muted">Bs.</span>
                <input
                  v-model.number="rateInput"
                  data-testid="system-bcv-rate"
                  type="number"
                  step="0.0001"
                  :disabled="!canManageRate"
                  class="w-full rounded-xl border border-line bg-surface py-4 pl-12 pr-4 text-2xl font-black font-mono text-primary outline-none transition-colors focus:border-accent disabled:cursor-not-allowed disabled:opacity-60"
                />
              </div>
              <div class="whitespace-nowrap text-xs font-bold text-muted">/ 1 USD</div>
            </div>
          </div>

          <div class="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div class="rounded-lg border border-line bg-surface px-4 py-3">
              <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Fuente") }}</p>
              <p class="mt-1 text-sm font-black text-primary">{{ rateSourceLabel }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface px-4 py-3">
              <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Última actualización") }}</p>
              <p class="mt-1 text-sm font-black text-primary">{{ rateUpdatedLabel }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface px-4 py-3">
              <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Bloqueada para") }}</p>
              <p class="mt-1 font-mono text-sm font-black text-primary">{{ rateMeta.lock_date || "—" }}</p>
            </div>
          </div>

          <p v-if="referenceRateLabel" class="mt-3 text-[11px] font-bold text-muted">
            {{ referenceRateLabel }}
          </p>

          <div v-if="canManageRate" class="mt-5 flex flex-wrap items-center justify-end gap-2 border-t border-line pt-4">
            <AppButton
              variant="secondary"
              class="h-11 min-w-[150px]"
              :loading="isFetchingRate"
              :icon="RefreshCw"
              @click="autoFetchRate"
            >
              {{ isFetchingRate ? tExt.fetching : tExt.btnFetchOnline }}
            </AppButton>
            <AppButton
              variant="primary"
              class="h-11 min-w-[150px]"
              data-testid="system-save-rate"
              :icon="Save"
              write-action
              @click="saveRate"
            >
              {{ tExt.btnSaveRate }}
            </AppButton>
          </div>
        </div>

        <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
            <div>
              <h3 class="text-base font-bold text-primary">{{ $tv("Historial de tasa BCV") }}</h3>
              <p class="mt-0.5 text-xs text-muted">{{ $tv("Un valor por día; las ventas guardan su propia tasa.") }}</p>
            </div>
          </div>

          <div v-if="isLoadingRateHistory && rateHistory.length === 0" class="py-8 text-center text-sm text-muted">
            {{ $tv("Cargando...") }}
          </div>
          <div v-else-if="rateHistory.length === 0" class="py-8 text-center text-sm text-muted">
            {{ $tv("Todavía no hay tasas registradas.") }}
          </div>
          <BaseTable
            v-else
            embedded
            class="mt-3"
            :columns="rateColumns"
            :data="rateHistory"
            row-key="date"
            min-width="min-w-[520px]"
            :sticky-first-column="false"
            :empty-text="$tv('Todavía no hay tasas registradas.')"
          >
            <template #cell-date="{ row }">
              <span class="font-mono text-[13px] font-bold text-primary">{{ row.date }}</span>
            </template>
            <template #cell-rate="{ row }">
              <span class="font-mono text-[13px] font-black text-primary tabular-nums">
                {{ formatNumber(row.rate, 4) }}
              </span>
            </template>
            <template #cell-source="{ row }">
              <span
                class="rounded px-1.5 py-0.5 text-[10px] font-black uppercase"
                :class="row.source === 'manual' ? 'bg-warning/10 text-warning' : 'bg-accent/10 text-accent'"
              >
                {{ row.source === 'manual' ? $tv("Manual") : $tv("Oficial") }}
              </span>
            </template>
            <template #cell-operator="{ row }">
              <span class="text-[13px] text-secondary">{{ row.operator || "—" }}</span>
            </template>
          </BaseTable>
        </div>
      </div>

      <aside class="min-w-0 space-y-4">
        <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
          <p class="text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Tasa vigente") }}</p>
          <p class="mt-1 font-mono text-3xl font-black text-primary">{{ formattedRate }}</p>
          <p class="text-xs font-bold text-muted">Bs / USD</p>
          <div class="mt-4 flex flex-wrap items-center gap-2">
            <span
              class="rounded-md px-2 py-1 text-[10px] font-black uppercase"
              :class="rateMeta.stale ? 'bg-warning/10 text-warning' : 'bg-success/10 text-success'"
            >
              {{ rateMeta.stale ? $tv("Desactualizada") : $tv("Actualizada") }}
            </span>
            <span class="text-[11px] font-bold text-muted">{{ rateSourceLabel }}</span>
          </div>
        </div>

        <div class="rounded-xl border border-line bg-surface p-5 text-xs leading-relaxed text-muted shadow-sm">
          <p class="font-bold text-primary">{{ $tv("Cómo se aplica") }}</p>
          <ul class="mt-2 space-y-2">
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("La tasa se bloquea una vez al día; la actualización automática no la cambia.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Obtener Online cambia a modo automático; si el día ya está bloqueado, no lo reemplaza.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Las ventas ya guardadas conservan su tasa histórica.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Caja y reportes del día usan la tasa bloqueada.") }}</span></li>
          </ul>
        </div>
      </aside>
    </div>

    <!-- ==================== RESPALDOS & 数据库清理 ==================== -->
    <div
      v-if="activeTab === 'respaldos'"
      class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]"
    >
      <div class="min-w-0 space-y-4">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-success/10 text-success flex items-center justify-center font-bold text-lg shadow-sm">
            <ShieldCheck :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv('Sistema de respaldo') }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Respaldo automático cada 24h") }}</p>
          </div>
        </div>

        <div class="flex justify-between items-center bg-surface-raised p-3 rounded-xl border border-line">
          <div>
            <p class="text-sm font-bold text-primary">{{ $tv('Restaurar desde archivo local') }}</p>
            <p class="text-[11px] text-muted mt-0.5">{{ $tv('Sube un .zip (base + imágenes) o .sql para reemplazar el sistema actual') }}</p>
          </div>
          <label class="px-4 py-2 bg-danger hover:bg-danger/90 text-white rounded-xl text-xs font-bold transition-colors cursor-pointer flex items-center gap-2" :class="{'opacity-50 pointer-events-none': isUploading}">
            <Loader2 v-if="isUploading" :size="14" class="animate-spin" />
            <UploadCloud v-else :size="14" />
            {{ isUploading ? $tv('Subiendo...') : $tv('Subir respaldo') }}
            <input type="file" accept=".sql,.zip,.enc" class="hidden" @change="handleDbFileSelect" :disabled="isUploading || isRestoring" />
          </label>
        </div>

        <div class="flex justify-between items-center mt-2 gap-4">
          <div class="text-xs text-muted space-y-1">
            <p>{{ tExt.autoBackupHint }}</p>
            <p v-if="autoStatus?.backup?.last_run">
              {{ tExt.lastBackup }}: {{ formatDateTime(autoStatus.backup.last_run) }}
              <span :class="autoStatus.backup.last_success ? 'text-success' : 'text-danger'">
                · {{ autoStatus.backup.last_success ? tExt.backupOk : tExt.backupFail }}
              </span>
            </p>
            <p v-if="autoStatus?.backup?.next_run">{{ tExt.nextBackup }}: {{ formatDateTime(autoStatus.backup.next_run) }}</p>
          </div>
          <AppButton variant="success" size="sm" :loading="isBackingUp" :icon="Save" @click="triggerBackup">
            {{ isBackingUp ? tExt.backingUp : tExt.manualBackupBtn }}
          </AppButton>
        </div>

        <div class="space-y-2 max-h-64 overflow-y-auto custom-scrollbar pr-2">
          <div v-for="bf in backupList" :key="bf.filename" class="flex items-center justify-between bg-surface-raised p-3 rounded-xl border border-line transition-colors">
            <div>
              <p class="font-mono text-xs font-bold text-primary">{{ bf.filename }}</p>
              <p class="text-[10px] text-muted mt-1">{{ bf.created_at }} | {{ bf.size_mb }} MB</p>
            </div>
            <div class="flex items-center gap-2">
              <AppButton variant="secondary" size="xs" :icon="Download" @click="downloadBackup(bf.filename)">
                {{ $tv('Descargar') }}
              </AppButton>
              <AppButton variant="ghost" size="xs" class="text-danger hover:bg-danger/10" :icon="RotateCcw" write-action @click="promptRestore(bf.filename)">
                {{ $tv('Restaurar') }}
              </AppButton>
            </div>
          </div>
          <div v-if="backupList.length === 0" class="text-center py-6 text-muted text-xs">{{ $tv('Sin copias de seguridad') }}</div>
        </div>
      </div>

      <!-- 维护操作：VACUUM 只回收内部空间，不删除业务数据 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
            <Eraser :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ tExt.cleanupTitle }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ tExt.cleanupSub }}</p>
          </div>
        </div>
        <div class="bg-warning/5 p-4 rounded-xl border border-warning/20">
          <p class="text-[11px] text-warning leading-relaxed font-medium flex items-start gap-2">
            <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ tExt.cleanupWarning }}
          </p>
        </div>
        <AppButton variant="secondary" size="lg" block class="mt-auto" write-action @click="showCleanupModal = true">
          {{ tExt.btnCleanup }}
        </AppButton>
      </div>
      </div>

      <aside class="min-w-0 space-y-4">
        <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
          <h3 class="text-base font-bold text-primary">{{ $tv("Guía rápida") }}</h3>
          <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Descargue un respaldo antes de restaurar o compactar la base.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Use .zip para base + imágenes; .sql solo reemplaza la base.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Tras restaurar, verifique caja, inventario y últimas ventas.") }}</span></li>
          </ol>
        </div>
        <div class="rounded-xl border border-line bg-surface p-5 text-xs leading-relaxed text-muted shadow-sm">
          <p class="font-bold text-primary">{{ $tv("Qué hace la compactación") }}</p>
          <ul class="mt-2 space-y-2">
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Libera el espacio interno que la base de datos ya no usa.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("No elimina ventas, clientes, productos ni movimientos.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Puede no reducir el tamaño del archivo; solo deja espacio reutilizable.") }}</span></li>
          </ul>
        </div>
        <div class="rounded-xl border border-danger/20 bg-danger/5 p-4 text-xs leading-relaxed text-danger">
          {{ $tv("Restaurar reemplaza los datos actuales. Confirme que el archivo corresponde a este negocio.") }}
        </div>
      </aside>
    </div>

    <!-- ==================== EXPORTAR / IMPORTAR ==================== -->
    <div v-if="activeTab === 'exportar'" class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
      <div class="min-w-0 space-y-4">
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5 flex flex-col">
          <div class="flex items-center gap-3 border-b border-line pb-4">
            <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
              <FileSpreadsheet :size="20" />
            </div>
            <div>
              <h3 class="font-bold text-primary text-base">{{ tExt.exportTitle }}</h3>
              <p class="text-xs text-muted mt-0.5">{{ tExt.exportSub }}</p>
            </div>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <AppButton variant="secondary" size="lg" block :icon="FileSpreadsheet" @click="$emit('export-parts')">
              {{ tExt.btnExportParts }}
            </AppButton>
            <AppButton variant="secondary" size="lg" block :icon="FileSpreadsheet" @click="$emit('export-clients')">
              {{ tExt.btnExportClients }}
            </AppButton>
          </div>
          <AppButton variant="secondary" size="lg" block class="mt-auto" :icon="Database" @click="$emit('download-db')">
            {{ tExt.btnDownloadDb }}
          </AppButton>
        </div>

        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
          <div class="flex items-center gap-3 border-b border-line pb-4">
            <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
              <UploadCloud :size="20" />
            </div>
            <div>
              <h3 class="font-bold text-primary text-base">{{ tExt.importTitle }}</h3>
              <p class="text-xs text-muted mt-0.5">{{ tExt.importSub }}</p>
            </div>
          </div>
          <div class="flex gap-2">
            <AppButton variant="ghost" size="md" class="flex-1 text-success bg-success/10 hover:bg-success/15 ring-1 ring-success/25" :icon="Download" @click="downloadTemplate">
              {{ tExt.btnDownloadTemplate }}
            </AppButton>
          </div>
          <div class="border-2 border-dashed border-line rounded-xl p-6 text-center hover:bg-surface-raised transition-colors flex-1 flex flex-col justify-center">
            <input type="file" ref="fileInputRef" accept=".csv, .xlsx, .xls" @change="handleFileSelect" class="w-full text-xs text-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-accent/10 file:text-accent hover:file:bg-accent/20 cursor-pointer" />
            <p class="text-[11px] text-muted mt-3">{{ tExt.fileHint }}</p>
          </div>
          <label v-if="selectedFile" class="mt-3 flex items-start gap-2 text-xs text-muted cursor-pointer">
            <input type="checkbox" v-model="syncStock" class="mt-0.5 accent-accent" />
            <span>{{ tExt.stockSyncLabel }}</span>
          </label>
          <div v-if="selectedFile" class="mt-2 flex gap-2">
            <AppButton variant="secondary" size="md" block :icon="Eye" @click="uploadCsv(true)">
              {{ tExt.btnPreviewImport }}
            </AppButton>
            <AppButton variant="primary" size="md" block :icon="UploadCloud" write-action @click="uploadCsv(false)">
              {{ tExt.btnConfirmImport }}
            </AppButton>
          </div>
          <div v-if="previewResult" class="mt-2 rounded-lg border border-line bg-surface-raised p-3 text-xs text-muted space-y-1">
            <p class="font-semibold text-primary">{{ tExt.previewTitle }}</p>
            <p>{{ tExt.previewCreate }}: {{ previewResult.created_count }} · {{ tExt.previewUpdate }}: {{ previewResult.updated_count }} · {{ tExt.previewSkip }}: {{ previewResult.skipped_count }} · {{ tExt.previewStock }}: {{ previewResult.stock_adjusted_count }}</p>
          </div>
        </div>
      </div>

      <aside class="min-w-0 space-y-4" data-testid="export-guide">
        <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
          <h3 class="text-base font-bold text-primary">{{ $tv("Guía rápida") }}</h3>
          <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Descargue primero una copia de seguridad antes de importar en masa.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Use la plantilla y revise que las columnas coincidan antes de subir el archivo.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Ejecute Vista previa y confirme solo si los conteos son correctos.") }}</span></li>
          </ol>
        </div>
        <div class="rounded-xl border border-line bg-surface p-5 text-xs leading-relaxed text-muted shadow-sm">
          <p class="font-bold text-primary">{{ $tv("Buenas prácticas") }}</p>
          <ul class="mt-2 space-y-2">
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Exportar productos y clientes no modifica datos.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("La importación actualiza por código/marca; no borra los productos que no aparecen en el archivo.") }}</span></li>
            <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Si activa sincronizar stock, se generarán movimientos de ajuste.") }}</span></li>
          </ul>
        </div>
        <div class="rounded-xl border border-warning/20 bg-warning/10 p-4 text-xs leading-relaxed text-warning">
          {{ $tv("No cierre la pestaña durante una importación. Si algo falla, restaure el respaldo descargado.") }}
        </div>
      </aside>
    </div>

    <!-- ==================== TERMINAL FISCAL ==================== -->
    <DeviceManagerView
      v-if="activeTab === 'dispositivos' && canSettings"
    />

    <div v-if="activeTab === 'fiscal_terminal' && canSettings" class="space-y-6">
      <div class="grid gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
        <!-- 左栏：操作 + 终端列表（同宽） -->
        <div class="min-w-0 space-y-6">
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5" data-testid="terminal-main-card">
          <div class="flex items-start gap-3 border-b border-line pb-4">
            <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center shadow-sm">
              <Usb :size="20" />
            </div>
            <div class="min-w-0">
              <h3 class="font-bold text-primary text-base">{{ $tv("Terminal Fiscal") }} · {{ fiscalDriverLabel }}</h3>
              <p class="text-xs text-muted mt-0.5">
                {{ $tv("Solo lectura de estado e identidad. No imprime, no abre Z y no transmite al SENIAT.") }}
              </p>
            </div>
            <span
              class="ml-auto shrink-0 rounded-lg px-2.5 py-1 text-[10px] font-black uppercase tracking-wider"
              :class="fiscalProbe ? (fiscalProbeOk ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning') : 'border border-line bg-surface text-muted'"
            >
              {{ fiscalProbe ? (fiscalProbeOk ? $tv("Listo") : $tv("Revisar")) : $tv("Sin probar") }}
            </span>
          </div>

          <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div class="space-y-2">
              <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Modelo de máquina") }}</label>
              <select
                v-model="fiscalForm.driver_key"
                class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary outline-none focus:border-accent"
              >
                <option value="pp9">ACLAS PP9 Plus</option>
                <option value="hka80">FISCAT HKA80</option>
                <option value="agent">{{ $tv("Por agente de impresión (red)") }}</option>
              </select>
            </div>
            <div class="space-y-2">
              <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Modo de operación") }}</label>
              <select
                v-model="fiscalForm.mode"
                class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary outline-none focus:border-accent"
              >
                <option value="training">{{ $tv("Entrenamiento (no fiscal)") }}</option>
                <option value="fiscal">{{ $tv("Fiscal (facturación real)") }}</option>
              </select>
              <p class="text-[11px] text-muted leading-relaxed">
                {{ $tv("En Entrenamiento las facturas quedan marcadas como TEST y no cuentan como crédito fiscal.") }}
              </p>
            </div>
          </div>

          <div v-if="fiscalForm.mode === 'training'" class="flex items-start gap-2.5 rounded-xl border border-warning/30 bg-warning/10 px-4 py-3">
            <AlertTriangle :size="16" class="mt-0.5 shrink-0 text-warning" />
            <p class="text-[11px] leading-relaxed text-warning">
              {{ $tv("Modo Entrenamiento: las facturas salen con marca NO FISCAL y NOVA POS las registra como TEST.") }}
            </p>
          </div>

          <div class="border-t border-line pt-5">
            <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
              <!-- Agent：串口在收银机本地，后端只认地址与钥匙 -->
              <div v-if="isAgentDriver" class="space-y-2">
                <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Dirección del agente") }}</label>
                <input
                  v-model.trim="fiscalForm.agent_url"
                  type="text"
                  spellcheck="false"
                  placeholder="http://192.168.1.50:8799"
                  class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm font-mono outline-none focus:border-accent transition-colors"
                />
                <p class="text-[11px] text-muted leading-relaxed">
                  {{ $tv("Es la dirección de NOVA POS Print Agent en la caja, no la del servidor.") }}
                </p>

                <label class="block pt-1 text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Clave del agente") }}</label>
                <input
                  v-model.trim="fiscalForm.agent_key"
                  type="password"
                  autocomplete="off"
                  :placeholder="$tv('No cambiar')"
                  class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 font-mono text-sm outline-none focus:border-accent transition-colors"
                />
                <p class="text-[11px] text-muted leading-relaxed">
                  {{ $tv("La clave solo se escribe; nunca se vuelve a mostrar. Vacía = conservar la actual.") }}
                </p>

                <label class="block pt-1 text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Máquina detrás del agente") }}</label>
                <select
                  v-model="fiscalForm.upstream_driver_key"
                  class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary outline-none focus:border-accent"
                >
                  <option value="pp9">ACLAS PP9 Plus</option>
                  <option value="hka80">FISCAT HKA80</option>
                </select>

                <div class="flex flex-wrap gap-2 pt-1">
                  <AppButton
                    variant="primary"
                    size="sm"
                    :icon="Network"
                    :loading="isProbingFiscal"
                    :disabled="!fiscalForm.agent_url"
                    @click="probeFiscal"
                  >
                    {{ $tv("Probar conexión") }}
                  </AppButton>
                </div>
              </div>

              <div v-else class="space-y-2">
                <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Puerto serial") }}</label>
                <input
                  v-model.trim="fiscalForm.port"
                  list="fiscal-port-list"
                  type="text"
                  spellcheck="false"
                  :placeholder="$tv('/dev/cu.usbmodem...')"
                  class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm font-mono outline-none focus:border-accent transition-colors"
                />
                <datalist id="fiscal-port-list">
                  <option v-for="port in fiscalPorts" :key="port.device" :value="port.device">
                    {{ port.description || port.device }}
                  </option>
                </datalist>
                <div class="flex flex-wrap gap-2 pt-1">
                  <AppButton variant="secondary" size="sm" :icon="RefreshCw" :loading="isLoadingFiscalPorts" @click="loadFiscalPorts">
                    {{ $tv("Detectar puertos") }}
                  </AppButton>
                  <AppButton
                    variant="primary"
                    size="sm"
                    :icon="Usb"
                    :loading="isProbingFiscal"
                    :disabled="!fiscalForm.port"
                    @click="probeFiscal"
                  >
                    {{ $tv("Probar conexión") }}
                  </AppButton>
                </div>
                <p class="text-[11px] text-muted leading-relaxed">
                  {{ $tv("Si no aparece el puerto, reconecte el USB y actualice. En macOS use /dev/cu.*, no /dev/tty.*.") }}
                </p>
              </div>

              <div class="rounded-xl border border-line bg-surface-raised p-4 space-y-3">
                <div class="flex items-center justify-between gap-3">
                  <p class="text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Estado de conexión") }}</p>
                  <span v-if="fiscalProbe" :class="fiscalProbeOk ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'" class="rounded-lg px-2.5 py-1 text-[10px] font-black uppercase tracking-wider">
                    {{ fiscalProbeOk ? $tv("Listo") : $tv("Revisar") }}
                  </span>
                  <span v-else class="rounded-lg bg-surface px-2.5 py-1 text-[10px] font-black uppercase tracking-wider text-muted">
                    {{ $tv("Sin probar") }}
                  </span>
                </div>
                <template v-if="fiscalProbe">
                  <div class="flex items-center gap-2 text-sm">
                    <CheckCircle2 v-if="fiscalProbeOk" :size="16" class="text-success" />
                    <XCircle v-else :size="16" class="text-warning" />
                    <span class="font-bold text-primary">
                      {{ isAgentDriver
                        ? (fiscalProbeOk ? $tv("Agente en línea") : $tv("No se pudo verificar el agente"))
                        : (fiscalProbeOk ? $tv("Máquina fiscal detectada") : $tv("Máquina no lista")) }}
                    </span>
                  </div>
                  <div v-if="isAgentDriver" class="grid grid-cols-2 gap-2 text-[11px]">
                    <div class="rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("Versión") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5">{{ fiscalProbe.version || "-" }}</p>
                    </div>
                    <div class="rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("La caja reporta") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ fiscalProbe.agent_terminal_id || "-" }}</p>
                    </div>
                    <div class="col-span-2 rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("Puertos seriales") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ (fiscalProbe.serial_ports || []).join(", ") || "-" }}</p>
                    </div>
                  </div>
                  <p v-if="isAgentDriver && agentTerminalMismatch" class="text-[11px] text-warning leading-relaxed">
                    {{ $tv("El agente dice ser otra caja. Si guarda así, esta caja imprimirá en la máquina de la otra.") }}
                  </p>
                  <div v-if="!isAgentDriver" class="grid grid-cols-2 gap-2 text-[11px]">
                    <div class="rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("Modo") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5">{{ fiscalModeLabel(fiscalProbe.mode) }}</p>
                    </div>
                    <div class="rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("Última factura") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5">{{ fiscalProbe.identity?.last_invoice_no || fiscalProbe.last_invoice_no || "-" }}</p>
                    </div>
                    <div class="rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("RIF") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ fiscalProbe.identity?.rif || fiscalProbe.rif || "-" }}</p>
                    </div>
                    <div class="rounded-lg bg-surface p-2.5 border border-line">
                      <p class="text-muted">{{ $tv("Registro") }}</p>
                      <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ fiscalProbe.identity?.machine_registration || fiscalProbe.machine_registration || "-" }}</p>
                    </div>
                  </div>
                  <p v-if="!isAgentDriver && fiscalProbe.identity_error" class="text-[11px] text-warning leading-relaxed">
                    {{ $tv("Estado disponible, pero S1 no respondió:") }} {{ fiscalProbe.identity_error }}
                  </p>
                </template>
                <p v-else class="text-xs text-muted leading-relaxed">
                  {{ isAgentDriver
                    ? $tv("Escriba la dirección del agente y pruebe. Nada se guarda hasta confirmar.")
                    : $tv("Seleccione el puerto y pruebe. No se guarda nada hasta confirmar.") }}
                </p>
              </div>
            </div>
          </div>

          <div v-if="fiscalProbeError" class="rounded-xl border border-danger/20 bg-danger/10 p-4 text-xs text-danger leading-relaxed">
            <p class="font-bold">{{ isAgentDriver ? $tv("No se pudo contactar el agente") : $tv("No se pudo detectar la máquina") }}</p>
            <p class="mt-1">{{ fiscalProbeError }}</p>
          </div>

          <div v-if="fiscalProbe && !fiscalProbeOk" class="rounded-xl border border-warning/20 bg-warning/10 p-4 text-xs text-warning leading-relaxed">
            <p class="font-bold">{{ $tv("La máquina respondió, pero no está lista para facturar.") }}</p>
            <p class="mt-1">{{ $tv("Puede guardar el puerto para diagnóstico, pero no se recomienda ponerla como predeterminada.") }}</p>
          </div>

          <div class="border-t border-line pt-5 space-y-4">
            <button
              type="button"
              class="flex w-full items-center justify-between gap-3 text-left"
              @click="showFiscalAdvanced = !showFiscalAdvanced"
            >
              <div>
                <p class="text-sm font-black text-primary">{{ $tv("Opciones avanzadas") }}</p>
                <p class="text-[11px] text-muted mt-0.5">{{ $tv("Solo para instalación o soporte. El cajero no debe modificarlas.") }}</p>
              </div>
              <ChevronDown :size="18" class="text-muted transition-transform" :class="showFiscalAdvanced ? 'rotate-180' : ''" />
            </button>

            <div v-if="showFiscalAdvanced" class="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Código del terminal") }}</label>
                <input v-model.trim="fiscalForm.code" type="text" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
              </div>
              <div>
                <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Nombre") }}</label>
                <input v-model.trim="fiscalForm.name" type="text" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm outline-none transition-colors focus:border-accent" />
              </div>
              <div>
                <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Serial fiscal") }}</label>
                <input v-model.trim="fiscalForm.fiscal_serial" type="text" placeholder="Z7C7022986" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
              </div>
              <div>
                <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Clave de cajero (opcional)") }}</label>
                <input v-model.trim="fiscalForm.cashier_secret" type="password" autocomplete="off" :placeholder="$tv('No cambiar')" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
                <p class="mt-1 text-[11px] text-muted">{{ $tv("Es el código CAJERO dentro de la máquina fiscal, no la contraseña de NOVA POS.") }}</p>
              </div>
              <div class="md:col-span-2">
                <div class="flex flex-wrap items-end justify-between gap-2">
                  <div>
                    <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Medios de pago de la máquina") }}</label>
                    <p class="text-[11px] text-muted">{{ $tv("Se graban en la impresora y salen con ese nombre en la factura, X y Z.") }}</p>
                  </div>
                  <div class="flex flex-wrap gap-2">
                    <AppButton
                      variant="secondary"
                      size="sm"
                      :icon="Printer"
                      :loading="isProgrammingMethods"
                      :disabled="!fiscalTerminalForForm"
                      @click="programFiscalMethods"
                    >
                      {{ $tv("Grabar en la máquina") }}
                    </AppButton>
                    <AppButton
                      variant="ghost"
                      size="sm"
                      :icon="FileText"
                      :loading="isPrintingProgramReport"
                      :disabled="!fiscalTerminalForForm"
                      @click="printFiscalProgramReport"
                    >
                      {{ $tv("Reporte D") }}
                    </AppButton>
                  </div>
                </div>

                <div class="mt-2 space-y-1.5">
                  <div
                    v-for="method in fiscalForm.methods"
                    :key="method.key"
                    class="grid grid-cols-[1fr_4.5rem_1fr] items-center gap-2"
                  >
                    <span class="truncate text-[11px] font-bold text-muted">{{ $tv(method.label) }}</span>
                    <input
                      v-model.trim="method.code"
                      type="text"
                      inputmode="numeric"
                      maxlength="2"
                      class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 text-center font-mono text-xs outline-none focus:border-accent"
                    />
                    <input
                      v-model.trim="method.name"
                      type="text"
                      maxlength="14"
                      class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 font-mono text-xs uppercase outline-none focus:border-accent"
                    />
                  </div>
                </div>
                <p class="mt-2 text-[11px] text-muted leading-relaxed">
                  {{ $tv("Los medios 20–24 están reservados para IGTF. Nombres de 14 caracteres como máximo.") }}
                </p>
              </div>

              <div class="md:col-span-2 rounded-xl border border-line bg-surface px-4 py-4">
                <div class="flex flex-wrap items-end justify-between gap-2">
                  <div>
                    <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Reimpresión de documentos") }}</label>
                    <p class="text-[11px] text-muted">{{ $tv("Para cuando faltó papel o el ticket salió mal. No genera número nuevo.") }}</p>
                  </div>
                  <div class="flex flex-wrap gap-2">
                    <AppButton
                      variant="secondary"
                      size="sm"
                      :icon="Printer"
                      :loading="isReprintingLast"
                      :disabled="!fiscalTerminalForForm"
                      @click="reprintFiscalLast"
                    >
                      {{ $tv("Reimprimir el último") }}
                    </AppButton>
                    <AppButton
                      variant="ghost"
                      size="sm"
                      :icon="FileText"
                      :loading="isReprintingNumber"
                      :disabled="!fiscalTerminalForForm || !fiscalReprintNumber.trim()"
                      @click="reprintFiscalNumber"
                    >
                      {{ $tv("Por número") }}
                    </AppButton>
                  </div>
                </div>

                <div class="mt-3 grid grid-cols-[7.5rem_1fr_1fr] items-center gap-2">
                  <select
                    v-model="fiscalReprintType"
                    class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 text-xs outline-none focus:border-accent"
                  >
                    <option value="F">{{ $tv("Factura") }}</option>
                    <option value="Z">{{ $tv("Reporte Z") }}</option>
                  </select>
                  <input
                    v-model.trim="fiscalReprintNumber"
                    type="text"
                    inputmode="numeric"
                    maxlength="7"
                    :placeholder="$tv('Número inicial')"
                    class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 font-mono text-xs outline-none focus:border-accent"
                  />
                  <input
                    v-model.trim="fiscalReprintEnd"
                    type="text"
                    inputmode="numeric"
                    maxlength="7"
                    :placeholder="$tv('Hasta (opcional)')"
                    class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 font-mono text-xs outline-none focus:border-accent"
                  />
                </div>
                <p class="mt-2 text-[11px] text-muted leading-relaxed">
                  {{ $tv("El último se resuelve por el tipo elegido: factura por el número de S1, Z por el contador de cierres. Nunca reimprime «lo que sea».") }}
                </p>
              </div>
            </div>

            <label class="flex items-start gap-2 text-xs text-secondary cursor-pointer">
              <input v-model="fiscalForm.is_default" type="checkbox" class="mt-0.5 accent-accent" />
              <span>{{ $tv("Usar este terminal como predeterminado para facturar.") }}</span>
            </label>

            <div class="flex justify-end">
              <AppButton
                variant="primary"
                size="md"
                :icon="Save"
                :loading="isSavingFiscal"
                :disabled="!fiscalProbeOk"
                write-action
                @click="saveFiscalTerminal"
              >
                {{ $tv("Guardar terminal") }}
              </AppButton>
            </div>

            <div
              v-if="isAgentDriver && fiscalTerminalForForm && fiscalTerminalForForm.driver_key === 'agent'"
              class="rounded-xl border border-line bg-surface-raised p-4 space-y-3"
            >
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p class="text-sm font-black text-primary">{{ $tv("Emparejar el agente") }}</p>
                  <p class="text-[11px] text-muted mt-0.5">
                    {{ $tv("Genere la clave que el agente usará en esta caja. Rotarla invalida la anterior al instante.") }}
                  </p>
                </div>
                <AppButton
                  variant="secondary"
                  size="sm"
                  :icon="KeyRound"
                  :loading="isGeneratingKey"
                  @click="generatePairingKey"
                >
                  {{ $tv("Generar clave") }}
                </AppButton>
              </div>
              <div v-if="pairingKey" class="space-y-2">
                <div class="rounded-lg border border-warning/30 bg-warning/10 p-3">
                  <p class="text-[11px] font-bold text-warning">{{ $tv("Cópiela ahora: no se vuelve a mostrar.") }}</p>
                  <div class="mt-2 flex flex-wrap items-center gap-2">
                    <code class="min-w-0 flex-1 break-all rounded-lg bg-surface px-3 py-2 font-mono text-xs text-primary">{{ pairingKey }}</code>
                    <AppButton variant="ghost" size="sm" :icon="Copy" @click="copyPairingKey">
                      {{ $tv("Copiar") }}
                    </AppButton>
                  </div>
                </div>
                <p class="text-[11px] text-muted leading-relaxed">
                  {{ $tv("Péguela en agent.config.json (server_key) y reinicie el agente de esta caja.") }}
                </p>
              </div>
            </div>
          </div>
        </div>

        <FiscalBindingsCard />
        <FiscalReportHistory class="mt-4" />

        <!-- 终端列表：与上方 Terminal fiscal 卡片同宽 -->
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-3" data-testid="terminal-list-card">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h4 class="text-sm font-black text-primary">{{ $tv("Terminales registrados") }}</h4>
              <p class="text-[11px] text-muted mt-0.5">{{ $tv("Puede volver a Mock sin apagar la máquina fiscal.") }}</p>
            </div>
            <AppButton variant="secondary" size="sm" :icon="RotateCcw" :loading="isSettingFiscalDefault" @click="restoreMockTerminal">
              {{ $tv("Restablecer Mock") }}
            </AppButton>
          </div>

          <div v-if="fiscalTerminals.length" class="grid gap-2">
            <div
              v-for="terminal in fiscalTerminals"
              :key="terminal.id"
              class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised px-4 py-3"
            >
              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="font-bold text-primary text-sm">{{ terminal.code }}</span>
                  <span class="rounded-md bg-surface px-2 py-0.5 text-[10px] font-bold text-muted uppercase">{{ fiscalDriverKeyLabel(terminal.driver_key) }}</span>
                  <span v-if="terminal.is_default" class="rounded-md bg-success/10 px-2 py-0.5 text-[10px] font-black text-success uppercase">{{ $tv("Predeterminado") }}</span>
                  <span v-if="!terminal.enabled" class="rounded-md bg-warning/10 px-2 py-0.5 text-[10px] font-black text-warning uppercase">{{ $tv("Deshabilitado") }}</span>
                </div>
                <p class="mt-1 text-[11px] text-muted break-all">
                  {{ terminal.name || terminal.code }}
                  <span v-if="terminal.port"> · {{ terminal.port }}</span>
                  <span v-if="terminal.agent_url"> · {{ terminal.agent_url }}</span>
                  <span v-if="terminal.last_invoice_no"> · {{ $tv("Última factura") }} {{ terminal.last_invoice_no }}</span>
                </p>
              </div>
              <AppButton
                v-if="!terminal.is_default && terminal.enabled"
                variant="secondary"
                size="sm"
                :loading="isSettingFiscalDefault"
                @click="makeFiscalDefault(terminal)"
              >
                {{ $tv("Usar este") }}
              </AppButton>
            </div>
          </div>
          <p v-else class="text-xs text-muted">{{ $tv("Todavía no hay terminales registrados.") }}</p>
        </div>
        </div>

        <!-- 右栏：说明 -->
        <div class="space-y-6">
          <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
            <h3 class="font-bold text-primary text-base">{{ $tv("Guía rápida") }}</h3>
            <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
              <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Conecte la máquina fiscal por USB y enciéndala.") }}</span></li>
              <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Actualice los puertos y elija el que empieza por /dev/cu.") }}</span></li>
              <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Pruebe la conexión. Solo con la máquina lista puede guardar.") }}</span></li>
            </ol>
          </div>

          <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
            <h3 class="font-bold text-primary text-base">{{ $tv("Modo de operación") }}</h3>
            <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
              <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("Fiscal: cada factura es real y se declara al SENIAT.") }}</span></li>
              <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Entrenamiento: sale con marca NO FISCAL y NOVA POS la guarda como TEST.") }}</span></li>
              <li class="flex gap-2"><span class="text-muted">•</span><span>{{ $tv("Cambiar de modo es decisión del técnico, no del cajero.") }}</span></li>
            </ul>
          </div>

          <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
            <h3 class="font-bold text-primary text-base">{{ $tv("Si no detecta la máquina") }}</h3>
            <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
              <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Verifique que esté encendida y en modo facturación.") }}</span></li>
              <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Revise el cable USB y vuelva a pulsar Detectar puertos.") }}</span></li>
              <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Cierre el programa del fabricante que tenga el puerto abierto.") }}</span></li>
            </ul>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== IMPRESORA ==================== -->
    <!-- ==================== FORMATOS DE IMPRESIÓN ==================== -->
    <div v-if="activeTab === 'formatos' && canSettings">
      <PrintTemplatesPanel />
    </div>

    <div v-if="activeTab === 'impresora'" class="grid gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-success/10 text-success flex items-center justify-center font-bold text-lg shadow-sm">
            <Printer :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Diagnóstico de Impresora") }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Verifique el estado del agente de impresión") }}</p>
          </div>
          <span
            class="ml-auto rounded-lg px-3 py-1.5 text-[11px] font-black uppercase tracking-wider"
            :class="printerReady || pdfPrinterReady ? 'bg-success/10 text-success' : (printAgentConnected ? 'bg-warning/10 text-warning' : 'bg-surface border border-line text-muted')"
          >
            {{ printerBadge }}
          </span>
        </div>

        <div class="grid gap-4 md:grid-cols-2">
          <div class="rounded-xl border border-line bg-surface-raised p-5 flex flex-col gap-4">
            <div>
              <p class="font-bold text-primary text-sm">{{ $tv("Estado del Servicio") }}</p>
              <p class="text-xs text-muted mt-1">{{ $tv("Prueba de conexión con el servicio de impresión") }}</p>
            </div>
            <AppButton variant="secondary" size="md" block :loading="isCheckingPrinter" @click="checkPrinterStatus">
              {{ isCheckingPrinter ? $tv('Verificando...') : $tv('Verificar Estado') }}
            </AppButton>
          </div>

          <div class="rounded-xl border border-line bg-surface-raised p-5 flex flex-col gap-4">
            <div>
              <p class="font-bold text-primary text-sm">{{ $tv("Prueba de Impresión") }}</p>
              <p class="text-xs text-muted mt-1">{{ $tv("Envía un ticket de prueba a la impresora") }}</p>
            </div>
            <AppButton variant="primary" size="md" block :loading="isTestingPrint" @click="testPrint">
              {{ isTestingPrint ? $tv('Imprimiendo...') : $tv('Test de Impresión (80mm)') }}
            </AppButton>
            <AppButton variant="secondary" size="md" block :loading="isTestingA4" @click="testPrintA4">
              {{ isTestingA4 ? $tv('Imprimiendo...') : $tv('Test de Impresión A4') }}
            </AppButton>
            <p class="text-[11px] leading-relaxed text-muted">
              {{ $tv("El test A4 usa la misma plantilla que las facturas: revise que el pie y los totales salgan completos.") }}
            </p>
          </div>
        </div>

        <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div class="rounded-lg border border-line bg-surface px-4 py-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Servicio de impresión") }}</p>
            <p class="mt-1 font-mono text-sm font-black" :class="printerReady || pdfPrinterReady ? 'text-success' : (printAgentConnected ? 'text-warning' : 'text-danger')">{{ printerBadge }}</p>
          </div>
          <div class="rounded-lg border border-line bg-surface px-4 py-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">80 mm</p>
            <p class="mt-1 text-sm font-black" :class="printerReady ? 'text-success' : 'text-warning'">{{ printerName || "—" }}</p>
          </div>
          <div class="rounded-lg border border-line bg-surface px-4 py-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">A4 PDF</p>
            <p class="mt-1 text-sm font-black" :class="pdfPrinterReady ? 'text-success' : 'text-warning'">{{ pdfPrinterName || "—" }}</p>
          </div>
          <div class="rounded-lg border border-line bg-surface px-4 py-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Puerto local") }}</p>
            <p class="mt-1 font-mono text-sm font-black text-primary">127.0.0.1:8899</p>
          </div>
        </div>

        <div class="bg-warning/10 p-4 rounded-xl border border-warning/20">
          <p class="text-xs text-warning leading-relaxed font-medium flex items-start gap-2">
            <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ $tv('Si la impresora no funciona, asegúrese de que NOVA POS Print Agent esté ejecutándose en esta computadora.') }}
          </p>
        </div>
      </div>

      <div class="space-y-6">
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
          <h3 class="font-bold text-primary text-base">{{ $tv("Guía rápida") }}</h3>
          <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Compruebe que el servicio de impresión esté iniciado.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Verifique la conexión y el estado de la cola.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Envíe una prueba antes de cobrar.") }}</span></li>
          </ol>
        </div>
        <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
          <h3 class="font-bold text-primary text-base">{{ $tv("Si no imprime") }}</h3>
          <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
            <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Confirme que la impresora esté encendida y con papel.") }}</span></li>
            <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Revise el cable USB y la cola predeterminada.") }}</span></li>
            <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Reinicie el servicio de impresión si el estado sigue sin conexión.") }}</span></li>
          </ul>
        </div>
      </div>
    </div>

    <!-- ==================== SEGURIDAD (修改密码) ==================== -->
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
                v-model="pwdForm.old_password"
                :type="showPwd.old ? 'text' : 'password'"
                autocomplete="current-password"
                class="w-full bg-surface-raised border border-line rounded-xl px-4 pr-11 py-3 text-sm outline-none focus:border-accent font-semibold transition-colors"
              />
              <button
                type="button"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
                :aria-label="showPwd.old ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
                @click="showPwd.old = !showPwd.old"
              >
                <EyeOff v-if="showPwd.old" :size="16" />
                <Eye v-else :size="16" />
              </button>
            </div>
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Nueva Contraseña") }}</label>
            <div class="relative">
              <input
                v-model="pwdForm.new_password"
                :type="showPwd.new ? 'text' : 'password'"
                autocomplete="new-password"
                :placeholder="$tv('Mínimo 8 caracteres')"
                class="w-full bg-surface-raised border border-line rounded-xl px-4 pr-11 py-3 text-sm outline-none focus:border-accent font-semibold transition-colors"
              />
              <button
                type="button"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
                :aria-label="showPwd.new ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
                @click="showPwd.new = !showPwd.new"
              >
                <EyeOff v-if="showPwd.new" :size="16" />
                <Eye v-else :size="16" />
              </button>
            </div>
            <p class="mt-1.5 text-[11px] text-muted">{{ $tv("Mínimo 8 caracteres. Debe coincidir con la confirmación.") }}</p>
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Confirmar nueva contraseña") }}</label>
            <div class="relative">
              <input
                v-model="pwdForm.confirm_password"
                :type="showPwd.confirm ? 'text' : 'password'"
                autocomplete="new-password"
                :placeholder="$tv('Repite la nueva contraseña')"
                class="w-full bg-surface-raised border rounded-xl px-4 pr-11 py-3 text-sm outline-none font-semibold transition-colors"
                :class="pwdConfirmError ? 'border-danger focus:border-danger' : 'border-line focus:border-accent'"
                @blur="pwdConfirmTouched = true"
              />
              <button
                type="button"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-muted hover:text-primary"
                :aria-label="showPwd.confirm ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
                @click="showPwd.confirm = !showPwd.confirm"
              >
                <EyeOff v-if="showPwd.confirm" :size="16" />
                <Eye v-else :size="16" />
              </button>
            </div>
            <p class="mt-1.5 min-h-[16px] text-[11px] font-semibold" :class="pwdConfirmError ? 'text-danger' : 'text-muted'">
              {{ pwdConfirmError || $tv('Debe coincidir con la nueva contraseña.') }}
            </p>
          </div>
        </div>

        <div class="flex justify-end pt-4 border-t border-line">
          <AppButton variant="primary" size="md" :loading="isChangingPwd" :disabled="!canChangePassword" :icon="Save" @click="changePassword">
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

    <!-- ==================== SISTEMA (版本信息) ==================== -->
    <div v-if="activeTab === 'sistema'" class="space-y-6">
    <div class="grid gap-6 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
            <Laptop :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Información del Sistema") }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Versión instalada y actualización disponible") }}</p>
          </div>
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div class="bg-surface-raised p-5 rounded-xl border border-line">
            <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Versión Actual") }}</p>
            <p data-testid="system-version" class="font-mono text-2xl font-black text-primary">v{{ sysVersion.version || $tv('Desconocida') }}</p>
          </div>
          <div class="bg-surface-raised p-5 rounded-xl border border-line">
            <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Fecha de Compilación") }}</p>
            <p data-testid="system-build-date" class="font-mono text-base font-bold text-primary">{{ sysVersion.build_date || 'N/A' }}</p>
          </div>
        </div>

        <p class="text-[11px] text-muted">
          {{ $tv("Desarrollado por") }} Elias Liang ·
          <a class="text-accent hover:underline" href="mailto:l19928921314@gmail.com">l19928921314@gmail.com</a>
        </p>

      </div>

      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm flex flex-col gap-4">
        <h3 class="font-bold text-primary text-base">{{ $tv("Actualizaciones") }}</h3>
        <AppButton variant="secondary" size="md" block :loading="isCheckingUpdates" :disabled="isCheckingUpdates" :icon="RefreshCw" data-testid="system-check-updates" @click="checkUpdates">
          {{ isCheckingUpdates ? $tv('Buscando actualizaciones...') : $tv('Buscar Actualizaciones') }}
        </AppButton>
        <div
          v-if="updateResult && !isCheckingUpdates"
          data-testid="system-update-result"
          class="rounded-lg border px-3 py-2 text-xs leading-relaxed"
          :class="updateResult.has_update
            ? 'border-accent/30 bg-accent/10 text-accent'
            : ((updateResult.error || updateResult.enabled === false) ? 'border-warning/30 bg-warning/10 text-warning' : 'border-success/30 bg-success/10 text-success')"
        >
          <p class="font-bold">{{ updateResultLabel }}</p>
          <a
            v-if="updateResult.has_update && updateResult.release_url"
            :href="updateResult.release_url"
            target="_blank"
            rel="noopener"
            class="mt-1 inline-flex items-center gap-1 font-bold underline underline-offset-2"
          >{{ $tv("Ir a la descarga") }}</a>
        </div>
        <div v-if="showAutoUpdate" class="space-y-2" data-testid="system-auto-update">
          <template v-if="autoUpdatePhase === 'downloading' || autoUpdatePhase === 'verifying'">
            <p class="text-xs font-bold text-primary" data-testid="system-update-progress-label">
              {{ autoUpdatePhase === 'verifying'
                ? $tv("Verificando archivo...")
                : localizeTemplate("Descargando actualización... {percent}%", { percent: autoUpdatePercent }) }}
            </p>
            <div class="h-2 rounded-full bg-surface-raised border border-line overflow-hidden">
              <div class="h-full bg-accent transition-all duration-300" :style="{ width: autoUpdatePercent + '%' }"></div>
            </div>
          </template>
          <p v-else-if="autoUpdatePhase === 'ready'" class="text-[11px] text-muted leading-relaxed">
            {{ $tv("La actualización está lista. Al instalar se reiniciará el servicio y la ventana se cerrará unos minutos; los datos no se pierden.") }}
          </p>
          <input
            v-if="autoUpdatePhase === 'ready' && !autoUpdatePgSaved"
            v-model="updatePgPassword"
            type="password"
            autocomplete="off"
            data-testid="system-update-pg-password"
            :placeholder="$tv('Contraseña de PostgreSQL (superusuario)')"
            class="w-full rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs text-primary"
          />
          <AppButton
            v-if="autoUpdatePhase === 'idle' || autoUpdatePhase === 'error'"
            variant="primary"
            size="md"
            block
            :loading="autoUpdateLoading"
            :disabled="autoUpdateLoading"
            :icon="Download"
            data-testid="system-update-download"
            @click="downloadUpdate"
          >{{ $tv("Descargar actualización") }}</AppButton>
          <AppButton
            v-else-if="autoUpdatePhase === 'ready'"
            variant="primary"
            size="md"
            block
            :loading="autoUpdateLoading"
            :disabled="autoUpdateLoading || (!autoUpdatePgSaved && !updatePgPassword.trim())"
            :icon="Rocket"
            data-testid="system-update-install"
            @click="askInstallUpdate"
          >{{ $tv("Instalar actualización") }}</AppButton>
          <p v-else-if="autoUpdatePhase === 'installing'" class="text-xs font-bold text-accent" data-testid="system-update-installing">
            {{ $tv("Instalando actualización... no apague esta computadora") }}
          </p>
          <p v-if="autoUpdateErrorLabel" class="text-[11px] text-danger font-bold" data-testid="system-update-error">{{ autoUpdateErrorLabel }}</p>
        </div>
        <p class="mt-auto text-[11px] text-muted">{{ $tv("Las actualizaciones se instalan desde el paquete del sistema.") }}</p>
      </div>
    </div>

    <!-- Paquete de diagnóstico -->
    <div v-if="canDb" class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4" data-testid="system-diagnostics-card">
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div class="w-10 h-10 rounded-xl bg-info/10 text-info flex items-center justify-center shadow-sm">
          <Stethoscope :size="20" />
        </div>
        <div>
          <h3 class="font-bold text-primary text-base">{{ $tv("Paquete de diagnóstico") }}</h3>
          <p class="text-xs text-muted mt-0.5">{{ $tv("Reúna registros y configuración para soporte remoto") }}</p>
        </div>
      </div>
      <p class="text-xs text-muted leading-relaxed">{{ $tv("Genera un archivo ZIP con los registros recientes, la configuración enmascarada (sin contraseñas) y la lista de impresoras. No incluye la base de datos ni archivos de ventas.") }}</p>
      <AppButton variant="secondary" size="md" :loading="isDownloadingDiagnostics" :disabled="isDownloadingDiagnostics" :icon="Download" data-testid="system-download-diagnostics" @click="downloadDiagnostics">
        {{ $tv("Descargar paquete de diagnóstico") }}
      </AppButton>
    </div>

    <!-- 账实核对（只读体检） -->
    <div v-if="canIntegrityCheck" class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4" data-testid="system-integrity-card">
      <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-warning/10 text-warning flex items-center justify-center font-bold text-lg shadow-sm">
            <ClipboardCheck :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Verificación de integridad") }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Solo lectura: cuentas por cobrar, cuentas por pagar, inventario, totales y pagos de órdenes") }}</p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <AppButton variant="secondary" size="sm" data-testid="system-integrity-run" :loading="isCheckingIntegrity" :icon="RefreshCw" @click="runIntegrityCheck">
            {{ isCheckingIntegrity ? $tv("Verificando...") : $tv("Ejecutar verificación") }}
          </AppButton>
          <AppButton
            v-if="integrityResult && !integrityResult.healthy"
            variant="secondary"
            size="sm"
            :icon="Download"
            :loading="integrityExporting === 'all'"
            :disabled="Boolean(integrityExporting)"
            data-testid="system-integrity-export-all"
            @click="exportIntegrityCheck('all')"
          >
            {{ $tv("Exportar todo (CSV)") }}
          </AppButton>
          <AppButton
            v-if="integrityResult"
            variant="ghost"
            size="sm"
            data-testid="system-integrity-toggle"
            @click="integrityExpanded = !integrityExpanded"
          >
            <ChevronDown :size="14" class="mr-1 transition-transform" :class="integrityExpanded ? 'rotate-180' : ''" />
            {{ integrityExpanded ? $tv("Contraer") : $tv("Expandir") }}
          </AppButton>
        </div>
      </div>

      <div v-if="!integrityResult" class="rounded-xl border border-line bg-surface-raised p-4 text-xs leading-relaxed text-muted">
        {{ $tv("Pulse una vez para revisar todos los libros. Es solo lectura y no modifica datos.") }}
      </div>

      <template v-else>
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-bold"
            :class="integrityResult.healthy ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'"
            data-testid="system-integrity-status"
          >
            <CheckCircle2 v-if="integrityResult.healthy" :size="14" />
            <AlertTriangle v-else :size="14" />
            {{ integrityResult.healthy ? $tv("Libros cuadrados") : $tv("Se encontraron diferencias") }}
          </span>
          <span class="text-muted">{{ formatDateTime(integrityResult.checked_at) }}</span>
        </div>

        <template v-if="integrityExpanded">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <div
            v-for="card in integrityCards"
            :key="card.key"
            class="rounded-xl border p-3"
            :class="card.anomaly_count > 0 ? 'border-danger/30 bg-danger/5' : 'border-line bg-surface-raised'"
          >
            <div class="flex items-center justify-between gap-2">
              <p class="text-[11px] font-bold text-muted">{{ card.label }}</p>
              <CheckCircle2 v-if="card.anomaly_count === 0" :size="14" class="text-success shrink-0" />
              <AlertTriangle v-else :size="14" class="text-danger shrink-0" />
            </div>
            <p class="mt-1 text-sm font-black" :class="card.anomaly_count > 0 ? 'text-danger' : 'text-success'">
              {{ card.anomaly_count > 0 ? integrityAnomalyLabel(card.anomaly_count) : $tv("Sin diferencias") }}
            </p>
            <p class="mt-0.5 text-[10px] text-muted">{{ card.checkedLabel }}</p>
            <p v-if="card.extraLabel" class="mt-0.5 text-[10px] text-danger">{{ card.extraLabel }}</p>
          </div>
        </div>

        <p v-if="integrityInventoryUnlinked > 0" class="rounded-lg border border-warning/20 bg-warning/5 px-3 py-2 text-[11px] text-warning">
          {{ integrityUnlinkedLabel }}
        </p>

        <div v-if="integrityDetailGroups.length" class="space-y-3">
          <p class="text-xs font-bold text-primary">{{ $tv("Detalles de diferencias") }}</p>
          <div v-for="group in integrityDetailGroups" :key="group.key" class="rounded-xl border border-line bg-surface-raised">
            <div class="flex items-center justify-between border-b border-line px-3 py-2">
              <p class="text-xs font-bold text-primary">{{ group.title }}</p>
              <span class="rounded-full bg-danger/10 px-2 py-0.5 text-[10px] font-bold text-danger">{{ group.count }}</span>
            </div>
            <div class="max-h-56 divide-y divide-line overflow-y-auto custom-scrollbar">
              <div v-for="row in group.rows" :key="row.key" class="flex items-center justify-between gap-3 px-3 py-2 text-xs">
                <div class="min-w-0">
                  <p class="truncate font-semibold text-primary">{{ row.primary }}</p>
                  <p class="mt-0.5 truncate text-[10px] text-muted">{{ row.meta }}</p>
                </div>
                <span class="shrink-0 font-mono font-bold" :class="group.tone === 'danger' ? 'text-danger' : 'text-warning'">{{ row.value }}</span>
              </div>
            </div>
            <div class="flex flex-wrap items-center justify-between gap-2 border-t border-line px-3 py-2 text-[11px]">
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-muted">{{ $tv("Mostrando") }} {{ group.displayed }} / {{ group.total }}</span>
                <AppButton
                  variant="link"
                  size="xs"
                  :loading="integrityExporting === group.category"
                  :disabled="Boolean(integrityExporting)"
                  data-testid="system-integrity-export-group"
                  @click="exportIntegrityCheck(group.category)"
                >
                  {{ $tv("Exportar CSV") }}
                </AppButton>
              </div>
              <div v-if="group.hasMore" class="flex flex-wrap items-center gap-2">
                <AppButton
                  variant="link"
                  size="xs"
                  :loading="group.loading"
                  :disabled="group.loading"
                  data-testid="system-integrity-load-more"
                  @click="loadIntegrityMore(group, group.total - group.displayed <= 200)"
                >
                  {{ group.total - group.displayed <= 200
                    ? `${$tv("Cargar todo")} (${group.total - group.displayed})`
                    : `${$tv("Cargar más")} (200)` }}
                </AppButton>
                <AppButton
                  v-if="group.total - group.displayed > 200"
                  variant="link"
                  size="xs"
                  :disabled="group.loading"
                  data-testid="system-integrity-load-all"
                  @click="loadIntegrityMore(group, true)"
                >
                  {{ $tv("Cargar todo") }} ({{ group.total - group.displayed }})
                </AppButton>
              </div>
              <span v-else class="font-bold text-success">{{ $tv("Todo mostrado") }}</span>
            </div>
          </div>
          <p class="text-[10px] text-muted">{{ $tv("Las diferencias se cargan por páginas de 200; use Cargar más o Cargar todo.") }}</p>
        </div>
        </template>
      </template>
    </div>

    <!-- 多电脑接入：主机地址 + 生成客户端桌面图标 -->
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
          <Network :size="20" />
        </div>
        <div>
          <h3 class="font-bold text-primary text-base">{{ $tv("Acceso desde otras computadoras") }}</h3>
          <p class="text-xs text-muted mt-0.5">{{ $tv("Varias cajas, una misma tienda: cada equipo entra por la red local") }}</p>
        </div>
      </div>

      <div class="grid gap-4 sm:grid-cols-2">
        <div class="bg-surface-raised p-5 rounded-xl border border-line">
          <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Dirección de esta computadora (servidor)") }}</p>
          <p class="font-mono text-xl font-black text-primary">{{ lanInfo.ip || '—' }}</p>
          <p data-testid="system-lan-url" class="text-[11px] text-muted mt-2 break-all">{{ lanInfo.url }}</p>
        </div>
        <div class="bg-surface-raised p-5 rounded-xl border border-line flex flex-col gap-3">
          <p class="text-xs text-muted font-bold uppercase">{{ $tv("Icono para las demás cajas") }}</p>
          <AppButton variant="secondary" size="md" data-testid="system-download-shortcut" block :icon="Download" @click="downloadClientShortcut">
            {{ $tv("Descargar icono NOVA POS") }}
          </AppButton>
          <p class="text-[11px] text-muted leading-relaxed">{{ $tv("Archivo .bat: en la otra computadora se ejecuta con doble clic y crea el icono en el escritorio.") }}</p>
        </div>
      </div>

      <ol class="text-xs text-muted leading-relaxed list-decimal pl-5 space-y-1">
        <li>{{ $tv("En el router de la tienda, reserve una IP fija por MAC para esta computadora (se hace una sola vez).") }}</li>
        <li>{{ $tv("En cada caja, abra esta misma página y descargue el icono, o copie el archivo que viene en la carpeta client-setup de la instalación.") }}</li>
        <li>{{ $tv("Doble clic en el archivo: se crea NOVA POS en el escritorio y se abre en modo aplicación, sin barra de direcciones.") }}</li>
      </ol>
    </div>
  </div>

    <!-- ==================== 通用弹窗与提示 ==================== -->
    <ConfirmDialog
      write-action
      :visible="showLogoRemoveModal"
      :title="$tv('Eliminar logo')"
      :message="$tv('El archivo del logo se borrará del servidor y la pantalla de venta volverá a mostrar el nombre de la tienda. Esta acción no se puede deshacer.')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Eliminar')"
      @cancel="showLogoRemoveModal = false"
      @confirm="executeRemoveLogo"
    />

    <ConfirmDialog
      write-action
      :visible="showCleanupModal"
      :title="tExt.confirmCleanupTitle"
      :message="tExt.confirmCleanupMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="tExt.btnCleanup"
      @cancel="showCleanupModal = false"
      @confirm="runCleanup"
    />

    <ConfirmDialog
      write-action
      :visible="showUploadModal"
      :title="$tv('ADVERTENCIA CRÍTICA')"
      :message="$tv('¿Estás seguro de que deseas reemplazar TODA la base de datos actual con el archivo que estás subiendo? Esta acción es irreversible y desconectará a todos los usuarios.')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Sí, reemplazar')"
      @cancel="showUploadModal = false; uploadFile = null"
      @confirm="executeUploadRestore"
    />

    <ConfirmDialog
      write-action
      :visible="showRestoreModal"
      :title="$tv('Confirmar Restauración')"
      :message="$tv('ADVERTENCIA: Esto reemplazará TODOS los datos actuales. Esta acción no se puede deshacer. ¿Está seguro?')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Restaurar')"
      @cancel="showRestoreModal = false"
      @confirm="executeRestore"
    />

    <ConfirmDialog
      write-action
      :visible="showUpdateInstallModal"
      :title="$tv('Instalar actualización ahora')"
      :message="$tv('El servicio se detendrá y la aplicación se cerrará unos minutos. El instalador crea una copia de seguridad automática antes de actualizar. ¿Continuar?')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Instalar ahora')"
      @cancel="showUpdateInstallModal = false"
      @confirm="executeInstallUpdate"
    />

    <!-- 上传恢复全屏遮罩（阻断一切操作，防止 AdminShutdown） -->
    <div v-if="isUploading || isRestoring" class="fixed inset-0 z-[99999] erp-modal-overlay flex flex-col items-center justify-center text-white">
      <Loader2 class="w-12 h-12 animate-spin text-accent mb-4" />
      <h2 class="text-xl font-bold">{{ $tv('Restaurando base de datos...') }}</h2>
      <p class="text-sm text-white/75 mt-2">{{ $tv("Por favor, no cierre ni actualice la página.") }}</p>
      <p v-if="restoreStage" class="text-xs text-white/60 mt-3">{{ restoreStage }}</p>
    </div>

    <!-- 导入进度遮罩 -->
    <div v-if="isImporting" class="fixed inset-0 erp-modal-overlay z-50 flex flex-col items-center justify-center">
      <div class="bg-surface p-8 rounded-xl shadow-2xl w-96 text-center space-y-4">
        <Rocket class="w-12 h-12 text-accent animate-bounce mx-auto" />
        <h3 class="font-bold text-lg text-primary">{{ $tv('Subiendo y analizando datos') }}</h3>
        <div class="w-full bg-surface-muted rounded-full h-4 overflow-hidden">
          <div class="bg-accent h-4 rounded-full transition-all duration-300" :style="{ width: importProgress + '%' }"></div>
        </div>
        <p class="text-sm text-muted">{{ importProgress }}% {{ tExt.uploadProgressSuffix }}</p>
      </div>
    </div>

    <!-- 导入结果报告弹窗 -->
    <BaseModal
      :visible="showImportReport"
      :title="$tv('Reporte de importación')"
      size="md"
      body-class="p-6 space-y-4"
      @update:visible="(v) => { if (!v) closeImportReport() }"
    >
        <div class="grid grid-cols-2 gap-4">
          <div class="bg-success/10 p-4 rounded-xl text-center">
            <p class="text-xs text-success font-bold">{{ $tv("Importado con éxito") }}</p>
            <p class="text-2xl font-black text-success mt-1">{{ importStats.imported }}</p>
          </div>
          <div class="bg-danger/10 p-4 rounded-xl text-center">
            <p class="text-xs text-danger font-bold">{{ $tv("Omitidos / Fallidos") }}</p>
            <p class="text-2xl font-black text-danger mt-1">{{ importStats.skipped }}</p>
          </div>
        </div>
        <div v-if="importErrorDetails.length > 0" class="space-y-2">
          <p class="text-xs font-bold text-muted">{{ $tv("Detalles del error (máx. 5):") }}</p>
          <ul class="text-xs text-danger bg-danger/5 p-3 rounded-xl max-h-32 overflow-y-auto custom-scrollbar">
            <li v-for="(err, i) in importErrorDetails" :key="i" class="mb-1">{{ err }}</li>
          </ul>
        </div>
      <template #footer>
        <div class="flex justify-end">
          <AppButton variant="primary" size="md" @click="closeImportReport">{{ $tv('Entendido') }}</AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 应用内更新安装遮罩 -->
    <div v-if="isInstallingUpdate" class="fixed inset-0 z-[99999] erp-modal-overlay flex flex-col items-center justify-center text-white" data-testid="system-update-overlay">
      <Loader2 class="w-12 h-12 animate-spin text-accent mb-4" />
      <h2 class="text-xl font-bold">{{ $tv("Instalando actualización...") }}</h2>
      <p class="text-sm text-white/75 mt-2">{{ $tv("No apague ni reinicie esta computadora. La ventana se recargará automáticamente al terminar.") }}</p>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, watch, defineAsyncComponent } from "vue";
import {
  Database, Building2, TrendingUp, ShieldCheck, Eraser, FileSpreadsheet,
  UploadCloud,
  Eye, EyeOff, Save, Loader2, KeyRound, Rocket, AlertTriangle, Download,
  Printer, Laptop, RefreshCw, RotateCcw, Usb, CheckCircle2, XCircle, ChevronDown,
  FileText, Network, Copy, ClipboardCheck, Stethoscope
} from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import PageHeader from "./ui/PageHeader.vue";
import BaseModal from "./ui/BaseModal.vue";
import BaseTable from "./ui/BaseTable.vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { backupApi } from "../api/backup";
import { fiscalTerminalsApi } from "../api/fiscalTerminals";
import { settingsApi, systemApi } from "../api/system";
import { apiUrl, apiFetch, readApiError, formatApiError, clearAuthStorage, getToken, getTerminalId } from "../utils/api";
import { presentPdf } from "../utils/print/pdf";
import { apiDownload } from "../utils/download";
import { formatNumber } from "../utils/money";
import { veDateKey } from "../utils/veDate";
import { useInventory } from "../composables/useInventory";
import { usePermissions } from "../composables/usePermissions";
import { useFiscalMode } from "../composables/useFiscalMode";
import { useCashControlMode } from "../composables/useCashControlMode";
import { useClientCreditControl } from "../composables/useClientCreditControl";
import { usePrintAgent } from "../composables/usePrintAgent";
import { useUpdateCheck } from "../composables/useUpdateCheck";
import { useAutoUpdate } from "../composables/useAutoUpdate";
import ConfirmDialog from "./ConfirmDialog.vue";
const PrintTemplatesPanel = defineAsyncComponent(() => import("./PrintTemplatesPanel.vue"));
const UsersView = defineAsyncComponent(() => import("./UsersView.vue"));
const DeviceManagerView = defineAsyncComponent(() => import("./DeviceManagerView.vue"));
const FiscalBindingsCard = defineAsyncComponent(() => import("./FiscalBindingsCard.vue"));
const FiscalReportHistory = defineAsyncComponent(() => import("./FiscalReportHistory.vue"));

const props = defineProps({
  initialTab: { type: String, default: "" },
});
const emit = defineEmits([
  "export-parts",
  "export-clients",
  "download-db",
  "initial-tab-consumed",
  "navigate",
]);

const { t, currentLang } = useI18n();
const { showToast } = useNotifications();
const { bcvRate, bcvRateMeta, updateBcvRate, fetchBcvRate } = useInventory();
const { hasPermission } = usePermissions();
const { checking: isCheckingUpdates, result: updateResult, check: runUpdateCheck } = useUpdateCheck();
const {
  status: autoUpdateStatus,
  loading: autoUpdateLoading,
  errorCode: autoUpdateErrorCode,
  phase: autoUpdatePhase,
  percent: autoUpdatePercent,
  supported: autoUpdateSupported,
  pgPasswordSaved: autoUpdatePgSaved,
  fetchStatus: fetchAutoUpdateStatus,
  startDownload: startAutoUpdateDownload,
  startInstall: startAutoUpdateInstall,
} = useAutoUpdate();
const updatePgPassword = ref("");
const showUpdateInstallModal = ref(false);
const isInstallingUpdate = ref(false);
const isDownloadingDiagnostics = ref(false);
const { setFiscalMode } = useFiscalMode();
const { isSimpleMode, loadCashControlMode, setCashControlMode } = useCashControlMode();
const { loadClientCreditControl, setClientCreditControl } = useClientCreditControl();
const {
  isConnected: printAgentConnected,
  printerReady,
  printerName,
  pdfPrinterReady,
  pdfPrinterName,
  pdfPrinterState,
  refreshStatus,
  printReceipt,
  printPdfBlob,
} = usePrintAgent();
const printerBadge = computed(() => {
  if (!printAgentConnected.value) return localize("OFFLINE");
  return printerReady.value || pdfPrinterReady.value
    ? localize("ONLINE")
    : localize("SIN IMPRESORA");
});
const canManageRate = hasPermission("settings:rate_manage");

const activeTab = ref("");

// 页签按权限过滤：没权限的页签不显示，避免点进去全是 403。
const canSettings = hasPermission("settings:manage");
const canRate = hasPermission("settings:rate_manage") || canSettings;
const canDb = hasPermission("db:maintenance");
const canIntegrityCheck = hasPermission("financial:view");
const canUsers = hasPermission("users:manage");

const tabs = computed(() =>
  [
    { key: "empresa", label: localize("Empresa"), visible: canSettings },
    { key: "tasas", label: localize("Tasas BCV"), visible: canRate },
    { key: "usuarios", label: localize("Usuarios"), visible: canUsers },
    { key: "respaldos", label: localize("Respaldos"), visible: canDb },
    {
      key: "exportar",
      label: localize("Exportación"),
      visible: canSettings || canDb,
    },
    {
      key: "dispositivos",
      label: localize("Dispositivos"),
      // 极简模式不强制设备绑定：隐藏设备管理页签。
      visible: canSettings && !isSimpleMode.value,
    },
    {
      key: "fiscal_terminal",
      label: localize("Terminal Fiscal"),
      visible: canSettings,
    },
    {
      key: "formatos",
      label: localize("Formatos de impresión"),
      visible: canSettings,
    },
    {
      key: "impresora",
      label: localize("Impresora"),
      visible: canSettings || canDb,
    },
    { key: "seguridad", label: localize("Seguridad"), visible: true },
    { key: "sistema", label: localize("Versión"), visible: true },
  ].filter((tab) => tab.visible),
);
const backupTabItems = computed(() =>
  tabs.value.map((tab) => ({ value: tab.key, label: tab.label })),
);

const rateInput = ref(0);
const isFetchingRate = ref(false);
const rateColumns = computed(() => [
  { key: "date", label: localize("Fecha"), headerClass: "px-2", cellClass: "px-2" },
  { key: "rate", label: localize("Tasa"), align: "right", headerClass: "px-2", cellClass: "px-2" },
  { key: "source", label: localize("Origen"), headerClass: "px-2", cellClass: "px-2" },
  { key: "operator", label: localize("Registrado por"), headerClass: "px-2", cellClass: "px-2" },
]);
const rateHistory = ref([]);
const isLoadingRateHistory = ref(false);
const formattedRate = computed(() => formatNumber(Number(bcvRate.value) || 0, 4));
const rateMeta = computed(() => bcvRateMeta.value || {
  source: "",
  stale: true,
  locked: false,
  lock_date: null,
  reference_rate: null,
  reference_at: null,
});
const showBillingRate = computed(
  () =>
    Number(bcvRate.value) > 0 &&
    !rateMeta.value.stale &&
    rateMeta.value.locked &&
    (rateMeta.value.lock_date
      ? rateMeta.value.lock_date === veDateKey()
      : rateMeta.value.source === "manual_override"),
);
const referenceRateLabel = computed(() => {
  const rate = Number(rateMeta.value.reference_rate) || 0;
  if (rate <= 0 || !rateMeta.value.reference_at) return "";
  if (showBillingRate.value && Math.abs(rate - (Number(bcvRate.value) || 0)) <= 1e-9) return "";
  const at = rateMeta.value.reference_at;
  const when = at ? new Date(at).toLocaleString("es-VE", { dateStyle: "short", timeStyle: "short" }) : "";
  return `${localize("Última consulta BCV")}: ${formatNumber(rate, 4)}${when ? " · " + when : ""}`;
});
const rateUpdatedLabel = computed(() => {
  const raw = rateMeta.value.updated_at;
  if (!raw) return localize("Sin datos");
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) return localize("Sin datos");
  return d.toLocaleString("es-VE", { dateStyle: "short", timeStyle: "short" });
});
const rateSourceLabel = computed(() => {
  const source = String(rateMeta.value.source || "");
  if (source === "manual_override" || source === "manual") return localize("Manual");
  if (source === "official" || source === "auto" || source.startsWith("cache:official")) {
    return localize("Oficial (BCV)");
  }
  if (source === "fallback" || source.startsWith("cache:")) return localize("Respaldo");
  return localize("Sin datos");
});
const settings = ref({
  company_name: "",
  rif: "",
  address: "",
  phone: "",
  issuer_phone: "",
  email: "",
  logo_url: "",
  purchase_price_alert_pct: 30,
  purchase_price_admin_pct: 50,
  fiscal_mode_enabled: true,
  cash_control_mode: "strict",
  client_credit_control_enabled: true,
});
const logoInput = ref(null);
const isUploadingLogo = ref(false);
const showLogoRemoveModal = ref(false);
const backupList = ref([]);
const isBackingUp = ref(false);
const showCleanupModal = ref(false);
const showRestoreModal = ref(false);
const targetRestoreFile = ref("");
const uploadFile = ref(null);
const isUploading = ref(false);
const isRestoring = ref(false);
const restoreStage = ref("");
const autoStatus = ref(null);
const showUploadModal = ref(false);
const pwdForm = ref({ old_password: "", new_password: "", confirm_password: "" });
const isChangingPwd = ref(false);
const showPwd = ref({ old: false, new: false, confirm: false });
const pwdConfirmTouched = ref(false);
const pwdConfirmError = computed(() => {
  if (!pwdConfirmTouched.value || !pwdForm.value.confirm_password) return "";
  return pwdForm.value.new_password === pwdForm.value.confirm_password
    ? ""
    : localize("Las contraseñas no coinciden");
});
const canChangePassword = computed(
  () =>
    Boolean(pwdForm.value.old_password) &&
    pwdForm.value.new_password.length >= 8 &&
    pwdForm.value.new_password === pwdForm.value.confirm_password,
);
const sysVersion = ref({ version: "", build_date: "" });
const lanInfo = ref({ ip: "", port: 8000, url: "" });
const integrityResult = ref(null);
const integrityExpanded = ref(true);
const isCheckingIntegrity = ref(false);
const integrityExtraData = ref({});
const integrityLoadingMore = ref({});
const integrityExporting = ref("");

const exportIntegrityCheck = async (category = "all") => {
  if (!canIntegrityCheck || integrityExporting.value) return;
  integrityExporting.value = category;
  try {
    const lang = String(currentLang.value || "es").toLowerCase().slice(0, 2);
    const query = new URLSearchParams({ category, lang });
    const fallback = `TOS_IntegrityCheck_${category === "all" ? "ALL" : category}_${lang.toUpperCase()}.csv`;
    const ok = await apiDownload(`/api/export/integrity-check?${query.toString()}`, fallback);
    if (!ok) showToast(localize("No se pudo exportar"), "error");
  } finally {
    integrityExporting.value = "";
  }
};

const runIntegrityCheck = async () => {
  if (!canIntegrityCheck || isCheckingIntegrity.value) return;
  isCheckingIntegrity.value = true;
  try {
    const res = await systemApi.integrityCheck(20);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    integrityExtraData.value = {};
    integrityLoadingMore.value = {};
    integrityResult.value = await res.json();
    integrityExpanded.value = true;
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isCheckingIntegrity.value = false;
  }
};

const integrityCards = computed(() => {
  const checks = integrityResult.value?.checks || {};
  const defs = [
    { key: "client_debt", label: "Cuentas por cobrar" },
    { key: "supplier_debt", label: "Cuentas por pagar" },
    { key: "inventory", label: "Inventario" },
    { key: "order_total", label: "Total de órdenes" },
    { key: "order_paid", label: "Pagado en órdenes" },
  ];
  return defs.map(({ key, label }) => {
    const check = checks[key] || {};
    const drift = Number(check.ledger_drift_count || 0);
    const negative = Number(check.negative_stock_count || 0);
    const extra = key === "inventory" && (drift > 0 || negative > 0)
      ? localizeTemplate("{d} de flujo · {n} en negativo", { d: drift, n: negative })
      : "";
    return {
      key,
      label: localize(label),
      anomaly_count: Number(check.anomaly_count || 0),
      checkedLabel: localizeTemplate("Revisados: {n}", { n: Number(check.checked_count || 0) }),
      extraLabel: extra,
    };
  });
});

const integrityAnomalyLabel = (count) =>
  localizeTemplate("{n} anomalía(s)", { n: count });

const integrityDetailGroups = computed(() => {
  const checks = integrityResult.value?.checks;
  if (!checks) return [];
  const money = (value) => `$${formatNumber(Number(value) || 0, 2)}`;
  const qtyText = (value) => formatNumber(Number(value) || 0, 4);
  const groups = [];
  const addGroup = (key, category, title, items, total, mapRow, tone = "danger") => {
    if (!items?.length) return;
    const extraState = integrityExtraData.value[key];
    const extraItems = extraState?.items || [];
    const combined = [...items, ...extraItems];
    const totalCount = Math.max(Number(extraState?.total ?? total ?? combined.length), combined.length);
    groups.push({
      key,
      category,
      title: localize(title),
      count: totalCount,
      tone,
      displayed: combined.length,
      total: totalCount,
      hasMore: combined.length < totalCount,
      loading: Boolean(integrityLoadingMore.value[key]),
      rows: combined.map((row, index) => ({ key: `${key}-${index}`, ...mapRow(row) })),
    });
  };

  addGroup(
    "client_debt",
    "client_debt",
    "Diferencias en cuentas por cobrar",
    checks.client_debt?.items,
    checks.client_debt?.anomaly_count,
    (row) => ({
      primary: row.client_name,
      meta: `${localize("Registrado")} ${money(row.stored_debt_usd)} · ${localize("Calculado")} ${money(row.open_orders_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  addGroup(
    "supplier_debt",
    "supplier_debt",
    "Diferencias en cuentas por pagar",
    checks.supplier_debt?.items,
    checks.supplier_debt?.anomaly_count,
    (row) => ({
      primary: row.supplier_name,
      meta: `${localize("Registrado")} ${money(row.stored_debt_usd)} · ${localize("Calculado")} ${money(row.open_payables_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  addGroup(
    "inventory_drift",
    "inventory_drift",
    "Diferencias de inventario",
    checks.inventory?.items,
    checks.inventory?.ledger_drift_count,
    (row) => ({
      primary: `${row.code} · ${row.name}`,
      meta: `${localize("Registrado")} ${qtyText(row.stored_stock)} · ${localize("Flujo")} ${qtyText(row.ledger_stock)}`,
      value: qtyText(row.difference),
    }),
  );
  addGroup(
    "inventory_negative",
    "inventory_negative",
    "Productos con stock negativo",
    checks.inventory?.negative_stock_items,
    checks.inventory?.negative_stock_count,
    (row) => ({
      primary: `${row.code} · ${row.name}`,
      meta: row.brand || "",
      value: qtyText(row.stock),
    }),
    "warning",
  );
  addGroup(
    "order_total",
    "order_total",
    "Diferencias en el total de órdenes",
    checks.order_total?.items,
    checks.order_total?.anomaly_count,
    (row) => ({
      primary: row.order_no,
      meta: `${localize("Registrado")} ${money(row.stored_total_usd)} · ${localize("Calculado")} ${money(row.derived_total_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  addGroup(
    "order_paid",
    "order_paid",
    "Diferencias en pagos de órdenes",
    checks.order_paid?.items,
    checks.order_paid?.anomaly_count,
    (row) => ({
      primary: row.order_no,
      meta: `${localize("Registrado")} ${money(row.stored_paid_usd)} · ${localize("Calculado")} ${money(row.expected_paid_usd)}`,
      value: money(row.difference_usd),
    }),
  );
  return groups;
});

const loadIntegrityMore = async (group, loadAll = false) => {
  if (!group?.hasMore || group.loading || !group.category || isCheckingIntegrity.value) return;
  const key = group.key;
  integrityLoadingMore.value = { ...integrityLoadingMore.value, [key]: true };
  try {
    let extra = [...(integrityExtraData.value[key]?.items || [])];
    let displayed = group.displayed;
    let total = group.total;
    let hasMore = group.hasMore;
    while (hasMore) {
      const res = await systemApi.integrityCheckDetail(group.category, {
        skip: displayed,
        limit: 200,
      });
      if (!res.ok) {
        showToast(await readApiError(res), "error");
        break;
      }
      const data = await res.json();
      const incoming = Array.isArray(data.items) ? data.items : [];
      total = Number(data.total ?? total);
      if (incoming.length) {
        extra = [...extra, ...incoming];
        displayed += incoming.length;
      }
      integrityExtraData.value = {
        ...integrityExtraData.value,
        [key]: { items: extra, total },
      };
      hasMore = Boolean(data.has_more) && incoming.length > 0 && displayed < total;
      if (!incoming.length || !loadAll) break;
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    integrityLoadingMore.value = { ...integrityLoadingMore.value, [key]: false };
  }
};

const integrityInventoryUnlinked = computed(() =>
  Number(integrityResult.value?.checks?.inventory?.unlinked_transactions_count || 0),
);
const integrityUnlinkedLabel = computed(() =>
  localizeTemplate(
    "Hay {n} movimiento(s) antiguo(s) sin producto asociado; excluidos del cotejo.",
    { n: integrityInventoryUnlinked.value },
  ),
);
const isCheckingPrinter = ref(false);
const isTestingPrint = ref(false);
const isTestingA4 = ref(false);

// Terminal fiscal
const fiscalPorts = ref([]);
const fiscalTerminals = ref([]);
const fiscalProbe = ref(null);
const fiscalProbeError = ref("");
const isLoadingFiscalPorts = ref(false);
const isProbingFiscal = ref(false);
const isSavingFiscal = ref(false);
const isProgrammingMethods = ref(false);
const isPrintingProgramReport = ref(false);
const isReprintingLast = ref(false);
const isReprintingNumber = ref(false);
const fiscalReprintType = ref("F");
const fiscalReprintNumber = ref("");
const fiscalReprintEnd = ref("");
const isSettingFiscalDefault = ref(false);
const showFiscalAdvanced = ref(false);
// 支付方式草稿：编号 + 票面名称，保存后随终端一起落库，可一键写进打印机。
const createFiscalMethods = () => [
  { key: "cash_bs", label: "Efectivo Bs", code: "01", name: "EFECTIVO BS" },
  { key: "card", label: "Tarjeta débito", code: "02", name: "TARJETA DEBITO" },
  { key: "card_credit", label: "Tarjeta crédito", code: "03", name: "TARJETA CRED" },
  { key: "pago_movil", label: "Pago Móvil", code: "04", name: "PAGO MOVIL" },
  { key: "transfer", label: "Transferencia", code: "06", name: "TRANSFERENCIA" },
  { key: "credit", label: "Crédito", code: "07", name: "CREDITO" },
  { key: "cash_usd", label: "Efectivo USD", code: "20", name: "EFECTIVO USD" },
  { key: "transfer_usd", label: "Transferencia USD", code: "21", name: "TRANSF USD" },
];

const fiscalForm = ref({
  code: "01",
  name: "Caja 1",
  driver_key: "pp9",
  mode: "training",
  port: "",
  fiscal_serial: "",
  cashier_secret: "",
  agent_url: "",
  agent_key: "",
  upstream_driver_key: "pp9",
  methods: createFiscalMethods(),
  is_default: true,
});

// Agent 型终端：没有本地串口，改填收银机上代理的地址与钥匙。
const isAgentDriver = computed(() => fiscalForm.value.driver_key === "agent");
const isGeneratingKey = ref(false);
const pairingKey = ref("");
// Agent 自报的工位与当前机器码不一致 —— 串机风险，只警告不拦（可能还没启动注册）。
const localTerminalId = (() => {
  try {
    return getTerminalId();
  } catch (e) {
    return "";
  }
})();
const agentTerminalMismatch = computed(() => {
  const reported = fiscalProbe.value?.agent_terminal_id;
  return Boolean(reported && localTerminalId && reported !== localTerminalId);
});

// 切换连接方式（串口 / 代理）后，上一次的探测结果不作数，必须重测。
watch(
  () => fiscalForm.value.driver_key,
  () => {
    fiscalProbe.value = null;
    fiscalProbeError.value = "";
    pairingKey.value = "";
  },
);
const fiscalProbeOk = computed(() => {
  const probe = fiscalProbe.value;
  if (!probe?.ready) return false;
  // Agent 只证明"代理活着且认这把钥匙"，机器状态由代理自己转述，这里不重复判定。
  if (probe.transport === "agent") return true;
  // 训练模式的机器 fiscal_mode=false，但连接是好的，允许保存。
  return Boolean(probe.fiscal_mode || probe.mode === "TRAINING");
});

const fiscalDriverLabel = computed(() => {
  const labels = {
    pp9: "ACLAS PP9 Plus",
    hka80: "FISCAT HKA80",
    agent: "Agente de impresión",
  };
  return localize(labels[fiscalForm.value.driver_key] || "FISCAT HKA80");
});

const fiscalDriverKeyLabel = (key) => {
  const labels = {
    pp9: "ACLAS PP9 Plus",
    hka80: "FISCAT HKA80",
    agent: "Agente de impresión",
    mock: "Mock",
  };
  return localize(labels[key] || key || "-");
};

const fiscalModeLabel = (mode) => {
  const value = String(mode || "").toUpperCase();
  if (!value) return "-";
  if (value.startsWith("TRAIN")) return localize("Entrenamiento (no fiscal)");
  if (value.startsWith("FISC")) return localize("Fiscal (facturación real)");
  return String(mode);
};

const fiscalTerminalPort = (terminal) => terminal?.port || "";

// 终端里存的是 {bucket: code} 和 {code: name}，这里还原成表格草稿。
const fiscalMethodsFromTerminal = (terminal) => {
  const codes = terminal?.payment_methods || {};
  const names = terminal?.payment_method_names || {};
  return createFiscalMethods().map((method) => {
    const code = codes[method.key] || method.code;
    return {
      ...method,
      code: String(code).padStart(2, "0"),
      name: names[String(code).padStart(2, "0")] || method.name,
    };
  });
};

const fiscalTerminalForForm = computed(() =>
  fiscalTerminals.value.find(
    (terminal) => terminal.code === fiscalForm.value.code.trim(),
  ),
);

const fillFiscalForm = (terminal, preserveProbe = false) => {
  fiscalForm.value = {
    code: terminal.code || "01",
    name: terminal.name || "Caja 1",
    driver_key: ["hka80", "agent"].includes(terminal.driver_key)
      ? terminal.driver_key
      : "pp9",
    mode: terminal.mode === "fiscal" ? "fiscal" : "training",
    port: fiscalTerminalPort(terminal),
    fiscal_serial: terminal.fiscal_serial || "",
    cashier_secret: "",
    agent_url: terminal.agent_url || "",
    // 后端不回传 agent_key，留空表示"不修改"
    agent_key: "",
    upstream_driver_key: terminal.upstream_driver_key || "pp9",
    methods: fiscalMethodsFromTerminal(terminal),
    is_default: Boolean(terminal.is_default),
  };
  pairingKey.value = "";
  if (!preserveProbe) {
    fiscalProbe.value = null;
    fiscalProbeError.value = "";
  }
};

const loadFiscalPorts = async () => {
  isLoadingFiscalPorts.value = true;
  try {
    const res = await fiscalTerminalsApi.serialPorts();
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    fiscalPorts.value = data.items || [];
    if (!fiscalForm.value.port && fiscalPorts.value.length) {
      const preferred =
        fiscalPorts.value.find((port) =>
          /28E9:018A|GD32|usbmodem/i.test(
            `${port.hwid || ""} ${port.description || ""}`,
          ),
        ) ||
        fiscalPorts.value.find((port) => port.device.includes("/cu.usbmodem")) ||
        fiscalPorts.value.find((port) => port.device.includes("/cu.")) ||
        fiscalPorts.value[0];
      fiscalForm.value.port = preferred.device;
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isLoadingFiscalPorts.value = false;
  }
};

const loadFiscalTerminals = async ({ preserveProbe = false } = {}) => {
  try {
    const res = await fiscalTerminalsApi.terminals();
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    fiscalTerminals.value = data.items || [];
    const real =
      fiscalTerminals.value.find((terminal) => terminal.is_default) ||
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "pp9") ||
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "hka80");
    if (real) fillFiscalForm(real, preserveProbe);
  } catch (e) {
    showToast(localize("Error de red"), "error");
  }
};

const loadFiscalSetup = async () => {
  await loadFiscalPorts();
  await loadFiscalTerminals();
};

const probeFiscal = async () => {
  if (isAgentDriver.value) {
    return probeFiscalAgent();
  }
  if (!fiscalForm.value.port) {
    return showToast(localize("Seleccione un puerto serial"), "error");
  }
  isProbingFiscal.value = true;
  fiscalProbe.value = null;
  fiscalProbeError.value = "";
  try {
    const res = await fiscalTerminalsApi.probe({
      port: fiscalForm.value.port,
      driver_key: fiscalForm.value.driver_key,
      mode: fiscalForm.value.mode,
      cashier_secret: fiscalForm.value.cashier_secret || null,
      fiscal_serial: fiscalForm.value.fiscal_serial || null,
    });
    if (!res.ok) {
      fiscalProbeError.value = await readApiError(res);
      return;
    }
    fiscalProbe.value = await res.json();
    if (fiscalProbe.value?.identity?.machine_registration) {
      fiscalForm.value.fiscal_serial =
        fiscalProbe.value.identity.machine_registration;
    }
  } catch (e) {
    fiscalProbeError.value = localize("Error de red");
  } finally {
    isProbingFiscal.value = false;
  }
};

const probeFiscalAgent = async () => {
  const baseUrl = fiscalForm.value.agent_url.trim();
  if (!baseUrl) {
    return showToast(localize("Escriba la dirección del agente"), "error");
  }
  isProbingFiscal.value = true;
  fiscalProbe.value = null;
  fiscalProbeError.value = "";
  try {
    const res = await fiscalTerminalsApi.testAgent({
      base_url: baseUrl,
      // 留空则后端用该终端已存的 key 试连，避免把明文 key 反复送到浏览器
      agent_key: fiscalForm.value.agent_key || null,
      terminal_code: fiscalForm.value.code.trim() || null,
    });
    if (!res.ok) {
      fiscalProbeError.value = await readApiError(res);
      return;
    }
    const data = await res.json();
    if (data.status !== "ok") {
      fiscalProbeError.value = `${data.code}: ${data.message}`;
      return;
    }
    fiscalProbe.value = { ...data, ready: true, transport: "agent" };
  } catch (e) {
    fiscalProbeError.value = localize("Error de red");
  } finally {
    isProbingFiscal.value = false;
  }
};

const saveFiscalTerminal = async () => {
  if (!fiscalProbeOk.value) {
    return showToast(localize("Primero debe probar la máquina fiscal"), "error");
  }
  isSavingFiscal.value = true;
  try {
    const payload = {
      code: fiscalForm.value.code.trim(),
      name: fiscalForm.value.name.trim() || fiscalDriverLabel.value,
      driver_key: fiscalForm.value.driver_key,
      mode: fiscalForm.value.mode,
      fiscal_serial: fiscalForm.value.fiscal_serial.trim(),
      payment_methods: Object.fromEntries(
        fiscalForm.value.methods
          .filter((method) => method.code.trim())
          .map((method) => [method.key, method.code.trim().padStart(2, "0")]),
      ),
      is_default: Boolean(fiscalForm.value.is_default),
    };
    // connection_type 由后端按 driver 能力决定，前端不再硬写 serial
    if (isAgentDriver.value) {
      payload.agent_url = fiscalForm.value.agent_url.trim();
      payload.upstream_driver_key = fiscalForm.value.upstream_driver_key;
      // 只有真的填了新钥匙才发送；留空表示沿用库里的
      if (fiscalForm.value.agent_key) {
        payload.agent_key = fiscalForm.value.agent_key;
      }
    } else {
      payload.port = fiscalForm.value.port.trim();
    }
    if (fiscalForm.value.cashier_secret) {
      payload.cashier_secret = fiscalForm.value.cashier_secret;
    }
    const res = await fiscalTerminalsApi.saveTerminal(payload);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    await loadFiscalTerminals({ preserveProbe: true });
    showToast(localize("Terminal fiscal guardado"), "success");
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isSavingFiscal.value = false;
  }
};

const generatePairingKey = async () => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de generar la clave"), "error");
  }
  isGeneratingKey.value = true;
  try {
    const res = await fiscalTerminalsApi.pairingKey(terminal.id);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    pairingKey.value = data.agent_key || "";
    // 新钥匙立刻回填到表单，再保存时不会被旧值覆盖
    fiscalForm.value.agent_key = pairingKey.value;
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isGeneratingKey.value = false;
  }
};

const copyPairingKey = async () => {
  try {
    await navigator.clipboard.writeText(pairingKey.value);
    showToast(localize("Clave copiada"), "success");
  } catch (e) {
    showToast(localize("No se pudo copiar"), "error");
  }
};

const fiscalMethodsPayload = () =>
  fiscalForm.value.methods
    .filter((method) => method.code.trim() && method.name.trim())
    .map((method) => ({
      code: method.code.trim().padStart(2, "0"),
      name: method.name.trim().toUpperCase().slice(0, 14),
    }));

const programFiscalMethods = async () => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de grabar los medios de pago"), "error");
  }
  const methods = fiscalMethodsPayload();
  if (!methods.length) {
    return showToast(localize("No hay medios de pago para grabar"), "error");
  }
  isProgrammingMethods.value = true;
  try {
    const res = await fiscalTerminalsApi.programPaymentMethods(terminal.id, methods);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    await loadFiscalTerminals({ preserveProbe: true });
    showToast(
      localizeTemplate("Medios de pago grabados: {count}", { count: methods.length }),
      "success",
    );
    if (data?.report_error) {
      showToast(data.report_error, "warning");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProgrammingMethods.value = false;
  }
};

const printFiscalProgramReport = async () => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de imprimir el reporte"), "error");
  }
  isPrintingProgramReport.value = true;
  try {
    // 打印编程报告不需要改名称，发送一条同名覆盖即可触发报告。
    const methods = fiscalMethodsPayload();
    const res = await fiscalTerminalsApi.programPaymentMethods(
      terminal.id,
      methods.length ? methods : [],
    );
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(localize("Reporte de programación enviado"), "success");
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isPrintingProgramReport.value = false;
  }
};

const reprintFiscal = async ({ withNumber }) => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de reimprimir"), "error");
  }
  const body = { doc_type: fiscalReprintType.value };
  if (withNumber) {
    const number = fiscalReprintNumber.value.trim();
    const end = fiscalReprintEnd.value.trim();
    if (!number) {
      return showToast(localize("Indique el número a reimprimir"), "error");
    }
    body.number = number;
    if (end) body.end_number = end;
  }
  const flag = withNumber ? isReprintingNumber : isReprintingLast;
  flag.value = true;
  try {
    const res = await fiscalTerminalsApi.reprint(terminal.id, body);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(localize("Reimpresión enviada a la máquina"), "success");
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    flag.value = false;
  }
};

const reprintFiscalLast = () => reprintFiscal({ withNumber: false });
const reprintFiscalNumber = () => reprintFiscal({ withNumber: true });

const makeFiscalDefault = async (terminal) => {
  if (!terminal || terminal.is_default) return;
  isSettingFiscalDefault.value = true;
  try {
    const res = await fiscalTerminalsApi.setDefault(terminal.id);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    await loadFiscalTerminals();
    showToast(
      localizeTemplate("Terminal predeterminado: {code}", { code: terminal.code }),
      "success",
    );
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isSettingFiscalDefault.value = false;
  }
};

const restoreMockTerminal = async () => {
  const mock = fiscalTerminals.value.find(
    (terminal) => terminal.driver_key === "mock" || terminal.code === "MOCK-01",
  );
  if (!mock) {
    return showToast(localize("No hay terminal Mock registrado"), "error");
  }
  await makeFiscalDefault(mock);
  const currentMock = fiscalTerminals.value.find(
    (terminal) => terminal.driver_key === "mock" || terminal.code === "MOCK-01",
  );
  if (currentMock?.is_default) {
    const real =
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "pp9") ||
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "hka80");
    if (real) fillFiscalForm(real);
  }
};

const fetchBackupStatus = async () => {
  try {
    const res = await backupApi.status();
    if (res.ok) autoStatus.value = await res.json();
  } catch (e) { console.error(e); }
};

const formatDateTime = (iso) => {
  if (!iso) return "-";
  return String(iso).replace("T", " ").slice(0, 16);
};

const fetchBackups = async () => {
  try {
    const res = await backupApi.list();
    if (res.ok) backupList.value = await res.json();
  } catch (e) { console.error(e); }
};

const triggerBackup = async () => {
  isBackingUp.value = true;
  try {
    const res = await backupApi.trigger();
    if (res.ok) {
      showToast(tExt.value.backupSuccess, "success");
      await Promise.all([fetchBackups(), fetchBackupStatus()]);
    } else {
      showToast(tExt.value.backupFailed, "error");
    }
  } catch (e) { showToast(tExt.value.networkError, "error"); } finally { isBackingUp.value = false; }
};

const downloadBackup = (filename) => {
  apiDownload(`/api/backup/download/${filename}`, filename);
};

const handleDbFileSelect = (e) => {
  const file = e.target.files[0];
  if (file) {
    uploadFile.value = file;
    showUploadModal.value = true;
  }
  e.target.value = ""; // 允许重复选择同一个文件
};

const pollRestore = async () => {
  try {
    const res = await backupApi.restoreStatus();
    if (!res.ok) {
      restoreStage.value = tExt.value.restoreWaiting;
      setTimeout(pollRestore, 3000);
      return;
    }
    const st = await res.json();
    if (st.running) {
      restoreStage.value = tExt.value.restoreRunning;
      setTimeout(pollRestore, 2000);
      return;
    }
    isRestoring.value = false;
    restoreStage.value = "";
    if (st.success && st.partial) {
      showToast(tExt.value.restorePartial, "error");
    } else if (st.success) {
      showToast(tExt.value.restoreDone, "success");
    } else {
      showToast(`${tExt.value.restoreFailed}: ${(st.message || "").split("\n").slice(-2).join(" ")}`, "error");
    }
    setTimeout(() => window.location.reload(), 1500);
  } catch (e) {
    setTimeout(pollRestore, 3000);
  }
};

const beginRestorePolling = () => {
  isUploading.value = false;
  isRestoring.value = true;
  restoreStage.value = tExt.value.restoreRunning;
  setTimeout(pollRestore, 1500);
};

const executeUploadRestore = async () => {
  if (!uploadFile.value) return;
  showUploadModal.value = false;
  isUploading.value = true;
  try {
    const res = await backupApi.uploadRestore(uploadFile.value);
    if (res.ok) {
      beginRestorePolling();
    } else {
      showToast(await readApiError(res), "error");
      isUploading.value = false;
      uploadFile.value = null;
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
    isUploading.value = false;
    uploadFile.value = null;
  }
};

const promptRestore = (filename) => {
  targetRestoreFile.value = filename;
  showRestoreModal.value = true;
};

const executeRestore = async () => {
  showRestoreModal.value = false;
  try {
    const res = await backupApi.restore(targetRestoreFile.value);
    if (res.ok) {
      beginRestorePolling();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) { showToast(localize("Error de red"), "error"); }
};

// Hardware
const checkPrinterStatus = async () => {
  isCheckingPrinter.value = true;
  try {
    const status = await refreshStatus();
    if (status && (status.printerReady || status.pdfPrinterReady)) {
      const ready = [status.printer, status.pdfPrinter].filter(Boolean).join(" · ");
      showToast(localizeTemplate("Servicio de impresión conectado: {status}", { status: "OK · " + ready }), "success");
    } else if (status) {
      const states = [status.printerState, status.pdfPrinterState].filter(Boolean).join(" / ");
      showToast(localizeTemplate("Servicio de impresión conectado, impresora no disponible: {state}", { state: states || "unknown" }), "error");
    } else {
      showToast(localize("El servicio de impresión no está en ejecución"), "error");
    }
  } catch (e) {
    showToast(localize("El servicio de impresión no está en ejecución"), "error");
  } finally { isCheckingPrinter.value = false; }
};

const testPrint = async () => {
  isTestingPrint.value = true;
  try {
    await printReceipt({
      company_name: "",
      rif: "",
      address: "Prueba de impresión",
      phone: "",
      order_no: "TEST-001",
      date: new Date().toLocaleString("es-VE"),
      client_name: "Consumidor final",
      cashier: "Agente",
      exchange_rate: 36.5,
      items: [
        { name: "Producto de prueba A", quantity: 1, price: 10, tax_rate: 0.16 },
        { name: "Producto de prueba B", quantity: 2, price: 5, tax_rate: 0 },
      ],
      base_usd: 17.24,
      tax_usd: 2.76,
      igtf_usd: 0,
      total_usd: 20,
      total_bs: 730,
      payment: { cashUsd: 20 },
    });
    showToast(localize("Ticket de prueba enviado"), "success");
  } catch (e) {
    showToast(e?.message || localize("No se pudo imprimir el ticket de prueba"), "error");
  } finally { isTestingPrint.value = false; }
};

/**
 * A4 测试：后端用真实订单模板生成样张，前端走和订单相同的代理打印。
 * 只测 80mm 会漏掉纸型/页底安全区/合计色带这些只有 A4 才暴露的问题。
 */
const testPrintA4 = async () => {
  isTestingA4.value = true;
  try {
    const res = await apiFetch("/api/system/print-test-a4");
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    if (!printAgentConnected.value) {
      showToast(localize("El servicio de impresión no está en ejecución"), "error");
      return;
    }
    if (pdfPrinterName.value && !pdfPrinterReady.value) {
      showToast(
        localizeTemplate("La impresora A4 no está disponible: {state}", {
          state: pdfPrinterState.value || "unknown",
        }),
        "error",
      );
      return;
    }
    if (pdfPrinterReady.value) {
      await printPdfBlob(blob, "prueba_a4.pdf");
      showToast(localize("Prueba A4 enviada"), "success");
      return;
    }
    const url = URL.createObjectURL(blob);
    presentPdf(url, { filename: "prueba_a4.pdf" });
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
    showToast(localize("No hay cola A4 configurada: se abrió la vista previa"), "error");
  } catch (e) {
    showToast(e?.message || localize("No se pudo imprimir la prueba A4"), "error");
  } finally {
    isTestingA4.value = false;
  }
};

// Sistema
const fetchSystemVersion = async () => {
  try {
    const res = await systemApi.version();
    if (res.ok) sysVersion.value = await res.json();
  } catch (e) {}
};

const fetchLanInfo = async () => {
  try {
    const res = await systemApi.lanInfo();
    if (res.ok) lanInfo.value = await res.json();
  } catch (e) {}
};

const downloadClientShortcut = () => {
  apiDownload("/api/system/client-shortcut", "NOVA-POS-acceso-directo.bat");
};

const updateResultLabel = computed(() => {
  const r = updateResult.value;
  if (!r) return "";
  if (r.enabled === false) return localize("La verificación de actualizaciones está desactivada");
  if (r.error) return localize("No se pudo verificar la actualización");
  if (r.has_update) {
    return localizeTemplate("Nueva versión disponible: v{version}", {
      version: r.latest_version || "",
    });
  }
  return localizeTemplate("Ya está en la última versión (v{version})", {
    version: r.latest_version || r.current_version || "",
  });
});

const checkUpdates = async () => {
  const data = await runUpdateCheck({ force: true });
  if (!data || data.error) {
    showToast(localize("No se pudo verificar la actualización"), "error");
  } else if (data.enabled === false) {
    showToast(localize("La verificación de actualizaciones está desactivada"), "error");
  } else if (data.has_update) {
    showToast(
      localizeTemplate("Nueva versión disponible: v{version}", {
        version: data.latest_version || "",
      }),
      "success",
    );
    if (canDb && data.installer_available) fetchAutoUpdateStatus();
  } else {
    showToast(localize("Ya está en la última versión"), "success");
  }
};

const AUTO_UPDATE_ERROR_KEYS = {
  auto_update_unsupported: "Esta función solo está disponible en la versión instalada de Windows",
  update_check_unavailable: "No se pudo verificar la actualización",
  no_update_available: "No hay actualización disponible",
  installer_unavailable: "El instalador de esta versión no está disponible; descárguelo desde la página de descarga",
  checksums_unavailable: "El instalador de esta versión no está disponible; descárguelo desde la página de descarga",
  checksum_failed: "No se pudo obtener la suma de verificación SHA256",
  checksum_missing: "No se pudo obtener la suma de verificación SHA256",
  checksum_mismatch: "El archivo descargado no coincide con la suma SHA256",
  download_failed: "No se pudo descargar la actualización",
  busy: "Ya hay una descarga o instalación en curso",
  not_ready: "No se pudo instalar la actualización",
  pg_password_missing: "Falta la contraseña de PostgreSQL para actualizar",
  pg_password_invalid: "Falta la contraseña de PostgreSQL para actualizar",
  print_role_unknown: "No se pudo determinar la configuración de impresión de esta PC",
  print_host_invalid: "No se pudo determinar la configuración de impresión de esta PC",
  installer_missing: "El instalador no está en esta PC; descárguelo de nuevo",
  schedule_failed: "No se pudo instalar la actualización",
  schedule_run_failed: "No se pudo instalar la actualización",
  command_too_long: "No se pudo instalar la actualización",
  forbidden: "No tiene permiso para esta acción",
  unavailable: "No se pudo instalar la actualización",
};

const showAutoUpdate = computed(() =>
  Boolean(
    canDb &&
      updateResult.value?.has_update &&
      updateResult.value?.installer_available &&
      autoUpdateSupported.value,
  ),
);

const autoUpdateErrorLabel = computed(() => {
  const code = autoUpdateErrorCode.value || autoUpdateStatus.value?.error || "";
  if (!code) return "";
  const key = AUTO_UPDATE_ERROR_KEYS[code];
  return key ? localize(key) : localize("No se pudo instalar la actualización");
});

const downloadUpdate = async () => {
  const data = await startAutoUpdateDownload();
  if (!data) {
    showToast(autoUpdateErrorLabel.value || localize("No se pudo descargar la actualización"), "error");
  }
};

const askInstallUpdate = () => {
  if (autoUpdateLoading.value) return;
  if (!autoUpdatePgSaved.value && !updatePgPassword.value.trim()) {
    showToast(localize("Falta la contraseña de PostgreSQL para actualizar"), "error");
    return;
  }
  showUpdateInstallModal.value = true;
};

const waitForUpdateRestart = async (oldVersion) => {
  isInstallingUpdate.value = true;
  const startedAt = Date.now();
  let serviceDown = false;
  while (Date.now() - startedAt < 8 * 60 * 1000) {
    await new Promise((resolve) => setTimeout(resolve, 3000));
    try {
      const res = await fetch(apiUrl("/api/health"), { cache: "no-store" });
      if (!res.ok) throw new Error("down");
      const data = await res.json();
      const newVersion = data?.version || "";
      if (serviceDown || (newVersion && newVersion !== oldVersion)) {
        window.location.reload();
        return;
      }
    } catch (e) {
      serviceDown = true;
    }
  }
  isInstallingUpdate.value = false;
  showToast(localize("La actualización está tardando más de lo esperado. Recargue la página en unos minutos."), "error");
};

const executeInstallUpdate = async () => {
  showUpdateInstallModal.value = false;
  const oldVersion = sysVersion.value?.version || "";
  const data = await startAutoUpdateInstall({ postgresPassword: updatePgPassword.value.trim() });
  if (!data) {
    showToast(autoUpdateErrorLabel.value || localize("No se pudo instalar la actualización"), "error");
    return;
  }
  updatePgPassword.value = "";
  waitForUpdateRestart(oldVersion);
};

const downloadDiagnostics = async () => {
  if (isDownloadingDiagnostics.value) return;
  isDownloadingDiagnostics.value = true;
  try {
    const ok = await apiDownload("/api/system/diagnostics", "NOVA-diagnostics.zip");
    if (ok) showToast(localize("Paquete de diagnóstico descargado"), "success");
  } finally {
    isDownloadingDiagnostics.value = false;
  }
};

// Seguridad
const changePassword = async () => {
  if (!pwdForm.value.old_password) return showToast(localize("Ingresa tu contraseña actual"), "error");
  if (pwdForm.value.new_password.length < 8) return showToast(localize("La nueva contraseña debe tener al menos 8 caracteres"), "error");
  if (pwdForm.value.new_password !== pwdForm.value.confirm_password) return showToast(localize("Las contraseñas no coinciden"), "error");

  isChangingPwd.value = true;
  try {
    const res = await systemApi.changePassword(
      pwdForm.value.old_password,
      pwdForm.value.new_password,
    );
    if (res.ok) {
      showToast(localize("Contraseña actualizada. Iniciando sesión de nuevo..."), "success");
      setTimeout(() => {
        clearAuthStorage();
        window.location.reload();
      }, 1500);
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) { showToast(localize("Error de red"), "error"); } finally { isChangingPwd.value = false; }
};

// 通用配置
const tExt = computed(() => {
  return localize({
    settingsTitle: "Configuración de Empresa",
    settingsSub: "Configure la información en PDF y la tasa BCV",
    labelCompanyName: "Nombre de la Empresa",
    labelRif: "RIF",
    labelAddress: "Dirección",
    labelPhone: "Teléfono empresa",
    labelIssuerPhone: "Teléfono del vendedor",
    rateTitle: "Configuración de Tasa BCV",
    offlineMode: "Modo Offline",
    rateDesc: "Configure la tasa local de BCV. Se usará para todas las ventas y finanzas.",
    btnSaveRate: "Guardar Tasa",
    fetching: "Obteniendo",
    btnFetchOnline: "Obtener Online",
    btnSaveSettings: "Guardar Configuración",
    exportTitle: "Exportación y Respaldo",
    exportSub: "Generar archivos CSV de inventario y clientes",
    btnExportParts: "Exportar Productos",
    btnExportClients: "Exportar Clientes",
    btnDownloadDb: "Descargar Base de Datos",
    importTitle: "Importar Productos",
    importSub: "Actualice inventario y costos mediante Excel/CSV",
    btnDownloadTemplate: "Descargar Plantilla Excel",
    fileHint: "Seleccione un archivo Excel o CSV válido",
    btnConfirmImport: "Confirmar Importación",
    btnPreviewImport: "Vista previa",
    stockSyncLabel: "Sincronizar stock (genera movimientos de ajuste)",
    previewTitle: "Vista previa (no se ha guardado nada)",
    previewCreate: "Nuevos",
    previewUpdate: "Actualizados",
    previewSkip: "Omitidos",
    previewStock: "Ajustes de stock",
    cleanupTitle: "Compactación de base de datos",
    cleanupSub: "Libera el espacio interno de la base de datos; no borra datos de negocio",
    cleanupWarning: "VACUUM no elimina ventas, clientes ni inventario. Tampoco garantiza que el archivo se haga más pequeño: solo marca espacio reutilizable. No cierre el servidor durante el proceso.",
    btnCleanup: "Ejecutar compactación",
    confirmCleanupTitle: "Confirmar compactación",
    confirmCleanupMsg: "Se optimizará la base de datos. No se borrarán datos; el sistema puede responder más lento mientras termina.",
    toastSettingsSaved: "¡Configuración guardada!",
    toastSettingsFail: "Error al guardar",
    toastRateInvalid: "Ingrese una tasa válida",
    toastRateSaved: "¡Tasa local actualizada!",
    toastRateFail: "Error al guardar la tasa",
    toastFetchSuccess: "¡Tasa obtenida y aplicada!",
    toastFetchFail: "Error al obtener, ingrese manualmente",
    toastNetworkError: "Error de conexión",
    toastCleanupSuccess: "Compactación completada. No se borraron datos.",
    toastCleanupFail: "Error en la limpieza",
    toastImportSuccess: "¡Importación exitosa! Procesados:",
    toastImportFail: "Error de importación, revise el archivo.",
    backingUp: "Respaldando...",
    manualBackupBtn: "Respaldar ahora",
    uploadProgressSuffix: "subido",
    backupSuccess: "¡Respaldo exitoso!",
    autoBackupHint: "Incluye base de datos e imágenes (cifrado AES-256)",
    lastBackup: "Último respaldo",
    nextBackup: "Próximo respaldo",
    backupOk: "correcto",
    backupFail: "fallido",
    restoreRunning: "Restaurando base de datos e imágenes...",
    restoreWaiting: "Esperando al servidor...",
    restoreDone: "Restauración completada",
    restorePartial: "Base de datos restaurada, pero las imágenes no se pudieron reemplazar. Revisa uploads manualmente.",
    restoreFailed: "Restauración fallida (se revirtió al estado anterior)",
    backupFailed: "Error de respaldo",
    networkError: "Error de red",
    importFailed: "Importación fallida",
    importUnknownError: "Importación fallida: error desconocido",
    networkConnError: "Error de conexión de red",
  });
});

watch(bcvRate, (newVal) => { rateInput.value = newVal || 0; }, { immediate: true });

watch(activeTab, (tab) => {
  if (tab === "fiscal_terminal") loadFiscalSetup();
  if (tab === "tasas") {
    fetchBcvRate();
    loadRateHistory();
  }
  if (tab === "sistema") fetchLanInfo();
});

const fetchSettings = async () => {
  try {
    const res = await settingsApi.load();
    if (res.ok) settings.value = await res.json();
  } catch (e) {}
};

const saveSettings = async () => {
  try {
    const res = await settingsApi.save(settings.value);
    if (res.ok) {
      setFiscalMode(settings.value.fiscal_mode_enabled);
      setCashControlMode(settings.value.cash_control_mode);
      setClientCreditControl(settings.value.client_credit_control_enabled);
      showToast(tExt.value.toastSettingsSaved, "success");
    } else showToast(tExt.value.toastSettingsFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); }
};

const uploadLogo = async (event) => {
  const file = event?.target?.files?.[0];
  if (!file) return;
  if (file.size > 2 * 1024 * 1024) {
    showToast(localize("El logo supera 2MB"), "error");
    event.target.value = "";
    return;
  }
  const form = new FormData();
  form.append("file", file);
  isUploadingLogo.value = true;
  try {
    const res = await settingsApi.uploadLogo(file);
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    settings.value.logo_url = data.logo_url || "";
    showToast(localize("Logo actualizado"), "success");
  } catch (e) {
    showToast(e.message || localize("No se pudo subir el logo"), "error");
  } finally {
    isUploadingLogo.value = false;
    if (event?.target) event.target.value = "";
  }
};

const executeRemoveLogo = async () => {
  showLogoRemoveModal.value = false;
  try {
    const res = await settingsApi.removeLogo();
    if (!res.ok) throw new Error(await readApiError(res));
    settings.value.logo_url = "";
    showToast(localize("Logo eliminado"), "success");
  } catch (e) {
    showToast(e.message || localize("No se pudo eliminar el logo"), "error");
  }
};

const saveRate = async () => {
  const val = parseFloat(rateInput.value);
  if (isNaN(val) || val <= 0) return showToast(tExt.value.toastRateInvalid, "error");
  const ok = await updateBcvRate(val);
  if (ok) showToast(tExt.value.toastRateSaved, "success");
  else showToast(tExt.value.toastRateFail, "error");
};

const autoFetchRate = async () => {
  isFetchingRate.value = true;
  try {
    // 切回官方自动模式并立即抓一次；不再把在线价写死成手工汇率。
    const res = await systemApi.bcvAuto();
    if (!res.ok) {
      showToast(tExt.value.toastFetchFail, "error");
      return;
    }
    const data = await res.json();
    if (!Number(data.rate) || data.stale) {
      showToast(tExt.value.toastFetchFail, "error");
      return;
    }
    rateInput.value = formatNumber(data.rate, 4);
    await fetchBcvRate();
    showToast(tExt.value.toastFetchSuccess, "success");
  } catch (e) {
    showToast(tExt.value.toastNetworkError, "error");
  } finally {
    isFetchingRate.value = false;
  }
};

const loadRateHistory = async () => {
  isLoadingRateHistory.value = true;
  try {
    const res = await systemApi.bcvHistory(60);
    if (res.ok) {
      const data = await res.json();
      rateHistory.value = Array.isArray(data.items) ? data.items : [];
    }
  } catch (e) {
    // 历史读失败不阻塞汇率设置
  } finally {
    isLoadingRateHistory.value = false;
  }
};

const runCleanup = async () => {
  showCleanupModal.value = false;
  try {
    const res = await systemApi.cleanup();
    if (res.ok) {
      const data = await res.json();
      showToast(data.message || tExt.value.toastCleanupSuccess, "success");
    } else showToast(tExt.value.toastCleanupFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); }
};

onMounted(() => {
  loadCashControlMode();
  loadClientCreditControl();
  const requested = props.initialTab;
  const initial = requested && tabs.value.some((tab) => tab.key === requested)
    ? requested
    : tabs.value[0]?.key || "seguridad";
  activeTab.value = initial;
  if (requested) emit("initial-tab-consumed");
  if (canSettings) fetchSettings();
  if (canRate) fetchBcvRate();
  if (canDb) {
    fetchBackups();
    fetchBackupStatus();
    fetchAutoUpdateStatus();
  }
  fetchSystemVersion();
  fetchLanInfo();
});

const selectedFile = ref(null);
const fileInputRef = ref(null);
const handleFileSelect = (e) => { if (e.target.files[0]) selectedFile.value = e.target.files[0]; };

const isImporting = ref(false);
const importProgress = ref(0);
const showImportReport = ref(false);
const importStats = ref({ imported: 0, skipped: 0 });
const importErrorDetails = ref([]);
const syncStock = ref(false);
const previewResult = ref(null);

const uploadCsv = (preview = false) => {
  if (!selectedFile.value) return;
  isImporting.value = true; importProgress.value = 0;
  if (!preview) previewResult.value = null;
  const formData = new FormData(); formData.append("file", selectedFile.value);
  const xhr = new XMLHttpRequest();
  const params = new URLSearchParams();
  if (syncStock.value) params.append("update_stock", "true");
  if (preview) params.append("dry_run", "true");
  const qs = params.toString();
  xhr.open("POST", apiUrl(`/api/import/parts${qs ? "?" + qs : ""}`), true);
  const token = getToken();
  if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) importProgress.value = Math.round((e.loaded / e.total) * 100); };
  xhr.onload = () => {
    isImporting.value = false;
    if (xhr.status >= 200 && xhr.status < 300) {
      const data = JSON.parse(xhr.responseText);
      if (data.dry_run) {
        previewResult.value = data;
        return;
      }
      importStats.value = { imported: data.imported_count, skipped: data.skipped_count };
      importErrorDetails.value = data.errors || [];
      showImportReport.value = true;
      if (data.imported_count > 0) { selectedFile.value = null; if (fileInputRef.value) fileInputRef.value.value = ""; }
    } else {
      try {
        const payload = JSON.parse(xhr.responseText);
        showToast(`${tExt.value.importFailed}: ${formatApiError(payload, xhr.status)}`, "error");
      }
      catch (e) { showToast(tExt.value.importUnknownError, "error"); }
    }
  };
  xhr.onerror = () => { isImporting.value = false; showToast(tExt.value.networkConnError, "error"); };
  xhr.send(formData);
};

const closeImportReport = () => { showImportReport.value = false; };
const downloadTemplate = () => {
  apiDownload("/api/export/template/parts", "TOS_Parts_Template.csv");
};
</script>