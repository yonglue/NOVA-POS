<!-- src/components/ui/StatusBadge.vue -->
<!--
  全站唯一状态标签。两种用法：
    1) 显式色号：<StatusBadge type="success">Pagado</StatusBadge>
    2) 业务状态：<StatusBadge status="PARTIALLY_RECEIVED" />  ← 自动取色与文案

  色号只有五档，语义固定，不新增：
    success 已完成 / warning 待办 / danger 失败或已取消 / info 进行中 / gray 中性
-->
<template>
  <span
    :class="[
      'inline-flex items-center gap-1 whitespace-nowrap rounded-sm border px-2 py-0.5 text-[11px] font-bold',
      badgeClass,
    ]"
  >
    <span v-if="dot" class="h-1.5 w-1.5 shrink-0 rounded-full" :class="dotClass" />
    <slot>{{ labelText ? $tv(labelText) : "" }}</slot>
  </span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  type: { type: String, default: "" },
  // 业务状态值，优先于 type
  status: { type: String, default: "" },
  // 左侧圆点，行多时更易扫读
  dot: { type: Boolean, default: false },
});

/**
 * 状态 → 色号 + 文案。后端各模块状态值不统一，这里是唯一映射表。
 * 未登记的状态回退 gray 并原样显示，不吞信息。
 */
const STATUS_MAP = {
  // 采购 / 收货
  DRAFT: ["gray", "Borrador"],
  PENDING: ["warning", "Pendiente"],
  SENT: ["info", "Enviado"],
  CONFIRMED: ["success", "Confirmado"],
  PARTIAL: ["warning", "Parcial"],
  PARTIALLY_RECEIVED: ["warning", "Recibido parcial"],
  RECEIVED: ["success", "Recibido"],
  CONVERTED: ["success", "Convertido"],
  CANCELLED: ["danger", "Anulado"],
  // 收款 / 付款
  PAID: ["success", "Pagado"],
  UNPAID: ["warning", "Sin pagar"],
  PARTIALLY_PAID: ["warning", "Abono parcial"],
  REFUNDED: ["danger", "Reembolsado"],
  OVERDUE: ["danger", "Vencido"],
  // 班次
  OPEN: ["success", "Abierta"],
  CLOSING: ["warning", "Cerrando"],
  CLOSED: ["gray", "Cerrada"],
  // 税控
  ISSUED: ["success", "Emitida"],
  TEST_ISSUED: ["info", "Prueba"],
  QUEUED: ["warning", "En cola"],
  FAILED: ["danger", "Falló"],
  // 员工
  ACTIVE: ["success", "Activo"],
  ON_LEAVE: ["warning", "De permiso"],
  TERMINATED: ["danger", "Retirado"],
  // 库存
  LOW: ["warning", "Bajo"],
  OUT: ["danger", "Agotado"],
  OK: ["success", "Normal"],
  // 兜底
  UNKNOWN: ["gray", "Desconocido"],
  MANUAL_ENTERED: ["info", "Manual"],
  // Contabilidad
  LOCKED: ["success", "Bloqueado"],
  REISSUED: ["warning", "Reemitido"],
  NO_HUBO_ACTIVIDAD: ["gray", "Sin actividad"],
  Z_DIFF_EXCEPTION: ["danger", "Diferencia Z aprobada"],
  Z_DIFF_EXCEPTION_APPROVED: ["danger", "Diferencia Z aprobada"],
  MATCH: ["success", "Cuadra"],
  MISMATCH: ["danger", "No cuadra"],
  NO_Z_REPORT: ["warning", "Sin Z"],
  NOT_APPLICABLE: ["gray", "No aplica"],
  RECONCILED: ["success", "Conciliado"],
  VOID: ["danger", "Anulado"],
  DIFF: ["danger", "Diferencia"],
};

const resolved = computed(() => {
  const key = (props.status || "").toUpperCase();
  if (key && STATUS_MAP[key]) {
    return { type: STATUS_MAP[key][0], label: STATUS_MAP[key][1] };
  }
  if (key) return { type: props.type || "gray", label: props.status };
  return { type: props.type || "gray", label: "" };
});

const labelText = computed(() => resolved.value.label);

const badgeClass = computed(() => {
  const map = {
    success: "bg-success/10 text-success border-success/20",
    warning: "bg-warning/10 text-warning border-warning/20",
    danger: "bg-danger/10 text-danger border-danger/20",
    info: "bg-accent/10 text-accent border-accent/20",
    gray: "bg-surface-muted text-secondary border-line/60",
  };
  return map[resolved.value.type] || map.gray;
});

const dotClass = computed(() => {
  const map = {
    success: "bg-success",
    warning: "bg-warning",
    danger: "bg-danger",
    info: "bg-accent",
    gray: "bg-muted",
  };
  return map[resolved.value.type] || map.gray;
});
</script>
