<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import PosCartTable from './PosCartTable.vue';
import PosScanBar from './PosScanBar.vue';
import PosHeader from './PosHeader.vue';
import PosGridFooter from './PosGridFooter.vue';
import PosClientPicker from './PosClientPicker.vue';
import PosRecallModal from './PosRecallModal.vue';
import PosPriceApprovalModal from './PosPriceApprovalModal.vue';
import ConfirmDialog from '../ConfirmDialog.vue';
import { apiFetch } from '../../utils/api';
import { pickPrice } from '../../utils/pricing';
import { goodsTotalUsd, baseTotalUsd, taxTotalUsd } from '../../utils/pos/calc';
import { formatMoney, formatBsAmount } from '../../utils/money';
import { usePermissions } from '../../composables/usePermissions';
import { localize } from '../../composables/useI18n';
import { usePosPrint } from '../../composables/usePosPrint';

const { hasPermission } = usePermissions();
const toastText = ref('');
const toastKind = ref('success');
const toastNotify = (message, type = 'success') => {
  toastText.value = message;
  toastKind.value = type;
  clearTimeout(toastTimerRef.value);
  toastTimerRef.value = setTimeout(() => (toastText.value = ''), 4000);
};
const toastTimerRef = ref(null);
const configRef = computed(() => props.systemConfig || {});
const { autoPrintReceipt } = usePosPrint(toastNotify, configRef);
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
  systemConfig: { type: Object, default: () => ({}) },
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

/* ───────── 挂单 / 取单（与 Detal 同一套接口，按 sale_mode=mayor 隔离）───────── */
const canHoldOrders = computed(() => hasPermission('pos:hold'));
const holdList = ref([]);
const recallModalVisible = ref(false);
const recallConfirmVisible = ref(false);
const pendingRecall = ref(null);
const isHolding = ref(false);
const holdText = computed(() =>
  localize({
    recallTitle: 'Ventas pendientes',
    recallBtn: 'Recuperar',
    recallVoid: 'Descartar',
    recallTime: 'Hora:',
    recallEmpty: 'No hay ventas pendientes',
    recallNoMatch: 'No hay ventas pendientes con esa búsqueda',
    recallSearch: 'Buscar N° o cliente…',
    recallFound: 'ventas',
    holdSuccess: 'Venta pausada. Puede recuperarla en Pendientes.',
    holdEmpty: 'Agregue productos antes de pausar la venta.',
    holdError: 'No se pudo pausar la venta. Intente de nuevo.',
    recallSuccess: 'Venta recuperada.',
    recallError: 'No se pudo recuperar la venta.',
  }),
);

const fetchHoldList = async () => {
  if (!canHoldOrders.value) {
    holdList.value = [];
    return;
  }
  try {
    const res = await apiFetch('/api/held-orders?sale_mode=mayor');
    holdList.value = res.ok ? await res.json() : [];
  } catch (e) {
    holdList.value = [];
  }
};

const holdCurrentOrder = async () => {
  if (!cartItems.value.length) {
    toastNotify(holdText.value.holdEmpty, 'error');
    return;
  }
  // 请求未回来前挡掉连按/自动重复，避免同一单被挂两次。
  if (isHolding.value) return;
  isHolding.value = true;
  try {
    const res = await apiFetch('/api/held-orders', {
      method: 'POST',
      body: JSON.stringify({
        client_name: client.value?.name || 'Cliente general',
        payment_method: 'Pago_Mixto',
        sale_mode: 'mayor',
        items: cartItems.value,
        total_amount: totalUsd.value,
      }),
    });
    if (res.ok) {
      cartItems.value.splice(0, cartItems.value.length);
      selectedIndex.value = -1;
      client.value = null;
      toastNotify(holdText.value.holdSuccess);
      fetchHoldList();
    } else {
      toastNotify(holdText.value.holdError, 'error');
    }
  } catch (e) {
    toastNotify(holdText.value.holdError, 'error');
  } finally {
    isHolding.value = false;
  }
};

