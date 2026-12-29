<template>
<!-- 部分收货弹窗 -->
<BaseModal
  :visible="visible"
  :title="tExt.receiveTitle"
  size="2xl"
  :auto-focus="false"
  panel-class="max-h-[96vh]"
  body-class="p-3 sm:p-4 flex flex-col min-h-0"
  @update:visible="visible = $event"
>
  <div class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised/50 px-4 py-3">
    <div>
      <p class="font-mono text-sm font-bold text-accent">{{ receiveOrderRef?.po_no }}</p>
      <p class="mt-1 text-xs text-muted">{{ getSupplierName(receiveOrderRef?.supplier_id) }}</p>
    </div>
    <div class="text-right">
      <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ canViewCost ? tExt.receiveTotal : tExt.receiveNow }}</p>
      <p class="font-mono tabular-nums text-xl font-black text-accent">{{ canViewCost ? formatMoney(receiveAmount) : `${formatQty(receiveQtyTotal)} / ${formatQty(receivePendingTotal)}` }}</p>
    </div>
  </div>

  <p class="mb-4 shrink-0 text-xs leading-5 text-muted">{{ tExt.receiveSubtitle }}</p>

  <div v-if="receiveWarehouses.length" class="mb-4 flex flex-wrap items-center gap-2">
    <label class="text-xs font-bold text-secondary">{{ localize("Almacén destino") }}</label>
    <select
      v-model="receiveWarehouseId"
      class="h-9 min-w-[220px] rounded-lg border border-line bg-surface px-2 text-xs font-medium text-primary"
    >
      <option v-if="!receiveWarehouseId" value="">{{ localize("Seleccionar almacén") }}</option>
      <option v-for="w in receiveWarehouses" :key="w.id" :value="w.id">
        {{ w.code }} · {{ w.name }}
      </option>
    </select>
  </div>

  <BaseTable
    fill
    embedded
    class="rounded-xl border border-line text-xs"
    :columns="receiveColumns"
    :data="receiveLines"
    row-key="key"
    min-width="min-w-[720px]"
    :sticky-first-column="false"
    :empty-text="localize('Sin líneas')"
  >
    <template #cell-product="{ row: line }">
      <p class="font-bold text-primary">{{ line.name }}</p>
      <p class="font-mono text-[10px] text-muted">{{ line.code }} · {{ line.brand }}</p>
    </template>
    <template #cell-quantity="{ row: line }">
      <span class="font-mono tabular-nums text-secondary">{{ formatQty(line.quantity) }}</span>
    </template>
    <template #cell-received="{ row: line }">
      <span class="font-mono font-bold tabular-nums text-success">{{ formatQty(line.received) }}</span>
    </template>
    <template #cell-pending="{ row: line }">
      <span class="font-mono font-bold tabular-nums text-warning">{{ formatQty(line.pending) }}</span>
    </template>
    <template #cell-receive_now="{ row: line }">
      <div class="mx-auto w-24" data-receive-qty>
        <BaseInput
          v-model.number="line.receive_qty"
          type="number"
          min="0"
          :step="qtyStep(Boolean(line.base_unit_allows_decimal))"
          :inputmode="line.base_unit_allows_decimal ? 'decimal' : 'numeric'"
          :max="line.pending"
          :disabled="line.pending === 0"
          class="text-center"
        />
        <p v-if="line.receive_qty > line.pending" class="mt-1 text-[10px] font-bold text-danger">
          {{ tExt.receiveExcess }}
        </p>
      </div>
    </template>
  </BaseTable>

  <template #footer>
    <div class="flex w-full flex-wrap items-center justify-between gap-3">
      <p class="text-xs text-muted">
        {{ formatQty(receivePendingTotal) }} {{ tExt.pendingQty }}
      </p>
      <div class="flex items-center gap-3">
        <AppButton variant="secondary" size="md" :disabled="!receiveHasPending" @click="$emit('fill-all')">
          {{ tExt.receiveAll }}
        </AppButton>
        <AppButton variant="secondary" size="md" @click="visible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          data-testid="btn-confirm-receive"
          data-kb-submit
          :icon="PackageCheck"
          write-action
          :loading="isReceiving"
          :disabled="!receivePayloadValid"
          @click="$emit('submit')"
        >
          {{ isReceiving ? tExt.receiving : tExt.receiveConfirm }}
        </AppButton>
      </div>
    </div>
  </template>
</BaseModal>
</template>

<script setup>
import { PackageCheck } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import BaseInput from "../ui/BaseInput.vue";
import AppButton from "../ui/AppButton.vue";
import { qtyStep } from "../../utils/quantity";

const visible = defineModel("visible", { type: Boolean, default: false });
const receiveWarehouseId = defineModel("receiveWarehouseId", {
  type: [String, Number],
  default: "",
});

defineProps({
  tExt: { type: Object, required: true },
  canViewCost: { type: Boolean, default: false },
  receiveOrderRef: { type: Object, default: null },
  receiveColumns: { type: Array, default: () => [] },
  receiveLines: { type: Array, default: () => [] },
  receiveWarehouses: { type: Array, default: () => [] },
  receiveAmount: { type: [Number, String], default: 0 },
  receiveQtyTotal: { type: [Number, String], default: 0 },
  receivePendingTotal: { type: [Number, String], default: 0 },
  receiveHasPending: { type: Boolean, default: false },
  receivePayloadValid: { type: Boolean, default: false },
  isReceiving: { type: Boolean, default: false },
  getSupplierName: { type: Function, required: true },
  formatMoney: { type: Function, required: true },
  formatQty: { type: Function, required: true },
  localize: { type: Function, required: true },
});

defineEmits(["fill-all", "submit"]);
</script>
