// 构建期功能开关。设为 VITE_UNIFIED_INVENTORY_HISTORY=false 可回退到旧流水列表入口。
export const FEATURES = {
  unifiedInventoryHistory:
    import.meta.env.VITE_UNIFIED_INVENTORY_HISTORY !== "false",
};
