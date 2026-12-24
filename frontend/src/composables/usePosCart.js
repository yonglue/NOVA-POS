// src/composables/usePosCart.js
import { computed, ref } from "vue";
import { toMoney } from "../utils/money";
import { normalizeQty } from "../utils/quantity";

const cartItems = ref([]);
const quoteClientName = ref("Cliente general");
const quoteClientId = ref(null);
const paymentReference = ref("");

// 报价单 → Mayor 的一次性交接。报价列表不再把商品塞进 Detal 的购物车，
// 而是把已核验的明细交给 Mayor 自己接管，避免两套收银口径混用。
const mayorQuoteDraft = ref(null);

// 🌟 支付流水列表（替换掉原来的单一对象）
// 结构: { id, method: 'Cash_USD', amount: 20, currency: 'USD' | 'BS' }
const paymentRecords = ref([]);

export function usePosCart() {
  const addToCart = (part) => {
    const unitCode = part.unit_code || "base";
    const allowDecimal = unitCode === "base" && Boolean(part.base_unit_allows_decimal);
    const qty = normalizeQty(part.quantity, {
      allowDecimal,
      min: allowDecimal ? 0.001 : 1,
    });
    const boxUnit = Array.isArray(part.units)
      ? part.units.find((unit) => !unit.is_base)
      : null;
    const packagingQty = Math.max(
      1,
      Math.trunc(Number(boxUnit?.qty_per_base ?? part.packaging_qty) || 1),
    );
    const isPackaging = unitCode !== "base";
    const baseQty = isPackaging ? qty * packagingQty : qty;

    // 同商品编码（SKU）+ 同销售单位才合并；base 和 box 必须保持两行
    const existing = cartItems.value.find(
      (i) => i.code === part.code && (i.unit_code || "base") === unitCode,
    );
    if (existing) {
      existing.quantity = normalizeQty(existing.quantity + qty, {
        allowDecimal,
        min: allowDecimal ? 0.001 : 1,
      });
      existing.base_quantity = isPackaging
        ? existing.quantity * packagingQty
        : existing.quantity;
    } else {
      cartItems.value.push({
        id: part.id,
        code: part.code,
        name: part.name,
        brand: part.brand,
        price: part.price,
        tax_rate: part.tax_rate ?? 0.16,
        quantity: qty,
        unit_code: unitCode,
        base_quantity: baseQty,
        base_unit: part.base_unit,
        packaging_unit: part.packaging_unit,
        packaging_qty: packagingQty,
        base_price: part.base_price ?? part.price,
        packaging_price: part.packaging_price,
        cost_price: part.cost_price,
        image_url: part.image_url,
        stock: part.stock,
        base_unit_allows_decimal: Boolean(part.base_unit_allows_decimal),
        units: Array.isArray(part.units) ? part.units : [],
        has_any_units:
          (Array.isArray(part.units) && part.units.length > 0) ||
          Boolean(part.has_any_units),
      });
    }
  };

  const clearCart = () => {
    cartItems.value = [];
    paymentRecords.value = []; // 清空购物车时连带清空支付流水
    quoteClientName.value = "Cliente general";
    quoteClientId.value = null;
    paymentReference.value = "";
  };

  const setMayorQuoteDraft = (draft) => {
    mayorQuoteDraft.value = draft || null;
  };

  const consumeMayorQuoteDraft = () => {
    const draft = mayorQuoteDraft.value;
    mayorQuoteDraft.value = null;
    return draft;
  };

  // 添加一笔支付流水
  const addPaymentRecord = (method, amount, currency, bcvRate) => {
    const numAmount = Number(amount) || 0;
    if (numAmount <= 0) return false;

    // 统一折算为 USD 金额
    const amountUsd =
      currency === "BS" ? numAmount / (bcvRate || 1) : numAmount;

    paymentRecords.value.push({
      id: Date.now() + Math.random().toString(36).substring(2, 7),
      method,
      originalAmount: numAmount,
      currency,
      amountUsd: toMoney(amountUsd),
    });
    return true;
  };

  // 删除一笔支付流水
  const removePaymentRecord = (id) => {
    paymentRecords.value = paymentRecords.value.filter((r) => r.id !== id);
  };

  const cartTotalUsd = computed(
    () =>
      cartItems.value.reduce(
        (sum, i) => sum + Math.round(Math.round(i.price * 100) * i.quantity),
        0,
      ) / 100,
  );

  // 计算总 IGTF (仅对 Cash_USD 的支付流水征收 3%)
  const totalIgtfUsd = computed(() => {
    const cashUsdRecords = paymentRecords.value.filter(
      (r) => r.method === "Cash_USD",
    );
    const totalCashUsd = cashUsdRecords.reduce(
      (sum, r) => sum + r.amountUsd,
      0,
    );
    return Math.round(totalCashUsd * 100 * 0.03) / 100;
  });

  // 计算已付总额 (USD 等值)
  const totalPaidUsd = computed(() => {
    const paidCents = paymentRecords.value.reduce(
      (sum, r) => sum + Math.round(r.amountUsd * 100),
      0,
    );
    return paidCents / 100;
  });

  return {
    cartItems,
    quoteClientName,
    quoteClientId,
    paymentReference,
    paymentRecords, // 导出流水
    cartTotalUsd,
    totalIgtfUsd,
    totalPaidUsd,
    addToCart,
    clearCart,
    setMayorQuoteDraft,
    consumeMayorQuoteDraft,
    addPaymentRecord,
    removePaymentRecord,
  };
}
