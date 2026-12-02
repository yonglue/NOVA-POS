<!-- src/components/FiscalCashierView.vue -->
<script setup>
import { ref } from "vue";
import { X } from "lucide-vue-next";
import PosView from "./PosView.vue";
import FiscalInvoiceView from "./FiscalInvoiceView.vue";
import { useNotifications } from "../composables/useNotifications";

defineProps({
  partsList: Array,
  clientsList: Array,
  bcvRate: Number,
  bcvRateMeta: { type: Object, default: () => ({}) },
  currentDateTime: String,
  currentUser: Object,
  canViewSalesHistory: { type: Boolean, default: true },
  canCloseCash: { type: Boolean, default: true },
});

defineEmits(["exit-pos", "refresh-clients", "refresh"]);

const { showToast } = useNotifications();
// 正单收银台使用独立购物车，避免与 Presupuestos 的购物车串单。
const cartItems = ref([]);
const queueVisible = ref(false);
</script>

<template>
  <PosView
    mode="detal"
    :fiscalCheckout="true"
    :partsList="partsList"
    :clientsList="clientsList"
    :cartItems="cartItems"
    :bcvRate="bcvRate"
    :bcvRateMeta="bcvRateMeta"
    :currentDateTime="currentDateTime"
    :currentUser="currentUser"
    :can-view-sales-history="canViewSalesHistory"
    :can-close-cash="canCloseCash"
    @clear-cart="cartItems = []"
    @open-fiscal-queue="queueVisible = true"
    @exit-pos="$emit('exit-pos')"
    @refresh-clients="$emit('refresh-clients')"
    @generate-quote="$emit('refresh')"
  />

  <Teleport to="body">
    <div
      v-if="queueVisible"
      class="fixed inset-0 z-[95] flex bg-black/40 p-2 backdrop-blur-[2px] md:p-6"
      @click.self="queueVisible = false"
    >
      <div class="mx-auto h-full w-full max-w-6xl overflow-y-auto rounded-2xl border border-line bg-surface p-4 shadow-2xl">
        <div class="mb-3 flex items-center justify-end">
          <button
            type="button"
            class="rounded-lg border border-line bg-surface-raised p-2 text-muted hover:text-primary"
            @click="queueVisible = false"
          >
            <X :size="18" />
          </button>
        </div>
        <FiscalInvoiceView @toast="({ message, type }) => showToast(message, type)" />
      </div>
    </div>
  </Teleport>
</template>
