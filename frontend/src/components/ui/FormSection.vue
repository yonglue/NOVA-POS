<!-- src/components/ui/FormSection.vue -->
<!-- 轻量表单分区：统一标题、图标、分隔线与卡片底色，避免各表单各写一套。 -->
<script setup>
defineProps({
  title: { type: String, required: true },
  icon: { type: [Object, Function], default: null },
});
</script>

<template>
  <section class="min-w-0 rounded-xl border border-line bg-surface-raised p-4">
    <div class="mb-3 flex items-center gap-2.5">
      <component
        :is="icon"
        v-if="icon"
        :size="15"
        class="shrink-0 text-muted"
        aria-hidden="true"
      />
      <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">
        {{ title }}
      </span>
      <span class="h-px flex-1 bg-line"></span>
    </div>
    <slot />
  </section>
</template>
