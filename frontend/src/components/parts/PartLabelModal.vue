<script setup>
import { ref } from "vue";
import { Printer, X } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BarcodeSvg from "../ui/BarcodeSvg.vue";
import { formatMoney } from "../../utils/money";

const visible = ref(false);
const part = ref(null);

const open = (p) => {
  part.value = p;
  visible.value = true;
};

const close = () => {
  visible.value = false;
};

const printLabel = () => {
  window.print();
};

defineExpose({ open });
</script>

<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="fixed inset-0 z-[9999] erp-modal-overlay flex items-center justify-center p-4"
    >
      <div
        class="bg-surface print:bg-white rounded-xl shadow-xl w-full max-w-sm overflow-hidden flex flex-col print:shadow-none print:w-auto print:max-w-none"
      >
        <div
          class="px-6 py-4 border-b border-line flex justify-between items-center bg-surface-raised/50"
        >
          <h3 class="font-bold text-primary">{{ $tv('Vista Previa de Etiqueta') }}</h3>
          <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="close" />
        </div>
        <div class="p-6 flex justify-center bg-surface-raised">
          <div
            id="print-label-area"
            class="bg-surface border border-line-strong shadow-sm flex flex-col items-center justify-between p-2"
            style="width: 50mm; height: 30mm; box-sizing: border-box"
          >
            <div
              class="text-[10px] font-bold text-center leading-tight line-clamp-2 w-full mb-0.5"
            >
              {{ part?.name }}
            </div>
            <div class="w-full flex justify-center my-0.5">
              <BarcodeSvg
                v-if="part?.barcode"
                :value="part.barcode"
                :height="24"
                :width="1.2"
                :font-size="8"
              />
              <div v-else class="text-[10px] text-muted my-2">{{ $tv("Sin código") }}</div>
            </div>
            <div class="w-full flex justify-between items-end">
              <span class="text-[8px] text-muted font-mono leading-none">{{
                part?.oem
              }}</span>
              <span class="text-[13px] font-black leading-none"
                >${{ formatMoney(part?.price, { withSymbol: false }) }}</span
              >
            </div>
          </div>
        </div>
        <div
          class="px-6 py-4 border-t border-line bg-surface-raised/50 flex justify-end gap-2 print:hidden"
        >
          <AppButton variant="ghost" size="sm" @click="close">{{ $tv('Cancelar') }}</AppButton>
          <AppButton variant="primary" size="sm" :icon="Printer" @click="printLabel">{{ $tv('Imprimir') }}</AppButton>
        </div>
      </div>
    </div>
  </Teleport>
</template>
