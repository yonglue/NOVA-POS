<!-- src/components/pos/PosHeader.vue -->
<script setup>
import { useNotifications } from "../../composables/useNotifications";
const { showToast } = useNotifications();

import { User,
  BarChart3,
  LogOut,
  Calendar,
  Keyboard,
  History,
  FileText,
  AlertTriangle,
  Truck,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { useI18n, localize } from "../../composables/useI18n";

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
  t: { type: Object, required: true },
  currentUser: { type: Object },
  heldOrders: { type: Array, default: () => [] },
  isConnected: { type: Boolean, default: false },
  currentDateTime: { type: String, default: "" },
  bcvRate: { type: Number, default: 1 },
  overdueCount: { type: Number, default: 0 },
});

defineEmits([
  "open-client-modal",
  "open-recall",
  "open-history",
  "open-overdue",
  "open-wholesale",
  "open-quotations",
  "open-shift",
  "open-help",
  "confirm-exit",
]);
</script>

<template>
  <header
    class="h-12 bg-surface backdrop-blur-xl border-b border-line px-4 flex items-center justify-between shrink-0 shadow-sm"
  >
    <div class="flex items-center space-x-3">
      <span
        class="text-white text-xs px-2.5 py-1 rounded-lg font-mono font-bold shadow-sm bg-accent"
      >
        POS v3.1
      </span>

      <!-- 打印状态指示灯 -->
      <div
        class="flex items-center justify-center p-1 cursor-pointer transition-all"
        :title="isConnected ? t.pos.printerConnected : t.pos.printerOffline"
        @click="!isConnected && showToast(t.pos.printerOfflineAlert, 'error')"
      >
        <svg
          class="w-5 h-5 transition-colors duration-300"
          :class="isConnected ? 'text-success' : 'text-muted'"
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

      <span class="text-sm font-bold text-secondary">{{
        currentDateTime
      }}</span>
      <span class="text-sm text-success font-mono font-bold"
        >{{ t.dashboard.bcvLabel }}: {{ bcvRate }}</span
      >

      
    </div>

    <div class="flex items-center gap-2">
      <AppButton
        variant="secondary"
        size="sm"
        :icon="User"
        class="mr-1 max-w-[240px]"
        @click="$emit('open-client-modal')"
      >
        <span class="truncate max-w-[180px] min-w-[80px]">{{ clientName || $tv('Cliente General') }}</span>
      </AppButton>
      <AppButton
        variant="secondary"
        size="sm"
        :icon="Truck"
        class="text-accent border-accent/40"
        data-testid="pos-wholesale-btn"
        :tooltip="$tv('Pedido mayorista a crédito')"
        @click="$emit('open-wholesale')"
      >
        {{ $tv("Mayorista") }}
      </AppButton>
      <AppButton
        v-if="heldOrders.length > 0"
        variant="secondary"
        size="sm"
        class="text-warning"
        @click="$emit('open-recall')"
      >
        {{ t.pos.holdPool }} ({{ heldOrders.length }}) [Ctrl+R]
      </AppButton>
      <AppButton
        variant="secondary"
        size="sm"
        data-testid="pos-history-btn"
        @click="$emit('open-history')"
      >
        {{ t.pos.salesHistory }}
      </AppButton>
      <!-- 到期赊账：有逾期才亮红，没逾期也留入口备查 -->
      <AppButton
        variant="secondary"
        size="sm"
        :icon="AlertTriangle"
        :class="overdueCount > 0 ? 'text-danger border-danger/40' : 'text-muted'"
        data-testid="pos-overdue-btn"
        :tooltip="$tv('Cuentas por cobrar vencidas')"
        @click="$emit('open-overdue')"
      >
        {{ $tv("Vencidos") }}<span v-if="overdueCount > 0" class="ml-1 font-black">({{ overdueCount }})</span>
      </AppButton>
      <AppButton
        variant="secondary"
        size="sm"
        :icon="FileText"
        data-testid="pos-quotations-btn"
        :tooltip="$tv('Historial de Cotizaciones')"
        @click="$emit('open-quotations')"
      >
        {{ $tv("Cotizaciones") }}
      </AppButton>
      <!-- Cierre Z eliminado -->
      <AppButton
        variant="secondary"
        size="sm"
        icon-only
        :icon="Keyboard"
        :tooltip="t.pos.shortcutGuide"
        @click="$emit('open-help')"
      />

      <div class="flex items-center gap-2 pl-2.5 border-l border-line">
        <div
          class="flex items-center gap-2 bg-surface-raised border border-line pl-2 pr-3.5 py-1 rounded-md shadow-sm cursor-pointer transition-colors hover:bg-surface-muted"
        >
          <div
            class="relative flex items-center justify-center w-7 h-7 rounded-sm bg-accent text-white font-black text-xs uppercase shrink-0"
          >
            {{ currentUser?.username ? currentUser.username.charAt(0) : "U" }}
          </div>
          <div class="text-left">
            <span
              class="text-[9px] text-muted block uppercase font-extrabold tracking-wider leading-none truncate max-w-[110px]"
              >{{ roleLabel(currentUser?.role) }}</span
            >
            <span
              class="text-xs font-bold text-primary leading-tight block mt-0.5 truncate max-w-[110px]"
              >{{ currentUser?.username || "User" }}</span
            >
          </div>
        </div>
        <AppButton
          variant="secondary"
          size="sm"
          icon-only
          :icon="LogOut"
          :tooltip="t.pos.exit"
          class="text-danger"
          @click="$emit('confirm-exit')"
        />
      </div>
    </div>
  </header>
</template>
