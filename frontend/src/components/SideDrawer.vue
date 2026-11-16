<!-- src/components/SideDrawer.vue -->
<template>
  <Teleport to="body">
    <Transition name="drawer-slide">
      <div
        v-if="visible"
        class="fixed inset-0 z-[100]"
        :class="overlay ? 'pointer-events-auto' : 'pointer-events-none'"
      >
        <!-- 遮罩层 -->
        <div
          v-if="overlay"
          @click="$emit('close')"
          class="absolute inset-0 bg-slate-900/40 backdrop-blur-xs transition-opacity"
        ></div>

        <!-- 右侧面板 (pointer-events-auto 保证面板本身可点击) -->
        <div
          id="side-drawer-panel"
          @mousedown.stop
          @click.stop
          class="absolute right-0 top-0 h-full w-full bg-surface border-l border-line shadow-[-20px_0_40px_-10px_rgba(0,0,0,0.1)] flex flex-col pointer-events-auto"
          :class="widthClass"
        >
          <!-- 头部 -->
          <div
            class="flex items-center justify-between px-6 py-4 border-b border-line shrink-0"
          >
            <div class="flex items-center gap-2">
              <component v-if="typeof icon !== 'string'" :is="icon" :size="20" class="text-accent dark:text-accent" />
              <span v-else-if="icon" class="text-xl">{{ icon }}</span>
              <h3 class="font-bold text-primary text-base">{{ title }}</h3>
            </div>
            <div class="flex items-center gap-2">
              <!-- 插槽：头部右侧按钮组（如只读态的编辑/删除按钮） -->
              <slot name="header-actions"></slot>

              <!-- 关闭按钮 -->
              <button
                @click="$emit('close')"
                class="text-muted hover:text-primary text-lg font-bold cursor-pointer w-8 h-8 flex items-center justify-center rounded-lg hover:bg-surface-muted transition-colors"
              >
                ×
              </button>
            </div>
          </div>

          <!-- 内容区（可滚动） -->
          <div class="flex-1 overflow-y-auto relative">
            <slot></slot>
          </div>

          <!-- 插槽：底部操作区（如编辑态的取消/保存按钮） -->
          <slot name="footer"></slot>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ClipboardList } from "lucide-vue-next";

defineProps({
  visible: {
    type: Boolean,
    required: true,
  },
  title: {
    type: String,
    required: true,
  },
  icon: {
    type: [String, Object, Function],
    default: "",
  },
  widthClass: {
    type: String,
    default: "max-w-[560px]", // 默认宽度，可通过 props 覆盖
  },
  overlay: {
    type: Boolean,
    default: true, // 默认显示遮罩
  },
});

defineEmits(["close"]);
</script>
<style scoped>
.drawer-slide-enter-active,
.drawer-slide-leave-active {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.drawer-slide-enter-active .absolute.right-0,
.drawer-slide-leave-active .absolute.right-0 {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.drawer-slide-enter-from .absolute.right-0,
.drawer-slide-leave-to .absolute.right-0 {
  transform: translateX(100%);
}
</style>
