<template>
  <div class="min-h-full bg-surface-raised">
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-2 border-b border-line bg-surface-raised px-3 pb-2 pt-2.5">
      <MobilePageHeader :title="labels.title" :icon="Settings">
        <template #leading>
          <MobileIconButton :aria-label="$tv('Volver')" @click="backHome">
            <ArrowLeft :size="18" />
          </MobileIconButton>
        </template>
      </MobilePageHeader>
      <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" />
    </header>
    </Teleport>

    <div class="space-y-3 px-3 pt-2.5">
      <!-- 用户信息卡片 -->
      <section class="flex items-center gap-3 rounded-xl border border-line bg-surface p-3 shadow-sm">
        <div class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-gradient-to-tr from-accent to-accent-hover text-lg font-black text-white shadow-sm">
          {{ userInitial }}
        </div>
        <div class="min-w-0">
          <h2 class="truncate text-base font-bold text-primary">
            {{ currentUserObj?.username || labels.unknown }}
          </h2>
          <p class="mt-0.5 truncate text-[11px] font-bold uppercase tracking-wide text-accent">
            {{ roleLabel }}
          </p>
        </div>
      </section>

      <!-- 偏好设置 -->
      <section>
        <MobileSectionTitle :title="labels.preferences" class="mb-2" />
        <div class="overflow-hidden rounded-xl border border-line bg-surface">
          <!-- 深色模式开关 -->
          <div class="flex items-center justify-between border-b border-line/60 p-3">
            <div class="flex items-center gap-3">
              <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent">
                <Moon v-if="isDark" :size="16" />
                <Sun v-else :size="16" />
              </div>
              <span class="text-sm font-semibold text-primary">{{ labels.darkMode }}</span>
            </div>
            <button
              type="button"
              role="switch"
              :aria-checked="isDark"
              :aria-label="labels.darkMode"
              @click="setTheme(isDark ? 'light' : 'dark')"
              data-testid="mobile-theme-toggle"
              class="relative -m-2 inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
            >
              <span
                class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200"
                :class="isDark ? 'bg-accent' : 'bg-surface-muted'"
              >
                <span data-ui-allow-bg-white class="inline-block h-5 w-5 shrink-0 transform rounded-full bg-white shadow-sm ring-1 ring-black/5 transition-transform duration-200"
                  :class="isDark ? 'translate-x-[22px]' : 'translate-x-[2px]'"
                />
              </span>
            </button>
          </div>

          <!-- 语言 -->
          <div class="border-b border-line/60 p-3">
            <div class="mb-2 flex items-center gap-3">
              <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-muted text-secondary">
                <Globe :size="16" />
              </div>
              <span class="text-sm font-semibold text-primary">{{ $tv("Idioma") }}</span>
            </div>
            <MobileSegment
              :model-value="currentLang"
              :options="langOptions"
              @update:model-value="setLanguage"
            />
          </div>

          <!-- 修改密码 -->
          <button
            v-if="!isReadonly"
            type="button"
            @click="showChangePwd = true"
            class="flex w-full items-center justify-between p-3 text-left transition-colors active:bg-surface-muted"
          >
            <span class="flex items-center gap-3">
              <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-surface-muted text-secondary">
                <KeyRound :size="16" />
              </span>
              <span class="text-sm font-semibold text-primary">{{ $tv("Cambiar Contraseña") }}</span>
            </span>
            <ChevronRight :size="16" class="shrink-0 text-muted" />
          </button>
        </div>
      </section>

      <!-- 多门店管理入口 -->
      <section v-if="canManageStores || canViewAccounting">
        <MobileSectionTitle :title="labels.multiStore" class="mb-2" />
        <div class="overflow-hidden rounded-xl border border-line bg-surface">
          <button
            v-if="canManageStores"
            type="button"
            class="flex w-full items-center justify-between border-b border-line/60 p-3 text-left active:bg-surface-muted"
            data-testid="mobile-settings-stores"
            @click="storesSheetOpen = true"
          >
            <span class="flex items-center gap-3">
              <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent">
                <StoreIcon :size="16" />
              </span>
              <span class="text-sm font-semibold text-primary">{{ $tv("Tiendas y almacenes") }}</span>
            </span>
            <ChevronRight :size="16" class="shrink-0 text-muted" />
          </button>
          <button
            v-if="canViewAccounting"
            type="button"
            class="flex w-full items-center justify-between p-3 text-left active:bg-surface-muted"
            data-testid="mobile-settings-tax-books"
            @click="taxBooksSheetOpen = true"
          >
            <span class="flex items-center gap-3">
              <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent">
                <BookOpen :size="16" />
              </span>
              <span class="text-sm font-semibold text-primary">{{ $tv("Libros fiscales") }}</span>
            </span>
            <ChevronRight :size="16" class="shrink-0 text-muted" />
          </button>
        </div>
      </section>

      <!-- 手机现金台账：只统计老板本人收的现金，不含钱箱 -->
      <section v-if="canPay && !isReadonly">
        <MobileSectionTitle :title="labels.myCash" class="mb-2">
          <template #right>
            <MobileButton variant="ghost" size="sm" class="-mr-2" @click="openCashLedger">
              {{ labels.viewDetail }}
            </MobileButton>
          </template>
        </MobileSectionTitle>
        <div class="rounded-xl border border-line bg-surface p-3 shadow-xs">
          <div class="grid grid-cols-2 gap-3">
            <div class="min-w-0">
              <p class="text-[10px] font-bold uppercase tracking-wider text-muted">USD</p>
              <p class="mt-1 truncate font-mono text-xl font-black tabular-nums text-success">{{ formatMoney(cashLedger.usd_total || 0) }}</p>
            </div>
            <div class="min-w-0 border-l border-line pl-3">
              <p class="text-[10px] font-bold uppercase tracking-wider text-muted">Bs</p>
              <p class="mt-1 truncate font-mono text-xl font-black tabular-nums text-primary">{{ formatBsAmount(cashLedger.bs_total || 0) }}</p>
            </div>
          </div>
          <p class="mt-2 text-[10px] text-muted">{{ labels.cashHint }}</p>
        </div>
      </section>

      <!-- 数据与文件：与 PC 导出中心同一批后端导出接口 -->
      <section v-if="canDownloadBackup || canDownloadTemplate">
        <MobileSectionTitle :title="labels.dataSection" class="mb-2" />
        <p
          v-if="!isMobileOnline"
          data-testid="settings-download-offline"
          class="mb-2 flex items-start gap-1.5 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold text-warning-dark"
        >
          <WifiOff :size="14" class="mt-0.5 shrink-0" />
          {{ $tv("Sin conexión: la descarga requiere conexión.") }}
        </p>
        <div class="overflow-hidden rounded-xl border border-line bg-surface">
          <button
            v-if="canDownloadBackup"
            type="button"
            :disabled="dataDownloading === 'backup' || !isMobileOnline"
            data-testid="mobile-download-backup"
            class="flex w-full items-center justify-between gap-3 p-3 text-left transition-colors active:bg-surface-muted disabled:opacity-60"
            :class="canDownloadTemplate ? 'border-b border-line/60' : ''"
            @click="downloadBackup"
          >
            <span class="flex min-w-0 items-center gap-3">
              <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
                <Database :size="16" />
              </span>
              <span class="min-w-0">
                <span class="block text-sm font-semibold text-primary">{{ labels.downloadBackup }}</span>
                <span class="mt-0.5 block text-[11px] leading-snug text-muted">{{ labels.downloadBackupHint }}</span>
              </span>
            </span>
            <Download :size="16" class="shrink-0 text-muted" />
          </button>
          <button
            v-if="canDownloadTemplate"
            type="button"
            :disabled="dataDownloading === 'template' || !isMobileOnline"
            data-testid="mobile-download-import-template"
            class="flex w-full items-center justify-between gap-3 p-3 text-left transition-colors active:bg-surface-muted disabled:opacity-60"
            @click="downloadTemplate"
          >
            <span class="flex min-w-0 items-center gap-3">
              <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-muted text-secondary">
                <FileSpreadsheet :size="16" />
              </span>
              <span class="min-w-0">
                <span class="block text-sm font-semibold text-primary">{{ labels.downloadTemplate }}</span>
                <span class="mt-0.5 block text-[11px] leading-snug text-muted">{{ labels.downloadTemplateHint }}</span>
              </span>
            </span>
            <Download :size="16" class="shrink-0 text-muted" />
          </button>
        </div>
      </section>

      <!-- 退出登录 -->
      <div class="pt-1">
        <MobileButton variant="danger" block @click="showLogoutConfirm = true">
          <LogOut :size="18" />
          {{ labels.logout }}
        </MobileButton>
      </div>

      <!-- 系统版本（移入根 div 内，避免多根节点） -->
      <p class="pb-2 pt-4 text-center font-mono text-[10px] text-muted">
        NOVA POS · v{{ serverVersion }}
      </p>
    </div>

    <!-- 修改密码：移动端全屏表单 -->
    <MobileChangePasswordSheet :open="showChangePwd" @close="showChangePwd = false" />

    <MobileStoresSheet :open="storesSheetOpen" @close="storesSheetOpen = false" />

    <MobileTaxBooksSheet :open="taxBooksSheetOpen" @close="taxBooksSheetOpen = false" />

    <MobileConfirmDialog
      :visible="showLogoutConfirm"
      :title="$tv('¿Cerrar sesión?')"
      :message="$tv('Se cerrará la sesión en este dispositivo.')"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Cerrar Sesión')"
      danger
      @cancel="showLogoutConfirm = false"
      @confirm="confirmLogout"
    />

    <!-- 我的现金收款明细 -->
    <MobileDetailSheet
      :open="showCashLedger"
      :title="labels.myCash"
      body-class="space-y-3 px-4 py-4"
      @close="showCashLedger = false"
    >
      <p class="text-[10px] leading-snug text-muted">{{ labels.cashHint }}</p>
      <div v-if="cashLoading && cashLedger.entries.length === 0" class="flex flex-col items-center gap-2 py-10 text-muted">
        <Loader2 :size="20" class="animate-spin" />
        <span class="text-xs font-semibold">{{ $tv("Cargando...") }}</span>
      </div>
      <div
        v-else-if="cashError && cashLedger.entries.length === 0"
        data-testid="cash-ledger-error"
        class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-4 text-center"
      >
        <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" :disabled="cashLoading" @click="loadCashLedger">
          <RotateCcw :size="14" />
          {{ $tv("Reintentar") }}
        </MobileButton>
      </div>
      <MobileEmpty v-else-if="cashLedger.entries.length === 0" :text="labels.noCash" />
      <template v-else>
        <div
          v-if="cashError || cashStale"
          data-testid="cash-ledger-stale"
          class="flex items-center justify-between gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold text-warning-dark"
        >
          <span class="flex min-w-0 items-start gap-1.5">
            <WifiOff :size="14" class="mt-0.5 shrink-0" />
            <span>{{ cashError ? $tv("No se pudo actualizar. Mostrando datos anteriores.") : $tv("Sin conexión: mostrando datos guardados.") }}</span>
          </span>
          <button
            v-if="cashError"
            type="button"
            :disabled="cashLoading"
            class="shrink-0 font-bold text-accent underline disabled:opacity-60"
            @click="loadCashLedger"
          >
            {{ $tv("Reintentar") }}
          </button>
        </div>
        <div v-if="cashLoading" class="flex items-center justify-center gap-2 py-1 text-[11px] font-semibold text-muted">
          <Loader2 :size="14" class="animate-spin" />
          {{ $tv("Cargando...") }}
        </div>
        <div
          v-for="entry in cashLedger.entries"
          :key="entry.id"
          class="flex items-center justify-between rounded-xl border p-3"
          :class="entry.voided ? 'border-danger/25 bg-danger/5 opacity-80' : 'border-line bg-surface'"
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-1.5">
              <p
                class="truncate text-xs font-bold"
                :class="entry.voided ? 'text-muted line-through' : 'text-primary'"
              >{{ entry.client_name }}</p>
              <MobileBadge v-if="entry.voided" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
            </div>
            <p class="mt-1 font-mono text-[10px] text-muted">{{ formatMobileDateTime(entry.timestamp, currentLang) }}</p>
            <p v-if="entry.receipt_no" class="mt-0.5 font-mono text-[10px] font-bold text-accent">{{ entry.receipt_no }}</p>
            <p v-if="entry.void_reason" class="mt-0.5 break-words text-[10px] text-danger">
              {{ $tv("Motivo") }}: {{ entry.void_reason }}
            </p>
          </div>
          <div class="shrink-0 text-right">
            <p
              class="font-mono text-sm font-black tabular-nums"
              :class="entry.voided ? 'text-muted line-through' : entry.currency === 'BS' ? 'text-primary' : 'text-success'"
            >
              {{ entry.currency === 'BS' ? formatBsAmount(entry.amount) : formatMoney(entry.amount) }}
            </p>
            <p class="text-[10px] text-muted" :class="entry.voided ? 'line-through' : ''">{{ formatMoney(entry.amount_usd) }}</p>
          </div>
        </div>
      </template>
    </MobileDetailSheet>
  </div>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted, onActivated, onDeactivated } from "vue";
