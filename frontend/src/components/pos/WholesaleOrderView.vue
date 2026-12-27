<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import PosCartTable from './PosCartTable.vue';
import PosEmptyBrand from './PosEmptyBrand.vue';
import PosScanBar from './PosScanBar.vue';
import PosHeader from './PosHeader.vue';
import PosGridFooter from './PosGridFooter.vue';
import PosClientPicker from './PosClientPicker.vue';
import ClientFormModal from '../clients/ClientFormModal.vue';
import PosRecallModal from './PosRecallModal.vue';
import PosPriceApprovalModal from './PosPriceApprovalModal.vue';
import PosMoneyInput from './PosMoneyInput.vue';
import ConfirmDialog from '../ConfirmDialog.vue';
import BaseModal from '../ui/BaseModal.vue';
import AppButton from '../ui/AppButton.vue';
import { Banknote, CreditCard, Fingerprint, Smartphone, Wallet, X } from 'lucide-vue-next';
import { apiFetch, readApiError } from '../../utils/api';
import { normalizeTier, pickPrice } from '../../utils/pricing';
import {
  balanceUsd,
  baseTotalUsd,
  goodsTotalUsd,
  paidTotalBs,
  paidTotalUsd,
  taxTotalUsd,
} from '../../utils/pos/calc';
import { formatMoney, toMoney } from '../../utils/money';
import { usePermissions } from '../../composables/usePermissions';
import { localize } from '../../composables/useI18n';
import { useClientCreditControl } from '../../composables/useClientCreditControl';
import { usePosCart } from '../../composables/usePosCart';
import { usePosPrint } from '../../composables/usePosPrint';
import { printOrPreviewOrderA4 } from '../../utils/print/orderA4';
import { isDesktopShell } from '../../utils/print/pdf';
import {
  getEffectivePackQty,
  getFmcgPackUnit,
  resolveUnitQtyPerBase,
} from '../../utils/packaging';
import { buildReorderRow } from '../../utils/pos/reorder';
import { normalizeQty } from '../../utils/quantity';

const { hasPermission } = usePermissions();
const { consumeMayorQuoteDraft } = usePosCart();
const pendingQuoteId = ref(null);
const toastText = ref('');
const toastKind = ref('success');
const toastNotify = (message, type = 'success') => {
  toastText.value = message;
  toastKind.value = type;
  clearTimeout(toastTimerRef.value);
  toastTimerRef.value = setTimeout(() => (toastText.value = ''), 4000);
};
const toastTimerRef = ref(null);
// 报价的“看历史/删除”仍要 quotations:export；真正开报价单后端只要求 pos:access，
// 所以按钮不能拿导出权限当门槛，否则收银员在 Mayor 里看不到 Cotizar。
const canViewQuotations = computed(() => hasPermission('quotations:export'));
const canCreateQuotations = computed(() => hasPermission('pos:access'));
const canEditClients = computed(
  () => hasPermission('clients:manage') || hasPermission('clients:edit'),
);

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
  printerReady: { type: Boolean, default: false },
  overdueCount: { type: Number, default: 0 },
  heldOrders: { type: Array, default: () => [] },
  systemConfig: { type: Object, default: () => ({}) },
});

const { pdfPrinterReady, printPdfViaAgent } = usePosPrint(toastNotify, computed(() => props.systemConfig));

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
  'open-display',
  'display-state',
  'open-control-interno-preview',
]);

