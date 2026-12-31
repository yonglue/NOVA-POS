<template>
  <!-- 首页右下角 + 快速登记 -->
  <button
    v-if="showFab"
    type="button"
    data-testid="mobile-quick-add"
    :aria-label="$tv('Registro rápido')"
    class="fixed right-4 bottom-[calc(84px+env(safe-area-inset-bottom))] z-[var(--mobile-z-quick-fab)] flex h-14 w-14 items-center justify-center rounded-full bg-accent text-white shadow-lg shadow-accent/30 transition-transform active:scale-90"
    :class="sheetMode === 'actions' ? 'rotate-45' : ''"
    :aria-expanded="sheetMode === 'actions'"
    @click="sheetMode === 'actions' ? closeActions() : openActions()"
  >
    <Plus :size="26" :stroke-width="2.4" />
  </button>

  <!-- 点击空白关闭 -->
  <div
    v-if="sheetMode === 'actions'"
    class="fixed inset-0 z-[var(--mobile-z-quick-scrim)] bg-scrim/25"
    aria-hidden="true"
    @click="closeActions"
  ></div>

  <!-- 从 + 上方弹出的快捷胶囊按钮 -->
  <Transition name="qa-pop">
    <div
      v-if="sheetMode === 'actions'"
      ref="menuEl"
      role="dialog"
      aria-modal="true"
      :aria-label="$tv('Registro rápido')"
      tabindex="-1"
      class="fixed right-4 bottom-[calc(152px+env(safe-area-inset-bottom))] z-[var(--mobile-z-quick-menu)] flex flex-col items-end gap-2 outline-none"
      @keydown.esc.stop.prevent="closeActions"
    >
      <button
        v-if="canCollect"
        type="button"
        data-testid="quick-action-payment"
        class="flex h-11 items-center gap-2 rounded-full border border-line bg-surface px-4 shadow-lg shadow-black/10 transition-transform active:scale-95"
        @click="goFromActions('payment')"
      >
        <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-success/10 text-success">
          <HandCoins :size="16" />
        </span>
        <span class="whitespace-nowrap text-sm font-bold text-primary">{{ $tv("Registrar cobro") }}</span>
      </button>

      <button
        v-if="canExpense"
        type="button"
        data-testid="quick-action-expense"
        class="flex h-11 items-center gap-2 rounded-full border border-line bg-surface px-4 shadow-lg shadow-black/10 transition-transform active:scale-95"
        @click="goFromActions('expense')"
      >
        <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-warning/10 text-warning">
          <Receipt :size="16" />
        </span>
        <span class="whitespace-nowrap text-sm font-bold text-primary">{{ $tv("Registrar gasto") }}</span>
      </button>

      <button
        v-if="canViewExpenses"
        type="button"
        data-testid="quick-action-expenses"
        class="flex h-11 items-center gap-2 rounded-full border border-line bg-surface px-4 shadow-lg shadow-black/10 transition-transform active:scale-95"
        @click="goFromActions('expenses')"
      >
        <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-info/10 text-info">
          <Wallet :size="16" />
        </span>
        <span class="whitespace-nowrap text-sm font-bold text-primary">{{ $tv(expensesActionLabel) }}</span>
      </button>
    </div>
  </Transition>

  <!-- 登记费用：移动端全屏表单 -->
  <MobileQuickExpenseSheet
    ref="expenseSheetRef"
    :open="sheetMode === 'expense'"
    @close="closeExpense"
    @saved="onExpenseSaved"
  />

  <!-- 客户回款：先选客户 -->
  <MobileQuickClientPickerSheet
    v-if="openedSheets.clientPicker"
    ref="clientPickerRef"
    :open="sheetMode === 'payment'"
    @close="closeClientPicker"
    @select="chooseClient"
  />

  <MobileExpensesSheet
    v-if="openedSheets.expenses"
    :open="sheetMode === 'expenses'"
    @close="closeExpenses"
    @saved="onExpensesChanged"
  />

  <!-- 复用现有回款面板 -->
  <MobilePaymentSheet
    v-if="openedSheets.payment"
    :open="paymentOpen"
    :client="selectedClient"
    @close="closePayment"
    @saved="onPaymentSaved"
  />
</template>