import { ArrowLeft, Moon, Sun, LogOut, Settings, KeyRound, ChevronRight, Globe, Store as StoreIcon, BookOpen, Database, FileSpreadsheet, Download, Loader2, RotateCcw, WifiOff } from "lucide-vue-next";
import { useI18n, localize, localizeReactive } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme";
import { useAppVersion } from "../composables/useAppVersion";
import { useAuth } from "../composables/useAuth";
import { useCapabilities } from "../composables/useCapabilities";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import { defineMobileAsyncSheet } from "./ui/asyncSheet";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { formatBsAmount, formatMoney } from "../utils/money";
import MobileButton from "./ui/MobileButton.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import { formatMobileDateTime } from "./dateFormat";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
const MobileChangePasswordSheet = defineMobileAsyncSheet(() => import("./MobileChangePasswordSheet.vue"));
const MobileStoresSheet = defineMobileAsyncSheet(() => import("./MobileStoresSheet.vue"));
const MobileTaxBooksSheet = defineMobileAsyncSheet(() => import("./MobileTaxBooksSheet.vue"));

// 视图级文案：localizeReactive 按当前语言翻译，未收录的 key 回退原文
const labels = localizeReactive({
  title: "Mi Perfil",
  preferences: "Preferencias",
  darkMode: "Modo Oscuro",
  logout: "Cerrar Sesión",
  unknown: "Desconocido",
  staff: "Empleado",
  superAdmin: "Superadministrador",
  admin: "Administrador",
  manager: "Gerente",
  cashier: "Cajero",
  warehouse: "Almacén",
  accountant: "Contador",
  myCash: "Mis cobros en efectivo",
  viewDetail: "Ver detalle",
  cashHint: "Solo efectivo recibido por el propietario; no entra a la caja.",
  noCash: "Todavía no hay cobros en efectivo.",
  dataSection: "Datos y archivo",
  downloadBackup: "Descargar copia de seguridad",
  downloadBackupHint: "Copia completa de la base de datos (solo administradores).",
  downloadTemplate: "Descargar plantilla de importación",
  downloadTemplateHint: "Plantilla Excel para importar productos.",
  multiStore: "Multi-tienda",
})