/* ───────── 挂单 / 取单（与 Detal 同一套接口，按 sale_mode=mayor 隔离）───────── */
const canHoldOrders = computed(() => hasPermission('pos:hold'));
const holdList = ref([]);
const recallModalVisible = ref(false);
const recallConfirmVisible = ref(false);
const pendingRecall = ref(null);
const isHolding = ref(false);
// 审计批次5 W1：幂等键一次结算生成一次，成功后才清空；
// 失败重试复用同一 id，后端不会把同一张批发单落两次。
const pendingRequestId = ref(null);
const pendingHeldOrderId = ref(null);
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
    // Mayor 只取回 Mayor 挂单，Detal / Facturación 的挂单不跨模式混用。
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
        sales_channel: 'mayor',
        items: cartItems.value,
        total_amount: totalUsd.value,
      }),
    });
    if (res.ok) {
      const previousHeldId = pendingHeldOrderId.value;
      pendingHeldOrderId.value = null;
      if (previousHeldId != null) {
        try {
          await apiFetch(`/api/held-orders/${previousHeldId}`, { method: 'DELETE' });
        } catch {
          // 跨账号重挂时若旧单无权删除，不阻断本次新挂单成功流程
        }
      }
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
    // 审计批次5 W3：挂单行补回单位/换算/税率快照，箱装线不再按主单位少扣库存。
    const parsed = JSON.parse(order.items_json || '[]').map((row) => {
      const part = props.partsList.find(
        (p) => p.code === row.code && (p.brand || 'GENERAL') === (row.brand || 'GENERAL'),
      );
      return {
        ...row,
        tax_rate: row.tax_rate ?? part?.tax_rate ?? 0.16,
        unit_code: row.unit_code || null,
        base_quantity: row.base_quantity || null,
        base_unit_allows_decimal:
          row.base_unit_allows_decimal ??
          part?.base_unit_allows_decimal ??
          false,
        units: Array.isArray(part?.units) ? part.units : row.units || [],
      };
    });
    cartItems.value.splice(0, cartItems.value.length, ...parsed);
    selectedIndex.value = cartItems.value.length ? 0 : -1;
    client.value =
      clientsSource.value.find((c) => c.name === order.client_name) || null;
    // 挂单改为结账时由后端原子核销（同时把录单人写入 salesperson）
    pendingHeldOrderId.value = order.id;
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
  // 收款面板也是普通浮层，不能被下面的 .erp-modal-overlay 兜底逻辑吃掉 ESC。
  if (payVisible.value) {
    payVisible.value = false;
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

  // F4：与 Detal 一致，直接跳到当前行单价格并全选，改价继续走审批。
  if (e.key === 'F4') {
    e.preventDefault();
    if (!cartItems.value.length) return;
    const index = Math.min(
      Math.max(selectedIndex.value, 0),
      cartItems.value.length - 1,
    );
    cartTableRef.value?.focusPrice?.(index);
    return;
  }

  if (e.key === 'F6') {
    if (!props.showHistory) return;
    e.preventDefault();
    emit('open-history');
    return;
  }

  // F8：车里有货就挂起，空车打开挂单池（与 Detal 同一套语义）
  if (e.key === 'F8') {
    e.preventDefault();
    if (e.repeat) return;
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
const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();

onMounted(() => {
  loadClientCreditControl();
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
  return item && item.code ? item : null;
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
    if (!length) {
      selectedIndex.value = -1;
      pendingQuoteId.value = null;
      pendingHeldOrderId.value = null;
    } else if (selectedIndex.value < 0 || selectedIndex.value >= length) selectedIndex.value = 0;
  },
);

const handleUpdateCart = (items) => {
  const normalized = items.map((row) => {
    const part = props.partsList.find((p) => p.code === row.code) || {};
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
  const message = `${localize('Sin stock')}: ${part?.code || ''}`;
  lastScan.value = { status: 'error', code: part?.code || '', message };
  notify(message);
};

const handleUnitRounded = (info = {}) => {
  const label = info.unitLabel || '';
  toastNotify(
    `${info.code || ''}: ${localize('Cantidad ajustada al empaque')} ${info.fromQty} → ${info.toQty} ${label}`.trim(),
    'error',
  );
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
    code: item.code || '',
    name: item.name || '',
    quantity: Math.max(1, Number(item.quantity || 1) + delta),
  };
  nextTick(() => cartTableRef.value?.scrollToCartIndex?.(index));
};

const addWholesaleProduct = (part, scanCode = '') => {
  if (Number(part?.stock) <= 0) {
    const message = `${part.code}: ${localize('sin stock')}`;
    lastScan.value = { status: 'error', code: part.code, message };
    notify(message);
    nextTick(() => scanBarRef.value?.focus?.());
    return;
  }

  const existingIndex = cartItems.value.findIndex(
    (item) =>
      (item.id != null &&
        part.id != null &&
        String(item.id) === String(part.id)) ||
      (item.code === part.code &&
        (item.brand || 'GENERAL') === (part.brand || 'GENERAL')),
  );

  if (existingIndex !== -1) {
    const existing = cartItems.value[existingIndex];
    existing.quantity = normalizeQty(Number(existing.quantity || 0) + 1, {
      allowDecimal:
        (existing.unit_code || 'base') === 'base' &&
        Boolean(existing.base_unit_allows_decimal),
      min: 1,
    });
    const unitsPerLine =
      existing.unit_code === 'base'
        ? 1
        : resolveUnitQtyPerBase(part, existing.unit_code);
    existing.units = Array.isArray(part.units) ? part.units : existing.units || [];
    existing.base_quantity = Number((existing.quantity * unitsPerLine).toFixed(4));
    selectedIndex.value = existingIndex;
  } else {
    const basePrice = Number(pickPrice(part, clientPriceTier.value) || 0);
    const packUnit = getFmcgPackUnit(part);
    const packagingQty = getEffectivePackQty(part);
    const packagingLabel =
      packUnit?.name ||
      (part.packaging_unit && part.packaging_unit !== '↑'
        ? part.packaging_unit
        : 'Caja');
    // Mayor 开单台默认按包装单位录入；没有包装单位的商品仍按基本单位。
    const hasPackaging =
      packagingQty > 1 && Boolean(packUnit?.code || (part.packaging_unit && part.packaging_unit !== '↑'));
    const unitCode = hasPackaging ? (packUnit?.code || 'box') : 'base';
    const packagingPrice = toMoney(basePrice * (hasPackaging ? packagingQty : 1));
    cartItems.value.push({
      id: part.id,
      code: part.code,
      name: part.name,
      brand: part.brand || 'GENERAL',
      price: hasPackaging ? packagingPrice : basePrice,
      base_price: basePrice,
      // Mayor 默认 Normal；选客户后全单重算到客户档位。
      price_tier: clientPriceTier.value,
      tier_manual: false,
      packaging_price: packagingPrice,
      cost_price: part.cost_price || 0,
      image_url: part.image_url || '',
      stock: part.stock,
      tax_rate: part.tax_rate ?? 0.16,
      quantity: 1,
      base_unit_allows_decimal: Boolean(part.base_unit_allows_decimal),
      unit_code: unitCode,
      base_quantity: hasPackaging ? packagingQty : 1,
      base_unit: part.base_unit || '个',
      packaging_unit: packagingLabel || '箱',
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
    code: scanCode || part.code || '',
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
const clientPriceTier = computed(() =>
  normalizeTier(client.value?.client_type || 'Normal'),
);

// 选客户 / 清客户后整单重算：Mayor 默认 Normal，客户有档位就跟客户档位。
// 手选过 Tarifa 的行保留手选值，避免改客户时把收银员刚选的档位冲掉。
const repriceCartForClient = () => {
  const tier = clientPriceTier.value;
  (cartItems.value || []).forEach((item) => {
    const part = props.partsList.find(
      (candidate) =>
        candidate.code === item.code &&
        (candidate.brand || 'GENERAL') === (item.brand || 'GENERAL'),
    );
    if (!part) return;
    const nextTier = item.tier_manual ? normalizeTier(item.price_tier) : tier;
    const basePrice = Number(pickPrice(part, nextTier) || 0);
    const defaultPackQty = getEffectivePackQty(part);
    const isBase = (item.unit_code || 'base') === 'base';
    // 多级包装：按当前选中的 unit_code 取换算系数，不再一律套默认包装价。
    const unitsPerLine = isBase ? 1 : resolveUnitQtyPerBase(part, item.unit_code);
    item.price_tier = nextTier;
    item.base_price = basePrice;
    item.units = Array.isArray(part.units) ? part.units : item.units || [];
    item.packaging_qty = isBase ? defaultPackQty : unitsPerLine;
    item.packaging_price = toMoney(basePrice * item.packaging_qty);
    item.price = isBase ? basePrice : toMoney(basePrice * unitsPerLine);
    item.base_quantity = Number((Number(item.quantity || 0) * unitsPerLine).toFixed(4));
  });
};

const searchClientsForPicker = async (query) => {
  try {
    const res = await apiFetch(
      `/api/clients/lookup?q=${encodeURIComponent(query)}&limit=50`,
    );
    if (!res.ok) return [];
    const data = await res.json();
    return data.items || [];
  } catch (e) {
    console.error('搜索客户失败', e);
    return [];
  }
};

const openClientPicker = () => {
  clientPickerVisible.value = true;
};

const selectClient = (c) => {
  client.value = c;
  clientPickerVisible.value = false;
  repriceCartForClient();
};

// 新建客户由父级统一走 /api/clients，建好后回填并立即选中，避免 Mayor 再手动找。
const addNewClient = (created) => {
  if (!created?.id) return;
  const exists = ownClients.value.some((item) => item.id === created.id);
  if (!exists) ownClients.value = [created, ...ownClients.value];
  client.value = created;
  clientPickerVisible.value = false;
  repriceCartForClient();
  toastNotify(localize("Cliente creado y seleccionado"));
};

// 历史订单重新加入购物车：替换当前 Mayor 购物车，数量/单位沿用原单，价格按当前客户档位重算。
const loadHistoryOrder = (items = []) => {
  const byCode = new Map(
    (props.partsList || []).map((part) => [String(part?.code || '').trim(), part]),
  );
  const rows = [];
  let skipped = 0;
  for (const item of items) {
    const part = byCode.get(String(item?.code || '').trim());
    const row = buildReorderRow(part, item, clientPriceTier.value);
    if (row) rows.push(row);
    else skipped += 1;
  }
  if (!rows.length) return { count: 0, skipped };
  cartItems.value = rows;
  selectedIndex.value = 0;
  lastScan.value = { status: 'ok', code: '', name: '', quantity: rows.length };
  nextTick(() => cartTableRef.value?.scrollToCartIndex?.(0));
  return { count: rows.length, skipped };
};

defineExpose({
  addNewClient,
  loadHistoryOrder,
  cartCount: () => cartItems.value.length,
});

const clearClient = () => {
  client.value = null;
  repriceCartForClient();
};

// 报价列表点“Cargar a Mayor”后，由这里接管一次性草稿。
// 报价快照已经带客户/档位/单位，不在 Mayor 再套一次折扣或重算价格。
const applyMayorQuoteDraft = (draft) => {
  if (!draft || !Array.isArray(draft.items) || !draft.items.length) return;
  cartItems.value.splice(
    0,
    cartItems.value.length,
    ...draft.items.map((row) => ({ ...row })),
  );
  selectedIndex.value = 0;
  pendingQuoteId.value = draft.quotationId ?? null;

  const wantedId = draft.clientId;
  const wantedName = String(draft.clientName || '').trim();
  const matched =
    (wantedId != null &&
      clientsSource.value.find((row) => String(row.id) === String(wantedId))) ||
    (wantedName &&
      clientsSource.value.find((row) => String(row.name) === wantedName)) ||
    null;
  client.value = matched;

  if (client.value) {
    cartItems.value.forEach((item) => {
      if (!item.price_tier) item.price_tier = clientPriceTier.value;
    });
  }

  if (!matched) {
    const genericName =
      !wantedName || /^cliente\s+general$/i.test(wantedName) || wantedName === 'Consumidor final';
    toastNotify(
      genericName
        ? localize('Cotización cargada. Seleccione el cliente')
        : `${localize('Cotización cargada. Seleccione el cliente')}: ${wantedName}`,
      'error',
    );
  } else {
    toastNotify(
      `${localize('Cotización cargada a Mayor')}: ${draft.quotationNo || ''}`.trim(),
      'success',
    );
  }
};

const editClientVisible = ref(false);
const editingClient = ref({});
const savingEditedClient = ref(false);

const openEditClient = async (row) => {
  if (!row?.id) return;
  try {
    // 选客列表只有精简字段；先取完整档案，避免保存时把地址/备注/额度清空。
    const res = await apiFetch(`/api/clients/${row.id}/edit-profile`);
    if (!res.ok) {
      toastNotify(await readApiError(res), 'error');
      return;
    }
    editingClient.value = await res.json();
    clientPickerVisible.value = false;
    editClientVisible.value = true;
  } catch (e) {
    toastNotify(localize('No se pudo abrir el cliente'), 'error');
  }
};

const saveEditedClient = async (form) => {
  const clientId = editingClient.value?.id;
  if (!clientId) return;
  const payload = {
    ...editingClient.value,
    ...form,
    name: String(form.name || '').trim(),
    client_code: String(form.client_code || '').trim(),
    store_name: String(form.store_name || '').trim(),
    address: String(form.address || '').trim(),
    phone: String(form.phone || '').trim(),
    rif_or_cedula: String(form.rif_or_cedula || '').trim().toUpperCase(),
    notes: String(form.notes || '').trim(),
    credit_limit: Math.max(0, Number(form.credit_limit) || 0),
    discount_percent: Math.min(100, Math.max(0, Number(form.discount_percent) || 0)),
    payment_terms: Math.max(0, Math.trunc(Number(form.payment_terms) || 0)),
  };
  if (!payload.name) {
    toastNotify(localize('El nombre es obligatorio'), 'error');
    return;
  }
  savingEditedClient.value = true;
  try {
    const res = await apiFetch(`/api/clients/${clientId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      toastNotify(await readApiError(res), 'error');
      return;
    }
    const data = await res.json();
    const rows = [...clientsSource.value];
    const idx = rows.findIndex((row) => String(row.id) === String(clientId));
    if (idx >= 0) rows.splice(idx, 1, { ...rows[idx], ...data });
    else rows.unshift(data);
    ownClients.value = rows;
    if (String(client.value?.id) === String(clientId)) client.value = data;
    editClientVisible.value = false;
    clientPickerVisible.value = true;
    toastNotify(localize('Cliente actualizado'));
  } catch (e) {
    toastNotify(localize('No se pudo actualizar el cliente'), 'error');
  } finally {
    savingEditedClient.value = false;
  }
};

onMounted(async () => {
  // 收银台只在用到时才加载客户，批发页必须自己取一次（含欠款/额度/账期）
  try {
    const res = await apiFetch('/api/clients');
    if (res.ok) ownClients.value = await res.json();
  } catch (e) {
    /* 取不到就用父组件传进来的列表 */
  }
  // 报价列表只把草稿交给 Mayor，商品不会进入 Detal 的共享购物车。
  applyMayorQuoteDraft(consumeMayorQuoteDraft());
});

/* ───────── 合计 ───────── */
// 审计批次5 W2：后端按客户档案折扣落单，前端必须同口径显示，
// 否则收银台按全价收钱、后端按折后入账，挂账/找零全错。
const effectiveDiscountPercent = computed(() => {
  const pct = Number(client.value?.discount_percent || 0);
  return Math.min(100, Math.max(0, pct));
});
const totalUsd = computed(() => goodsTotalUsd(cartItems.value, effectiveDiscountPercent.value));

/* ───────── 客显（第二块屏）───────── */
// 客显窗口由父级 PosView 统一打开；这里只把 Mayor 的购物车整理成 payload。
function displayState() {
  const items = cartItems.value.map((item) => ({
    name: item.name || '',
    quantity: Number(item.quantity || 0),
    lineTotalUsd:
      Math.round(
        Number(item.price || 0) *
          Number(item.quantity || 0) *
          (1 - effectiveDiscountPercent.value / 100) *
          100,
      ) / 100,
  }));
  const customerName = client.value?.name || '';
  return {
    mode: 'cart',
    items,
    totalUsd: totalUsd.value,
    totalBs: Math.round(totalUsd.value * Number(props.bcvRate || 0) * 100) / 100,
    bcvRate: Number(props.bcvRate || 0),
    customerName: ['Cliente general', 'Cliente General', 'Consumidor final'].includes(customerName)
      ? ''
      : customerName,
  };
}
function handleOpenDisplay() {
  emit('display-state', displayState());
  emit('open-display');
}
watch(
  () => [
    cartItems.value.length,
    cartItems.value.map((item) => `${item.name}:${item.quantity}:${item.price}`).join('|'),
    totalUsd.value,
    Number(props.bcvRate || 0),
    client.value?.name || '',
  ],
  () => emit('display-state', displayState()),
  { immediate: true },
);
const baseUsd = computed(() => baseTotalUsd(cartItems.value, effectiveDiscountPercent.value));
const taxUsd = computed(() => taxTotalUsd(totalUsd.value, baseUsd.value));

/* ───────── 当场收款 ───────── */
// Mayor 允许当场收款，余额才挂账；没有收款入口时大额单会被信用额度直接挡住。
const payVisible = ref(false);
const payAmountRef = ref(null);
const payAmountStyle = ref({});
let payAmountFrame = 0;

// 与 Detal 收款面板同一口径：金额位数超长时逐级缩小，不能穿出左栏。
const fitPayAmount = () => {
  if (payAmountFrame) cancelAnimationFrame(payAmountFrame);
  payAmountFrame = requestAnimationFrame(() => {
    const el = payAmountRef.value;
    if (!el) return;
    el.style.fontSize = '';
    const baseSize = Number.parseFloat(window.getComputedStyle(el).fontSize) || 60;
    let size = baseSize;
    const available = el.clientWidth;
    if (available > 0) {
      while (size > 18 && el.scrollWidth > available + 1) {
        size -= 2;
        el.style.fontSize = `${size}px`;
      }
    }
    payAmountStyle.value = { fontSize: `${size}px` };
  });
};
const paySplit = ref({ cashUsd: 0, cashBs: 0, pagoMovil: 0, biopago: 0, cardPos: 0 });
// 审计批次5 W7：收款用可刷新汇率；提交前重新拉取权威值，
// 避免页面打开期间 BCV 变价导致欠款/找零与收银员所见不一致。
const livePayRate = ref(Number(props.bcvRate) || 0);
watch(
  () => props.bcvRate,
  (v) => {
    livePayRate.value = Number(v) || 0;
  },
);
const payRate = computed(() => livePayRate.value);
const payTotal = computed(() => Math.round(Number(totalUsd.value || 0) * 100) / 100);
const payTotalBs = computed(() => Math.round(payTotal.value * payRate.value * 100) / 100);
// 与 Detal 共用同一份实收/余额口径（utils/pos/calc），不再各算一套。
const paidUsd = computed(() => paidTotalUsd(paySplit.value, payRate.value));
// Bs 原币实收不经过 USD 分舍入反乘，避免 100 Bs 显示成 103,35 Bs。
const paidBs = computed(() => paidTotalBs(paySplit.value, payRate.value));
const creditUsd = computed(() => Math.max(0, balanceUsd(payTotal.value, paidUsd.value)));
const payChangeUsd = computed(() => Math.max(0, balanceUsd(paidUsd.value, payTotal.value)));
const creditBs = computed(() =>
  creditUsd.value > 0 ? Math.max(0, toMoney(payTotalBs.value - paidBs.value)) : 0,
);
const payChangeBs = computed(() =>
  payChangeUsd.value > 0 ? Math.max(0, toMoney(paidBs.value - payTotalBs.value)) : 0,
);
const cashCoverUsd = computed(() => {
  const rate = payRate.value;
  const cashBs = Number(paySplit.value.cashBs) || 0;
  return Math.round(
    ((Number(paySplit.value.cashUsd) || 0) + (rate > 0 ? cashBs / rate : 0)) * 100,
  ) / 100;
});
const payValid = computed(() => payChangeUsd.value <= cashCoverUsd.value + 0.009);
// 空格是单渠道开关：有金额先清空，再按一次补足剩余应收（与 Detal 同口径）。
const fillPayRemaining = (channel) => {
  const current = Number(paySplit.value[channel]) || 0;
  if (current > 0.009) {
    paySplit.value[channel] = 0;
    return;
  }
  if (channel !== 'cashUsd' && !(payRate.value > 0)) return;
  const remainingUsd = Math.max(0, Number(creditUsd.value) || 0);
  const value = channel === 'cashUsd' ? remainingUsd : remainingUsd * payRate.value;
  paySplit.value[channel] = toMoney(value);
};
// 币种切换与参考号：与 Detal 的 PosPaymentPanel 口径一致（只改展示币种，不改记账口径）。
const payCurrency = ref('BS');
watch([payTotal, payRate, payCurrency, payVisible], () => nextTick(fitPayAmount));
onMounted(() => {
  if (payVisible.value) nextTick(fitPayAmount);
});
onBeforeUnmount(() => {
  if (payAmountFrame) cancelAnimationFrame(payAmountFrame);
});
const payReference = ref('');
const cardPosRef = ref(null);
const biopagoRef = ref(null);
const pagoMovilRef = ref(null);
const cashBsRef = ref(null);
const cashUsdRef = ref(null);
const referenceRef = ref(null);
const setPayCurrency = (currency) => {
  if (currency !== 'USD' && currency !== 'BS') return;
  payCurrency.value = currency;
};
const togglePayCurrency = () => setPayCurrency(payCurrency.value === 'USD' ? 'BS' : 'USD');
const focusPayChannel = (channel) => {
  const map = {
    cardPos: cardPosRef,
    biopago: biopagoRef,
    pagoMovil: pagoMovilRef,
    cashBs: cashBsRef,
    cashUsd: cashUsdRef,
  };
  nextTick(() => map[channel]?.value?.focus());
};
// 与 Detal 的 money() 一致：Bs 用 "Bs 1.234,56"，USD 用 "$ 1,234.56"。
const payMoney = (usd, bsValue = null) =>
  payCurrency.value === 'USD'
    ? formatMoney(usd)
    : `Bs ${formatMoney(bsValue ?? Number(usd || 0) * payRate.value, { withSymbol: false })}`;
// 超大字号只放数字，币种由右上角标签标注（Detal 同款）。
const payAmountText = (usd) =>
  payCurrency.value === 'USD'
    ? formatMoney(usd, { withSymbol: false })
    : formatMoney(Number(usd || 0) * payRate.value, { withSymbol: false });
const payProgress = computed(() => {
  if (!(payTotal.value > 0)) return 0;
  return Math.min(100, Math.round((Math.min(paidUsd.value, payTotal.value) / payTotal.value) * 100));
});
const handlePayEnter = () => {
  if (submitting.value || !payValid.value) return;
  confirmPayment();
};
const handlePayKeydown = (event) => {
  // Shift+F2 = Biopago，和 Detal/Facturación 面板保持同一快捷键。
  if (event.key === 'F2' && event.shiftKey) {
    event.preventDefault();
    focusPayChannel('biopago');
    return;
  }
  const keyMap = { F1: 'cardPos', F2: 'pagoMovil', F3: 'cashBs', F4: 'cashUsd' };
  if (keyMap[event.key]) {
    event.preventDefault();
    focusPayChannel(keyMap[event.key]);
    return;
  }
  if (event.key === 'F5') {
    event.preventDefault();
    togglePayCurrency();
    return;
  }
  if (event.key === 'F8') {
    event.preventDefault();
    nextTick(() => referenceRef.value?.focus());
  }
};
const payError = ref('');
const focusFirstPayInput = () => {
  const order = ['cardPos', 'biopago', 'pagoMovil', 'cashBs', 'cashUsd'];
  focusPayChannel(order.find((channel) => Number(paySplit.value[channel]) > 0) || 'cashBs');
};
watch(
  [paySplit, payReference],
  () => {
    if (payError.value) payError.value = '';
  },
  { deep: true },
);
const openPayment = () => {
  payError.value = '';
  payVisible.value = true;
  nextTick(() => focusPayChannel('cashBs'));
};
const resetPayment = () => {
  paySplit.value = { cashUsd: 0, cashBs: 0, pagoMovil: 0, biopago: 0, cardPos: 0 };
  payReference.value = '';
  payError.value = '';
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
        code: item.code,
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
const isGeneratingQuote = ref(false);
const quoteResultVisible = ref(false);
const quoteResult = ref(null);
const quoteReprinting = ref(false);
const notify = (msg) => toastNotify(msg, 'error');

// 报价是付款前的动作：只生成快照并打印 A4，不扣库存、不产生订单/应收。
const generateQuotation = async () => {
  if (isGeneratingQuote.value || submitting.value) return;
  if (!canCreateQuotations.value) {
    notify(localize('No tiene permiso para crear cotizaciones.'));
    return;
  }
  if (!cartItems.value.length) {
    notify(localize('El pedido está vacío.'));
    return;
  }

  let pdfWindow = null;
  if (!isDesktopShell() && !pdfPrinterReady.value) {
    // 先占住用户手势，避免 await 后新窗口被浏览器拦截。
    pdfWindow = window.open('about:blank', '_blank');
    if (pdfWindow) {
      try {
        pdfWindow.document.title = 'Cargando PDF...';
        pdfWindow.document.body.textContent = 'Cargando PDF...';
      } catch (_) {
        /* about:blank 在部分壳内不可写，交给 A4 helper 兜底 */
      }
    }
  }

  isGeneratingQuote.value = true;
  let quotation = null;
  try {
    const response = await apiFetch('/api/quotations/generate', {
      method: 'POST',
      body: JSON.stringify({
        client_id: client.value?.id ?? null,
        client_name: client.value?.name || 'Cliente General',
        lang: 'es',
        payment_method: 'quotation',
        sale_mode: 'mayor',
        items: cartItems.value.map((item) => ({
          code: item.code,
          name: item.name,
          brand: item.brand || 'GENERAL',
          quantity: item.quantity,
          price: item.price,
          unit_code: item.unit_code || 'base',
          base_quantity: item.base_quantity ?? null,
          base_price: item.base_price ?? null,
          packaging_price: item.packaging_price ?? null,
          packaging_qty: item.packaging_qty ?? null,
          price_tier: item.price_tier || (client.value ? clientPriceTier.value : null),
          tier_manual: Boolean(item.tier_manual),
        })),
      }),
    });
    if (!response.ok) throw new Error(await readApiError(response));
    quotation = await response.json();

    const recordId = Number(quotation.quotation_id);
    if (!Number.isInteger(recordId) || recordId <= 0) {
      throw new Error(localize('No se pudo identificar la cotización generada.'));
    }

    let printHandled = false;
    let printError = '';
    try {
      printHandled = await printOrPreviewOrderA4(recordId, {
        win: pdfWindow,
        source: 'quotation',
        filename: `Cotizacion_${quotation.quotation_no || recordId}.pdf`,
        printViaAgent: printPdfViaAgent,
      });
    } catch (printErr) {
      if (pdfWindow && !pdfWindow.closed) pdfWindow.close();
      printError = printErr?.message || localize('No se pudo imprimir el PDF.');
    }
    pdfWindow = null;

    cartItems.value = [];
    selectedIndex.value = -1;
    pendingQuoteId.value = null;
    resetPayment();
    emit('refresh');
    quoteResult.value = {
      id: recordId,
      no: quotation.quotation_no || String(recordId),
      state: printError ? 'error' : (printHandled ? 'ready' : 'downloaded'),
      message: printError
        ? `${localize('La cotización se guardó, pero el PDF no se pudo imprimir.')} ${printError}`
        : (printHandled
          ? localize('PDF abierto o enviado a la impresora.')
          : localize('PDF descargado')),
    };
    quoteResultVisible.value = true;
  } catch (err) {
    if (pdfWindow && !pdfWindow.closed) pdfWindow.close();
    // 报价单已经落库时也清空，避免用户重试生成重复报价。
    if (quotation) {
      cartItems.value = [];
      selectedIndex.value = -1;
      pendingQuoteId.value = null;
      resetPayment();
      emit('refresh');
      quoteResult.value = {
        id: Number(quotation.quotation_id),
        no: quotation.quotation_no || String(quotation.quotation_id),
        state: 'error',
        message: `${localize('La cotización se guardó, pero el PDF no se pudo imprimir.')} ${err?.message || ''}`.trim(),
      };
      quoteResultVisible.value = true;
    } else {
      notify(err?.message || localize('No se pudo generar la cotización.'));
    }
  } finally {
    isGeneratingQuote.value = false;
  }
};

const reprintQuote = async () => {
  const quote = quoteResult.value;
  if (!quote?.id || quoteReprinting.value) return;
  quoteReprinting.value = true;
  let pdfWindow = null;
  if (!isDesktopShell() && !pdfPrinterReady.value) {
    pdfWindow = window.open('about:blank', '_blank');
  }
  try {
    const handled = await printOrPreviewOrderA4(quote.id, {
      win: pdfWindow,
      source: 'quotation',
      filename: `Cotizacion_${quote.no || quote.id}.pdf`,
      printViaAgent: printPdfViaAgent,
    });
    quote.state = handled ? 'ready' : 'downloaded';
    quote.message = handled
      ? localize('PDF abierto o enviado a la impresora.')
      : localize('PDF descargado');
  } catch (err) {
    if (pdfWindow && !pdfWindow.closed) pdfWindow.close();
    quote.state = 'error';
    quote.message = `${localize('No se pudo imprimir el PDF.')} ${err?.message || ''}`.trim();
  } finally {
    pdfWindow = null;
    quoteReprinting.value = false;
  }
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

const refreshBcvRate = async () => {
  try {
    const res = await apiFetch('/api/settings/bcv-rate');
    if (res.ok) {
      const data = await res.json();
      const rate = Number(data.rate) || 0;
      if (rate > 0 && !data.stale) {
        if (Math.abs(rate - payRate.value) > 0.0001) {
          livePayRate.value = rate;
          return false;
        }
      }
    }
  } catch (_) {
    /* 拉不到保持原值，提交由后端最终校验 */
  }
  return true;
};

const confirmPayment = async () => {
  if (submitting.value) return;
  payError.value = '';
  if (!(payRate.value > 0)) {
    payError.value = localize('La tasa BCV no está disponible. Actualice antes de cobrar.');
    return;
  }
  if (!(await refreshBcvRate())) {
    payError.value = localize('La tasa BCV se actualizó. Verifique el cobro antes de confirmar.');
    return;
  }
  if (!payValid.value) {
    payError.value = localize('El vuelto solo puede salir del efectivo.');
    return;
  }
  if (creditUsd.value > 0 && clientCreditControlEnabled.value) {
    const creditLimit = Number(client.value?.credit_limit || 0);
    const currentDebt = Number(client.value?.debt || 0);
    if (creditLimit > 0 && currentDebt + creditUsd.value > creditLimit + 0.009) {
      payError.value = localize('Límite de crédito excedido') + ` (${formatMoney(currentDebt)} + ${formatMoney(creditUsd.value)} / ${formatMoney(creditLimit)})`;
      return;
    }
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

  submitting.value = true;
  try {
    const payload = {
      client_id: client.value.id,
      client_name: client.value.name,
      payment_method: 'Pago_Mixto',
      sale_mode: 'mayor',
      payment_splits: {
        cardPos: Number(paySplit.value.cardPos) || 0,
        biopago: Number(paySplit.value.biopago) || 0,
        pagoMovil: Number(paySplit.value.pagoMovil) || 0,
        cashBs: Number(paySplit.value.cashBs) || 0,
        cashUsd: Number(paySplit.value.cashUsd) || 0,
      },
      igtf_amount: 0,
      payment_reference: payReference.value || null,
      request_id:
        pendingRequestId.value ||
        (pendingRequestId.value = `wholesale-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`),
      items: cartItems.value.map((r) => ({
        code: r.code,
        name: r.name,
        brand: r.brand || 'GENERAL',
        quantity: r.quantity,
        price: r.price,
        unit_code: r.unit_code || 'base',
        price_tier: r.price_tier || clientPriceTier.value,
        // base_quantity 不再由前端提交：换算以服务端 FMCG 单位表为权威。
      })),
    };
    if (approvalPin) {
      payload.price_override_pin = approvalPin;
      payload.force_override_pin = approvalPin;
    }
    if (priceReason) payload.price_override_reason = priceReason;
    if (pendingHeldOrderId.value != null) {
      payload.held_order_id = pendingHeldOrderId.value;
    }

    const res = await apiFetch('/api/pos/orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      if (
        res.status === 409 &&
        detail &&
        typeof detail === 'object' &&
        detail.code === 'HELD_ORDER_ALREADY_USED'
      ) {
        pendingHeldOrderId.value = null;
        fetchHoldList().catch(() => {});
      }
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
          : detail?.message || data?.message || localize('No se pudo crear el pedido.'),
      );
    }
    if (!data.order_id) throw new Error('No se pudo identificar el pedido creado.');

    const quoteIdToConvert = pendingQuoteId.value;
    pendingQuoteId.value = null;
    const saldo = Math.round((Number(data.total_usd || 0) - Number(data.paid_amount_usd || 0)) * 100) / 100;
    notify(`Pedido ${data.order_no || ''} creado · saldo ${formatMoney(saldo)}`);

    pendingRequestId.value = null;
    pendingHeldOrderId.value = null;
    cartItems.value = [];
    fetchHoldList().catch(() => {});
    selectedIndex.value = -1;
    resetPayment();
    priceApprovalVisible.value = false;
    priceApprovalItems.value = [];
    priceApprovalError.value = '';
    emit('refresh');

    if (quoteIdToConvert) {
      apiFetch(`/api/quotations/${quoteIdToConvert}/mark-converted`, {
        method: 'POST',
        body: JSON.stringify({ order_id: data.order_id }),
      })
        .then(async (markRes) => {
          if (!markRes.ok) throw new Error(await readApiError(markRes));
        })
        .catch((err) => {
          toastNotify(
            `${localize('Pedido creado, pero no se pudo marcar la cotización.')}${err?.message ? ` ${err.message}` : ''}`,
            'error',
          );
        });
    }

    if (!isDesktopShell() && !pdfPrinterReady.value) {
      // 浏览器未连接静默打印代理：在页面内显示「复刻预印底图 + 可变数据」完整样张；
      // 实际打印/下载仍走只含可变数据的 PDF，预印内容由实体纸提供。
      emit('open-control-interno-preview', {
        id: data.order_id,
        order_no: data.order_no,
      });
    } else {
      try {
        await printOrPreviewOrderA4(data.order_id, {
          source: 'order',
          filename: `Pedido_${data.order_no || data.order_id}.pdf`,
          printViaAgent: printPdfViaAgent,
        });
      } catch (err) {
        notify(
          `${localize('Pedido creado, pero no se pudo abrir el documento A4.')}${err?.message ? ` ${err.message}` : ''}`,
        );
      }
    }
  } catch (err) {
    // 提交失败时保留已录的收款拆分，重新打开收款面板并就地显示错误，
    // 不再只弹 4 秒 toast 后让收银员从头重录。
    const message = err?.message || localize('No se pudo crear el pedido.');
    payError.value = message;
    payVisible.value = true;
    nextTick(focusFirstPayInput);
  } finally {
    submitting.value = false;
  }
};
</script>

<template>
  <div
    data-kb-ignore
    data-testid="pos-wholesale-view"
    class="pos-soft fixed inset-0 z-[80] bg-surface-raised flex flex-col overflow-hidden text-primary font-sans transition-all"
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
      :printer-ready="printerReady || pdfPrinterReady"
      :currentDateTime="currentDateTime"
      :bcvRate="bcvRate"
      :overdueCount="overdueCount"
      :showOverdue="false"
      :showHoldActions="canHoldOrders"
      :showHistory="showHistory"
      :showCashClose="false"
      :showQuotations="canViewQuotations"
      :historyLabel="$tv('Facturas')"
      :allowModeSwitch="true"
      @switch-mode="$emit('switch-sale-mode', $event)"
      @open-history="$emit('open-history')"
      @open-overdue="$emit('open-overdue')"
      @open-quotations="$emit('open-quotations')"
      @open-help="$emit('open-help')"
      @open-shift="$emit('open-shift')"
      @open-display="handleOpenDisplay"
      @confirm-exit="requestExit"
      @open-recall="openRecallModal"
    />

    <!-- 挂单池：Detal / Mayor / Facturación 共用，同一张单可在任意收银台取回 -->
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
      :allow-edit="canEditClients"
      :create-label="$tv('Crear este cliente')"
      :search-clients="searchClientsForPicker"
      @select="selectClient"
      @clear="clearClient"
      @create="(name) => emit('create-client', name)"
      @edit="openEditClient"
    />

    <ClientFormModal
      v-model:visible="editClientVisible"
      mode="edit"
      :initial="editingClient"
      :saving="savingEditedClient"
      @close="editClientVisible = false"
      @request-close="editClientVisible = false"
      @save="saveEditedClient"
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
        <div class="relative flex flex-1 min-h-0 flex-col">
          <PosCartTable
            ref="cartTableRef"
            :bcvRate="payRate"
            :cartItems="cartItems"
            :partsList="partsList"
            :clientType="clientPriceTier"
            :force-wholesale="true"
            :selectedCartIndex="selectedIndex"
            :showDiscount="true"
            @update-cart="handleUpdateCart"
            @select-item="selectWholesaleItem"
            @stock-error="handleStockError"
            @request-search="focusSearch"
            @request-checkout="submit"
            @duplicate-error="notify"
            @unit-rounded="handleUnitRounded"
          />
          <PosEmptyBrand
            v-if="cartItems.length === 0"
            :logo-url="systemConfig.logo_url || ''"
            :company-name="systemConfig.company_name || ''"
            :rif="systemConfig.rif || ''"
            :address="systemConfig.address || ''"
          />
        </div>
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
          :checkoutLabel="submitting ? localize('Creando…') : (client ? localize('Facturar') : localize('Seleccione cliente'))"
          checkoutVariant="wholesale"
          :checkoutLoading="submitting"
          shortcutLabel="Ctrl+Enter"
          :showQuoteAction="canCreateQuotations"
          :quoteLoading="isGeneratingQuote"
          :quoteDisabled="cartItems.length === 0"
          @quote="generateQuotation"
          @checkout="submit"
        />
      </div>
    </div>

    <!-- 当场收款：余额自动转成挂账（版式与 Detal 的 PosPaymentPanel 对齐） -->
    <Teleport to="body">
      <div
        v-if="payVisible"
        class="erp-modal-overlay fixed inset-0 z-[95] flex items-center justify-center bg-black/45 p-4"
        @click.self="payVisible = false"
      >
        <div
          class="flex max-h-[88vh] w-full max-w-[1280px] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
          @keydown="handlePayKeydown"
        >
          <!-- 顶部标题 + 币种切换 + 关闭 -->
          <div class="flex shrink-0 items-center justify-between gap-3 border-b border-line/70 px-6 py-4">
            <div class="flex min-w-0 items-center gap-2">
              <span class="text-[11px] font-black uppercase tracking-[0.16em] text-muted">
                {{ $tv('Facturar') }}
              </span>
              <span
                v-if="!(payRate > 0)"
                class="rounded-md bg-danger/10 px-1.5 py-0.5 text-[9px] font-black uppercase tracking-wider text-danger"
              >
                {{ $tv('Tasa BCV') }}
              </span>
            </div>
            <div class="flex shrink-0 items-center gap-2">
              <span class="pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F5</span>
              <div class="grid w-[168px] grid-cols-2 gap-0.5 rounded-lg border border-line bg-surface-raised p-0.5">
                <button
                  type="button"
                  class="flex h-10 items-center justify-center rounded-md px-1 text-[13px] font-black transition-colors"
                  :class="payCurrency === 'USD' ? 'bg-accent text-white shadow-sm' : 'text-muted hover:text-primary'"
                  @click="setPayCurrency('USD')"
                >
                  $ USD
                </button>
                <button
                  type="button"
                  class="flex h-10 items-center justify-center rounded-md px-1 text-[13px] font-black transition-colors"
                  :class="payCurrency === 'BS' ? 'bg-accent text-white shadow-sm' : 'text-muted hover:text-primary'"
                  @click="setPayCurrency('BS')"
                >
                  Bs
                </button>
              </div>
              <button
                type="button"
                class="flex h-10 w-10 items-center justify-center rounded-lg border border-line text-muted transition-colors hover:border-danger/40 hover:bg-danger/5 hover:text-danger"
                @click="payVisible = false"
              >
                <X :size="17" />
              </button>
            </div>
          </div>

          <div class="grid min-h-0 flex-1 grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] max-[900px]:grid-cols-1">
            <!-- 左栏：总额、进度、Falta / Vuelto -->
            <section class="flex min-h-0 flex-col gap-4 overflow-y-auto border-r border-line/60 px-6 py-5 max-[900px]:border-r-0 max-[900px]:border-b">
              <div
                v-if="!(payRate > 0)"
                class="rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[11px] font-bold leading-snug text-danger"
              >
                {{ $tv('La tasa BCV no está disponible o está desactualizada. Actualice antes de cobrar.') }}
              </div>

              <div class="min-w-0">
                <div class="mb-1 flex items-end justify-between gap-2">
                  <span class="text-xs font-black uppercase tracking-[0.16em] text-muted">
                    {{ $tv('Total a cobrar') }}
                  </span>
                  <span class="text-[10px] font-black uppercase tracking-[0.18em] text-muted">
                    {{ payCurrency === 'USD' ? 'USD' : 'Bs' }}
                  </span>
                </div>
                <div
                  ref="payAmountRef"
                  :style="payAmountStyle"
                  class="flex min-h-[92px] max-w-full items-center overflow-hidden whitespace-nowrap text-6xl font-black leading-none tracking-tighter text-primary sm:text-7xl"
                >
                  {{ payAmountText(payTotal) }}
                </div>
                <div class="mt-2 flex max-w-full items-baseline gap-3 truncate whitespace-nowrap font-mono text-xs font-bold text-muted">
                  <span>{{ payCurrency === 'USD' ? `Bs ${formatMoney(payTotalBs, { withSymbol: false })}` : formatMoney(payTotal) }}</span>
                  <span class="font-normal">{{ $tv('Tasa') }} {{ formatMoney(payRate) }} Bs/USD</span>
                </div>
              </div>

              <div class="h-2 overflow-hidden rounded-full bg-surface-muted">
                <div
                  class="h-full rounded-full transition-all duration-300"
                  :class="payProgress >= 100 ? 'bg-success' : 'bg-accent'"
                  :style="{ width: `${payProgress}%` }"
                ></div>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="font-bold uppercase tracking-wider text-muted">{{ $tv('Recibido') }}</span>
                <span class="whitespace-nowrap font-mono font-black" :class="payProgress >= 100 ? 'text-success' : 'text-primary'">
                  {{ payMoney(paidUsd, paidBs) }}
                </span>
              </div>

              <div class="grid grid-cols-2 gap-2">
                <div class="rounded-lg border border-line bg-surface-raised px-4 py-3">
                  <div class="text-[10px] font-black uppercase tracking-[0.14em] text-muted">
                    {{ $tv('Saldo a crédito') }}
                  </div>
                  <div class="mt-1 font-mono text-xl font-black" :class="creditUsd > 0 ? 'text-warning' : 'text-success'">
                    {{ payMoney(creditUsd, creditBs) }}
                  </div>
                </div>
                <div class="rounded-lg border border-line bg-surface-raised px-4 py-3">
                  <div class="text-[10px] font-black uppercase tracking-[0.14em] text-muted">
                    {{ $tv('Vuelto') }}
                  </div>
                  <div class="mt-1 font-mono text-xl font-black" :class="payChangeUsd > 0 ? 'text-success' : 'text-muted'">
                    {{ payMoney(payChangeUsd, payChangeBs) }}
                  </div>
                </div>
              </div>
              <div
                v-if="creditUsd > 0"
                class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-[11px] font-bold leading-snug text-muted"
              >
                {{ $tv('El saldo queda en la cuenta del cliente según su plazo de crédito.') }}
              </div>
              <div
                v-else-if="payChangeUsd > 0 && !payValid"
                class="rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[10px] font-bold leading-snug text-danger"
              >
                {{ $tv('El vuelto solo puede salir del efectivo.') }}
              </div>
            </section>

            <!-- 右栏：付款渠道、参考号 -->
            <section class="flex min-h-0 flex-col overflow-y-auto px-6 py-4">
              <div class="mb-2 flex items-center justify-between px-1">
                <h3 class="text-xs font-black uppercase tracking-[0.16em] text-muted">
                  {{ $tv('Formas de pago') }}
                </h3>
              </div>

              <div class="flex flex-col">
                <!-- Punto de venta -->
                <div
                  class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
                  @click="focusPayChannel('cardPos')"
                >
                  <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
                    <div class="flex min-w-0 items-center gap-2">
                      <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><CreditCard :size="17" /></span>
                      <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ $tv('Punto de venta') }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F1</span>
                    </div>
                    <div class="flex items-baseline justify-end gap-1">
                      <span class="text-xs font-bold text-muted">Bs</span>
                      <PosMoneyInput ref="cardPosRef" data-channel="cardPos" class="flex-1" :model-value="paySplit.cardPos" @update:model-value="paySplit.cardPos = $event" :step="10" @space="fillPayRemaining('cardPos')" @up="focusPayChannel('cashUsd')" @down="focusPayChannel('biopago')" @enter="handlePayEnter" />
                    </div>
                  </div>
                </div>

                <!-- Biopago -->
                <div
                  class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
                  @click="focusPayChannel('biopago')"
                >
                  <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
                    <div class="flex min-w-0 items-center gap-2">
                      <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Fingerprint :size="17" /></span>
                      <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ $tv('Biopago') }}</span>
                      <span class="ml-1.5 flex shrink-0 items-center gap-0.5">
                        <kbd class="pos-keycap inline-flex h-[18px] items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted shadow-sm">Shift</kbd>
                        <kbd class="pos-keycap inline-flex h-[18px] items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted shadow-sm">F2</kbd>
                      </span>
                    </div>
                    <div class="flex items-baseline justify-end gap-1">
                      <span class="text-xs font-bold text-muted">Bs</span>
                      <PosMoneyInput ref="biopagoRef" data-channel="biopago" class="flex-1" :model-value="paySplit.biopago" @update:model-value="paySplit.biopago = $event" :step="10" @space="fillPayRemaining('biopago')" @up="focusPayChannel('cardPos')" @down="focusPayChannel('pagoMovil')" @enter="handlePayEnter" />
                    </div>
                  </div>
                </div>

                <!-- Pago Móvil -->
                <div
                  class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
                  @click="focusPayChannel('pagoMovil')"
                >
                  <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
                    <div class="flex min-w-0 items-center gap-2">
                      <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Smartphone :size="17" /></span>
                      <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ $tv('Pago Móvil') }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F2</span>
                    </div>
                    <div class="flex items-baseline justify-end gap-1">
                      <span class="text-xs font-bold text-muted">Bs</span>
                      <PosMoneyInput ref="pagoMovilRef" data-channel="pagoMovil" class="flex-1" :model-value="paySplit.pagoMovil" @update:model-value="paySplit.pagoMovil = $event" :step="10" @space="fillPayRemaining('pagoMovil')" @up="focusPayChannel('biopago')" @down="focusPayChannel('cashBs')" @enter="handlePayEnter" />
                    </div>
                  </div>
                </div>

                <!-- Efectivo Bs -->
                <div
                  class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-4 transition-all hover:bg-surface-raised focus-within:bg-accent/[0.06]"
                  @click="focusPayChannel('cashBs')"
                >
                  <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
                    <div class="flex min-w-0 items-center gap-2">
                      <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-accent/10 text-accent"><Wallet :size="17" /></span>
                      <span class="truncate text-[15px] font-bold text-primary group-hover:text-accent">{{ $tv('Efectivo Bs') }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F3</span>
                    </div>
                    <div class="flex items-baseline justify-end gap-1">
                      <span class="text-xs font-bold text-muted">Bs</span>
                      <PosMoneyInput ref="cashBsRef" data-channel="cashBs" class="flex-1" :model-value="paySplit.cashBs" @update:model-value="paySplit.cashBs = $event" :step="10" @space="fillPayRemaining('cashBs')" @up="focusPayChannel('pagoMovil')" @down="focusPayChannel('cashUsd')" @enter="handlePayEnter" />
                    </div>
                  </div>
                </div>

                <!-- Efectivo USD -->
                <div
                  class="group -mx-3 flex cursor-pointer flex-col gap-1 border-b border-line/40 px-3 py-3.5 transition-all hover:bg-success/5 focus-within:bg-accent/[0.06]"
                  @click="focusPayChannel('cashUsd')"
                >
                  <div class="grid grid-cols-[minmax(0,1fr)_200px] items-center gap-2">
                    <div class="flex min-w-0 items-center gap-2">
                      <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-success/10 text-success"><Banknote :size="17" /></span>
                      <span class="truncate text-[15px] font-bold text-success">{{ $tv('Efectivo USD') }}</span><span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F4</span>
                    </div>
                    <div class="flex items-baseline justify-end gap-1">
                      <span class="text-xs font-bold text-success">$</span>
                      <PosMoneyInput ref="cashUsdRef" data-channel="cashUsd" class="flex-1" :model-value="paySplit.cashUsd" @update:model-value="paySplit.cashUsd = $event" :step="0.5" @space="fillPayRemaining('cashUsd')" @up="focusPayChannel('cashBs')" @down="focusPayChannel('cardPos')" @enter="handlePayEnter" />
                    </div>
                  </div>
                </div>

                <!-- 参考号 -->
                <div class="mt-2 -mx-3 flex flex-col px-3 py-3">
                  <div class="flex items-center justify-between">
                    <span class="flex w-1/3 shrink-0 items-center text-sm font-bold text-muted">{{ $tv('Referencia') }}:<span class="ml-1.5 pos-keycap inline-flex h-[18px] shrink-0 items-center rounded border border-line bg-surface px-1 font-mono text-[9px] font-black leading-none text-muted">F8</span></span>
                    <input
                      ref="referenceRef"
                      data-testid="mayor-pay-reference"
                      v-model="payReference"
                      type="text"
                      :placeholder="t.pos.refPlaceholder"
                      class="w-2/3 border-b bg-transparent pb-1.5 text-right text-base font-bold text-primary outline-none transition-colors placeholder:text-muted"
                      :class="'border-line focus:border-accent'"
                    />
                  </div>
                </div>
              </div>
            </section>
          </div>

          <div
            v-if="payError"
            data-testid="mayor-checkout-error"
            role="alert"
            aria-live="polite"
            class="shrink-0 whitespace-pre-line border-t border-danger/30 bg-danger/10 px-6 py-2.5 text-xs font-bold leading-snug text-danger"
          >
            {{ payError }}
          </div>

          <!-- 底部确认：金额已在左栏，这里只留操作 -->
          <div class="flex shrink-0 items-stretch justify-end gap-2 border-t border-line bg-surface-raised px-6 py-3">
            <AppButton
              data-testid="mayor-checkout-cancel"
              variant="danger"
              size="xl"
              class="shrink-0 !h-auto min-h-[52px] px-5"
              :disabled="submitting"
              @click="payVisible = false"
            >
              {{ $tv('Cancelar') }}
            </AppButton>
            <button
              type="button"
              data-testid="mayor-checkout-btn"
              class="inline-flex min-h-[52px] min-w-[240px] shrink-0 items-center justify-center rounded-lg bg-success px-6 text-base font-black text-white disabled:opacity-50"
              :disabled="submitting || !payValid"
              @click="confirmPayment"
            >
              {{ submitting ? $tv('Procesando…') : $tv('Facturar') }}
            </button>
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

    <BaseModal
      v-model:visible="quoteResultVisible"
      :title="$tv('Cotización generada')"
      size="sm"
    >
      <div v-if="quoteResult" class="space-y-3">
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <p class="text-xs font-black uppercase tracking-wide text-muted">{{ $tv('Cotización') }}</p>
          <p class="mt-1 font-mono text-2xl font-black text-accent">{{ quoteResult.no }}</p>
          <p class="mt-2 text-xs font-bold leading-relaxed text-warning">
            {{ $tv('No es una factura fiscal. No descuenta stock ni genera IVA.') }}
          </p>
        </div>
        <p
          class="rounded-lg px-3 py-2 text-xs font-semibold leading-relaxed"
          :class="quoteResult.state === 'error' ? 'border border-danger/30 bg-danger/10 text-danger' : 'border border-line bg-surface text-secondary'"
        >
          {{ quoteResult.message }}
        </p>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="quoteResultVisible = false">
            {{ $tv('Cerrar') }}
          </AppButton>
          <AppButton variant="primary" size="md" :loading="quoteReprinting" @click="reprintQuote">
            {{ $tv('Imprimir de nuevo') }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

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
