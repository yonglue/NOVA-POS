<template>
<!-- 采购退货弹窗 -->
<BaseModal
  :visible="isReturnModalVisible"
  :title="tExt.returnTitle"
  size="2xl"
  :auto-focus="false"
  panel-class="max-h-[96vh]"
  body-class="p-3 sm:p-4 flex flex-col min-h-0"
  @update:visible="isReturnModalVisible = $event"
>
  <div class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised/50 px-4 py-3">
    <div>
      <p class="font-mono text-sm font-bold text-accent">{{ returnOrderRef?.po_no }}</p>
      <p class="mt-1 text-xs text-muted">{{ getSupplierName(returnOrderRef?.supplier_id) }}</p>
    </div>
    <div class="text-right">
      <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ canViewCost ? tExt.returnTotal : tExt.returnQty }}</p>
      <p class="font-mono tabular-nums text-xl font-black text-danger">{{ canViewCost ? formatMoney(returnAmount) : `${formatQty(returnQtyTotal)} / ${formatQty(returnAvailableTotal)}` }}</p>
    </div>
  </div>

  <p class="mb-4 shrink-0 text-xs leading-5 text-muted">{{ tExt.returnSubtitle }}</p>

  <div class="mb-4 shrink-0">
    <BaseInput
      v-model="returnReason"
      :label="tExt.returnReasonLabel"
      :placeholder="tExt.returnReasonPlaceholder"
    />
  </div>

  <BaseTable
    fill
    embedded
    class="rounded-xl border border-line text-xs"
    :columns="returnColumns"
    :data="returnLines"
    row-key="key"
    min-width="min-w-[680px]"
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
    <template #cell-return_qty="{ row: line }">
      <div class="mx-auto w-24" data-return-qty>
        <BaseInput
          v-model.number="line.return_qty"
          type="number"
          min="0"
          :step="qtyStep(Boolean(line.base_unit_allows_decimal))"
          :inputmode="line.base_unit_allows_decimal ? 'decimal' : 'numeric'"
          :max="line.received"
          :disabled="line.received === 0"
          class="text-center"
        />
        <p v-if="line.return_qty > line.received" class="mt-1 text-[10px] font-bold text-danger">
          {{ tExt.returnExcess }}
        </p>
      </div>
    </template>
  </BaseTable>

  <template #footer>
    <div class="flex w-full flex-wrap items-center justify-between gap-3">
      <p class="text-xs text-muted">
        {{ formatQty(returnAvailableTotal) }} {{ tExt.detailReceived }}
      </p>
      <div class="flex items-center gap-3">
        <AppButton variant="secondary" size="md" :disabled="returnAvailableTotal <= 0" @click="$emit('fill-all')">
          {{ tExt.returnAll }}
        </AppButton>
        <AppButton variant="secondary" size="md" @click="visible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="danger"
          size="md"
          data-testid="btn-confirm-return"
          data-kb-submit
          :icon="RotateCcw"
          write-action
          :loading="isReturning"
          :disabled="!returnPayloadValid"
          @click="$emit('submit')"
        >
          {{ isReturning ? tExt.returning : tExt.returnConfirm }}
        </AppButton>
      </div>
    </div>
  </template>
</BaseModal>
</template>

<script setup>
import { RotateCcw } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import BaseInput from "../ui/BaseInput.vue";
import AppButton from "../ui/AppButton.vue";
import { qtyStep } from "../../utils/quantity";

const visible = defineModel("visible", { type: Boolean, default: false });
const returnReason = defineModel("returnReason", { type: String, default: "" });

defineProps({
  tExt: { type: Object, required: true },
  canViewCost: { type: Boolean, default: false },
  returnOrderRef: { type: Object, default: null },
  returnColumns: { type: Array, default: () => [] },
  returnLines: { type: Array, default: () => [] },
  returnAmount: { type: [Number, String], default: 0 },
  returnQtyTotal: { type: [Number, String], default: 0 },
  returnAvailableTotal: { type: Number, default: 0 },
  returnPayloadValid: { type: Boolean, default: false },
  isReturning: { type: Boolean, default: false },
  getSupplierName: { type: Function, required: true },
  formatMoney: { type: Function, required: true },
  formatQty: { type: Function, required: true },
  localize: { type: Function, required: true },
});

defineEmits(["fill-all", "submit"]);
</script>
