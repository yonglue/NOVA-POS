<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import PosCartTable from './PosCartTable.vue';
import PosScanBar from './PosScanBar.vue';
import PosHeader from './PosHeader.vue';
import PosGridFooter from './PosGridFooter.vue';
import PosClientPicker from './PosClientPicker.vue';
import PosPriceApprovalModal from './PosPriceApprovalModal.vue';
import ConfirmDialog from '../ConfirmDialog.vue';
import { apiFetch } from '../../utils/api';
import { filterBySmartSearch } from '../../utils/searchUtils';
import { pickPrice } from '../../utils/pricing';
import { goodsTotalUsd, baseTotalUsd, taxTotalUsd } from '../../utils/pos/calc';
import { formatMoney } from '../../utils/money';
import { usePermissions } from '../../composables/usePermissions';
import { localize } from '../../composables/useI18n';

const { hasPermission } = usePermissions();
const canViewQuotations = computed(() => hasPermission('quotations:export'));

const props = defineProps({
  partsList: { type: Array, default: () => [] },
  showHistory: { type: Boolean, default: true },
  showCashClose: { type: Boolean, default: true },
  clientsList: { type: Array, default: () => [] },
  bcvRate: { type: Number, default: 1 },
  currentUser: { type: Object, default: null },
  t: { type: Object, required: true },
  currentDateTime: { type: String, default: "" },
  isConnected: { type: Boolean, default: false },
  overdueCount: { type: Number, default: 0 },
  heldOrders: { type: Array, default: () => [] },
});

const emit = defineEmits([
  'close',
  'refresh',
  'open-history',
  'open-overdue',
  'open-quotations',
  'open-help',
  'switch-sale-mode',
  'open-shift',
  'create-client',
]);

/* ───────── ESC 退出确认 ───────── */
const exitConfirmVisible = ref(false);
const requestExit = () => {
  if (!cartItems.value.length) {
    emit('close');
    return;
  }
  exitConfirmVisible.value = true;
};
const handleEsc = (e) => {
  if (e.key !== 'Escape') return;
  if (clientPickerVisible.value) {
    clientPickerVisible.value = false;
    e.preventDefault();
    return;
  }
  if (exitConfirmVisible.value) {
    exitConfirmVisible.value = false;
    e.preventDefault();
    return;
  }
  if (document.querySelector('.erp-modal-content')) return;
  const active = document.activeElement;
  // 搜索框里还有内容时，ESC 先用于清空/收起下拉
  if (
    active &&
    ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName) &&
    String(active.value || '').trim()
  )
    return;
  exitConfirmVisible.value = true;
};
const handleGlobalKeys = (e) => {
  if (e.key === 'Escape') {
    handleEsc(e);
    return;
  }
  if (document.querySelector('.erp-modal-content')) return;

  const active = document.activeElement;
  const isInput =
    active && ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName);

  // F5 必须拦住，避免刷新丢失当前批发订单。
  if (e.key === 'F5') {
    e.preventDefault();
    return;
  }

  if (e.ctrlKey && e.key === 'Enter') {
    e.preventDefault();
    submit();
    return;
  }

  if (e.key === 'F1') {
    e.preventDefault();
    emit('open-help');
    return;
  }

  if (e.key === 'F2' || e.key === '/') {
    if (e.key === '/' && isInput) return;
    e.preventDefault();
    focusSearch();
    return;
  }

  if (e.key === 'F3') {
    e.preventDefault();
    openClientPicker();
    return;
  }

  if (e.key === 'F6') {
    e.preventDefault();
    emit('open-history');
    return;
  }

  if (e.key === 'F7') {
    e.preventDefault();
    emit('open-overdue');
    return;
  }

  if (e.key === 'F9') {
    e.preventDefault();
    submit();
    return;
  }
};
onMounted(() => {
  window.addEventListener('keydown', handleGlobalKeys);
  nextTick(() => scanBarRef.value?.focus?.());
});
onBeforeUnmount(() => window.removeEventListener('keydown', handleGlobalKeys));

