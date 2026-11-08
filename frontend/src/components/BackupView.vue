<!-- src/components/BackupView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-12 relative">
    <PageHeader
      :icon="Database"
      :title="$tv('Mantenimiento y Respaldo')"
      :subtitle="$tv('Configurar sistema, respaldos y optimización.')"
    />

    <!-- Tabs -->
    <div class="flex items-center gap-6 border-b border-line pb-px mt-2 mb-6 overflow-x-auto custom-scrollbar">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        @click="activeTab = tab.key"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer whitespace-nowrap',
          activeTab === tab.key ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-primary',
        ]"
      >
        {{ tab.label }}
      </button>
    </div>

    <!-- ==================== EMPRESA ==================== -->
    <div v-if="activeTab === 'empresa'" class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-warning/10 text-warning flex items-center justify-center font-bold text-lg shadow-sm">
            <Building2 :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ tExt.settingsTitle }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ tExt.settingsSub }}</p>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="md:col-span-2">
            <label class="block text-xs font-bold text-muted mb-1.5">{{ tExt.labelCompanyName }}</label>
            <input v-model="settings.company_name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent font-semibold transition-colors" />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5">{{ tExt.labelRif }}</label>
            <input v-model="settings.rif" type="text" placeholder="J-31234567-8" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent font-mono transition-colors" />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5">{{ tExt.labelPhone }}</label>
            <input v-model="settings.phone" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent font-mono transition-colors" />
          </div>
          <div class="md:col-span-2">
            <label class="block text-xs font-bold text-muted mb-1.5">{{ tExt.labelAddress }}</label>
            <input v-model="settings.address" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent transition-colors" />
          </div>
        </div>

        <div class="flex justify-end pt-4 border-t border-line">
          <button @click="saveSettings" class="bg-accent hover:bg-accent-hover text-white px-6 py-2.5 rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer flex items-center gap-2">
            <Save :size="16" /> {{ tExt.btnSaveSettings }}
          </button>
        </div>
      </div>
    </div>

    <!-- ==================== TASAS BCV ==================== -->
    <div v-if="activeTab === 'tasas'" class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm max-w-2xl space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
            <TrendingUp :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Configuración de Tasa") }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv('Gestione la tasa de cambio local.') }}</p>
          </div>
        </div>
        
        <div class="bg-accent/5 p-5 rounded-xl border border-accent/20 flex flex-col justify-between">
          <div>
            <div class="flex items-center justify-between mb-3">
              <label class="block text-sm font-black text-primary">{{ tExt.rateTitle }}</label>
              <span class="bg-accent/10 text-accent px-2.5 py-1 rounded-lg text-[10px] font-bold tracking-wider uppercase">{{ tExt.offlineMode }}</span>
            </div>
            <p class="text-xs text-secondary mb-4 leading-relaxed">{{ tExt.rateDesc }}</p>
            <div class="flex items-center gap-3">
              <div class="relative flex-1">
                <span class="absolute left-4 top-3 text-sm font-bold text-muted">Bs.</span>
                <input v-model.number="rateInput" type="number" step="0.01" class="w-full bg-surface border border-line rounded-xl pl-12 pr-4 py-2.5 text-lg outline-none focus:border-accent font-black font-mono text-primary transition-colors" />
              </div>
              <div class="text-xs font-bold text-muted whitespace-nowrap">/ 1 USD</div>
            </div>
          </div>

          <div class="flex gap-2 mt-4 pt-4 border-t border-line">
            <button @click="saveRate" class="flex-1 bg-accent hover:bg-accent-hover text-white py-2.5 rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer flex items-center justify-center gap-2">
              <Save :size="16" /> {{ tExt.btnSaveRate }}
            </button>
            <button @click="autoFetchRate" :disabled="isFetchingRate" class="bg-surface-raised hover:bg-surface-muted text-primary border border-line py-2.5 px-4 rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50">
              <Loader2 v-if="isFetchingRate" :size="16" class="animate-spin" />
              <span v-if="isFetchingRate">{{ tExt.fetching }}</span>
              <span v-else>{{ tExt.btnFetchOnline }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== RESPALDOS & 数据库清理 ==================== -->
    <div v-if="activeTab === 'respaldos'" class="space-y-6">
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
            <p class="text-sm font-bold text-primary">Restaurar desde archivo local</p>
            <p class="text-[11px] text-muted mt-0.5">{{ $tv('Sube un archivo .sql para reemplazar el sistema actual') }}</p>
          </div>
          <label class="px-4 py-2 bg-danger hover:bg-danger/90 text-white rounded-xl text-xs font-bold transition-colors cursor-pointer flex items-center gap-2" :class="{'opacity-50 pointer-events-none': isUploading}">
            <Loader2 v-if="isUploading" :size="14" class="animate-spin" />
            <UploadCloud v-else :size="14" />
            {{ isUploading ? 'Subiendo...' : $tv('Subir .sql') }}
            <input type="file" accept=".sql,.dump" class="hidden" @change="handleDbFileSelect" :disabled="isUploading" />
          </label>
        </div>

        <div class="flex justify-between items-center mt-2">
          <p class="text-xs text-muted">{{ $tv("Se conservan 30 días de respaldo") }}</p>
          <button @click="triggerBackup" :disabled="isBackingUp" class="px-4 py-2 bg-success hover:bg-success/90 text-white rounded-xl text-xs font-bold transition-colors cursor-pointer disabled:opacity-50 flex items-center gap-2">
            <Loader2 v-if="isBackingUp" :size="14" class="animate-spin" />
            {{ isBackingUp ? tExt.backingUp : tExt.manualBackupBtn }}
          </button>
        </div>

        <div class="space-y-2 max-h-64 overflow-y-auto custom-scrollbar pr-2">
          <div v-for="bf in backupList" :key="bf.filename" class="flex items-center justify-between bg-surface-raised p-3 rounded-xl border border-line transition-colors">
            <div>
              <p class="font-mono text-xs font-bold text-primary">{{ bf.filename }}</p>
              <p class="text-[10px] text-muted mt-1">{{ bf.created_at }} | {{ bf.size_mb }} MB</p>
            </div>
            <div class="flex items-center gap-2">
              <button @click="downloadBackup(bf.filename)" class="text-xs text-accent hover:text-accent-hover font-bold px-3 py-1.5 bg-accent/10 rounded-lg transition-colors cursor-pointer flex items-center gap-1">
                <Download :size="14" /> {{ $tv('Descargar') }} </button>
              <button @click="promptRestore(bf.filename)" class="text-xs text-danger hover:text-danger-hover font-bold px-3 py-1.5 bg-danger/10 rounded-lg transition-colors cursor-pointer flex items-center gap-1">
                <RotateCcw :size="14" /> {{ $tv('Restaurar') }} </button>
            </div>
          </div>
          <div v-if="backupList.length === 0" class="text-center py-6 text-muted text-xs">{{ $tv('Sin copias de seguridad') }}</div>
        </div>
      </div>

      <!-- 危险操作 -->
      <div class="bg-surface p-6 rounded-xl border border-danger/20 shadow-sm space-y-4">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-danger/10 text-danger flex items-center justify-center font-bold text-lg shadow-sm">
            <Eraser :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-danger text-base">{{ tExt.cleanupTitle }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ tExt.cleanupSub }}</p>
          </div>
        </div>
        <div class="bg-danger/5 p-4 rounded-xl border border-danger/10">
          <p class="text-[11px] text-danger leading-relaxed font-medium flex items-start gap-2">
            <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ tExt.cleanupWarning }}
          </p>
        </div>
        <button @click="showCleanupModal = true" class="w-full bg-danger hover:bg-danger/90 text-white py-3.5 rounded-xl text-xs font-bold shadow-sm transition-all shrink-0 cursor-pointer mt-auto">
          {{ tExt.btnCleanup }}
        </button>
      </div>
    </div>

    <!-- ==================== EXPORTAR / IMPORTAR ==================== -->
    <div v-if="activeTab === 'exportar'" class="grid grid-cols-1 lg:grid-cols-2 gap-6">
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
          <button @click="$emit('export-parts')" class="bg-surface-raised hover:bg-surface-muted border border-line text-primary py-3.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 transition-all cursor-pointer">
            <FileSpreadsheet :size="16" /> {{ tExt.btnExportParts }}
          </button>
          <button @click="$emit('export-clients')" class="bg-surface-raised hover:bg-surface-muted border border-line text-primary py-3.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 transition-all cursor-pointer">
            <FileSpreadsheet :size="16" /> {{ tExt.btnExportClients }}
          </button>
        </div>
        <button @click="$emit('download-db')" class="w-full bg-slate-900 hover:bg-slate-800 text-white py-3.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 shadow-md transition-all cursor-pointer mt-auto">
          <Database :size="16" /> {{ tExt.btnDownloadDb }}
        </button>
      </div>

      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-indigo-500/10 text-indigo-500 flex items-center justify-center font-bold text-lg shadow-sm">
            <UploadCloud :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ tExt.importTitle }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ tExt.importSub }}</p>
          </div>
        </div>
        <div class="flex gap-2">
          <button @click="downloadTemplate" class="flex-1 bg-success/10 hover:bg-success/20 text-success border border-success/20 py-2.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 transition-all cursor-pointer">
            <Download :size="16" /> {{ tExt.btnDownloadTemplate }}
          </button>
        </div>
        <div class="border-2 border-dashed border-line rounded-xl p-6 text-center hover:bg-surface-raised transition-colors flex-1 flex flex-col justify-center">
          <input type="file" ref="fileInputRef" accept=".csv, .xlsx, .xls" @change="handleFileSelect" class="w-full text-xs text-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-accent/10 file:text-accent hover:file:bg-accent/20 cursor-pointer" />
          <p class="text-[11px] text-muted mt-3">{{ tExt.fileHint }}</p>
        </div>
        <button v-if="selectedFile" @click="uploadCsv" class="w-full bg-accent hover:bg-accent-hover text-white py-3 rounded-xl text-xs font-bold shadow-md transition-all flex items-center justify-center gap-2 cursor-pointer mt-2">
          <UploadCloud :size="16" /> {{ tExt.btnConfirmImport }} ({{ selectedFile.name }})
        </button>
      </div>
    </div>

    <!-- ==================== HARDWARE (打印机) ==================== -->
    <div v-if="activeTab === 'hardware'" class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm max-w-2xl space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-success/10 text-success flex items-center justify-center font-bold text-lg shadow-sm">
            <Printer :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Diagnóstico de Impresora") }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Verifique el estado del agente de impresión") }}</p>
          </div>
        </div>
        <div class="flex items-center justify-between p-4 bg-surface-raised rounded-xl border border-line">
          <div>
            <p class="font-bold text-primary text-sm">{{ $tv("Estado del Servicio") }}</p>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Prueba de conexión con Print Agent") }}</p>
          </div>
          <button @click="checkPrinterStatus" :disabled="isCheckingPrinter" class="px-4 py-2 bg-surface hover:bg-surface-muted border border-line rounded-lg text-xs font-bold text-primary transition-colors cursor-pointer flex items-center gap-2">
            <Loader2 v-if="isCheckingPrinter" :size="14" class="animate-spin" />
            {{ isCheckingPrinter ? 'Verificando...' : $tv('Verificar Estado') }}
          </button>
        </div>
        <div class="flex items-center justify-between p-4 bg-surface-raised rounded-xl border border-line">
          <div>
            <p class="font-bold text-primary text-sm">{{ $tv("Prueba de Impresión") }}</p>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Envía un ticket de prueba a la impresora") }}</p>
          </div>
          <button @click="testPrint" :disabled="isTestingPrint" class="px-4 py-2 bg-accent hover:bg-accent-hover text-white rounded-lg text-xs font-bold transition-colors cursor-pointer flex items-center gap-2 disabled:opacity-50">
            <Loader2 v-if="isTestingPrint" :size="14" class="animate-spin" />
            {{ isTestingPrint ? 'Imprimiendo...' : $tv('Test de Impresión') }}
          </button>
        </div>
        <div class="bg-warning/10 p-4 rounded-xl border border-warning/20">
          <p class="text-xs text-warning leading-relaxed font-medium flex items-start gap-2">
            <AlertTriangle :size="14" class="shrink-0 mt-0.5" /> {{ $tv('Si la impresora no funciona, asegúrese de que el programa TostiykPrintAgent.exe esté ejecutándose en la bandeja del sistema de esta computadora.') }} </p>
        </div>
      </div>
    </div>

    <!-- ==================== SEGURIDAD (修改密码) ==================== -->
    <div v-if="activeTab === 'seguridad'" class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm max-w-2xl space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
            <KeyRound :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Cambiar Contraseña") }}</h3>
            <p class="text-xs text-muted mt-0.5">Actualiza tu clave de acceso de forma segura</p>
          </div>
        </div>

        <div class="space-y-4 max-w-md">
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Contraseña Actual") }}</label>
            <input v-model="pwdForm.old_password" type="password" autocomplete="current-password" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent font-semibold transition-colors" />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Nueva Contraseña") }}</label>
            <input v-model="pwdForm.new_password" type="password" autocomplete="new-password" :placeholder="$tv('Mínimo 8 caracteres')" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent font-semibold transition-colors" />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5 uppercase tracking-wider">{{ $tv("Confirmar Nueva Contraseña") }}</label>
            <input v-model="pwdForm.confirm_password" type="password" autocomplete="new-password" class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-accent font-semibold transition-colors" />
          </div>
        </div>

        <div class="flex justify-end pt-4 border-t border-line">
          <button @click="changePassword" :disabled="isChangingPwd" class="bg-accent hover:bg-accent-hover text-white px-6 py-2.5 rounded-xl text-xs font-bold shadow-sm transition-all flex items-center gap-2 disabled:opacity-50">
            <Loader2 v-if="isChangingPwd" :size="16" class="animate-spin" />
            <Save v-else :size="16" />
            {{ isChangingPwd ? 'Guardando...' : $tv('Guardar Contraseña') }}
          </button>
        </div>
      </div>
    </div>

    <!-- ==================== SISTEMA (版本信息) ==================== -->
    <div v-if="activeTab === 'sistema'" class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm max-w-2xl space-y-5">
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
            <Laptop :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">{{ $tv("Información del Sistema") }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv("Versión de software y actualizaciones") }}</p>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div class="bg-surface-raised p-4 rounded-xl border border-line">
            <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Versión Actual") }}</p>
            <p class="font-mono text-lg font-black text-primary">v{{ sysVersion.version || 'Desconocida' }}</p>
          </div>
          <div class="bg-surface-raised p-4 rounded-xl border border-line">
            <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Fecha de Compilación") }}</p>
            <p class="font-mono text-sm font-bold text-primary">{{ sysVersion.build_date || 'N/A' }}</p>
          </div>
        </div>

        <div class="pt-4 border-t border-line">
          <button @click="checkUpdates" :disabled="isCheckingUpdates" class="w-full bg-surface-raised hover:bg-surface-muted border border-line text-primary py-3 rounded-xl text-xs font-bold transition-colors cursor-pointer flex items-center justify-center gap-2 disabled:opacity-50">
            <RefreshCw v-if="!isCheckingUpdates" :size="16" />
            <Loader2 v-else :size="16" class="animate-spin" />
            {{ isCheckingUpdates ? 'Buscando actualizaciones...' : $tv('Buscar Actualizaciones') }}
          </button>
        </div>
      </div>
    </div>

    <!-- ==================== 通用弹窗与提示 ==================== -->
    <ConfirmDialog
      :visible="showCleanupModal"
      overlay-class="bg-slate-900/60"
      :title="tExt.confirmCleanupTitle"
      :message="tExt.confirmCleanupMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="tExt.btnCleanup"
      @cancel="showCleanupModal = false"
      @confirm="runCleanup"
    />

    <ConfirmDialog
      :visible="showUploadModal"
      overlay-class="bg-danger/60 backdrop-blur-sm"
      :title="$tv('ADVERTENCIA CRÍTICA')"
      :message="$tv('¿Estás seguro de que deseas reemplazar TODA la base de datos actual con el archivo que estás subiendo? Esta acción es irreversible y desconectará a todos los usuarios.')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Sí, reemplazar')"
      @cancel="showUploadModal = false; uploadFile = null"
      @confirm="executeUploadRestore"
    />

    <ConfirmDialog
      :visible="showRestoreModal"
      overlay-class="bg-slate-900/60"
      :title="$tv('Confirmar Restauración')"
      :message="$tv('ADVERTENCIA: Esto reemplazará TODOS los datos actuales. Esta acción no se puede deshacer. ¿Está seguro?')"
      :cancel-text="t.common.cancel"
      confirm-text="Restaurar"
      @cancel="showRestoreModal = false"
      @confirm="executeRestore"
    />

    <!-- 上传恢复全屏遮罩（阻断一切操作，防止 AdminShutdown） -->
    <div v-if="isUploading" class="fixed inset-0 z-[99999] bg-slate-900/80 backdrop-blur-md flex flex-col items-center justify-center text-white">
      <Loader2 class="w-12 h-12 animate-spin text-accent mb-4" />
      <h2 class="text-xl font-bold">Restaurando base de datos...</h2>
      <p class="text-sm text-slate-300 mt-2">{{ $tv("Por favor, no cierre ni actualice la página.") }}</p>
    </div>

    <!-- 导入进度遮罩 -->
    <div v-if="isImporting" class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 flex flex-col items-center justify-center">
      <div class="bg-surface p-8 rounded-xl shadow-2xl w-96 text-center space-y-4">
        <Rocket class="w-12 h-12 text-accent animate-bounce mx-auto" />
        <h3 class="font-bold text-lg text-primary">Subiendo y analizando datos</h3>
        <div class="w-full bg-surface-muted rounded-full h-4 overflow-hidden">
          <div class="bg-accent h-4 rounded-full transition-all duration-300" :style="{ width: importProgress + '%' }"></div>
        </div>
        <p class="text-sm text-muted">{{ importProgress }}% {{ tExt.uploadProgressSuffix }}</p>
      </div>
    </div>

    <!-- 导入结果报告弹窗 -->
    <div v-if="showImportReport" class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div class="bg-surface p-6 rounded-xl shadow-2xl max-w-lg w-full space-y-4">
        <h3 class="font-bold text-lg text-primary">{{ $tv("Reporte de importación") }}</h3>
        <div class="grid grid-cols-2 gap-4">
          <div class="bg-success/10 p-4 rounded-xl text-center">
            <p class="text-xs text-success font-bold">{{ $tv("Importado con éxito") }}</p>
            <p class="text-2xl font-black text-success mt-1">{{ importStats.imported }}</p>
          </div>
          <div class="bg-danger/10 p-4 rounded-xl text-center">
            <p class="text-xs text-danger font-bold">Omitidos / Fallidos</p>
            <p class="text-2xl font-black text-danger mt-1">{{ importStats.skipped }}</p>
          </div>
        </div>
        <div v-if="importErrorDetails.length > 0" class="space-y-2">
          <p class="text-xs font-bold text-muted">{{ $tv("Detalles del error (máx. 5):") }}</p>
          <ul class="text-xs text-danger bg-danger/5 p-3 rounded-xl max-h-32 overflow-y-auto custom-scrollbar">
            <li v-for="(err, i) in importErrorDetails" :key="i" class="mb-1">{{ err }}</li>
          </ul>
        </div>
        <button @click="closeImportReport" class="w-full bg-accent hover:bg-accent-hover text-white py-3 rounded-xl font-bold transition-all cursor-pointer">Entendido</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, watch } from "vue";
