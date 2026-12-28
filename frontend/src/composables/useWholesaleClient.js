import { computed, nextTick, ref } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { normalizeTier, pickPrice } from "../utils/pricing";
import { toMoney } from "../utils/money";
import {
  getEffectivePackQty,
  resolveUnitQtyPerBase,
} from "../utils/packaging";
import { buildReorderRow } from "../utils/pos/reorder";
import { localize } from "./useI18n";

/** 批发收银台客户选择、价格档位重算、历史订单回填、报价草稿应用与客户编辑。 */
export function useWholesaleClient({
  props,
  toastNotify,
  cartItems,
  selectedIndex,
  lastScan,
  cartTableRef,
  pendingQuoteId,
}) {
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


  return {
    ownClients,
    clientsSource,
    clientPickerVisible,
    client,
    clientPriceTier,
    repriceCartForClient,
    searchClientsForPicker,
    openClientPicker,
    selectClient,
    addNewClient,
    loadHistoryOrder,
    clearClient,
    applyMayorQuoteDraft,
    editClientVisible,
    editingClient,
    savingEditedClient,
    openEditClient,
    saveEditedClient,
  };
}