const { isDark, setTheme } = useTheme();
const { currentUserObj, handleLogout } = useAuth();
const { readonly: isReadonly } = useCapabilities();
const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const { downloadDatabaseBackup, downloadPartsTemplate } = useExports();
const canDownloadBackup = computed(() =>
  ["super_admin", "admin"].includes(currentUserObj.value?.role || ""),
);
const canDownloadTemplate = computed(
  () => hasPermission("settings:manage") || hasPermission("parts:manage"),
);
const dataDownloading = ref("");

const runDataDownload = async (kind) => {
  if (dataDownloading.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: la descarga requiere conexión."), "error");
    return;
  }
  dataDownloading.value = kind;
  try {
    const ok =
      kind === "backup"
        ? await downloadDatabaseBackup()
        : await downloadPartsTemplate();
    if (ok) showToast(localize("Lista descargada"), "success");
    else showToast(localize("Error de descarga"), "error");
  } catch (error) {
    showToast(localize("Error de descarga"), "error");
  } finally {
    dataDownloading.value = "";
  }
};
const downloadBackup = () => runDataDownload("backup");
const downloadTemplate = () => runDataDownload("template");
const canManageStores = computed(() => hasPermission("settings:manage"));
const canViewAccounting = computed(() => hasPermission("accounting:view"));
const storesSheetOpen = ref(false);
const taxBooksSheetOpen = ref(false);
const userInitial = computed(() =>
  (currentUserObj.value?.username || "?").trim().slice(0, 1).toUpperCase() || "?",
);
const backHome = () => {
  window.dispatchEvent(new CustomEvent("switch-mobile-tab", { detail: "home" }));
};