/* ───────── 本地购物车（与 POS 购物车互不干扰）───────── */
const cartItems = ref([]);
const selectedIndex = ref(-1);

const selectedItem = computed(() => {
  const item = cartItems.value[selectedIndex.value];
  return item && item.oem ? item : null;
});
const cartUnitCount = computed(() =>
  cartItems.value.reduce(
    (sum, item) =>
      sum +
      (Number(item.base_quantity) || Number(item.quantity) || 0),
    0,
  ),
);

const selectWholesaleItem = (index) => {
  selectedIndex.value = index;
};

watch(
  () => cartItems.value.length,
  (length) => {
    if (!length) selectedIndex.value = -1;
    else if (selectedIndex.value < 0 || selectedIndex.value >= length) selectedIndex.value = 0;
  },
);

const handleUpdateCart = (items) => {
  const normalized = items.map((row) => {
    const part = props.partsList.find((p) => p.oem === row.oem) || {};
    return { ...row, brand: row.brand || part.brand || 'GENERAL' };
  });
  // 原地替换，保持数组引用，避免表格每次改单元格都重建、丢焦点。
  cartItems.value.splice(0, cartItems.value.length, ...normalized);
};

/* ───────── 商品搜索（与 POS 一致，仅此一个入口）───────── */
const productQuery = ref('');
const productOpen = ref(false);
const productIndex = ref(0);
const posTopBarRef = ref(null);
const cartTableRef = ref(null);
const scanBarRef = ref(null);
const lastScan = ref(null);

const focusSearch = () => nextTick(() => scanBarRef.value?.focus?.());

const handleStockError = (part) => {
  const message = `${localize('Sin stock')}: ${part?.oem || ''}`;
  lastScan.value = { status: 'error', code: part?.oem || '', message };
  notify(message);
};

const handleScanNotFound = (code) => {
  const message = `${localize('Código no encontrado')}: ${code}`;
  lastScan.value = { status: 'error', code, message };
  notify(message);
};

const moveCartSelection = (delta) => {
  const length = cartItems.value.length;
  if (!length) return;
  const current =
    selectedIndex.value < 0
      ? (delta > 0 ? 0 : length - 1)
      : selectedIndex.value;
  selectedIndex.value = Math.min(
    length - 1,
    Math.max(0, current + (selectedIndex.value < 0 ? 0 : delta)),
  );
  nextTick(() => cartTableRef.value?.scrollToCartIndex?.(selectedIndex.value));
};

const adjustSelectedQty = (delta) => {
  const index = selectedIndex.value;
  const item = cartItems.value[index];
  if (!item) return;
  cartTableRef.value?.adjustQty(index, delta);
  lastScan.value = {
    status: 'ok',
    code: item.barcode || item.oem || '',
    name: item.name || '',
    quantity: Math.max(1, Number(item.quantity || 1) + delta),
  };
  nextTick(() => cartTableRef.value?.scrollToCartIndex?.(index));
};

watch(productQuery, (value) => {
  if (value.trim()) productOpen.value = true;
});

const productResults = computed(() => {
  if (!productQuery.value.trim()) return [];
  return filterBySmartSearch(
    props.partsList,
    productQuery.value,
    ['oem', 'name', 'brand', 'cross_references', 'barcode'],
    8,
  );
});

watch(productResults, () => {
  productIndex.value = 0;
});

const packagingQtyFor = (part) => {
  const boxUnit = Array.isArray(part?.units)
    ? part.units.find((unit) => !unit.is_base)
    : null;
  return Math.max(
    1,
    Math.trunc(Number(boxUnit?.qty_per_base ?? part?.packaging_qty) || 1),
  );
};