const openRecallModal = async () => {
  await fetchHoldList();
  recallModalVisible.value = true;
};

const applyRecall = (order) => {
  if (!order) return;
  try {
    const parsed = JSON.parse(order.items_json || '[]');
    cartItems.value.splice(0, cartItems.value.length, ...parsed);
    selectedIndex.value = cartItems.value.length ? 0 : -1;
    client.value =
      clientsSource.value.find((c) => c.name === order.client_name) || null;
    apiFetch(`/api/held-orders/${order.id}`, { method: 'DELETE' }).then(fetchHoldList);
    recallModalVisible.value = false;
    recallConfirmVisible.value = false;
    pendingRecall.value = null;
    toastNotify(holdText.value.recallSuccess);
  } catch (e) {
    toastNotify(holdText.value.recallError, 'error');
  }
};

const recallOrder = (order) => {
  if (cartItems.value.length) {
    pendingRecall.value = order;
    recallConfirmVisible.value = true;
    return;
  }
  applyRecall(order);
};

const cancelRecallOrder = () => {
  recallConfirmVisible.value = false;
  pendingRecall.value = null;
};

const confirmRecallOrder = () => applyRecall(pendingRecall.value);

const deleteHeldOrder = async (id) => {
  await apiFetch(`/api/held-orders/${id}`, { method: 'DELETE' });
  fetchHoldList();
};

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
  if (document.querySelector('.erp-modal-content, .erp-modal-overlay')) return;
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
  // 长按功能键的系统自动重复会先清空购物车、再当成「空车取单」弹窗，只认第一次按下。
  if (e.repeat && /^F\d{1,2}$/.test(e.key)) {
    e.preventDefault();
    return;
  }
  if (document.querySelector('.erp-modal-content, .erp-modal-overlay')) return;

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

  // F8：车里有货就挂起，空车打开挂单池（与 Detal 同一套语义）
  if (e.key === 'F8') {
    e.preventDefault();
    if (!canHoldOrders.value) return;
    if (cartItems.value.length > 0) {
      holdCurrentOrder();
    } else {
      openRecallModal();
    }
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
  fetchHoldList();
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
  } else {    const basePrice = pickPrice(part, 'Mayorista');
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

  const added = cartItems.value[selectedIndex.value];
  lastScan.value = {
    status: 'ok',
    code: scanCode || part.barcode || part.oem || '',
    name: part.name || '',
    quantity: added?.quantity || 1,
  };
  nextTick(() => scanBarRef.value?.focus?.());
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

/* ───────── 当场收款 ───────── */
// Mayor 允许当场收款，余额才挂账；没有收款入口时大额单会被信用额度直接挡住。
const payVisible = ref(false);
const paySplit = ref({ cashUsd: 0, cashBs: 0, pagoMovil: 0, cardPos: 0 });
const payRate = computed(() => Number(props.bcvRate) || 0);
const payTotal = computed(() => Math.round(Number(totalUsd.value || 0) * 100) / 100);
const payTotalBs = computed(() => Math.round(payTotal.value * payRate.value * 100) / 100);
const paidBs = computed(() => Math.round(paidUsd.value * payRate.value * 100) / 100);
const paidUsd = computed(() => {
  const s = paySplit.value;
  const rate = payRate.value;
  const bs = (Number(s.cashBs) || 0) + (Number(s.pagoMovil) || 0) + (Number(s.cardPos) || 0);
  // 汇率未就绪时不能拿 1 冒充；Bs 渠道一律视为 0，由支付校验拦住。
  if (rate <= 0) {
    return Math.round((Number(s.cashUsd) || 0) * 100) / 100;
  }
  return Math.round(((Number(s.cashUsd) || 0) + bs / rate) * 100) / 100;
});
const creditUsd = computed(() => Math.max(0, Math.round((payTotal.value - paidUsd.value) * 100) / 100));
const payChangeUsd = computed(() => Math.max(0, Math.round((paidUsd.value - payTotal.value) * 100) / 100));
const cashCoverUsd = computed(() => {
  const rate = payRate.value;
  const cashBs = Number(paySplit.value.cashBs) || 0;
  return Math.round(
    ((Number(paySplit.value.cashUsd) || 0) + (rate > 0 ? cashBs / rate : 0)) * 100,
  ) / 100;
});
const payValid = computed(() => payChangeUsd.value <= cashCoverUsd.value + 0.009);
const openPayment = () => {
  payVisible.value = true;
};
const resetPayment = () => {
  paySplit.value = { cashUsd: 0, cashBs: 0, pagoMovil: 0, cardPos: 0 };
};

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
const notify = (msg) => toastNotify(msg, 'error');

const printThermalVoucher = async (data, items, payment) => {
  const cfg = props.systemConfig || {};
  const rate = Number(cfg.bcv_rate || props.bcvRate || 0);
  await autoPrintReceipt({
    company_name: cfg.company_name || 'TOS ERP',
    rif: cfg.rif || '',
    address: cfg.address || '',
    phone: cfg.phone || '',
    document_title: 'NOTA DE ENTREGA',
    order_no: data.order_no || '-',
    date: props.currentDateTime || new Date().toLocaleString('es-VE'),
    print_time: new Date().toLocaleString('es-VE'),
    client_name: data.client_name || client.value?.name || '',
    client_rif: client.value?.rif_or_cedula || '',
    cashier: props.currentUser?.username || 'Admin',
    exchange_rate: rate,
    items: items.map((r) => ({
      name: r.name,
      oem: r.oem || '',
      quantity: r.quantity,
      price: Number(r.price) || 0,
      tax_rate: r.tax_rate ?? 0.16,
    })),
    total_usd: Number(data.total_usd || 0),
    total_bs: Number(data.total_bs || 0),
    paid_amount_usd: Number(data.paid_amount_usd || 0),
    due_date: data.due_date || '',
    payment,
  });
};

const submit = () => {
  if (submitting.value) return;
  if (!client.value) {
    notify('Seleccione un cliente para facturar al mayor.');
    return;
  }
  if (!cartItems.value.length) {
    notify('El pedido está vacío.');
    return;
  }
  resetPayment();
  openPayment();
};

const confirmPayment = () => {
  if (submitting.value) return;
  if (!(payRate.value > 0)) {
    notify('La tasa BCV no está disponible. Actualice antes de cobrar.');
    return;
  }
  if (!payValid.value) {
    notify('El vuelto solo puede salir del efectivo.');
    return;
  }
  if (creditUsd.value > 0 && !Number(client.value?.payment_terms || 0)) {
    notify('El saldo queda a crédito y el cliente no tiene plazo configurado.');
    return;
  }
  payVisible.value = false;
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

  // 出票交给本地 print-agent（ESC/POS 静默打印），不再打开浏览器打印框。
  const soldItems = cartItems.value.map((r) => ({ ...r }));
  const payment = {
    cashUsd: Number(paySplit.value.cashUsd) || 0,
    cashBs: Number(paySplit.value.cashBs) || 0,
    pagoMovil: Number(paySplit.value.pagoMovil) || 0,
    cardPos: Number(paySplit.value.cardPos) || 0,
  };

  submitting.value = true;
  try {
    const payload = {
      client_id: client.value.id,
      client_name: client.value.name,
      payment_method: 'Pago_Mixto',
      sale_mode: 'mayor',
      payment_splits: {
        cardPos: Number(paySplit.value.cardPos) || 0,
        pagoMovil: Number(paySplit.value.pagoMovil) || 0,
        cashBs: Number(paySplit.value.cashBs) || 0,
        cashUsd: Number(paySplit.value.cashUsd) || 0,
      },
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
    resetPayment();
    priceApprovalVisible.value = false;
    priceApprovalItems.value = [];
    priceApprovalError.value = '';
    emit('refresh');
    await printThermalVoucher(data, soldItems, payment).catch((err) => {
      notify(err?.message || 'Pedido creado, pero no se pudo imprimir.');
    });
  } catch (err) {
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
      :heldOrders="holdList"
      :isConnected="isConnected"
      :currentDateTime="currentDateTime"
      :bcvRate="bcvRate"
      :overdueCount="overdueCount"
      :showHoldActions="canHoldOrders"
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
      @open-recall="openRecallModal"
    />

    <!-- 挂单池（Mayor 与 Detal 各看各的单，按 sale_mode 隔离） -->
    <PosRecallModal
      v-model:visible="recallModalVisible"
      :heldOrders="holdList"
      :t="t"
      :tExt="holdText"
      @recall="recallOrder"
      @delete="deleteHeldOrder"
    />

    <ConfirmDialog
      :visible="recallConfirmVisible"
      icon="⚠"
      :title="$tv('¿Reemplazar la venta actual?')"
      :message="$tv('La venta en curso se perderá y se cargará la venta pendiente.')"
      :confirm-text="$tv('Sí, recuperar')"
      :cancel-text="$tv('Cancelar')"
      @cancel="cancelRecallOrder"
      @confirm="confirmRecallOrder"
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
          :bcvRate="payRate"
          :cartItems="cartItems"
          :partsList="partsList"
          :clientType="'Mayorista'"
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
          :bcvRate="payRate"
          :hasItems="cartItems.length > 0 && Boolean(client)"
          :checkoutLabel="submitting ? 'Creando…' : (client ? 'Facturar' : 'Seleccione cliente')"
          checkoutVariant="wholesale"
          :checkoutLoading="submitting"
          shortcutLabel="Ctrl+Enter"
          @checkout="submit"
        />
      </div>
    </div>

    <!-- 当场收款：余额自动转成挂账 -->
    <Teleport to="body">
      <div
        v-if="payVisible"
        class="erp-modal-overlay fixed inset-0 z-[95] flex items-center justify-center bg-black/45 p-4"
        @click.self="payVisible = false"
      >
        <div class="w-full max-w-md rounded-xl border border-line bg-surface shadow-xl">
          <div class="flex items-center justify-between border-b border-line px-4 py-3">
            <h3 class="text-sm font-black text-primary">{{ $tv('Cobro del pedido') }}</h3>
            <button type="button" class="text-muted hover:text-primary" @click="payVisible = false">✕</button>
          </div>
          <div class="space-y-3 px-4 py-3">
            <div class="rounded-lg bg-surface-raised px-3 py-2 text-sm">
              <div class="flex items-baseline justify-between">
                <span class="text-muted">{{ $tv('Total') }}</span>
                <span class="text-right">
                  <strong class="font-mono text-base">{{ formatBsAmount(payTotalBs) }}</strong>
                  <span class="ml-2 font-mono text-xs text-muted">{{ formatMoney(payTotal) }}</span>
                </span>
              </div>
              <div class="mt-1 flex justify-between text-xs text-muted"><span>{{ $tv('Tasa') }}</span><span>{{ formatMoney(payRate) }} Bs/USD</span></div>
            </div>
            <label class="block text-xs font-bold text-muted">
              {{ $tv('Efectivo Bs') }}
              <input v-model.number="paySplit.cashBs" type="number" min="0" step="0.01" class="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2 text-right font-mono text-sm text-primary" />
            </label>
            <label class="block text-xs font-bold text-muted">
              {{ $tv('Efectivo USD') }}
              <input v-model.number="paySplit.cashUsd" type="number" min="0" step="0.01" class="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2 text-right font-mono text-sm text-primary" />
            </label>
            <div class="grid grid-cols-2 gap-2">
              <label class="block text-xs font-bold text-muted">
                {{ $tv('Pago Móvil') }}
                <input v-model.number="paySplit.pagoMovil" type="number" min="0" step="0.01" class="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2 text-right font-mono text-sm text-primary" />
              </label>
              <label class="block text-xs font-bold text-muted">
                {{ $tv('Punto de venta') }}
                <input v-model.number="paySplit.cardPos" type="number" min="0" step="0.01" class="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2 text-right font-mono text-sm text-primary" />
              </label>
            </div>
            <div class="rounded-lg border border-line px-3 py-2 text-sm">
              <div class="flex justify-between"><span class="text-muted">{{ $tv('Recibido') }}</span><span class="font-mono">{{ formatBsAmount(paidBs) }} <span class="text-xs text-muted">/ {{ formatMoney(paidUsd) }}</span></span></div>
              <div class="mt-1 flex justify-between">
                <span class="text-muted">{{ payChangeUsd > 0 ? $tv('Vuelto') : $tv('Saldo a crédito') }}</span>
                <strong :class="payChangeUsd > 0 ? 'text-success' : (creditUsd > 0 ? 'text-warning' : 'text-success')">
                  {{ formatBsAmount((payChangeUsd > 0 ? payChangeUsd : creditUsd) * payRate) }}
                  <span class="ml-1 text-xs font-normal text-muted">/ {{ formatMoney(payChangeUsd > 0 ? payChangeUsd : creditUsd) }}</span>
                </strong>
              </div>
              <p v-if="creditUsd > 0" class="mt-1 text-[11px] text-muted">
                {{ $tv('El saldo queda en la cuenta del cliente según su plazo de crédito.') }}
              </p>
            </div>
          </div>
          <div class="flex items-center justify-between gap-3 border-t border-line px-4 py-3">
            <div class="min-w-0">
              <div class="flex flex-wrap items-baseline gap-x-2">
                <span class="text-xs font-black uppercase tracking-wide text-muted">{{ $tv('Total') }}</span>
                <span class="whitespace-nowrap font-mono text-base font-black text-primary">{{ formatBsAmount(payTotalBs) }}</span>
                <span class="font-mono text-xs font-bold text-muted">{{ formatMoney(payTotal) }}</span>
              </div>
              <div class="mt-0.5 flex flex-wrap items-baseline gap-x-2 text-xs font-bold">
                <span class="text-muted">
                  {{ $tv('Recibido') }} <span class="font-mono text-primary">{{ formatBsAmount(paidBs) }}</span>
                </span>
                <span v-if="creditUsd > 0" class="text-warning">
                  {{ $tv('Saldo a crédito') }} <span class="font-mono">{{ formatBsAmount(creditUsd * payRate) }}</span>
                </span>
                <span v-else-if="payChangeUsd > 0" class="text-success">
                  {{ $tv('Vuelto') }} <span class="font-mono">{{ formatBsAmount(payChangeUsd * payRate) }}</span>
                </span>
              </div>
            </div>
            <div class="flex shrink-0 items-center gap-2">
              <button type="button" class="rounded-lg border border-line px-3 py-2 text-xs font-bold text-secondary" @click="payVisible = false">
                {{ $tv('Cancelar') }}
              </button>
              <button
                type="button"
                class="min-w-[150px] rounded-lg bg-accent px-4 py-2 text-sm font-black text-white disabled:opacity-50"
                :disabled="submitting || !payValid"
                @click="confirmPayment"
              >
                {{ submitting ? $tv('Procesando…') : $tv('Facturar') }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- toast -->
    <div
      v-if="toastText"
      class="fixed bottom-5 left-1/2 -translate-x-1/2 z-[90] rounded bg-surface border border-line px-3 py-2 text-sm text-primary shadow-lg"
    >
      {{ toastText }}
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
