<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { X, ShoppingCart, User, Calendar, MapPin, FileText, Printer, Loader2 } from 'lucide-vue-next';
import PosCartTable from './PosCartTable.vue';
import PdfPreviewModal from '../ui/PdfPreviewModal.vue';
import ConfirmDialog from '../ConfirmDialog.vue';
import { apiFetch } from '../../utils/api';
import { filterBySmartSearch } from '../../utils/searchUtils';
import { goodsTotalUsd, baseTotalUsd, taxTotalUsd } from '../../utils/pos/calc';
import { formatMoney } from '../../utils/money';

const props = defineProps({
  partsList: { type: Array, default: () => [] },
  clientsList: { type: Array, default: () => [] },
  bcvRate: { type: Number, default: 1 },
  currentUser: { type: Object, default: null },
});

const emit = defineEmits(['close', 'refresh']);

/* ───────── ESC 退出确认 ───────── */
const exitConfirmVisible = ref(false);
const requestExit = () => {
  exitConfirmVisible.value = true;
};
const handleEsc = (e) => {
  if (e.key !== 'Escape') return;
  if (clientOpen.value) {
    clientOpen.value = false;
    e.preventDefault();
    return;
  }
  if (previewVisible.value) {
    previewVisible.value = false;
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

const handleUpdateCart = (items) => {
  cartItems.value = items.map((row) => {
    const part = props.partsList.find((p) => p.oem === row.oem) || {};
    return { ...row, brand: row.brand || part.brand || 'GENERAL' };
  });
};

/* ───────── 客户选择 ───────── */
const ownClients = ref([]);
const clientsSource = computed(() =>
  ownClients.value.length ? ownClients.value : props.clientsList || [],
);
const clientQuery = ref('');
const clientOpen = ref(false);
const client = ref(null);

const clientResults = computed(() => {
  // 空查询时也列出前 8 个客户，批发场景通常是固定几个老客户，点选更快
  if (!clientQuery.value.trim()) return clientsSource.value.slice(0, 8);
  return filterBySmartSearch(clientsSource.value, clientQuery.value, [
    "name",
    "store_name",
    "phone",
    "rif_or_cedula",
    "client_code",
  ], 8);
});

const selectClient = (c) => {
  client.value = c;
  clientQuery.value = '';
  clientOpen.value = false;
  if (c && c.payment_terms != null) termsDays.value = Number(c.payment_terms) || 0;
  if (c && !deliveryAddress.value) deliveryAddress.value = c.address || '';
};

/* ───────── 单据信息 ───────── */
const termsDays = ref(30);
const deliveryDate = ref('');
const deliveryAddress = ref('');
const clientRef = ref('');

onMounted(async () => {
  const d = new Date();
  deliveryDate.value = d.toISOString().slice(0, 10);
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
const discountUsd = computed(() =>
  cartItems.value.reduce((sum, r) => {
    const pct = Number(r.discount_percent) || 0;
    if (!pct) return sum;
    return sum + Math.round(Number(r.price) * r.quantity * pct / (100 - pct) * 100) / 100;
  }, 0),
);
const totalBs = computed(() => Math.round(totalUsd.value * (props.bcvRate || 1) * 100) / 100);

/* ───────── 提交 ───────── */
const submitting = ref(false);
const errorMsg = ref('');
const toast = ref('');
const toastTimer = ref(null);

const notify = (msg) => {
  toast.value = msg;
  clearTimeout(toastTimer.value);
  toastTimer.value = setTimeout(() => (toast.value = ''), 4000);
};

const previewVisible = ref(false);
const previewUrl = ref('');
const previewName = ref('');
const previewTitle = ref('');

watch(previewVisible, (v) => {
  if (!v && previewUrl.value) {
    URL.revokeObjectURL(previewUrl.value);
    previewUrl.value = '';
  }
});

const submit = async () => {
  errorMsg.value = '';
  if (!client.value) {
    errorMsg.value = 'Seleccione un cliente: el pedido mayorista va a crédito.';
    return;
  }
  if (!cartItems.value.length) {
    errorMsg.value = 'El pedido está vacío.';
    return;
  }
  submitting.value = true;
  try {
    const payload = {
      client_id: client.value.id,
      client_name: client.value.name,
      payment_method: 'Pago_Mixto',
      payment_splits: { cardPos: 0, pagoMovil: 0, cashBs: 0, cashUsd: 0 },
      igtf_amount: 0,
      request_id: `wholesale-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
      payment_terms_days: Number(termsDays.value) || 0,
      delivery_date: deliveryDate.value || null,
      delivery_address: deliveryAddress.value || null,
      client_ref: clientRef.value || null,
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
    const saldo = Math.round((Number(data.total_usd || 0) - Number(data.paid_amount_usd || 0)) * 100) / 100;
    notify(`Pedido ${data.order_no || ''} creado · saldo ${formatMoney(saldo)}`);
    cartItems.value = [];
    clientRef.value = '';
    emit('refresh');
    if (data.order_id) await openDeliveryNote(data.order_id);
  } catch (err) {
    errorMsg.value = err?.message || 'No se pudo crear el pedido.';
  } finally {
    submitting.value = false;
  }
};

const openDeliveryNote = async (orderId) => {
  try {
    const resp = await apiFetch(`/api/pos/orders/${orderId}/delivery-note`);
    if (!resp.ok) throw new Error('No se pudo generar la nota de entrega.');
    if (!(resp.headers.get('content-type') || '').includes('pdf'))
      throw new Error('La nota de entrega no se generó (respuesta no PDF).');
    const blob = await resp.blob();
    previewUrl.value = URL.createObjectURL(blob);
    previewName.value = `nota-entrega-${orderId}.pdf`;
    previewTitle.value = 'Nota de entrega';
    previewVisible.value = true;
  } catch (e) {
    // 单据已创建成功，只是送货单没出来：提示后可从历史补打
    notify(e?.message || 'No se pudo previsualizar la nota de entrega.');
  }
};
</script>

<template>
  <div class="fixed inset-0 z-[80] bg-surface-raised flex flex-col">
    <!-- 顶栏 -->
    <header class="h-14 shrink-0 flex items-center justify-between px-4 border-b border-line bg-surface">
      <div class="flex items-center gap-3">
        <ShoppingCart class="w-5 h-5 text-primary" />
        <h2 class="text-base font-semibold text-primary">Pedido mayorista</h2>
        <span class="text-xs text-muted">Crédito · Nota de entrega</span>
      </div>
      <button class="p-2 rounded hover:bg-surface-muted text-muted" @click="requestExit">
        <X class="w-5 h-5" />
      </button>
    </header>

    <div class="flex-1 min-h-0 flex">
      <!-- 明细 -->
      <div class="flex-1 min-w-0 flex flex-col p-3">
        <PosCartTable
          :cartItems="cartItems"
          :partsList="partsList"
          :clientType="client?.client_type || 'Mayorista'"
          :selectedCartIndex="selectedIndex"
          :showDiscount="true"
          @update-cart="handleUpdateCart"
          @select-item="(i) => (selectedIndex = i)"
          @duplicate-error="notify"
        />
      </div>

      <!-- 右侧单据面板 -->
      <aside class="w-[360px] shrink-0 border-l border-line bg-surface flex flex-col">
        <div class="flex-1 overflow-y-auto p-3 space-y-4">
          <!-- 客户 -->
          <section>
            <label class="text-xs font-medium text-muted flex items-center gap-1 mb-1">
              <User class="w-3.5 h-3.5" /> Cliente (obligatorio)
            </label>
            <div v-if="client" class="flex items-center justify-between rounded border border-line px-2 py-1.5">
              <div class="min-w-0">
                <div class="text-sm text-primary truncate">{{ client.name }}</div>
                <div class="text-[11px] text-muted">
                  {{ client.rif_or_cedula || client.phone || '' }}
                  <span v-if="client.credit_limit"> · Cupo {{ formatMoney(client.credit_limit) }}</span>
                </div>
                <div class="text-[11px] text-muted">
                  Deuda {{ formatMoney(client.debt || 0) }}
                  <span v-if="client.credit_limit" :class="(client.debt || 0) >= client.credit_limit ? 'text-danger' : 'text-success'">
                    · Disponible {{ formatMoney(Math.max(0, client.credit_limit - (client.debt || 0))) }}
                  </span>
                </div>
              </div>
              <button class="text-muted hover:text-primary p-1" @click="client = null">
                <X class="w-4 h-4" />
              </button>
            </div>
            <div v-else class="relative">
              <input
                v-model="clientQuery"
                @focus="clientOpen = true"
                type="text"
                placeholder="Buscar cliente…"
                class="w-full rounded border border-line bg-surface-raised px-2 py-1.5 text-sm text-primary outline-none focus:border-primary"
              />
              <div
                v-if="clientOpen && clientResults.length"
                class="absolute z-20 mt-1 w-full max-h-56 overflow-y-auto rounded border border-line bg-surface shadow-lg"
              >
                <button
                  v-for="c in clientResults"
                  :key="c.id"
                  class="w-full text-left px-2 py-1.5 hover:bg-surface-muted border-b border-line/60 last:border-0"
                  @click="selectClient(c)"
                >
                  <div class="text-sm text-primary truncate">{{ c.name }}</div>
                  <div class="text-[11px] text-muted truncate">
                    {{ c.rif_or_cedula || c.phone || '' }}<span v-if="c.debt"> · Deuda {{ formatMoney(c.debt) }}</span>
                  </div>
                </button>
              </div>
            </div>
          </section>

          <!-- 账期 -->
          <section>
            <label class="text-xs font-medium text-muted flex items-center gap-1 mb-1">
              <Calendar class="w-3.5 h-3.5" /> Plazo de pago (días)
            </label>
            <input
              v-model.number="termsDays"
              type="number"
              min="0"
              max="3650"
              class="w-full rounded border border-line bg-surface-raised px-2 py-1.5 text-sm font-mono text-primary outline-none focus:border-primary"
            />
            <p class="text-[11px] text-muted mt-1">Vence {{ termsDays }} días después de la fecha del pedido.</p>
          </section>

          <!-- 送货 -->
          <section class="space-y-2">
            <label class="text-xs font-medium text-muted flex items-center gap-1">
              <MapPin class="w-3.5 h-3.5" /> Entrega
            </label>
            <input
              v-model="deliveryDate"
              type="date"
              class="w-full rounded border border-line bg-surface-raised px-2 py-1.5 text-sm text-primary outline-none focus:border-primary"
            />
            <input
              v-model="deliveryAddress"
              type="text"
              :placeholder="client?.address || 'Dirección de entrega (opcional)'"
              class="w-full rounded border border-line bg-surface-raised px-2 py-1.5 text-sm text-primary outline-none focus:border-primary"
            />
            <p class="text-[11px] text-muted">
              Se imprime en la nota de entrega. Vacío = dirección del cliente.
            </p>
          </section>

          <!-- 客户单号 -->
          <section>
            <label class="text-xs font-medium text-muted flex items-center gap-1 mb-1">
              <FileText class="w-3.5 h-3.5" /> Referencia del cliente
            </label>
            <input
              v-model="clientRef"
              type="text"
              placeholder="PO-1234 (opcional)"
              class="w-full rounded border border-line bg-surface-raised px-2 py-1.5 text-sm text-primary outline-none focus:border-primary"
            />
            <p class="text-[11px] text-muted">
              N° de orden de compra del cliente; sale impreso en la nota para cruzar cuentas.
            </p>
          </section>
        </div>

        <!-- 合计 -->
        <div class="shrink-0 border-t border-line p-3 space-y-1.5">
          <div class="flex justify-between text-xs text-muted">
            <span>Base imponible</span><span class="font-mono">{{ formatMoney(baseUsd) }}</span>
          </div>
          <div class="flex justify-between text-xs text-muted">
            <span>IVA</span><span class="font-mono">{{ formatMoney(taxUsd) }}</span>
          </div>
          <div v-if="discountUsd > 0" class="flex justify-between text-xs text-warning">
            <span>Descuento</span><span class="font-mono">-{{ formatMoney(discountUsd) }}</span>
          </div>
          <div class="flex justify-between items-baseline pt-1 border-t border-line">
            <span class="text-sm font-medium text-primary">Total</span>
            <div class="text-right">
              <div class="text-lg font-mono font-semibold text-primary">{{ formatMoney(totalUsd) }}</div>
              <div class="text-[11px] text-muted font-mono">Bs {{ formatMoney(totalBs) }}</div>
            </div>
          </div>

          <div v-if="errorMsg" class="text-xs text-danger bg-danger/10 rounded px-2 py-1.5">
            {{ errorMsg }}
          </div>

          <button
            class="w-full mt-1 rounded bg-accent text-white py-2 text-sm font-semibold disabled:opacity-50 flex items-center justify-center gap-2"
            :disabled="submitting || !cartItems.length"
            @click="submit"
          >
            <Loader2 v-if="submitting" class="w-4 h-4 animate-spin" />
            <Printer v-else class="w-4 h-4" />
            {{ submitting ? 'Creando…' : 'Confirmar pedido y nota de entrega' }}
          </button>
          <p class="text-[11px] text-muted text-center">No se registra cobro: todo queda como cuenta por cobrar.</p>
        </div>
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
      title="¿Salir de Mayorista?"
      message="Volverá a la caja POS. El pedido mayorista sin guardar se perderá."
      @cancel="exitConfirmVisible = false"
      @confirm="emit('close')"
    />

    <PdfPreviewModal
      v-if="previewVisible"
      v-model:visible="previewVisible"
      :src="previewUrl"
      :filename="previewName"
      :title="previewTitle"
    />
  </div>
</template>
