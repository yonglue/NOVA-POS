<!-- src/components/ui/AppButton.vue -->
<!--
  统一按钮。替代历史上 6 种尺寸 / 4 种字重 / 3 种阴影的主按钮写法。

  用法：
    <AppButton variant="primary" size="md" :icon="Plus" @click="save">Guardar</AppButton>
    <AppButton variant="ghost" size="sm" :icon="Pencil" icon-only tooltip="Editar" />
-->
<script setup>
import { computed } from "vue";
import { Loader2 } from "lucide-vue-next";

const props = defineProps({
  // 语义变体：一个页面只允许一个 primary
  variant: {
    type: String,
    default: "primary",
    validator: (v) =>
      ["primary", "secondary", "ghost", "danger", "danger-soft", "success", "wholesale", "link"].includes(v),
  },
  // 尺寸：与输入框基线对齐（sm 28 / md 34 / lg 40 / xl 48）
  size: {
    type: String,
    default: "md",
    // xs(24) 专供表格行内操作，sm(28) / md(34) / lg(40) 为常规尺寸，xl 用于收银确认等强操作
    validator: (v) => ["xs", "sm", "md", "lg", "xl"].includes(v),
  },
  icon: { type: [Object, Function], default: null },
  iconRight: { type: [Object, Function], default: null },
  iconOnly: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  block: { type: Boolean, default: false },
  tooltip: { type: String, default: "" },
  type: { type: String, default: "button" },
  // 标记为写操作：License 只读期会禁用并弹只读提示，导出/打印/查询不要加。
  writeAction: { type: Boolean, default: false },
});

const emit = defineEmits(["click"]);

const VARIANT_CLASS = {
  primary: "bg-accent text-white hover:bg-accent-hover shadow-xs",
  secondary:
    "bg-surface text-secondary border border-line hover:bg-surface-raised hover:text-primary",
  ghost: "text-secondary hover:bg-surface-muted hover:text-primary",
  danger: "bg-danger text-white hover:opacity-90 shadow-xs",
  "danger-soft": "bg-danger/10 text-danger border border-danger/25 hover:bg-danger/15",
  success: "bg-success text-white hover:opacity-90 shadow-xs",
  wholesale: "bg-wholesale text-white hover:bg-wholesale-hover shadow-xs",
  link: "text-accent hover:underline",
};

const SIZE_CLASS = {
  xs: "h-6 gap-1 text-[11px] font-semibold",
  sm: "h-7 gap-1.5 text-xs font-semibold",
  md: "h-[34px] gap-2 text-[13px] font-semibold",
  lg: "h-10 gap-2 text-sm font-bold",
  xl: "h-12 gap-2.5 text-base font-black sm:text-lg",
};

const PADDING_CLASS = {
  xs: "px-1.5",
  sm: "px-2.5",
  md: "px-3.5",
  lg: "px-5",
  xl: "px-6",
};

const ICON_ONLY_CLASS = {
  xs: "w-6",
  sm: "w-7",
  md: "w-[34px]",
  lg: "w-10",
  xl: "w-12",
};

const ICON_SIZE = { xs: 14, sm: 14, md: 16, lg: 18, xl: 20 };

const classes = computed(() => {
  const size = props.size;
  const padding = props.iconOnly
    ? ICON_ONLY_CLASS[size]
    : props.variant === "link"
      ? ""
      : PADDING_CLASS[size];

  return [
    "relative inline-flex items-center justify-center rounded-md select-none whitespace-nowrap",
    "cursor-pointer",
    SIZE_CLASS[size],
    padding,
    VARIANT_CLASS[props.variant] || VARIANT_CLASS.primary,
    props.block ? "w-full" : "",
    props.disabled || props.loading
      ? "opacity-50 cursor-not-allowed pointer-events-none"
      : "",
  ];
});

const iconSize = computed(() => ICON_SIZE[props.size]);

function onClick(e) {
  if (props.disabled || props.loading) return;
  emit("click", e);
}
</script>

<template>
  <button
    :type="type"
    :class="classes"
    :disabled="disabled || loading"
    :data-license-write="writeAction ? '' : undefined"
    :aria-label="tooltip || undefined"
    :title="tooltip || undefined"
    @click="onClick"
  >
    <Loader2
      v-if="loading && (icon || iconOnly)"
      :size="iconSize"
      class="animate-spin shrink-0"
    />
    <Loader2
      v-else-if="loading"
      :size="iconSize"
      class="animate-spin shrink-0 absolute"
    />
    <component :is="icon" v-else-if="icon" :size="iconSize" class="shrink-0" />
    <span v-if="!iconOnly" class="truncate" :class="loading && !icon ? 'invisible' : ''"><slot /></span>
    <component
      :is="iconRight"
      v-if="iconRight && !iconOnly"
      :size="iconSize"
      class="shrink-0"
      :class="loading && !icon ? 'invisible' : ''"
    />
  </button>
</template>
