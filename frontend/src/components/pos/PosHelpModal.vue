<!-- src/components/pos/PosHelpModal.vue -->
<template>
  <div
    v-if="visible"
    @click.self="$emit('close')"
    class="fixed inset-0 erp-modal-overlay flex items-center justify-center z-50 p-6 cursor-pointer"
  >
    <div
      class="bg-surface/90 backdrop-blur-2xl rounded-xl shadow-2xl max-w-4xl w-full h-[88vh] max-h-[900px] overflow-hidden border border-white/80 flex flex-col cursor-default"
    >
      <!-- 顶部标题栏 -->
      <div
        class="px-6 py-4 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
      >
        <h3
          class="font-extrabold text-base text-primary flex items-center gap-2"
        >
          <span>{{ tExt.title }}</span>
        </h3>
        <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="$emit('close')" />
      </div>

      <!-- 快捷键内容区 -->
      <div class="flex-1 overflow-y-auto p-6 space-y-4 text-xs bg-surface/20">
        <!-- 搜索与点选 -->
        <div
          class="bg-surface p-4 rounded-md border border-line space-y-3"
        >
          <div
            class="font-bold text-muted uppercase tracking-wider mb-1 text-[11px]"
          >
            {{ tExt.groupSearch }}
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-primary">
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkFocus }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >{{ tExt.keySlash }}</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkSelectResult }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >↑ / ↓</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkConfirmAdd }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >{{ tExt.keyEnter }}</span
              >
            </div>
          </div>
        </div>

        <!-- 购物车与数量 -->
        <div
          class="bg-surface p-4 rounded-md border border-line space-y-3"
        >
          <div
            class="font-bold text-muted uppercase tracking-wider mb-1 text-[11px]"
          >
            {{ tExt.groupCart }}
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-primary">
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkSwitchRow }}</span>
              <span
                class="font-mono bg-surface-muted px-2.5 py-1 rounded text-accent dark:text-accent font-bold"
                >↑ / ↓</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkQtyAdd }}</span>
              <span
                class="font-mono bg-surface-muted px-2.5 py-1 rounded text-accent dark:text-accent font-bold"
                >+ / =</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkQtySub }}</span>
              <span
                class="font-mono bg-surface-muted px-2.5 py-1 rounded text-accent dark:text-accent font-bold"
                >-</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.hkDelete }}</span>
              <span
                class="font-mono bg-surface-muted px-2.5 py-1 rounded text-accent dark:text-accent font-bold"
                >Delete / Backspace</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line col-span-2"
            >
              <span class="font-bold">{{ tExt.hkMultiplier }}</span>
              <span
                class="font-mono bg-surface-muted px-2.5 py-1 rounded text-accent dark:text-accent font-bold"
                >"3*" {{ tExt.hkMultiplierTag }}</span
              >
            </div>
          </div>
        </div>

        <!-- 支付快捷键 -->
        <div
          class="bg-surface p-4 rounded-md border border-line space-y-3"
        >
          <div
            class="font-bold text-muted uppercase tracking-wider mb-1 text-[11px]"
          >
            {{ tExt.groupPay }}
          </div>
          <div class="grid grid-cols-2 md:grid-cols-4 gap-3 text-primary">
            <div
              class="bg-surface p-3 rounded-xl border border-line/80 text-center shadow-2xs"
            >
              <span class="block font-bold text-primary mb-1">{{
                tExt.payCash
              }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >F4</span
              >
            </div>
            <div
              class="bg-surface p-3 rounded-xl border border-line/80 text-center shadow-2xs"
            >
              <span class="block font-bold text-primary mb-1">{{
                tExt.payBs
              }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >F5</span
              >
            </div>
            <div
              class="bg-surface p-3 rounded-xl border border-line/80 text-center shadow-2xs"
            >
              <span class="block font-bold text-primary mb-1">{{
                tExt.payPos
              }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >F6</span
              >
            </div>
            <div
              class="bg-surface p-3 rounded-xl border border-line/80 text-center shadow-2xs"
            >
              <span class="block font-bold text-primary mb-1">{{
                tExt.payPago
              }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >F7</span
              >
            </div>
          </div>
          <div
            class="bg-surface p-3 rounded-xl border border-line/80 text-secondary text-center shadow-2xs mt-2"
          >
            {{ tExt.tipAutoFill1 }}
            <span class="font-mono font-bold text-accent dark:text-accent">Space</span>
            {{ tExt.tipAutoFill2 }}
            <span class="font-mono font-bold text-accent dark:text-accent">[=]</span>
            {{ tExt.tipAutoFill3 }}
          </div>
        </div>

        <!-- 常用系统快捷键 -->
        <div
          class="bg-surface p-4 rounded-md border border-line space-y-3"
        >
          <div
            class="font-bold text-muted uppercase tracking-wider mb-1 text-[11px]"
          >
            {{ tExt.groupSys }}
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-primary">
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.sysClient }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >Ctrl + F</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.sysHold }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >Ctrl + H</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.sysRecall }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >Ctrl + R</span
              >
            </div>
            <div
              class="flex justify-between items-center bg-surface px-3 py-2 rounded-md border border-line"
            >
              <span class="font-bold">{{ tExt.sysClear }}</span>
              <span
                class="whitespace-nowrap font-mono bg-surface-muted border border-line px-2 py-0.5 rounded-sm text-primary text-[11px] font-bold"
                >Ctrl + B</span
              >
            </div>
          </div>
        </div>
      </div>

      <!-- 底部关闭栏 -->
      <div
        class="px-6 py-4 border-t border-line bg-surface-raised/50 flex justify-end shrink-0"
      >
        <AppButton variant="primary" size="md" @click="$emit('close')">{{ tExt.btnClose }}</AppButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import {
  Keyboard,
  Search,
  ShoppingCart,
  Zap,
  CreditCard,
  X,
} from "lucide-vue-next";

import AppButton from "../ui/AppButton.vue";
import { computed } from "vue";
import { useI18n, localize } from "../../composables/useI18n";

defineProps({
  visible: { type: Boolean, default: false },
});
defineEmits(["close"]);

const tExt = computed(() => {
  return localize({
    title: "Guía de Atajos de Teclado POS",
    groupSearch: "Búsqueda de Productos",
    groupCart: "Operaciones de Carrito",
    groupPay: "Enfoque Rápido de Pago",
    groupSys: "Atajos del Sistema",
    hkFocus: "Enfocar caja de búsqueda",
    keySlash: "Tecla [ / ]",
    keyEnter: "Tecla Enter",
    hkSelectResult: "Seleccionar resultado",
    hkConfirmAdd: "Confirmar agregar",
    hkSwitchRow: "Cambiar fila del carrito",
    hkQtyAdd: "Aumentar cantidad",
    hkQtySub: "Disminuir cantidad",
    hkDelete: "Eliminar artículo",
    hkMultiplier: "Multiplicador rápido (ej: 3)",
    hkMultiplierTag: "sintaxis",
    payCash: "Efectivo USD",
    payBs: "Efectivo Bs.",
    payPos: "Punto de Venta",
    payPago: "Pago Móvil",
    tipAutoFill1: "Sugerencia: En cualquier campo de pago, presione",
    tipAutoFill2: "o",
    tipAutoFill3: "para llenar automáticamente el monto restante.",
    sysClient: "Seleccionar Cliente",
    sysHold: "Pausar Orden",
    sysRecall: "Recuperar Orden",
    sysClear: "Limpiar Carrito",
    btnClose: "Entendido (Cerrar)",
  });
});
</script>
