import { ref, computed } from "vue";
import {
  goodsTotalUsd as calcGoodsTotal,
  grossGoodsTotalUsd as calcGrossGoodsTotal,
  baseTotalUsd as calcBaseTotal,
  taxTotalUsd as calcTaxTotal,
} from "../utils/pos/calc";

/**
 * 收银台购物车金额：目录价、手工改价行、折扣覆盖率（Detal/Facturación 固定 0）
 * 以及货款/毛额/折扣/税基/税额等派生金额。
 * 输入 cartItems 为核心响应式购物车数组。
 */
export function usePosCartTotals({ cartItems }) {
const catalogUnitPrice = (item) => {
  if (!item) return 0;
  if ((item.unit_code || "base") === "base") return Number(item.base_price) || 0;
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
        unit_code: item.unit_code || "base",
        catalog_price: catalogPrice,
        submitted_price: submittedPrice,
        difference: submittedPrice - catalogPrice,
      };
    })
    .filter(Boolean),
);
const discountOverride = ref(null);
// Detal / Facturación 默认 0 折扣；只有授权岗位可以手动加临时折扣。
// 客户档案里的 discount_percent 不再自动带入这两个收银台。
const clientDiscountPercent = computed(() => 0);
const effectiveDiscountPercent = computed(() =>
  discountOverride.value == null
    ? clientDiscountPercent.value
    : Math.min(100, Math.max(0, Number(discountOverride.value) || 0)),
);

const goodsTotalUsd = computed(() =>
  calcGoodsTotal(cartItems.value, effectiveDiscountPercent.value),
);
const grossGoodsUsd = computed(() => calcGrossGoodsTotal(cartItems.value));
const discountAmountUsd = computed(() =>
  Math.max(0, Math.round((grossGoodsUsd.value - goodsTotalUsd.value) * 100) / 100),
);
const totalBaseUsd = computed(() =>
  calcBaseTotal(cartItems.value, effectiveDiscountPercent.value),
);
const totalTaxUsd = computed(() =>
  calcTaxTotal(goodsTotalUsd.value, totalBaseUsd.value),
);

  return {
    catalogUnitPrice,
    manualPriceLines,
    discountOverride,
    clientDiscountPercent,
    effectiveDiscountPercent,
    goodsTotalUsd,
    grossGoodsUsd,
    discountAmountUsd,
    totalBaseUsd,
    totalTaxUsd,
  };
}