const addWholesaleProduct = (part, scanCode = '') => {
  if (Number(part?.stock) <= 0) {
    const message = `${part.oem}: ${localize('sin stock')}`;
    lastScan.value = { status: 'error', code: part.oem, message };
    notify(message);
    nextTick(() => scanBarRef.value?.focus?.());
    return;
  }

  const existingIndex = cartItems.value.findIndex(
    (item) =>
      (item.id != null &&
        part.id != null &&
        String(item.id) === String(part.id)) ||
      (item.oem === part.oem &&
        (item.brand || 'GENERAL') === (part.brand || 'GENERAL')),
  );

  if (existingIndex !== -1) {
    const existing = cartItems.value[existingIndex];
    existing.quantity = Number(existing.quantity || 0) + 1;
    const unitsPerLine =
      existing.unit_code === 'base'
        ? 1
        : Math.max(1, Number(existing.packaging_qty) || 1);
    existing.base_quantity = existing.quantity * unitsPerLine;
    selectedIndex.value = existingIndex;
  } else {    const basePrice = pickPrice(part, client.value?.client_type || 'Mayorista');
    const packagingQty = packagingQtyFor(part);
    cartItems.value.push({
      id: part.id,
      oem: part.oem,
      name: part.name,
      brand: part.brand || 'GENERAL',
      price: basePrice,
      base_price: basePrice,
      packaging_price: basePrice * packagingQty,
      cost_price: part.cost_price || 0,
      image_url: part.image_url || '',
      stock: part.stock,
      tax_rate: part.tax_rate ?? 0.16,
      quantity: 1,
      unit_code: 'base',
      base_quantity: 1,
      base_unit: part.base_unit || '个',
      packaging_unit: part.packaging_unit || '箱',
      packaging_qty: packagingQty,
      units: Array.isArray(part.units) ? part.units : [],
      has_any_units:
        (Array.isArray(part.units) && part.units.length > 0) ||
        Boolean(part.has_any_units),
    });
    selectedIndex.value = cartItems.value.length - 1;
  }

  productQuery.value = '';
  productOpen.value = false;
  productIndex.value = 0;
  const added = cartItems.value[selectedIndex.value];
  lastScan.value = {
    status: 'ok',
    code: scanCode || part.barcode || part.oem || '',
    name: part.name || '',
    quantity: added?.quantity || 1,
  };
  nextTick(() => scanBarRef.value?.focus?.());
};

const handleProductKeydown = (e) => {
  if (!productResults.value.length) {
    if (e.key === 'Escape') {
      productQuery.value = '';
      productOpen.value = false;
    }
    if (
      e.key === 'Tab' &&
      !e.shiftKey &&
      !productQuery.value.trim() &&
      cartItems.value.length
    ) {
      e.preventDefault();
      selectedIndex.value = cartItems.value.length - 1;
      nextTick(() => cartTableRef.value?.focusLastQty());
    }
    if (
      e.key === 'ArrowDown' &&
      !productQuery.value.trim() &&
      cartItems.value.length
    ) {
      e.preventDefault();
      selectedIndex.value = 0;
      nextTick(() => cartTableRef.value?.focusFirstQty());
    }
    return;
  }
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    productIndex.value = (productIndex.value + 1) % productResults.value.length;
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    productIndex.value =
      (productIndex.value - 1 + productResults.value.length) %
      productResults.value.length;
  } else if (e.key === 'Enter') {
    e.preventDefault();
    const part = productResults.value[productIndex.value] || productResults.value[0];
    if (part) addWholesaleProduct(part);
  } else if (e.key === 'Escape') {
    productOpen.value = false;
  }
};

/* ───────── 客户选择（与 Facturación 共用同一选择器）───────── */
const ownClients = ref([]);
const clientsSource = computed(() =>
  ownClients.value.length ? ownClients.value : props.clientsList || [],
);
const clientPickerVisible = ref(false);
const client = ref(null);

const openClientPicker = () => {
  clientPickerVisible.value = true;
};

const selectClient = (c) => {
  client.value = c;
  clientPickerVisible.value = false;
};

// 新建客户由父级统一走 /api/clients，建好后回填并立即选中，避免 Mayor 再手动找。
const addNewClient = (created) => {
  if (!created?.id) return;
  const exists = ownClients.value.some((item) => item.id === created.id);
  if (!exists) ownClients.value = [created, ...ownClients.value];
  client.value = created;
  clientPickerVisible.value = false;
  showToast(localize("Cliente creado y seleccionado"));
};

