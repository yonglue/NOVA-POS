<!-- src/components/pos/PosHeader.vue -->
<script setup>
import { useNotifications } from "../../composables/useNotifications";
const { showToast } = useNotifications();

import {
  LogOut,
  Keyboard,
  History,
  Landmark,
  FileText,
  AlertTriangle,
  Store,
  Truck,
  ListRestart,
  Lock,
  User,
  ChevronDown,
  Receipt,
  Monitor,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { localize } from "../../composables/useI18n";
import { formatNumber } from "../../utils/money";
import { normalizeTier } from "../../utils/pricing";

const roleLabel = (role) => {
  const labels = {
    super_admin: localize("Superadministrador"),
    admin: localize("Administrador"),
    manager: localize("Manager"),
    cashier: localize("Cashier"),
    warehouse: localize("Warehouse"),
    accountant: localize("Contador"),
    staff: localize("Staff"),
  };
  return labels[role] || role || localize("Staff");
};

defineProps({
  clientName: { type: String, default: "" },
  quoteClientName: { type: String, default: "" },
  selectedClientDetails: { type: Object, default: null },
  t: { type: Object, required: true },
  currentUser: { type: Object },
  heldOrders: { type: Array, default: () => [] },
  isConnected: { type: Boolean, default: false },
  printerReady: { type: Boolean, default: false },
  currentDateTime: { type: String, default: "" },
  bcvRate: { type: Number, default: 0 },
  overdueCount: { type: Number, default: 0 },
  showOverdue: { type: Boolean, default: true },
  mode: { type: String, default: "pos" },
  contextTitle: { type: String, default: "" },
  contextSubtitle: { type: String, default: "" },
  showHoldActions: { type: Boolean, default: true },
  showQuotations: { type: Boolean, default: true },
  historyLabel: { type: String, default: "" },
  showHistory: { type: Boolean, default: true },
  showCashClose: { type: Boolean, default: true },
  shiftPendingFloat: { type: Boolean, default: false },
  allowModeSwitch: { type: Boolean, default: false },
  fiscalPendingCount: { type: Number, default: 0 },
  // 客显按钮：只有收银台（detal/mayor/fiscal）需要，后台预览时关掉。
  showDisplay: { type: Boolean, default: true },
});

defineEmits([
  "switch-mode",
  "open-client-modal",
  "open-recall",
  "open-history",
  "open-overdue",
  "open-quotations",
  "open-shift",
  "open-help",
  "confirm-exit",
  "open-display",
]);
</script>

<template>
  <header
    class="h-12 bg-surface border-b border-line px-4 flex items-center justify-between shrink-0 shadow-sm"
  >
    <div class="flex items-center space-x-3">
      <!-- 销售模式：单入口内切换 Detal / Mayor；有货时会先询问是否清空（Ctrl+M 同效） -->
      <div
        v-if="allowModeSwitch"
        class="hidden md:flex h-10 shrink-0 items-center rounded-lg border border-line bg-surface p-0.5"
        data-testid="pos-mode-switch"
        :data-mode="mode === 'pos' ? 'detal' : 'mayor'"
      >
        <button
          type="button"
          class="relative flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[11px] font-black tracking-[0.06em] transition-colors"
          :class="
            mode === 'pos'
              ? 'bg-accent text-white'
              : 'text-muted hover:text-primary disabled:cursor-not-allowed disabled:opacity-40'
          "
          :style="mode === 'pos' ? null : 'padding-right: 58px'"
          :title="$tv('Cambiar de modo (Ctrl+M)')"
          @click="$emit('switch-mode', 'detal')"
        >
          <Store :size="13" />
          {{ $tv('Detal') }}
          <span
            v-if="mode !== 'pos'"
            class="pointer-events-none absolute right-1 top-0.5 flex items-center gap-0.5"
          >
            <kbd class="pos-keycap inline-flex h-[14px] items-center rounded border border-line bg-surface px-1 font-mono text-[8px] font-black leading-none text-muted shadow-sm">Ctrl</kbd>
            <kbd class="pos-keycap inline-flex h-[14px] items-center rounded border border-line bg-surface px-1 font-mono text-[8px] font-black leading-none text-muted shadow-sm">M</kbd>
          </span>
        </button>
        <button
          type="button"
          class="relative flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[11px] font-black tracking-[0.06em] transition-colors"
          :class="
            mode !== 'pos'
              ? 'bg-wholesale text-white'
              : 'text-muted hover:text-primary disabled:cursor-not-allowed disabled:opacity-40'
          "
          :style="mode === 'pos' ? 'padding-right: 58px' : null"
          :title="$tv('Cambiar de modo (Ctrl+M)')"
          @click="$emit('switch-mode', 'mayor')"
        >
          <Truck :size="13" />
          {{ $tv('Mayor') }}
          <span
            v-if="mode === 'pos'"
            class="pointer-events-none absolute right-1 top-0.5 flex items-center gap-0.5"
          >
            <kbd class="pos-keycap inline-flex h-[14px] items-center rounded border border-line bg-surface px-1 font-mono text-[8px] font-black leading-none text-muted shadow-sm">Ctrl</kbd>
            <kbd class="pos-keycap inline-flex h-[14px] items-center rounded border border-line bg-surface px-1 font-mono text-[8px] font-black leading-none text-muted shadow-sm">M</kbd>
          </span>
        </button>
      </div>

      <!-- Facturación 内部左上角标识：与 Detal / Mayor 的胶囊保持一致 -->
      <div
        v-if="mode === 'fiscal'"
        class="hidden md:flex h-10 shrink-0 items-center gap-2 rounded-lg border border-accent/30 bg-accent/5 px-3 text-accent"
        data-testid="pos-fiscal-indicator"
        data-mode="fiscal"
      >
        <FileText :size="14" />
        <div class="leading-none">
          <span class="block text-[11px] font-black tracking-[0.08em]">
            {{ $tv('Facturación') }}
          </span>
        </div>
      </div>

      <!-- 静态徽标：Detal / Mayor（有模式切换时不重复显示） -->
      <div
        v-if="!allowModeSwitch && mode !== 'fiscal'"
        class="hidden md:flex h-10 shrink-0 items-center gap-2 rounded-lg border px-3"
        :class="
          mode === 'pos'
            ? 'border-accent/30 bg-accent/5 text-accent'
            : 'border-wholesale/40 bg-wholesale-soft text-wholesale'
        "
        data-testid="pos-mode-indicator"
        :data-mode="mode === 'pos' ? 'detal' : mode === 'fiscal' ? 'fiscal' : 'mayor'"
      >
        <Store v-if="mode === 'pos'" :size="14" />
        <Truck v-else :size="14" />
        <div class="leading-none">
          <span class="block text-[11px] font-black tracking-[0.08em]">
            {{ mode === 'pos' ? $tv('Detal') : $tv('Mayor') }}
          </span>
        </div>
      </div>

      <div v-if="contextTitle" class="min-w-0 hidden lg:block">
        <h2 class="truncate text-[13px] font-black leading-tight text-primary">{{ contextTitle }}</h2>
        <p class="truncate text-[9px] font-bold leading-tight text-muted">{{ contextSubtitle }}</p>
      </div>

      <!-- 打印状态指示灯 -->
      <div
        class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-line bg-surface cursor-pointer transition-all"
        :title="printerReady ? t.pos.printerConnected : (isConnected ? t.pos.printerNotReady : t.pos.printerOffline)"
        @click="!printerReady && showToast(isConnected ? t.pos.printerNotReadyAlert : t.pos.printerOfflineAlert, 'error')"
      >
        <svg
          class="w-5 h-5 transition-colors duration-300"
          :class="printerReady ? 'text-success' : (isConnected ? 'text-warning' : 'text-muted')"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z"
          ></path>
        </svg>
      </div>

      <span class="flex h-10 shrink-0 items-center rounded-lg border border-line bg-surface px-3 text-sm font-bold text-secondary whitespace-nowrap">{{ currentDateTime }}</span>

      <!-- BCV 汇率胶囊：与首页顶部保持一致 -->
      <div
        class="hidden sm:flex h-10 items-center gap-2 rounded-lg border border-line bg-surface px-3 shadow-2xs shrink-0"
        :title="$tv('Tasa BCV')"
      >
        <span class="flex h-5 w-5 items-center justify-center rounded-md bg-accent/10 text-accent">
          <Landmark :size="13" :stroke-width="2" />
        </span>
        <span class="text-[9px] font-bold uppercase tracking-[0.1em] text-muted">BCV</span>
        <span class="font-mono text-[12px] font-bold text-primary">
          {{ formatNumber(bcvRate || 0, 4) }}
        </span>
        <span class="text-[8px] font-bold uppercase tracking-[0.08em] text-muted">Bs/USD</span>
      </div>

      
    </div>

    <div class="flex items-center gap-1.5">
      <div v-if="showHoldActions" class="relative">
        <AppButton
          variant="secondary"
          size="sm"
          class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
          :icon="ListRestart"
          :tooltip="$tv('Ventas pendientes') + ' (F8)'"
          data-testid="pos-recall-btn"
          @click="$emit('open-recall')"
        >
          {{ t.pos.holdPool }}
        </AppButton>
        <span class="pointer-events-none pos-keycap absolute right-[2px] top-[1px] z-10 rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-[12px] text-muted shadow-sm">F8</span>
        <span
          v-if="heldOrders.length"
          class="pointer-events-none absolute -left-1 -top-1 min-w-[16px] rounded-full bg-warning px-1 text-center text-[9px] font-black leading-4 text-white"
        >{{ heldOrders.length > 9 ? '9+' : heldOrders.length }}</span>
      </div>

      <div v-if="showDisplay" class="relative">
        <AppButton
          variant="secondary"
          size="sm"
          class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
          :icon="Monitor"
          :tooltip="$tv('Abrir pantalla del cliente en el segundo monitor')"
          data-testid="pos-display-btn"
          @click="$emit('open-display')"
        >
          {{ $tv("Pantalla") }}
        </AppButton>
      </div>

      <div v-if="showHistory" class="relative">
        <AppButton
          variant="secondary"
          size="sm"
          class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
          :icon="History"
          :tooltip="mode === 'fiscal' ? $tv('Facturas pendientes y emitidas') : (historyLabel ? $tv('Historial de facturas') : $tv('Historial de ventas')) + ' (F6)'"
          data-testid="pos-history-btn"
          @click="$emit('open-history')"
        >
          {{ historyLabel || t.pos.salesHistory }}
        </AppButton>
        <span class="pointer-events-none pos-keycap absolute right-[2px] top-[1px] z-10 rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-[12px] text-muted shadow-sm">F6</span>
        <span
          v-if="fiscalPendingCount > 0"
          class="pointer-events-none absolute -left-1 -top-1 min-w-[16px] rounded-full bg-warning px-1 text-center text-[9px] font-black leading-4 text-white"
        >{{ fiscalPendingCount > 9 ? '9+' : fiscalPendingCount }}</span>
      </div>

      <div v-if="showOverdue" class="relative">
        <AppButton
          variant="secondary"
          size="sm"
          class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
          :icon="AlertTriangle"
          :class="overdueCount > 0 ? '!text-danger !border-danger/40' : ''"
          :tooltip="$tv('Cuentas por cobrar vencidas') + ' (F7)'"
          data-testid="pos-overdue-btn"
          @click="$emit('open-overdue')"
        >
          {{ t.pos.overdue }}
        </AppButton>
        <span class="pointer-events-none pos-keycap absolute right-[2px] top-[1px] z-10 rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-[12px] text-muted shadow-sm">F7</span>
        <span
          v-if="overdueCount"
          class="pointer-events-none absolute -left-1 -top-1 min-w-[16px] rounded-full bg-danger px-1 text-center text-[9px] font-black leading-4 text-white"
        >{{ overdueCount > 9 ? '9+' : overdueCount }}</span>
      </div>

      <AppButton
        v-if="showQuotations"
        variant="secondary"
        size="sm"
        class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
        :icon="FileText"
        :tooltip="$tv('Presupuestos')"
        data-testid="pos-quotations-btn"
        @click="$emit('open-quotations')"
      >
        {{ t.pos.quote }}
      </AppButton>

      <div v-if="showCashClose" class="relative">
        <AppButton
          variant="secondary"
          size="sm"
          class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
          :icon="Lock"
          :tooltip="(shiftPendingFloat ? $tv('Cierre de caja · Fondo pendiente') : $tv('Cierre de caja')) + ' (Alt+C)'"
          data-testid="pos-shift-btn"
          @click="$emit('open-shift')"
        >
          {{ $tv('Cierre') }}<span
            v-if="shiftPendingFloat"
            class="ml-1 inline-block h-1.5 w-1.5 rounded-full bg-danger align-middle"
            data-testid="pos-shift-pending-dot"
          ></span>
        </AppButton>
        <span class="pointer-events-none pos-keycap absolute right-[2px] top-[1px] z-10 rounded border border-line bg-surface px-1 font-mono text-[8px] font-black leading-[12px] text-muted shadow-sm">Alt C</span>
      </div>

      <div class="relative">
        <AppButton
          variant="secondary"
          size="sm"
          class="!h-10 !w-[80px] flex-col !gap-0.5 !px-1.5 !text-[11px]"
          :icon="Keyboard"
          :tooltip="$tv('Atajos de teclado') + ' (F1)'"
          @click="$emit('open-help')"
        >
          {{ t.pos.shortcutGuide }}
        </AppButton>
        <span class="pointer-events-none pos-keycap absolute right-[2px] top-[1px] z-10 rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-[12px] text-muted shadow-sm">F1</span>
      </div>

      <!-- 客户选择：与退出按钮同一水平线，放在最右侧操作组内 -->
      <button
        type="button"
        data-testid="pos-client-btn"
        class="group relative flex h-10 w-auto min-w-[176px] max-w-[240px] min-[1600px]:max-w-[340px] shrink-0 items-center gap-2 rounded-lg border pl-2.5 pr-7 text-left transition-colors"
        :class="
          quoteClientName
            ? 'border-accent/35 bg-accent/5 hover:bg-accent/10'
            : 'border-line bg-surface hover:border-accent/50 hover:text-accent'
        "
        :title="quoteClientName ? $tv('Cambiar cliente') : $tv('Seleccionar cliente')"
        @click="$emit('open-client-modal')"
      >
        <span class="pointer-events-none pos-keycap absolute right-1 top-1 z-10 rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-[12px] text-muted shadow-sm">F3</span>
        <span
          class="flex h-7 w-7 shrink-0 items-center justify-center rounded-md"
          :class="quoteClientName ? 'bg-accent/10 text-accent' : 'bg-surface-raised text-muted group-hover:text-accent'"
        >
          <User :size="14" />
        </span>
        <span class="min-w-0 flex-1 leading-tight">
          <span class="flex items-center gap-1.5 text-[12px] font-black text-primary">
            <span class="truncate">
              {{ quoteClientName ? (selectedClientDetails?.store_name || $tv(quoteClientName)) : (mode === 'pos' ? $tv('Cliente general') : $tv('Seleccionar cliente')) }}
            </span>
          </span>
          <span class="mt-0.5 flex items-center gap-1.5 truncate text-[9px] font-bold text-muted">
            <span v-if="selectedClientDetails?.rif_or_cedula" class="truncate font-mono">
              {{ selectedClientDetails.rif_or_cedula }}
            </span>
            <span v-if="selectedClientDetails?.client_type" class="truncate">
              {{ normalizeTier(selectedClientDetails.client_type) }}
            </span>
            <span v-if="!quoteClientName && mode === 'pos'" class="truncate">
              {{ $tv('Cliente opcional') }}
            </span>
          </span>
        </span>
        <ChevronDown :size="14" class="shrink-0 text-muted group-hover:text-accent" />
      </button>

      <div class="flex h-10 items-center gap-2 border-l border-line pl-2.5">
        <div
          class="hidden min-[1360px]:flex h-10 items-center gap-2 bg-surface-raised border border-line pl-2 pr-3 rounded-lg shadow-sm cursor-pointer transition-colors hover:bg-surface-muted"
        >
          <div
            class="relative flex items-center justify-center w-7 h-7 rounded-md bg-accent text-white font-black text-xs uppercase shrink-0"
          >
            {{ currentUser?.username ? currentUser.username.charAt(0) : "U" }}
          </div>
          <div class="text-left">
            <span
              class="text-[9px] text-muted block uppercase font-extrabold tracking-wider leading-none truncate max-w-[96px]"
              >{{ roleLabel(currentUser?.role) }}</span
            >
            <span
              class="text-xs font-bold text-primary leading-tight block mt-0.5 truncate max-w-[96px]"
              >{{ currentUser?.username || "User" }}</span
            >
          </div>
        </div>
        <AppButton
          variant="danger"
          size="sm"
          icon-only
          class="!h-10 !w-10"
          :icon="LogOut"
          :tooltip="t.pos.exit"
          data-testid="pos-exit-btn"
          @click="$emit('confirm-exit')"
        />
      </div>
    </div>
  </header>
</template>
