/**
 * 移动端统一吸顶顶栏：页面把 header 通过 Teleport 放进 MobileLayout 的固定槽位。
 *
 * 为什么不再各页写 sticky：滚动容器在 MobileLayout 里，页面 header 也在容器内，
 * 一旦祖先出现 overflow-hidden / transform，吸顶就会静默失效；而且每个页面都要重写一遍。
 * 改成布局级固定层后，顶栏不参与滚动，任何页面都稳定吸顶，页面只负责顶栏内容。
 *
 * KeepAlive 注意：组件被缓存时 DOM 会被移走，但 Teleport 出去的内容仍留在槽位里，
 * 切页会出现“上一个页面的顶栏”。所以失活时必须关闭 Teleport，让内容随组件一起隐藏。
 */
import { computed, onActivated, onDeactivated, ref } from "vue";

export const MOBILE_HEADER_SLOT_ID = "mobile-header-slot";

export function useMobileHeaderSlot() {
  // 注意：不能在 setup 里查槽位是否存在——初始挂载时整棵树还没插进 document，
  // getElementById 一定拿不到。页面模板用 <Teleport defer> 让 Vue 在渲染结束后再解析目标。
  const visible = ref(true);
  onActivated(() => {
    visible.value = true;
  });
  onDeactivated(() => {
    visible.value = false;
  });

  return {
    target: `#${MOBILE_HEADER_SLOT_ID}`,
    // 组件被 KeepAlive 缓存时关闭 Teleport，让顶栏随组件一起从视图里移除。
    disabled: computed(() => !visible.value),
    visible,
  };
}