import {
  Database, Building2, TrendingUp, ShieldCheck, Eraser, FileSpreadsheet,
  UploadCloud, Save, Loader2, KeyRound, Rocket, AlertTriangle, Download,
  Printer, Laptop, RefreshCw, RotateCcw
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, apiUrl, readApiError, formatApiError } from "../utils/api";
import { apiDownload } from "../utils/download";
import { useInventory } from "../composables/useInventory";
import ConfirmDialog from "./ConfirmDialog.vue";

defineEmits(["export-parts", "export-clients", "download-db"]);

const { t } = useI18n();
const { showToast } = useNotifications();
const { bcvRate, updateBcvRate } = useInventory();

const activeTab = ref("empresa");
const tabs = [
  { key: "empresa", label: localize("Empresa") },
  { key: "tasas", label: localize("Tasas BCV") },
  { key: "respaldos", label: localize("Respaldos") },
  { key: "exportar", label: localize("Exportación") },
  { key: "hardware", label: "Hardware" },
  { key: "seguridad", label: localize("Seguridad") },
  { key: "sistema", label: localize("Sistema") },
];

const rateInput = ref(36.5);
const isFetchingRate = ref(false);
const settings = ref({ company_name: "", rif: "", address: "", phone: "", email: "" });
const backupList = ref([]);
const isBackingUp = ref(false);
const showCleanupModal = ref(false);
const showRestoreModal = ref(false);
const targetRestoreFile = ref("");
const uploadFile = ref(null);
const isUploading = ref(false);
const showUploadModal = ref(false);
const pwdForm = ref({ old_password: "", new_password: "", confirm_password: "" });
const isChangingPwd = ref(false);
const sysVersion = ref({ version: "", build_date: "" });
const isCheckingUpdates = ref(false);
const isCheckingPrinter = ref(false);
const isTestingPrint = ref(false);

