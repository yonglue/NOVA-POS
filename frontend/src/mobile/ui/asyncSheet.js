import { defineAsyncComponent } from "vue";
import MobileSheetLoading from "./MobileSheetLoading.vue";

// 移动端弹层统一异步加载：弱网下延迟 120ms 再显示轻量加载层，
// 快速加载不闪烁，慢网下点击后不会像没反应。
export function defineMobileAsyncSheet(loader) {
  return defineAsyncComponent({
    loader,
    loadingComponent: MobileSheetLoading,
    delay: 120,
  });
}