const roleLabel = computed(() => {
  const role = currentUserObj.value?.role;
  const map = {
    super_admin: labels.superAdmin,
    admin: labels.admin,
    manager: labels.manager,
    cashier: labels.cashier,
    warehouse: labels.warehouse,
    accountant: labels.accountant,
  };
  return map[role] || labels.staff;
});

const { currentLang, setLanguage } = useI18n();

const langOptions = [
  { key: "es", label: "Español" },
  { key: "zh", label: "中文" },
  { key: "en", label: "English" },
];

const { serverVersion, check } = useAppVersion();

const canPay = ref(false);
const showCashLedger = ref(false);
const showLogoutConfirm = ref(false);
const cashLoading = ref(false);
const cashError = ref(false);
const cashStale = ref(false);
const cashLedger = ref({ usd_total: 0, bs_total: 0, entries: [] });

const fetchAccess = async () => {
  try {
    const res = await fetchMobileCached("/api/mobile/payments/access");
    canPay.value = res.ok ? Boolean(res.data?.can_write) : false;
  } catch (error) {
    canPay.value = false;
  }
};

const loadCashLedger = async () => {
  if (!canPay.value) return;
  cashLoading.value = true;
  cashError.value = false;
  cashStale.value = false;
  try {
    const res = await fetchMobileCached("/api/mobile/payments/cash-ledger?days=90");
    if (!res.ok) throw new Error("cash_ledger_load_failed");
    const data = res.data || {};
    cashLedger.value = {
      usd_total: Number(data.usd_total || 0),
      bs_total: Number(data.bs_total || 0),
      entries: Array.isArray(data.entries) ? data.entries : [],
    };
    cashStale.value = Boolean(res.fromCache);
  } catch (error) {
    cashError.value = true;
    cashStale.value = cashLedger.value.entries.length > 0;
  } finally {
    cashLoading.value = false;
  }
};