defineExpose({ addNewClient });

const clearClient = () => {
  client.value = null;
};

onMounted(async () => {
  // 收银台只在用到时才加载客户，批发页必须自己取一次（含欠款/额度/账期）
  try {
    const res = await apiFetch('/api/clients');
    if (res.ok) ownClients.value = await res.json();
  } catch (e) {
    /* 取不到就用父组件传进来的列表 */
  }
});

/* ───────── 合计 ───────── */
const totalUsd = computed(() => goodsTotalUsd(cartItems.value));
const baseUsd = computed(() => baseTotalUsd(cartItems.value));
const taxUsd = computed(() => taxTotalUsd(totalUsd.value, baseUsd.value));

/* ───────── 手工改价审批 ───────── */
const catalogUnitPrice = (item) => {
  if (!item) return 0;
  if ((item.unit_code || 'base') === 'base') return Number(item.base_price) || 0;
  return Number(item.packaging_price) || 0;
};
const manualPriceLines = computed(() =>
  (cartItems.value || [])
    .map((item) => {
      const catalogPrice = catalogUnitPrice(item);
      const submittedPrice = Number(item.price) || 0;
      if (catalogPrice <= 0 || Math.abs(catalogPrice - submittedPrice) <= 0.01) {
        return null;
      }
      return {
        oem: item.oem,
        name: item.name,
        brand: item.brand,
        unit_code: item.unit_code || 'base',
        catalog_price: catalogPrice,
        submitted_price: submittedPrice,
        difference: submittedPrice - catalogPrice,
      };
    })
    .filter(Boolean),
);
const priceApprovalVisible = ref(false);
const priceApprovalItems = ref([]);
const priceApprovalError = ref('');

const closePriceApproval = () => {
  if (submitting.value) return;
  priceApprovalVisible.value = false;
  priceApprovalError.value = '';
};

const handlePriceApproval = ({ pin, reason }) => {
  priceApprovalVisible.value = false;
  priceApprovalError.value = '';
  performSubmit(pin || null, reason || '');
};

/* ───────── 提交 ───────── */
const submitting = ref(false);
const toast = ref('');
const toastTimer = ref(null);

const notify = (msg) => {
  toast.value = msg;
  clearTimeout(toastTimer.value);
  toastTimer.value = setTimeout(() => (toast.value = ''), 4000);
};

const openPrintWindow = () => {
  const win = window.open('about:blank', '_blank');
  if (!win) {
    notify('Habilite las ventanas emergentes para imprimir.');
    return null;
  }
  try {
    win.document.title = 'Preparando nota de entrega...';
    win.document.body.textContent = 'Preparando nota de entrega...';
  } catch (_) {
    /* about:blank 跨域限制时忽略 */
  }
  return win;
};

const printSalesVoucher = async (orderId, printWindow) => {
  let pdfObjectUrl = null;
  try {
    const res = await apiFetch(`/api/quotations/download/${orderId}?source=order`);
    if (!res.ok) throw new Error('No se pudo generar la nota de entrega.');
    if (!(res.headers.get('content-type') || '').includes('pdf'))
      throw new Error('La nota de entrega no se generó (respuesta no PDF).');

    pdfObjectUrl = URL.createObjectURL(await res.blob());
    const frame = printWindow.document.createElement('iframe');
    frame.title = 'Nota de entrega';
    frame.style.cssText = 'width:100%;height:100%;border:0';
    printWindow.document.body.style.margin = '0';
    printWindow.document.body.replaceChildren(frame);
    frame.addEventListener(
      'load',
      () => {
        window.setTimeout(() => {
          if (printWindow.closed) {
            URL.revokeObjectURL(pdfObjectUrl);
            return;
          }
          printWindow.focus();
          frame.contentWindow.focus();
          frame.contentWindow.print();
        }, 300);
      },
      { once: true },
    );
    frame.src = pdfObjectUrl;
    printWindow.addEventListener(
      'afterprint',
      () => {
        URL.revokeObjectURL(pdfObjectUrl);
        if (!printWindow.closed) printWindow.close();
      },
      { once: true },
    );
    window.setTimeout(() => URL.revokeObjectURL(pdfObjectUrl), 60_000);
  } catch (e) {
    if (pdfObjectUrl) URL.revokeObjectURL(pdfObjectUrl);
    if (printWindow && !printWindow.closed) printWindow.close();
    // 订单已经创建成功，只是单据没打出来：提示后可从 Facturas 补打
    notify(e?.message || 'Pedido creado, pero no se pudo imprimir. Reimprima desde Facturas.');
  }
};