<script setup>
import { computed, nextTick, onActivated, onDeactivated, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { HandCoins, Plus, Receipt, Wallet } from "lucide-vue-next";
import { fetchMobileCached } from "./offline";
import { usePermissions } from "../composables/usePermissions";
import { useAuth } from "../composables/useAuth";

import { defineMobileAsyncSheet } from "./ui/asyncSheet";
import { lockMobileScroll, useDialogFocusTrap, useMobileBack, whenMobileBackSettled } from "./ui/overlay";

const MobileQuickExpenseSheet = defineMobileAsyncSheet(() => import("./MobileQuickExpenseSheet.vue"));
const MobileExpensesSheet = defineMobileAsyncSheet(() => import("./MobileExpensesSheet.vue"));
const MobileQuickClientPickerSheet = defineMobileAsyncSheet(() => import("./MobileQuickClientPickerSheet.vue"));
const MobilePaymentSheet = defineMobileAsyncSheet(() => import("./MobilePaymentSheet.vue"));

const emit = defineEmits(["saved"]);

const { hasPermission } = usePermissions();
const { currentUserObj } = useAuth();

const sheetMode = ref(null); // actions | expense | expenses | payment
const paymentOpen = ref(false);
const paymentReturning = ref(false);
const selectedClient = ref(null);
const canWritePayment = ref(false);
const isActive = ref(true);
const menuEl = ref(null);
const expenseSheetRef = ref(null);
const clientPickerRef = ref(null);
const openedSheets = reactive({});

useDialogFocusTrap(menuEl, computed(() => sheetMode.value === "actions"));

const isManager = computed(() => currentUserObj.value?.role === "manager");
const canExpense = computed(() => isManager.value || hasPermission("financial:manage"));
const canViewExpenses = computed(() => hasPermission("financial:view"));
const expensesActionLabel = computed(() => (canExpense.value ? "Administrar gastos" : "Ver gastos"));
const canCollect = computed(() => canWritePayment.value && (isManager.value || hasPermission("clients:view")));
const showFab = computed(
  () => isActive.value && (!sheetMode.value || sheetMode.value === "actions") && !paymentOpen.value && !paymentReturning.value && (canExpense.value || canCollect.value),
);

let actionScrollRelease = null;
watch(
  () => sheetMode.value === "actions",
  (open) => {
    if (open) {
      if (!actionScrollRelease) actionScrollRelease = lockMobileScroll();
      nextTick(() => menuEl.value?.focus({ preventScroll: true }));
    } else if (actionScrollRelease) {
      actionScrollRelease();
      actionScrollRelease = null;
    }
  },
);

useMobileBack(() => sheetMode.value === "actions", () => {
  sheetMode.value = null;
  return true;
});

function openActions() {
  if (sheetMode.value || paymentOpen.value) return;
  // 提前挂载客户选择弹层（此时仍关闭），点“登记收款”时可同步完成返回栈切换，
  // 避免异步分包加载期间先释放快捷菜单 marker 再补压 marker。
  openedSheets.clientPicker = true;
  sheetMode.value = "actions";
}

function closeActions() {
  sheetMode.value = null;
}

function goFromActions(mode) {
  if (sheetMode.value !== "actions") return;
  // 同一帧内把状态从快捷菜单切到目标弹层：旧菜单在 Transition 结束后退场，
  // 新弹层立刻盖在上面，不再先关闭菜单、等待返回栈结算而露出首页造成闪屏。
  // 历史标记由 useMobileBack 在后台自动对账（多余的标记会静默回退）。
  if (mode === "expense") sheetMode.value = "expense";
  else if (mode === "expenses") {
    openedSheets.expenses = true;
    sheetMode.value = "expenses";
  } else openClientPicker();
}

function closeExpense() {
  sheetMode.value = null;
}

function onExpenseSaved() {
  sheetMode.value = null;
  emit("saved", "expense");
}

function closeExpenses() {
  sheetMode.value = null;
}

function onExpensesChanged() {
  emit("saved", "expense");
}

function openClientPicker() {
  openedSheets.clientPicker = true;
  clientPickerRef.value?.reset();
  sheetMode.value = "payment";
}

function closeClientPicker() {
  sheetMode.value = null;
}

function chooseClient(client) {
  if (!client?.id) return;
  // 客户选择页保留在收款面板下方，收款面板滑入/滑出时不再先露出首页造成闪屏；
  // 取消收款时也会自然回到原来的客户列表和搜索词。
  selectedClient.value = client;
  openedSheets.payment = true;
  paymentOpen.value = true;
}

async function closePayment() {
  if (!paymentOpen.value) return;
  paymentReturning.value = true;
  paymentOpen.value = false;
  selectedClient.value = null;
  await nextTick();
  await whenMobileBackSettled();
  if (!isActive.value || sheetMode.value || paymentOpen.value) {
    paymentReturning.value = false;
    return;
  }
  // 取消或返回时回到客户选择页，保留刚才的搜索词与列表。
  sheetMode.value = "payment";
  paymentReturning.value = false;
  clientPickerRef.value?.ensureLoaded();
}

function onPaymentSaved() {
  paymentOpen.value = false;
  paymentReturning.value = false;
  sheetMode.value = null;
  selectedClient.value = null;
  emit("saved", "payment");
}

// ==================== 权限 ====================
async function fetchPaymentAccess() {
  try {
    const res = await fetchMobileCached("/api/mobile/payments/access");
    if (!res.ok) {
      canWritePayment.value = false;
      return;
    }
    canWritePayment.value = Boolean(res.data?.can_write);
  } catch (error) {
    canWritePayment.value = false;
  }
}

onMounted(() => {
  fetchPaymentAccess();
});

onDeactivated(() => {
  isActive.value = false;
  clientPickerRef.value?.cancelTimer();
  expenseSheetRef.value?.dismissConfirm();
  sheetMode.value = null;
  paymentOpen.value = false;
  paymentReturning.value = false;
  selectedClient.value = null;
});

onActivated(() => {
  isActive.value = true;
});

onUnmounted(() => {
  clientPickerRef.value?.cancelTimer();
  if (actionScrollRelease) {
    actionScrollRelease();
    actionScrollRelease = null;
  }
});
</script>

<style scoped>
.qa-pop-enter-active { transition: opacity 0.22s cubic-bezier(0.16, 1, 0.3, 1), transform 0.22s cubic-bezier(0.16, 1, 0.3, 1); }
.qa-pop-leave-active { transition: opacity 0.16s ease-in, transform 0.16s ease-in; }
.qa-pop-enter-from,
.qa-pop-leave-to { opacity: 0; transform: translateY(10px) scale(0.92); }
</style>