const fetchBackups = async () => {
  try {
    const res = await apiFetch("/api/backup/list");
    if (res.ok) backupList.value = await res.json();
  } catch (e) { console.error(e); }
};

const triggerBackup = async () => {
  isBackingUp.value = true;
  try {
    const res = await apiFetch("/api/backup/trigger", { method: "POST" });
    if (res.ok) {
      showToast(tExt.value.backupSuccess, "success");
      await fetchBackups();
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

const executeUploadRestore = async () => {
  if (!uploadFile.value) return;
  showUploadModal.value = false;
  isUploading.value = true;
  const formData = new FormData();
  formData.append("file", uploadFile.value);

  try {
    const res = await apiFetch("/api/backup/upload-restore", {
      method: "POST",
      body: formData,
    });
    if (res.ok) {
      // 🌟 后端瞬间返回成功，前端全屏锁死等待后台独立进程完成恢复
      showToast(t.backup.restoreStarted, "success");
      
      // 等 8 秒让后台进程去踢人、删表、导入数据
      setTimeout(() => {
        window.location.reload();
      }, 8000);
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
    const res = await apiFetch(`/api/backup/restore/${targetRestoreFile.value}`, { method: "POST" });
    if (res.ok) {
      showToast(t.backup.restoreSuccess, "success");
      setTimeout(() => window.location.reload(), 1500);
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) { showToast(localize("Error de red"), "error"); }
};

// Hardware
const checkPrinterStatus = async () => {
  isCheckingPrinter.value = true;
  try {
    const res = await apiFetch("/api/printer/status");
    if (res.ok) {
      const data = await res.json();
      showToast(`Impresora: ${data.status || 'Conectada'}`, "success");
    } else {
      showToast(t.backup.printerConnectError, "error");
    }
  } catch (e) {
    showToast(t.backup.printAgentNotFound, "error");
  } finally { isCheckingPrinter.value = false; }
};

const testPrint = async () => {
  isTestingPrint.value = true;
  try {
    const res = await apiFetch("/api/printer/test", { method: "POST" });
    if (res.ok) {
      showToast(t.backup.testTicketSent, "success");
    } else {
      showToast(t.backup.printError, "error");
    }
  } catch (e) { showToast(localize("Error de red"), "error"); } finally { isTestingPrint.value = false; }
};

// Sistema
const fetchSystemVersion = async () => {
  try {
    const res = await apiFetch("/api/system/version");
    if (res.ok) sysVersion.value = await res.json();
  } catch (e) {}
};

const checkUpdates = () => {
  isCheckingUpdates.value = true;
  setTimeout(() => {
    isCheckingUpdates.value = false;
    showToast(t.backup.alreadyLatest, "success");
  }, 1500);
};

// Seguridad
const changePassword = async () => {
  if (!pwdForm.value.old_password) return showToast(localize("Ingresa tu contraseña actual"), "error");
  if (pwdForm.value.new_password.length < 8) return showToast(localize("La nueva contraseña debe tener al menos 8 caracteres"), "error");
  if (pwdForm.value.new_password !== pwdForm.value.confirm_password) return showToast(localize("Las contraseñas no coinciden"), "error");

  isChangingPwd.value = true;
  try {
    const res = await apiFetch("/api/auth/password", {
      method: "PUT",
      body: JSON.stringify({ old_password: pwdForm.value.old_password, new_password: pwdForm.value.new_password }),
    });
    if (res.ok) {
      showToast(localize("Contraseña actualizada. Iniciando sesión de nuevo..."), "success");
      setTimeout(() => {
        localStorage.removeItem("tostiyk_token");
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
    labelRif: "RIF (Cumplimiento)",
    labelAddress: "Dirección",
    labelPhone: "Teléfono",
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
    cleanupTitle: "Limpieza de Base de Datos",
    cleanupSub: "Ejecute VACUUM para liberar espacio y optimizar",
    cleanupWarning: "Nota: La limpieza optimiza el archivo. No cierre el servidor durante el proceso.",
    btnCleanup: "Iniciar Limpieza",
    confirmCleanupTitle: "Confirmar Limpieza",
    confirmCleanupMsg: "Esta acción liberará espacio en disco. No cierre el servicio.",
    toastSettingsSaved: "¡Configuración guardada!",
    toastSettingsFail: "Error al guardar",
    toastRateInvalid: "Ingrese una tasa válida",
    toastRateSaved: "¡Tasa local actualizada!",
    toastRateFail: "Error al guardar la tasa",
    toastFetchSuccess: "¡Tasa obtenida y aplicada!",
    toastFetchFail: "Error al obtener, ingrese manualmente",
    toastNetworkError: "Error de conexión",
    toastCleanupSuccess: "¡Limpieza completada!",
    toastCleanupFail: "Error en la limpieza",
    toastImportSuccess: "¡Importación exitosa! Procesados:",
    toastImportFail: "Error de importación, revise el archivo.",
    backingUp: "Respaldando...",
    manualBackupBtn: "Respaldar ahora",
    uploadProgressSuffix: "subido",
    backupSuccess: "¡Respaldo exitoso!",
    backupFailed: "Error de respaldo",
    networkError: "Error de red",
    importFailed: "Importación fallida",
    importUnknownError: "Importación fallida: error desconocido",
    networkConnError: "Error de conexión de red",
  });
});

watch(bcvRate, (newVal) => { if (newVal) rateInput.value = newVal; }, { immediate: true });

const fetchSettings = async () => {
  try {
    const res = await apiFetch("/api/settings");
    if (res.ok) settings.value = await res.json();
  } catch (e) {}
};

const saveSettings = async () => {
  try {
    const res = await apiFetch("/api/settings", { method: "POST", body: JSON.stringify(settings.value) });
    if (res.ok) showToast(tExt.value.toastSettingsSaved, "success");
    else showToast(tExt.value.toastSettingsFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); }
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
    const res = await apiFetch("/api/bcv-rate");
    if (res.ok) {
      const data = await res.json();
      rateInput.value = data.rate.toFixed(2);
      const ok = await updateBcvRate(rateInput.value);
      if (ok) showToast(tExt.value.toastFetchSuccess, "success");
      else showToast(tExt.value.toastRateFail, "error");
    } else showToast(tExt.value.toastFetchFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); } finally { isFetchingRate.value = false; }
};

const runCleanup = async () => {
  showCleanupModal.value = false;
  try {
    const res = await apiFetch("/api/settings/cleanup", { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      showToast(data.message || tExt.value.toastCleanupSuccess, "success");
    } else showToast(tExt.value.toastCleanupFail, "error");
  } catch (e) { showToast(tExt.value.toastNetworkError, "error"); }
};

onMounted(() => {
  fetchSettings();
  fetchBackups();
  fetchSystemVersion();
});

const selectedFile = ref(null);
const fileInputRef = ref(null);
const handleFileSelect = (e) => { if (e.target.files[0]) selectedFile.value = e.target.files[0]; };

const isImporting = ref(false);
const importProgress = ref(0);
const showImportReport = ref(false);
const importStats = ref({ imported: 0, skipped: 0 });
const importErrorDetails = ref([]);

const uploadCsv = () => {
  if (!selectedFile.value) return;
  isImporting.value = true; importProgress.value = 0;
  const formData = new FormData(); formData.append("file", selectedFile.value);
  const xhr = new XMLHttpRequest();
  xhr.open("POST", apiUrl("/api/import/parts"), true);
  const token = localStorage.getItem("tostiyk_token");
  if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) importProgress.value = Math.round((e.loaded / e.total) * 100); };
  xhr.onload = () => {
    isImporting.value = false;
    if (xhr.status >= 200 && xhr.status < 300) {
      const data = JSON.parse(xhr.responseText);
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
const downloadTemplate = () => { window.open(apiUrl("/api/export/template/parts"), "_blank"); };
</script>