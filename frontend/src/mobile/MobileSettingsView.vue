<template>
  <div class="min-h-full bg-surface-raised pb-8">
    <header class="px-5 pt-6 pb-6">
      <div class="flex items-start gap-2">
        <button @click="backHome" class="-ml-2 shrink-0 rounded-full p-2 text-muted active:scale-90" :aria-label="$tv('Volver')">
          <ArrowLeft :size="20" />
        </button>
        <div class="min-w-0 flex-1">
          <h1 class="flex items-center gap-2 text-2xl font-black text-primary">
            <Settings :size="22" class="shrink-0 text-accent" />
            <span>{{ labels.title }}</span>
          </h1>
        </div>
      </div>
    </header>

    <!-- 用户信息卡片 -->
    <section class="px-5 mb-6">
      <div class="bg-surface rounded-xl p-4 border border-line flex items-center gap-4 shadow-sm">
        <div class="w-14 h-14 rounded-xl bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-black text-xl shadow-sm">
          {{ userInitial }}
        </div>
        <div>
          <h2 class="text-base font-bold text-primary">
            {{ currentUserObj?.username || labels.unknown }}
          </h2>
          <p class="text-[11px] font-bold text-accent uppercase tracking-wider mt-0.5">
            {{ roleLabel }}
          </p>
        </div>
      </div>
    </section>

    <!-- 偏好设置 -->
    <section class="px-5 mb-6">
      <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider mb-2 ml-1">
        {{ labels.preferences }}
      </h3>
      <div class="bg-surface rounded-xl border border-line overflow-hidden">
        <!-- 深色模式开关 -->
        <div class="flex items-center justify-between p-4 border-b border-line">
          <div class="flex items-center gap-3">
            <div class="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center text-accent">
              <Moon v-if="isDark" :size="16" />
              <Sun v-else :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{ labels.darkMode }}</span>
          </div>
          <button
            @click="setTheme(isDark ? 'light' : 'dark')"
            data-testid="mobile-theme-toggle"
            class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 focus:outline-none"
            :class="isDark ? 'bg-accent' : 'bg-surface-muted'"
          >
            <span
              class="inline-block h-5 w-5 transform rounded-full bg-surface transition-transform duration-200 shadow-sm"
              :class="isDark ? 'translate-x-[22px]' : 'translate-x-[2px]'"
            />
          </button>
        </div>

        <!-- 语言 -->
        <div class="p-4 border-b border-line">
          <div class="flex items-center gap-3 mb-2">
            <div class="w-8 h-8 rounded-lg bg-surface-muted flex items-center justify-center text-secondary">
              <Globe :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{ $tv("Idioma") }}</span>
          </div>
          <div class="grid grid-cols-3 gap-2">
            <button
              v-for="l in langs"
              :key="l.value"
              @click="setLanguage(l.value)"
              class="py-2 rounded-lg text-xs font-bold transition-colors"
              :class="currentLang === l.value ? 'bg-accent text-white' : 'bg-surface-muted text-secondary'"
            >
              {{ l.label }}
            </button>
          </div>
        </div>

        <!-- 修改密码 -->
        <div @click="showChangePwd = true" class="flex items-center justify-between p-4 active:bg-surface-muted transition-colors cursor-pointer">
          <div class="flex items-center gap-3">
            <div class="w-8 h-8 rounded-lg bg-surface-muted flex items-center justify-center text-secondary">
              <KeyRound :size="16" />
            </div>
            <span class="text-sm font-semibold text-primary">{{ $tv("Cambiar Contraseña") }}</span>
          </div>
          <ChevronRight :size="16" class="text-muted" />
        </div>
      </div>
    </section>

    <!-- 手机现金台账：只统计老板本人收的现金，不含钱箱 -->
    <section v-if="canPay" class="px-5 mb-6">
      <div class="mb-2 flex items-center justify-between">
        <h3 class="ml-1 text-[11px] font-bold uppercase tracking-wider text-muted">{{ labels.myCash }}</h3>
        <button @click="showCashLedger = true" class="rounded-lg bg-accent/10 px-2 py-1 text-[10px] font-bold text-accent active:scale-95">
          {{ labels.viewDetail }}
        </button>
      </div>
      <div class="rounded-xl border border-line bg-surface p-4 shadow-sm">
        <div class="grid grid-cols-2 gap-3">
          <div>
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">USD</p>
            <p class="mt-1 font-mono text-xl font-black tabular-nums text-success">{{ formatMoney(cashLedger.usd_total || 0) }}</p>
          </div>
          <div class="border-l border-line pl-3">
            <p class="text-[10px] font-bold uppercase tracking-wider text-muted">Bs</p>
            <p class="mt-1 font-mono text-xl font-black tabular-nums text-primary">Bs {{ formatNumber(cashLedger.bs_total || 0) }}</p>
          </div>
        </div>
        <p class="mt-2 text-[10px] text-muted">{{ labels.cashHint }}</p>
      </div>
    </section>

    <!-- 退出登录 -->
    <section class="px-5 mt-4">
      <button
        @click="handleLogout"
        class="w-full py-4 bg-danger rounded-xl border border-danger flex items-center justify-center gap-2 text-white font-bold text-sm shadow-sm active:scale-[0.98] transition-transform"
      >
        <LogOut :size="18" />
        {{ labels.logout }}
      </button>
    </section>

    <!-- 系统版本（移入根 div 内，避免多根节点） -->
    <div class="px-5 mt-8 text-center">
      <p class="text-[10px] text-muted font-mono">
        NOVA POS · v{{ serverVersion }}
        <span v-if="buildDate"> · {{ buildDate }}</span>
      </p>
    </div>

    <!-- 修改密码弹窗 -->
    <ChangePasswordModal v-model="showChangePwd" />

    <Teleport to="body">
      <Transition name="slide-up">
        <div v-if="showCashLedger" class="fixed inset-0 z-[9999] flex flex-col justify-end bg-black/50" @click.self="showCashLedger = false">
          <div class="flex h-[80vh] w-full flex-col overflow-hidden rounded-t-3xl bg-surface shadow-2xl">
            <div class="flex shrink-0 items-center justify-between border-b border-line px-4 py-3">
              <div>
                <h2 class="text-lg font-bold text-primary">{{ labels.myCash }}</h2>
                <p class="mt-0.5 text-[10px] text-muted">{{ labels.cashHint }}</p>
              </div>
              <button @click="showCashLedger = false" class="rounded-full bg-surface-raised p-2 text-muted active:scale-90">
                <X :size="20" />
              </button>
            </div>
            <div class="flex-1 space-y-3 overflow-y-auto px-4 py-3">
              <div v-if="cashLoading" class="py-10 text-center text-xs text-muted">...</div>
              <div v-else-if="cashLedger.entries.length === 0" class="py-10 text-center text-xs text-muted">{{ labels.noCash }}</div>
              <div
                v-for="entry in cashLedger.entries"
                :key="entry.id"
                class="flex items-center justify-between rounded-xl border border-line bg-surface-raised p-3"
              >
                <div class="min-w-0">
                  <p class="truncate text-xs font-bold text-primary">{{ entry.client_name }}</p>
                  <p class="mt-1 font-mono text-[10px] text-muted">{{ entry.timestamp?.substring(0, 16).replace('T', ' ') }}</p>
                  <p v-if="entry.receipt_no" class="mt-0.5 font-mono text-[10px] font-bold text-accent">{{ entry.receipt_no }}</p>
                </div>
                <div class="shrink-0 text-right">
                  <p class="font-mono text-sm font-black" :class="entry.currency === 'BS' ? 'text-primary' : 'text-success'">
                    {{ entry.currency === 'BS' ? 'Bs ' : '$' }}{{ formatNumber(entry.amount, 2) }}
                  </p>
                  <p class="text-[10px] text-muted">{{ formatMoney(entry.amount_usd) }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, ref, defineAsyncComponent, onMounted } from "vue";
