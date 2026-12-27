<template>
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
        <input type="file" accept=".sql,.zip,.enc" class="hidden" @change="$emit('db-file-select', $event)" :disabled="isUploading || isRestoring" />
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
      <AppButton variant="success" size="sm" :loading="isBackingUp" :icon="Save" @click="$emit('trigger-backup')">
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
          <AppButton variant="secondary" size="xs" :icon="Download" @click="$emit('download-backup', bf.filename)">
            {{ $tv('Descargar') }}
          </AppButton>
          <AppButton variant="ghost" size="xs" class="text-danger hover:bg-danger/10" :icon="RotateCcw" write-action @click="$emit('prompt-restore', bf.filename)">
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
    <AppButton variant="secondary" size="lg" block class="mt-auto" write-action @click="$emit('open-cleanup')">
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
</template>

<script setup>
import {
  ShieldCheck, Loader2, UploadCloud, Save, Download, RotateCcw,
  Eraser, AlertTriangle,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

defineProps({
  tExt: { type: Object, required: true },
  isUploading: { type: Boolean, default: false },
  isRestoring: { type: Boolean, default: false },
  autoStatus: { type: Object, default: null },
  isBackingUp: { type: Boolean, default: false },
  backupList: { type: Array, default: () => [] },
  formatDateTime: { type: Function, required: true },
});

defineEmits([
  "db-file-select",
  "trigger-backup",
  "download-backup",
  "prompt-restore",
  "open-cleanup",
]);
</script>
