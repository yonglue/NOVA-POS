<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { AlertCircle } from 'lucide-vue-next';
import PosCartTable from './PosCartTable.vue';
import PosHeader from './PosHeader.vue';
import PosTopBar from './PosTopBar.vue';
import PosCartSummary from './PosCartSummary.vue';
import PosItemPreview from './PosItemPreview.vue';
import PosClientPicker from './PosClientPicker.vue';
import ConfirmDialog from '../ConfirmDialog.vue';
import { apiFetch } from '../../utils/api';
import { filterBySmartSearch } from '../../utils/searchUtils';
import { pickPrice } from '../../utils/pricing';
import { goodsTotalUsd, baseTotalUsd, taxTotalUsd } from '../../utils/pos/calc';
import { formatMoney } from '../../utils/money';
import { usePermissions } from '../../composables/usePermissions';

const { hasPermission } = usePermissions();
const canViewQuotations = computed(() => hasPermission('quotations:export'));

const props = defineProps({
  partsList: { type: Array, default: () => [] },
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
onMounted(() => window.addEventListener('keydown', handleEsc));
onBeforeUnmount(() => window.removeEventListener('keydown', handleEsc));

/* ───────── 本地购物车（与 POS 购物车互不干扰）───────── */
const cartItems = ref([]);
const selectedIndex = ref(-1);

const selectedItem = computed(() => {
  const item = cartItems.value[selectedIndex.value];
  return item && item.oem ? item : null;
});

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
  cartItems.value = items.map((row) => {
    const part = props.partsList.find((p) => p.oem === row.oem) || {};
    return { ...row, brand: row.brand || part.brand || 'GENERAL' };
  });
};

/* ───────── 商品搜索（与 POS 一致，仅此一个入口）───────── */
const productQuery = ref('');
const productOpen = ref(false);
const productIndex = ref(0);
const posTopBarRef = ref(null);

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

const addWholesaleProduct = (part) => {
  if (Number(part?.stock) <= 0) {
    notify(`${part.oem}: sin stock`);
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
  nextTick(() => posTopBarRef.value?.focusSearch());
};

const handleProductKeydown = (e) => {
  if (!productResults.value.length) {
    if (e.key === 'Escape') {
      productQuery.value = '';
      productOpen.value = false;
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

const submit = async () => {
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

  // 先同步打开打印窗口，保住用户手势，避免 await 后被浏览器拦截
  const printWindow = openPrintWindow();
  if (!printWindow) return;

  submitting.value = true;
  try {
    const payload = {
      client_id: client.value.id,
      client_name: client.value.name,
      payment_method: 'Pago_Mixto',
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
    const res = await apiFetch('/api/pos/orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data?.detail || data?.message || 'No se pudo crear el pedido.');
    }
    if (!data.order_id) throw new Error('No se pudo identificar el pedido creado.');

    const saldo = Math.round((Number(data.total_usd || 0) - Number(data.paid_amount_usd || 0)) * 100) / 100;
    notify(`Pedido ${data.order_no || ''} creado · saldo ${formatMoney(saldo)}`);
    cartItems.value = [];
    selectedIndex.value = -1;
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
  <div class="fixed inset-0 z-[80] bg-surface-raised flex flex-col overflow-hidden text-primary font-sans transition-all">
    <!-- 顶栏：与收银台共用同一套结构、按钮和尺寸 -->
    <PosHeader
      mode="wholesale"
      :t="t"
      :currentUser="currentUser"
      :heldOrders="heldOrders"
      :isConnected="isConnected"
      :currentDateTime="currentDateTime"
      :bcvRate="bcvRate"
      :overdueCount="overdueCount"
      :hasItems="cartItems.length > 0"
      :showHoldActions="false"
      :showQuotations="canViewQuotations"
      :historyLabel="$tv('Facturas')"
      @back-to-pos="requestExit"
      @open-history="$emit('open-history')"
      @open-overdue="$emit('open-overdue')"
      @open-quotations="$emit('open-quotations')"
      @open-help="$emit('open-help')"
      @confirm-exit="requestExit"
    />

    <!-- 操作路径内的常驻防错提示：不是装饰，提交前必须满足 -->
    <div
      class="flex h-8 shrink-0 items-center gap-2 border-b border-wholesale/20 bg-wholesale/5 px-4 text-[10px] font-black text-wholesale"
      data-testid="wholesale-mode-banner"
    >
      <AlertCircle :size="13" class="shrink-0" />
      <span class="truncate">
        {{ $tv('Pedido a crédito · Cliente obligatorio · Precios al mayor') }}
      </span>
    </div>

    <!-- 客户选择在左，商品搜索在右；整组宽度与商品明细框一致 -->
    <PosTopBar
      ref="posTopBarRef"
      v-model="productQuery"
      :quoteClientName="client?.name || ''"
      :selectedClientDetails="client"
      :t="t"
      asideWidthClass="w-[25%]"
      @search-keydown="handleProductKeydown"
      @open-client-modal="openClientPicker"
    >
      <template #search-results>
        <div
          v-if="productOpen && productQuery.trim()"
          class="absolute left-0 right-0 top-[calc(100%+4px)] z-[60] overflow-hidden rounded-xl border border-line bg-surface shadow-2xl"
        >
          <button
            v-for="(part, idx) in productResults"
            :key="part.id || part.oem"
            type="button"
            class="flex w-full items-center gap-3 border-b border-line/50 px-4 py-2.5 text-left transition-colors last:border-0"
            :class="idx === productIndex ? 'bg-accent/10' : 'hover:bg-surface-raised'"
            @mousedown.prevent
            @click="addWholesaleProduct(part)"
          >
            <span class="font-mono text-[11px] font-black text-accent">{{ part.oem }}</span>
            <span class="min-w-0 flex-1 truncate text-xs font-bold text-primary">{{ part.name }}</span>
            <span class="font-mono text-[11px] font-bold text-muted">Stock {{ part.stock ?? 0 }}</span>
            <span class="font-mono text-xs font-black text-success">{{ formatMoney(pickPrice(part, client?.client_type || 'Mayorista')) }}</span>
          </button>
          <div class="flex items-center justify-between bg-surface-raised px-4 py-1.5 text-[10px] font-bold text-muted">
            <span>{{ productResults.length }} {{ $tv('resultados') }}</span>
            <span>↑↓ {{ $tv('moverse') }} · Enter {{ $tv('agregar') }} · Esc {{ $tv('cerrar') }}</span>
          </div>
        </div>
      </template>

      <template #aside>
        <PosCartSummary
          :count="cartItems.length"
          :label="cartItems.length === 1 ? $tv('artículo') : $tv('artículos')"
          tone="mayor"
        />
      </template>
    </PosTopBar>

    <PosClientPicker
      v-model:visible="clientPickerVisible"
      :clients="clientsSource"
      :selected-client="client"
      :selected-name="client?.name || ''"
      @select="selectClient"
      @clear="clearClient"
    />

    <div class="flex-1 min-h-0 flex overflow-hidden p-2 gap-2">
      <!-- 明细：与收银台同一边框、同一表格 -->
      <div class="flex-1 min-w-0 min-h-0 flex flex-col bg-surface rounded-xl border border-line/80 overflow-hidden shadow-sm">
        <PosCartTable
          :cartItems="cartItems"
          :partsList="partsList"
          :clientType="client?.client_type || 'Mayorista'"
          :selectedCartIndex="selectedIndex"
          :showDiscount="true"
          @update-cart="handleUpdateCart"
          @select-item="selectWholesaleItem"
          @duplicate-error="notify"
        />
      </div>

      <!-- 右侧商品预览与总额：与收银台同一组件、同一布局 -->
      <aside class="w-[25%] min-h-0 flex flex-col shrink-0 relative h-full overflow-hidden">
        <PosItemPreview
          :activeItem="selectedItem"
          priceLabel="Precio al mayor"
          priceTone="mayor"
          :unitPrice="Number(selectedItem?.price || 0)"
          :totalBase="baseUsd"
          :totalTax="taxUsd"
          :totalUsd="totalUsd"
          :hasItems="cartItems.length > 0"
          :checkoutLabel="submitting ? 'Creando…' : 'Confirmar pedido a crédito'"
          checkoutVariant="wholesale"
          :checkoutLoading="submitting"
          :showCheckoutShortcut="false"
          :emptyTitle="$tv('Seleccione una línea')"
          :emptyHint="$tv('Seleccione un producto del pedido para ver la foto.')"
          @checkout="submit"
        />
      </aside>
    </div>

    <!-- toast -->
    <div
      v-if="toast"
      class="fixed bottom-5 left-1/2 -translate-x-1/2 z-[90] rounded bg-surface border border-line px-3 py-2 text-sm text-primary shadow-lg"
    >
      {{ toast }}
    </div>

    <ConfirmDialog
      :visible="exitConfirmVisible"
      icon="⚠"
      :title="$tv('¿Salir de Mayor?')"
      :message="$tv('Volverá a Detal. El pedido al mayor sin guardar se perderá.')"
      @cancel="exitConfirmVisible = false"
      @confirm="emit('close')"
    />

</div>
</template>