const openCashLedger = () => {
  showCashLedger.value = true;
  loadCashLedger();
};

const confirmLogout = async () => {
  showLogoutConfirm.value = false;
  await handleLogout();
};

const isRefreshing = ref(false);
let lastRefreshedAt = 0;
const refresh = async () => {
  isRefreshing.value = true;
  try {
    await check();
    await fetchAccess();
    await loadCashLedger();
    lastRefreshedAt = Date.now();
  } finally {
    isRefreshing.value = false;
  }
};
defineExpose({ refresh });

onMounted(refresh);

const ACTIVATE_REFRESH_MS = 30_000;
const ACTIVATE_REFRESH_DELAY_MS = 200;
let hasActivated = false;
let activateRefreshTimer = null;
onActivated(() => {
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (lastRefreshedAt && Date.now() - lastRefreshedAt < ACTIVATE_REFRESH_MS) return;
  // 先完成页面挂回后的首帧渲染，再执行权限/现金明细刷新，避免切回设置页时卡顿。
  if (activateRefreshTimer) clearTimeout(activateRefreshTimer);
  activateRefreshTimer = setTimeout(() => {
    activateRefreshTimer = null;
    refresh();
  }, ACTIVATE_REFRESH_DELAY_MS);
});

const showChangePwd = ref(false);

onDeactivated(() => {
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
  showCashLedger.value = false;
  showLogoutConfirm.value = false;
  showChangePwd.value = false;
});

onUnmounted(() => {
  if (activateRefreshTimer) {
    clearTimeout(activateRefreshTimer);
    activateRefreshTimer = null;
  }
});
</script>