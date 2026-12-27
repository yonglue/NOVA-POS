import { computed, nextTick } from "vue";
import { pickPrice } from "../utils/pricing";
import { toMoney } from "../utils/money";
import { normalizeQty } from "../utils/quantity";
import { playScanFeedback } from "../utils/scanFeedback";

/**
 * 收银台扫码与加购：本地条码索引、扫码成功/失败反馈、整箱单位换算与加购入车。
 * 仅负责扫码条与商品网格触发的加购，结账与键盘捕获由各自 composable 复用这里的返回值。
 */
export function usePosScanAdd({
  props,
  emit,
  lastScan,
  selectedIndex,
  selectedCartIndex,
  scanBarRef,
  tExt,
  localize,
  localizeTemplate,
  showToast,
}) {
const normalizeScanCode = (value) =>
  String(value || "").trim().toUpperCase();

// Local exact-match index. A scan never waits for the network: SKU/product codes are
// resolved against the catalog already loaded by the POS.
const scanIndex = computed(() => {
  const index = new Map();
  for (const part of props.partsList || []) {
    const normalized = normalizeScanCode(part?.code);
    if (normalized && !index.has(normalized)) index.set(normalized, part);
  }
  return index;
});

const findPartByScan = (code) => scanIndex.value.get(normalizeScanCode(code)) || null;

const showScanSuccess = (part, code, quantity) => {
  const allowDecimal =
    (part?.unit_code || "base") === "base" &&
    Boolean(part?.base_unit_allows_decimal);
  lastScan.value = {
    status: "ok",
    code: normalizeScanCode(code || part?.code),
    name: part?.name || "",
    quantity: normalizeQty(quantity, {
      allowDecimal,
      min: allowDecimal ? 0.001 : 1,
    }),
  };
  playScanFeedback("ok");
};

const showScanError = (code, message) => {
  lastScan.value = {
    status: "error",
    code: normalizeScanCode(code),
    message: message || localize("Código no encontrado"),
  };
  playScanFeedback("error");
};

const handleLineAdded = ({ part, code, quantity } = {}) => {
  if (!part) return;
  showScanSuccess(part, code || part.code, quantity);
};

const handleScanNotFound = (code) => {
  const message = `${localize("Código no encontrado")}: ${normalizeScanCode(code)}`;
  showScanError(code, message);
  showToast(message, "error");
};

const handleUnitRounded = (info = {}) => {
  const label = info.unitLabel || "";
  showToast(
    `${info.code || ""}: ${localize("Cantidad ajustada al empaque")} ${info.fromQty} → ${info.toQty} ${label}`.trim(),
    "error",
  );
};

const handleDuplicateError = (name) => {
  const message = localizeTemplate("El producto {name} ya está en el carrito", { name });
  lastScan.value = { status: "error", code: String(name || ""), message };
  playScanFeedback("duplicate");
  showToast(message, "error");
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

const fmcgUnitName = (item, isBase) => {
  const unit = Array.isArray(item?.units)
    ? item.units.find((candidate) => Boolean(candidate.is_base) === isBase)
    : null;
  return String(
    unit?.name || (isBase ? item?.base_unit : item?.packaging_unit) || "",
  ).trim();
};

const displayUnitLabel = (item) => {
  const isPackaging = (item?.unit_code || "base") !== "base";
  const base = fmcgUnitName(item, true);
  const packaging = fmcgUnitName(item, false);
  if (isPackaging) return packaging || "Caja";
  // base_unit 与 packaging_unit 同名时，基础单位显示 Unidad，避免小票也出现两个 Caja
  if (!base || base === "↑" || base === packaging) return "Unidad";
  return base;
};

const selectAndAddToCart = (part, options = {}) => {
  if (part.stock <= 0) {
    showScanError(part.code, tExt.value.toastStockError);
    showToast(`${tExt.value.toastStockError}: ${part.code}`, "error");
    return;
  }
  const existingIndex = props.cartItems.findIndex(
    (i) =>
      (i.id != null &&
        part.id != null &&
        String(i.id) === String(part.id)) ||
      (i.code === part.code &&
        (i.brand || "GENERAL") === (part.brand || "GENERAL")),
  );
  const existing = existingIndex >= 0 ? props.cartItems[existingIndex] : null;
  if (existing) {
    existing.quantity = normalizeQty(Number(existing.quantity || 0) + 1, {
      allowDecimal:
        (existing.unit_code || "base") === "base" &&
        Boolean(existing.base_unit_allows_decimal),
      min:
        (existing.unit_code || "base") === "base" &&
        Boolean(existing.base_unit_allows_decimal)
          ? 0.001
          : 1,
    });
    const unitsPerLine =
      existing.unit_code === "base"
        ? 1
        : Math.max(1, Number(existing.packaging_qty) || 1);
    existing.base_quantity = existing.quantity * unitsPerLine;
  } else {
    const basePrice = pickPrice(part, "Normal");
    const packagingQty = packagingQtyFor(part);
    emit("push-cart-item", {
      id: part.id,
      code: part.code,
      name: part.name,
      brand: part.brand || "GENERAL",
      price: basePrice,
      base_price: basePrice,
      // Detal / Facturación 固定 Normal，不跟随客户档位。
      price_tier: "Normal",
      tier_manual: false,
      // 整箱价 = 当前客户等级的基础单价 × 换算率；mayorista_price 是单价，不能直接当箱价
      packaging_price: toMoney(basePrice * packagingQty),
      cost_price: part.cost_price || 0, // 核心修复：把进货价带入购物车，供红线与拦截使用
      image_url: part.image_url || "",
      stock: part.stock,
      tax_rate: part.tax_rate ?? 0.16,
      quantity: 1,
      base_unit_allows_decimal: Boolean(part.base_unit_allows_decimal),
      unit_code: "base",
      base_quantity: 1,
      base_unit: part.base_unit || "个",
      packaging_unit: part.packaging_unit || "箱",
      packaging_qty: packagingQty,
      units: Array.isArray(part.units) ? part.units : [],
      has_any_units:
        (Array.isArray(part.units) && part.units.length > 0) ||
        Boolean(part.has_any_units),
    });
  }
  selectedIndex.value = 0;
  selectedCartIndex.value = existingIndex >= 0 ? existingIndex : props.cartItems.length - 1;
  const addedItem = props.cartItems[selectedCartIndex.value];
  showScanSuccess(part, options.scanCode || part.code, addedItem?.quantity || 1);
  // 扫码/搜索加购后，焦点固定回独立扫码条，下一枪不会打进数量框。
  nextTick(() => scanBarRef.value?.focus?.());
};

const handleScanBarAdd = ({ part, code } = {}) => {
  if (part) selectAndAddToCart(part, { scanCode: code });
};


  return {
    normalizeScanCode,
    scanIndex,
    findPartByScan,
    showScanSuccess,
    showScanError,
    handleLineAdded,
    handleScanNotFound,
    handleUnitRounded,
    handleDuplicateError,
    packagingQtyFor,
    fmcgUnitName,
    displayUnitLabel,
    selectAndAddToCart,
    handleScanBarAdd,
  };
}
