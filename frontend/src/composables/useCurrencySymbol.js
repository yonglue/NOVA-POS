import { ref } from "vue";

/**
 * 订单币种符号开关（只换符号，不换算汇率）。
 *
 * 客户要的是：同一笔订单可以按 Bs. / $ / ¥ 三种符号展示，
 * 数字保持原值，方便当面报价时给对方看顺眼的符号。
 * 这里只管显示，不参与任何落库、收款或 A4 单据。
 */
export const CURRENCY_SYMBOLS = ["Bs.", "$", "¥"];

const STORAGE_KEY = "novapos_currency_symbol";

const readStored = () => {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return CURRENCY_SYMBOLS.includes(value) ? value : "Bs.";
  } catch (_) {
    return "Bs.";
  }
};

const currencySymbol = ref(readStored());

export function useCurrencySymbol() {
  const setSymbol = (value) => {
    if (!CURRENCY_SYMBOLS.includes(value)) return;
    currencySymbol.value = value;
    try {
      window.localStorage.setItem(STORAGE_KEY, value);
    } catch (_) {
      /* 隐私模式下写不进去也不影响本次显示 */
    }
  };

  const cycleSymbol = () => {
    const index = CURRENCY_SYMBOLS.indexOf(currencySymbol.value);
    setSymbol(CURRENCY_SYMBOLS[(index + 1) % CURRENCY_SYMBOLS.length]);
  };

  return { currencySymbol, setSymbol, cycleSymbol };
}