import { ArrowLeft, Moon, Sun, LogOut, Settings, KeyRound, ChevronRight, Globe, X } from "lucide-vue-next";
import { useI18n, localizeReactive } from "../composables/useI18n";
import { useTheme } from "../composables/useTheme";
import { useAppVersion } from "../composables/useAppVersion";
import { useAuth } from "../composables/useAuth";
import { apiFetch } from "../utils/api";
import { formatMoney, formatNumber } from "../utils/money";
const ChangePasswordModal = defineAsyncComponent(() => import("../components/ChangePasswordModal.vue"));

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
})

const { isDark, setTheme } = useTheme();
const { currentUserObj, handleLogout } = useAuth();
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

const langs = [
  { value: "es", label: "Español" },
  { value: "zh", label: "中文" },
  { value: "en", label: "English" },
];

const { serverVersion, buildDate, check } = useAppVersion();

const canPay = ref(false);
const showCashLedger = ref(false);
const cashLoading = ref(false);
const cashLedger = ref({ usd_total: 0, bs_total: 0, entries: [] });

const fetchAccess = async () => {
  try {
    const res = await apiFetch("/api/mobile/payments/access", { silent: true });
    canPay.value = res.ok ? Boolean((await res.json()).can_write) : false;
  } catch (error) {
    canPay.value = false;
  }
};

const loadCashLedger = async () => {
  if (!canPay.value) return;
  cashLoading.value = true;
  try {
    const res = await apiFetch("/api/mobile/payments/cash-ledger?days=90", { silent: true });
    if (res.ok) {
      const data = await res.json();
      cashLedger.value = {
        usd_total: Number(data.usd_total || 0),
        bs_total: Number(data.bs_total || 0),
        entries: Array.isArray(data.entries) ? data.entries : [],
      };
    }
  } catch (error) {
    console.error(error);
  } finally {
    cashLoading.value = false;
  }
};

const refresh = async () => {
  await check();
  await fetchAccess();
  await loadCashLedger();
};
defineExpose({ refresh });

onMounted(refresh);

const showChangePwd = ref(false);
</script>

<style scoped>
.slide-up-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-up-leave-active { transition: all 0.25s cubic-bezier(0.4, 0, 1, 1); }
.slide-up-enter-from { opacity: 0; transform: translateY(100%); }
.slide-up-leave-to { opacity: 0; transform: translateY(100%); }
</style>