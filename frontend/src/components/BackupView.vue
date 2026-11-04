<!-- src/components/BackupView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-12 relative">
    <!-- ==================== 第一层：页面大标题 ==================== -->
    <PageHeader
      :icon="Database"
      :title="'Mantenimiento y Respaldo'"
      :subtitle="'Configurar sistema, respaldos y optimización.'"
    />

    <!-- ==================== 一级导航 Tabs ==================== -->
    <div class="flex items-center gap-6 border-b border-line pb-px mt-2 mb-6">
      <button
        @click="activeTab = 'empresa'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'empresa'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Empresa
      </button>
      <button
        @click="activeTab = 'tasas'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'tasas'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Tasas BCV
      </button>
      <button
        @click="activeTab = 'respaldos'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'respaldos'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Respaldos
      </button>
      <button
        @click="activeTab = 'exportar'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'exportar'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Exportación
      </button>
    </div>

    <!-- ==================== 系统参数与汇率配置（全宽） ==================== -->
    <div
      v-if="activeTab === 'empresa'"
      class="bg-surface/80 /80 backdrop-blur-xl p-6 rounded-xl border border-line/80 shadow-sm space-y-5"
    >
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div
          class="w-10 h-10 rounded-xl bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 /30 text-amber-600 dark:text-amber-500 dark:text-amber-500 flex items-center justify-center font-bold text-lg shadow-sm"
        ></div>
        <div>
          <h3 class="font-bold text-primary text-base">
            {{ tExt.settingsTitle }}
          </h3>
          <p class="text-xs text-muted mt-0.5">
            {{ tExt.settingsSub }}
          </p>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-6 pt-1">
        <!-- 公司基础信息 -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="md:col-span-2">
            <label class="block text-xs font-bold text-muted mb-1.5">{{
              tExt.labelCompanyName
            }}</label>
            <input
              v-model="settings.company_name"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-amber-500 font-semibold transition-colors"
            />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5">{{
              tExt.labelRif
            }}</label>
            <input
              v-model="settings.rif"
              type="text"
              placeholder="J-31234567-8"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-amber-500 font-mono transition-colors"
            />
          </div>
          <div>
            <label class="block text-xs font-bold text-muted mb-1.5">{{
              tExt.labelPhone
            }}</label>
            <input
              v-model="settings.phone"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-amber-500 font-mono transition-colors"
            />
          </div>
          <div class="md:col-span-2">
            <label class="block text-xs font-bold text-muted mb-1.5">{{
              tExt.labelAddress
            }}</label>
            <input
              v-model="settings.address"
              type="text"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm outline-none focus:border-amber-500 transition-colors"
            />
          </div>
        </div>
      </div>
    </div>

    <div class="flex justify-end pt-2 border-t border-line">
      <button
        @click="saveSettings"
        class="bg-amber-600 hover:bg-amber-700 text-white px-6 py-2.5 rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer flex items-center gap-2"
      >
        {{ tExt.btnSaveSettings }}
      </button>
    </div>

    <!-- ==================== BCV 汇率配置（独立Tab） ==================== -->
    <div
      v-if="activeTab === 'tasas'"
      class="bg-surface/80 /80 backdrop-blur-xl p-6 rounded-xl border border-line/80 shadow-sm space-y-5 lg:col-span-2"
    >
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div
          class="w-10 h-10 rounded-xl bg-blue-50 /30 text-accent dark:text-accent flex items-center justify-center font-bold text-lg shadow-sm"
        >
          <TrendingUp :size="20" />
        </div>
        <div>
          <h3 class="font-bold text-primary text-base">
            Configuración de Tasa
          </h3>
          <p class="text-xs text-muted mt-0.5">
            Gestione la tasa de cambio local.
          </p>
        </div>
      </div>
      <div class="pt-1 max-w-xl">
        <!-- 汇率配置专区 -->
        <div
          class="bg-accent/10 dark:bg-accent/20 /20 p-5 rounded-xl border border-blue-100 /50 flex flex-col justify-between"
        >
          <div>
            <div class="flex items-center justify-between mb-3">
              <label class="block text-sm font-black text-blue-900">{{
                tExt.rateTitle
              }}</label>
              <span
                class="bg-blue-100 text-accent dark:text-accent px-2.5 py-1 rounded-lg text-[10px] font-bold tracking-wider uppercase"
                >{{ tExt.offlineMode }}</span
              >
            </div>
            <p
              class="text-xs text-accent/80 dark:text-accent/80 mb-4 leading-relaxed"
            >
              {{ tExt.rateDesc }}
            </p>
            <div class="flex items-center gap-3">
              <div class="relative flex-1">
                <span
                  class="absolute left-4 top-3 text-sm font-bold text-blue-500"
                  >Bs.</span
                >
                <input
                  v-model.number="rateInput"
                  type="number"
                  step="0.01"
                  class="w-full bg-surface border border-blue-200 rounded-xl pl-12 pr-4 py-2.5 text-lg outline-none focus:border-accent font-black font-mono text-blue-900 transition-colors"
                />
              </div>
              <div class="text-xs font-bold text-muted">
                / 1 USD
              </div>
            </div>
          </div>

          <div class="flex gap-2 mt-4 pt-4 border-t border-blue-100 /50">
            <button
              @click="saveRate"
              class="flex-1 bg-accent hover:bg-accent-hover text-white py-2.5 rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer"
            >
              {{ tExt.btnSaveRate }}
            </button>
            <button
              @click="autoFetchRate"
              :disabled="isFetchingRate"
              class="bg-surface hover:bg-accent/10 dark:bg-accent/20 hover:bg-surface-raised text-accent dark:text-accent dark:text-accent border border-blue-200 py-2.5 px-4 rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <span v-if="isFetchingRate">⏳ {{ tExt.fetching }}</span>
              <span v-else>{{ tExt.btnFetchOnline }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== 2x2 网格：数据维护区 ==================== -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <!-- 模块 1：自动备份系统 -->
      <div
        v-if="activeTab === 'respaldos'"
        class="bg-surface/80 /80 backdrop-blur-xl p-6 rounded-xl border border-line/80 shadow-sm space-y-5 lg:col-span-2"
      >
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div
            class="w-10 h-10 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 /30 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 flex items-center justify-center font-bold text-lg shadow-sm"
          >
            <ShieldCheck :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-primary text-base">
              {{ "Sistema de respaldo" }}
            </h3>
            <p class="text-xs text-muted mt-0.5">
              {{ "Respaldo automático cada 24h" }}
            </p>
          </div>
        </div>

        <div class="flex justify-between items-center">
          <p class="text-xs text-muted">
            {{ "Se conservan 30 días de respaldo" }}
          </p>
          <button
            @click="triggerBackup"
            :disabled="isBackingUp"
            class="px-4 py-2 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-colors cursor-pointer disabled:opacity-50"
          >
            {{ isBackingUp ? tExt.backingUp : tExt.manualBackupBtn }}
          </button>
        </div>

        <div class="space-y-2 max-h-48 overflow-y-auto custom-scrollbar pr-2">
          <div
            v-for="bf in backupList"
            :key="bf.filename"
            class="flex items-center justify-between bg-surface-raised p-3 rounded-xl border border-line hover:bg-surface-muted hover:bg-surface-raised transition-colors"
          >
            <div>
              <p class="font-mono text-xs font-bold text-primary">
                {{ bf.filename }}
              </p>
              <p class="text-[10px] text-muted mt-1">
                {{ bf.created_at }} | {{ bf.size_mb }} MB
              </p>
            </div>
            <button
              @click="downloadBackup(bf.filename)"
              class="text-xs text-accent dark:text-accent dark:text-accent hover:text-blue-800 font-bold px-2 py-1 bg-accent/10 dark:bg-accent/20 /30 hover:bg-blue-100 rounded-lg transition-colors cursor-pointer"
            >
              {{ "Descargar" }}
            </button>
          </div>
          <div
            v-if="backupList.length === 0"
            class="text-center py-6 text-muted text-xs"
          >
            {{ "Sin copias de seguridad" }}
          </div>
        </div>
      </div>

      <!-- 模块 2：数据导出与备份 -->
      <div
        v-if="activeTab === 'exportar'"
        class="bg-surface/80 /80 backdrop-blur-xl p-6 rounded-xl border border-line/80 shadow-sm space-y-5"
      >
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div
            class="w-10 h-10 rounded-xl bg-accent/10 dark:bg-accent/20 /30 text-accent dark:text-accent dark:text-accent flex items-center justify-center font-bold text-lg shadow-sm"
          ></div>
          <div>
            <h3 class="font-bold text-primary text-base">
              {{ tExt.exportTitle }}
            </h3>
            <p class="text-xs text-muted mt-0.5">
              {{ tExt.exportSub }}
            </p>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            @click="$emit('export-parts')"
            class="bg-surface-raised hover:bg-surface-muted hover:bg-surface-raised border border-line text-primary py-3.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 transition-all cursor-pointer"
          >
            <FileSpreadsheet :size="16" /> {{ tExt.btnExportParts }}
          </button>
          <button
            @click="$emit('export-clients')"
            class="bg-surface-raised hover:bg-surface-muted hover:bg-surface-raised border border-line text-primary py-3.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 transition-all cursor-pointer"
          >
            <FileSpreadsheet :size="16" /> {{ tExt.btnExportClients }}
          </button>
        </div>

        <button
          @click="$emit('download-db')"
          class="w-full bg-slate-900 hover:bg-slate-800 hover:bg-surface-raised text-white py-3.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 shadow-md transition-all cursor-pointer mt-2"
        >
          {{ tExt.btnDownloadDb }}
        </button>
      </div>

      <!-- 模块 3：批量导入商品 -->
      <div
        v-if="activeTab === 'exportar'"
        class="bg-surface/80 /80 backdrop-blur-xl p-6 rounded-xl border border-line/80 shadow-sm space-y-4"
      >
        <div class="flex items-center gap-3 border-b border-line pb-4">
          <div
            class="w-10 h-10 rounded-xl bg-indigo-50 dark:bg-indigo-950/30 dark:bg-indigo-950/30 /30 text-indigo-600 dark:text-indigo-400 dark:text-indigo-400 flex items-center justify-center font-bold text-lg shadow-sm"
          ></div>
          <div>
            <h3 class="font-bold text-primary text-base">
              {{ tExt.importTitle }}
            </h3>
            <p class="text-xs text-muted mt-0.5">
              {{ tExt.importSub }}
            </p>
          </div>
        </div>

        <div class="flex gap-2">
          <button
            @click="downloadTemplate"
            class="flex-1 bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 /30 hover:bg-emerald-100 text-emerald-700 dark:text-emerald-400 border border-emerald-200 py-2.5 rounded-xl text-xs font-bold flex items-center justify-center gap-2 transition-all cursor-pointer"
          >
            {{ tExt.btnDownloadTemplate }}
          </button>
        </div>

        <div
          class="border-2 border-dashed border-line rounded-xl p-4 text-center hover:bg-surface-raised hover:bg-surface-raised transition-colors"
        >
          <input
            type="file"
            ref="fileInputRef"
            accept=".csv, .xlsx, .xls"
            @change="handleFileSelect"
            class="w-full text-xs text-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-accent/10 dark:bg-accent/20 dark:file:bg-slate-700 file:text-accent dark:text-accent dark:file:text-blue-300 hover:file:bg-blue-100 cursor-pointer"
          />
          <p class="text-[11px] text-muted mt-2">
            {{ tExt.fileHint }}
          </p>
        </div>

        <button
          v-if="selectedFile"
          @click="uploadCsv"
          class="w-full bg-indigo-600 hover:bg-indigo-700 text-white py-3 rounded-xl text-xs font-bold shadow-md transition-all flex items-center justify-center gap-2 cursor-pointer mt-2"
        >
          {{ tExt.btnConfirmImport }} ({{ selectedFile.name }})
        </button>
      </div>

      <!-- 模块 4：数据库清理与优化 -->
      <div
        v-if="activeTab === 'empresa'"
        class="bg-surface/80 /80 backdrop-blur-xl p-6 rounded-xl border border-rose-200/60 /50 shadow-sm space-y-4 lg:col-span-2"
      >
        <div class="flex items-center gap-3 border-b border-rose-100 /50 pb-4">
          <div
            class="w-10 h-10 rounded-xl bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 /30 text-rose-600 dark:text-rose-400 dark:text-rose-400 flex items-center justify-center font-bold text-lg shadow-sm"
          >
            <Eraser :size="20" />
          </div>
          <div>
            <h3 class="font-bold text-rose-800 text-base">
              {{ tExt.cleanupTitle }}
            </h3>
            <p class="text-xs text-rose-500/80 /80 mt-0.5">
              {{ tExt.cleanupSub }}
            </p>
          </div>
        </div>

        <div
          class="bg-rose-50/50 dark:bg-rose-950/20 dark:bg-rose-950/20 /20 p-4 rounded-xl border border-rose-100 /50 flex-1"
        >
          <p class="text-[11px] text-rose-700 leading-relaxed font-medium">
            {{ tExt.cleanupWarning }}
          </p>
        </div>

        <button
          @click="showCleanupModal = true"
          class="w-full bg-rose-600 hover:bg-rose-700 text-white py-3.5 rounded-xl text-xs font-bold shadow-sm transition-all shrink-0 cursor-pointer mt-auto"
        >
          {{ tExt.btnCleanup }}
        </button>
      </div>
    </div>

    <!-- 通知提示浮窗 -->
    <transition name="fade">
      <div
        v-if="toast.show"
        class="fixed bottom-8 right-8 z-50 flex items-center gap-3 bg-slate-900 text-white px-5 py-3.5 rounded-xl shadow-2xl border border-slate-800"
      >
        <span class="text-lg">{{ toast.icon }}</span>
        <span class="text-xs font-bold">{{ toast.message }}</span>
      </div>
    </transition>

    <!-- 统一确认弹窗 -->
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

    <!-- 导入进度遮罩 -->
    <div
      v-if="isImporting"
      class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 flex flex-col items-center justify-center"
    >
      <div
        class="bg-surface p-8 rounded-xl shadow-2xl w-96 text-center space-y-4"
      >
        <div class="text-4xl animate-bounce"></div>
        <h3 class="font-bold text-lg">{{ "Subiendo y analizando datos" }}</h3>
        <div class="w-full bg-surface-muted rounded-full h-4 overflow-hidden">
          <div
            class="bg-indigo-600 h-4 rounded-full transition-all duration-300"
            :style="{ width: importProgress + '%' }"
          ></div>
        </div>
        <p class="text-sm text-muted">
          {{ importProgress }}% {{ tExt.uploadProgressSuffix }}
        </p>
      </div>
    </div>

    <!-- 导入结果报告弹窗 -->
    <div
      v-if="showImportReport"
      class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm z-50 flex items-center justify-center p-4"
    >
      <div
        class="bg-surface p-6 rounded-xl shadow-2xl max-w-lg w-full space-y-4"
      >
        <h3 class="font-bold text-lg flex items-center gap-2">
          <span>{{ importStats.imported > 0 ? "" : "" }}</span
          >{{ "Reporte de importación" }}
        </h3>

        <div class="grid grid-cols-2 gap-4">
          <div class="bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 /20 p-4 rounded-xl text-center">
            <p class="text-xs text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 font-bold">
              {{ "Importado con éxito" }}
            </p>
            <p class="text-2xl font-black text-emerald-700 dark:text-emerald-400">
              {{ importStats.imported }}
            </p>
          </div>
          <div class="bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 /20 p-4 rounded-xl text-center">
            <p class="text-xs text-rose-600 dark:text-rose-400 dark:text-rose-400 font-bold">
              {{ "Omitidos / Fallidos" }}
            </p>
            <p class="text-2xl font-black text-rose-700">
              {{ importStats.skipped }}
            </p>
          </div>
        </div>

        <div v-if="importErrorDetails.length > 0" class="space-y-2">
          <p class="text-xs font-bold text-muted">
            {{ "Detalles del error (máx. 5):" }}
          </p>
          <ul
            class="text-xs text-rose-500 dark:text-rose-400 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 /20 p-3 rounded-xl max-h-32 overflow-y-auto"
          >
            <li v-for="(err, i) in importErrorDetails" :key="i" class="mb-1">
              {{ err }}
            </li>
          </ul>
        </div>

        <button
          @click="closeImportReport"
          class="w-full bg-slate-900 hover:bg-slate-800 hover:bg-surface-raised text-white py-3 rounded-xl font-bold transition-all cursor-pointer"
        >
          {{ "Entendido" }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
const activeTab = ref("empresa");

import { ref, onMounted, reactive, computed, watch } from "vue";
import {
  FileSpreadsheet,
  Package,
  AlertTriangle,
  Settings,
  XCircle,
  Rocket,
  Download,
  CheckCircle2,
  Zap,
  Database,
  ShieldCheck,
  Eraser,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";
import { useI18n } from "../composables/useI18n";
import { apiFetch, apiUrl } from "../utils/api";
import { apiDownload } from "../utils/download";
import { useInventory } from "../composables/useInventory";
import ConfirmDialog from "./ConfirmDialog.vue";

defineEmits(["export-parts", "export-clients", "download-db"]);
const { t } = useI18n();

const { bcvRate, updateBcvRate } = useInventory();
const rateInput = ref(36.5);
const isFetchingRate = ref(false);

const settings = ref({
  company_name: "",
  rif: "",
  address: "",
  phone: "",
  email: "",
});

const showCleanupModal = ref(false);

const backupList = ref([]);
const isBackingUp = ref(false);

const fetchBackups = async () => {
  try {
    const res = await apiFetch("/api/backup/list");
    if (res.ok) {
      backupList.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
};

const triggerBackup = async () => {
  isBackingUp.value = true;
  try {
    const res = await apiFetch("/api/backup/trigger", { method: "POST" });
    if (res.ok) {
      showToast(tExt.value.backupSuccess, "¡Éxito!");
      await fetchBackups();
    } else {
      showToast(tExt.value.backupFailed, "");
    }
  } catch (e) {
    showToast(tExt.value.networkError, "");
  } finally {
    isBackingUp.value = false;
  }
};

const downloadBackup = (filename) => {
  apiDownload(`/api/backup/download/${filename}`, filename);
};

const tExt = computed(() => {
  return {
    settingsTitle: "Configuración de Empresa",
    settingsSub: "Configure la información en PDF y la tasa BCV",
    labelCompanyName: "Nombre de la Empresa",
    labelRif: "RIF (Cumplimiento)",
    labelAddress: "Dirección",
    labelPhone: "Teléfono",

    rateTitle: "Configuración de Tasa BCV",
    offlineMode: "Modo Offline",
    rateDesc:
      "Configure la tasa local de BCV. Se usará para todas las ventas y finanzas.",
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
    cleanupWarning:
      "Nota: La limpieza optimiza el archivo. No cierre el servidor durante el proceso.",
    btnCleanup: "Iniciar Limpieza",
    confirmCleanupTitle: "Confirmar Limpieza",
    confirmCleanupMsg:
      "Esta acción liberará espacio en disco. No cierre el servicio.",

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
    backupFailed: "Error de respaldo, verifique la base de datos",
    networkError: "Error de red",
    importFailed: "Importación fallida",
    importUnknownError: "Importación fallida: error desconocido",
    networkConnError: "Error de conexión de red",
  };
});

const toast = reactive({
  show: false,
  message: "",
  icon: "¡Éxito!",
});

const showToast = (msg, icon = "¡Éxito!") => {
  toast.message = msg;
  toast.icon = icon;
  toast.show = true;
  setTimeout(() => {
    toast.show = false;
  }, 3000);
};

watch(
  bcvRate,
  (newVal) => {
    if (newVal) rateInput.value = newVal;
  },
  { immediate: true },
);

const fetchSettings = async () => {
  try {
    const res = await apiFetch("/api/settings");
    if (res.ok) {
      settings.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
};

const saveSettings = async () => {
  try {
    const res = await apiFetch("/api/settings", {
      method: "POST",
      body: JSON.stringify(settings.value),
    });
    if (res.ok) {
      showToast(tExt.value.toastSettingsSaved, "¡Éxito!");
    } else {
      const errData = await res.json().catch(() => ({}));
      showToast(
        `${tExt.value.toastSettingsFail}: ${errData.detail || res.statusText}`,
        "",
      );
    }
  } catch (e) {
    console.error(e);
    showToast(tExt.value.toastNetworkError, "");
  }
};

const saveRate = async () => {
  const val = parseFloat(rateInput.value);
  if (isNaN(val) || val <= 0) {
    showToast(tExt.value.toastRateInvalid, "❌");
    return;
  }
  const ok = await updateBcvRate(val);
  if (ok) {
    showToast(tExt.value.toastRateSaved, "💱");
  } else {
    showToast(tExt.value.toastRateFail, "❌");
  }
};

const autoFetchRate = async () => {
  isFetchingRate.value = true;
  try {
    const res = await apiFetch("/api/bcv-rate");
    if (res.ok) {
      const data = await res.json();
      const newRate = data.rate.toFixed(2);
      rateInput.value = newRate;

      const ok = await updateBcvRate(newRate);
      if (ok) {
        showToast(tExt.value.toastFetchSuccess, "🌐");
      } else {
        showToast(tExt.value.toastRateFail, "");
      }
    } else {
      showToast(tExt.value.toastFetchFail, "");
    }
  } catch (e) {
    showToast(tExt.value.toastNetworkError, "");
  } finally {
    isFetchingRate.value = false;
  }
};

const runCleanup = async () => {
  showCleanupModal.value = false;
  try {
    const res = await apiFetch("/api/settings/cleanup", {
      method: "POST",
    });
    if (res.ok) {
      const data = await res.json();
      showToast(data.message || tExt.value.toastCleanupSuccess, "");
    } else {
      showToast(tExt.value.toastCleanupFail, "");
    }
  } catch (e) {
    console.error(e);
    showToast(tExt.value.toastNetworkError, "");
  }
};

onMounted(() => {
  fetchSettings();
  fetchBackups();
});

const selectedFile = ref(null);
const fileInputRef = ref(null);

const handleFileSelect = (e) => {
  const file = e.target.files[0];
  if (file) {
    selectedFile.value = file;
  }
};

const uploadCsv = () => {
  if (!selectedFile.value) return;

  isImporting.value = true;
  importProgress.value = 0;

  const formData = new FormData();
  formData.append("file", selectedFile.value);

  const xhr = new XMLHttpRequest();
  xhr.open("POST", apiUrl("/api/import/parts"), true);

  const token = localStorage.getItem("tostiyk_token");
  if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

  xhr.upload.onprogress = (e) => {
    if (e.lengthComputable) {
      importProgress.value = Math.round((e.loaded / e.total) * 100);
    }
  };

  xhr.onload = () => {
    isImporting.value = false;

    if (xhr.status >= 200 && xhr.status < 300) {
      const data = JSON.parse(xhr.responseText);

      importStats.value = {
        imported: data.imported_count,
        skipped: data.skipped_count,
      };
      importErrorDetails.value = data.errors || [];
      showImportReport.value = true;

      if (data.imported_count > 0) {
        selectedFile.value = null;
        if (fileInputRef.value) fileInputRef.value.value = "";
      }
    } else {
      try {
        const data = JSON.parse(xhr.responseText);
        showToast(`${tExt.value.importFailed}: ${data.detail}`, "");
      } catch (e) {
        showToast(tExt.value.importUnknownError, "");
      }
    }
  };

  xhr.onerror = () => {
    isImporting.value = false;
    showToast(tExt.value.networkConnError, "");
  };

  xhr.send(formData);
};

const isImporting = ref(false);
const importProgress = ref(0);
const showImportReport = ref(false);
const importStats = ref({ imported: 0, skipped: 0 });
const importErrorDetails = ref([]);

const closeImportReport = () => {
  showImportReport.value = false;
};

const downloadTemplate = () => {
  window.open(apiUrl("/api/export/template/parts"), "_blank");
};
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(10px);
}
</style>