const submit = () => {
  if (submitting.value) return;
  if (!client.value) {
    notify('Seleccione un cliente: el pedido mayorista va a crédito.');
    return;
  }
  if (!cartItems.value.length) {
    notify('El pedido está vacío.');
    return;
  }
  if (!Number(client.value.payment_terms || 0)) {
    notify('El cliente no tiene plazo de crédito configurado.');
    return;
  }
  if (manualPriceLines.value.length > 0) {
    priceApprovalItems.value = manualPriceLines.value;
    priceApprovalError.value = '';
    priceApprovalVisible.value = true;
    return;
  }
  performSubmit();
};

const performSubmit = async (approvalPin = null, priceReason = '') => {
  if (submitting.value) return;

  // 先同步打开打印窗口，保住用户手势，避免 await 后被浏览器拦截
  const printWindow = openPrintWindow();
  if (!printWindow) return;

  submitting.value = true;
  try {
    const payload = {
      client_id: client.value.id,
      client_name: client.value.name,
      payment_method: 'Pago_Mixto',
      sale_mode: 'mayor',
      payment_splits: { cardPos: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 },
      igtf_amount: 0,
      request_id: `wholesale-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
      items: cartItems.value.map((r) => ({
        oem: r.oem,
        name: r.name,
        brand: r.brand || 'GENERAL',
        quantity: r.quantity,
        price: r.price,
        unit_code: r.unit_code || 'base',
      })),
    };
    if (approvalPin) {
      payload.price_override_pin = approvalPin;
      payload.force_override_pin = approvalPin;
    }
    if (priceReason) payload.price_override_reason = priceReason;

    const res = await apiFetch('/api/pos/orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      if (
        res.status === 403 &&
        detail &&
        typeof detail === 'object' &&
        detail.code === 'PRICE_APPROVAL_REQUIRED'
      ) {
        if (printWindow && !printWindow.closed) printWindow.close();
        priceApprovalItems.value =
          Array.isArray(detail.overrides) && detail.overrides.length
            ? detail.overrides
            : manualPriceLines.value;
        priceApprovalError.value = detail.message || 'Cambio de precio requiere autorización.';
        priceApprovalVisible.value = true;
        return;
      }
      throw new Error(
        typeof detail === 'string'
          ? detail
          : detail?.message || data?.message || 'No se pudo crear el pedido.',
      );
    }
    if (!data.order_id) throw new Error('No se pudo identificar el pedido creado.');

    const saldo = Math.round((Number(data.total_usd || 0) - Number(data.paid_amount_usd || 0)) * 100) / 100;
    notify(`Pedido ${data.order_no || ''} creado · saldo ${formatMoney(saldo)}`);
    cartItems.value = [];
    selectedIndex.value = -1;
    priceApprovalVisible.value = false;
    priceApprovalItems.value = [];
    priceApprovalError.value = '';
    emit('refresh');
    await printSalesVoucher(data.order_id, printWindow);
  } catch (err) {
    if (printWindow && !printWindow.closed) printWindow.close();
    notify(err?.message || 'No se pudo crear el pedido.');
  } finally {
    submitting.value = false;
  }
};
</script>

<template>
  <div
    data-testid="pos-wholesale-view"
    class="fixed inset-0 z-[80] bg-surface-raised flex flex-col overflow-hidden text-primary font-sans transition-all"
  >
    <!-- 顶栏：与收银台共用同一套结构、按钮和尺寸 -->
    <PosHeader
      mode="wholesale"
      :quoteClientName="client?.name || ''"
      :selectedClientDetails="client"
      @open-client-modal="openClientPicker"
      :t="t"
      :currentUser="currentUser"
      :heldOrders="heldOrders"
      :isConnected="isConnected"
      :currentDateTime="currentDateTime"
      :bcvRate="bcvRate"
      :overdueCount="overdueCount"
      :hasItems="cartItems.length > 0"
      :showHoldActions="false"
      :showHistory="showHistory"
      :showCashClose="showCashClose"
      :showQuotations="canViewQuotations"
      :historyLabel="$tv('Facturas')"
      :allowModeSwitch="true"
      @switch-mode="$emit('switch-sale-mode', $event)"
      @open-history="$emit('open-history')"
      @open-overdue="$emit('open-overdue')"
      @open-quotations="$emit('open-quotations')"
      @open-help="$emit('open-help')"
      @open-shift="$emit('open-shift')"
      @confirm-exit="requestExit"
    />

    <PosClientPicker
      v-model:visible="clientPickerVisible"
      :clients="clientsSource"
      :selected-client="client"
      :selected-name="client?.name || ''"
      :allow-create="true"
      :create-label="$tv('Crear este cliente')"
      @select="selectClient"
      @clear="clearClient"
      @create="(name) => emit('create-client', name)"
    />

    <div class="flex-1 min-h-0 flex flex-col overflow-hidden p-2 gap-2">
      <PosScanBar
        ref="scanBarRef"
        :partsList="partsList"
        :status="lastScan"
        @add-part="({ part, code }) => addWholesaleProduct(part, code)"
        @not-found="handleScanNotFound"
        @move-selection="moveCartSelection"
        @adjust-qty="adjustSelectedQty"
      />
      <div class="flex-1 min-w-0 min-h-0 flex flex-col bg-surface rounded-xl border border-line/80 overflow-hidden shadow-sm">
        <PosCartTable
          ref="cartTableRef"
          :cartItems="cartItems"
          :partsList="partsList"
          :clientType="client?.client_type || 'Mayorista'"
          :selectedCartIndex="selectedIndex"
          :showDiscount="true"
          @update-cart="handleUpdateCart"
          @select-item="selectWholesaleItem"
          @stock-error="handleStockError"
          @request-search="focusSearch"
          @request-checkout="submit"
          @duplicate-error="notify"
        />
        <PosGridFooter
          mode="mayor"
          :item="selectedItem"
          :itemCount="cartItems.length"
          :totalUnits="cartUnitCount"
          priceLabel="Precio al mayor"
          :totalBase="baseUsd"
          :totalTax="taxUsd"
          :totalUsd="totalUsd"
          :hasItems="cartItems.length > 0 && Boolean(client)"
          :checkoutLabel="submitting ? 'Creando…' : (client ? 'Confirmar pedido a crédito' : 'Seleccione cliente')"
          checkoutVariant="wholesale"
          :checkoutLoading="submitting"
          shortcutLabel="Ctrl+Enter"
          @checkout="submit"
        />
      </div>
    </div>

    <!-- toast -->
    <div
      v-if="toast"
      class="fixed bottom-5 left-1/2 -translate-x-1/2 z-[90] rounded bg-surface border border-line px-3 py-2 text-sm text-primary shadow-lg"
    >
      {{ toast }}
    </div>

    <PosPriceApprovalModal
      :visible="priceApprovalVisible"
      :items="priceApprovalItems"
      :loading="submitting"
      :error="priceApprovalError"
      @cancel="closePriceApproval"
      @confirm="handlePriceApproval"
    />

    <ConfirmDialog
      :visible="exitConfirmVisible"
      icon="⚠"
      :title="$tv('¿Salir de Mayor?')"
      :message="$tv('Se perderá el pedido al mayor sin guardar.')"
      :confirm-text="$tv('Salir de Mayor')"
      @cancel="exitConfirmVisible = false"
      @confirm="emit('close')"
    />

</div>
</template>
