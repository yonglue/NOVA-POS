<template>
  <!-- 批量删除确认弹窗 -->
  <ConfirmDialog
    write-action
    :visible="batchDeleteVisible"
    :title="tExt.batchDeleteTitle"
    :message="tExt.batchDeleteMsg"
    :cancel-text="t.common.cancel"
    :confirm-text="t.common.delete"
    @cancel="batchDeleteVisible = false"
    @confirm="emit('confirm-batch-delete')"
  />

  <!-- 单个删除确认弹窗 -->
  <ConfirmDialog
    write-action
    :visible="singleDeleteVisible"
    :title="tExt.deleteTitle"
    :message="tExt.deleteMsg.replace('{name}', deleteTarget?.name || '')"
    :cancel-text="t.common.cancel"
    :confirm-text="t.common.delete"
    @cancel="singleDeleteVisible = false"
    @confirm="emit('confirm-single-delete')"
  />

  <!-- 未保存修改离开确认 -->
  <ConfirmDialog
    :visible="unsavedVisible"
    :title="$tv('Cambios sin guardar')"
    :message="$tv('¿Está seguro de que desea salir? Los cambios que ha realizado se perderán.')"
    icon="⚠"
    :cancel-text="t.common.cancel"
    :confirm-text="$tv('Salir sin guardar')"
    :is-danger="true"
    @cancel="cancelUnsaved"
    @confirm="emit('confirm-unsaved')"
  />

  <!-- 作废付款弹窗 -->
  <BaseModal
    :visible="voidPaymentVisible"
    :title="tExt.voidTitle"
    size="standard"
    body-class="p-3 sm:p-4"
    @update:visible="voidPaymentVisible = $event"
    @close="emit('close-void')"
  >
    <div class="space-y-4">
      <p class="text-xs leading-relaxed text-secondary">
        {{ tExt.voidDesc }}
      </p>
      <div v-if="voidPaymentTarget" class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs">
        <p class="font-semibold text-primary">
          {{ currentSupplier?.name }} · {{ voidPaymentTarget.payment_method }}
        </p>
        <p class="mt-1 font-mono tabular-nums text-secondary">
          {{ formatMoney(voidPaymentTarget.amount_usd) }}
        </p>
      </div>
      <div>
        <BaseInput
          v-model="voidPaymentReason"
          :label="tExt.voidReasonLabel + ' *'"
          :placeholder="tExt.voidReasonPlaceholder"
          maxlength="255"
          data-testid="supplier-payment-void-reason"
        />
      </div>
    </div>
    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <AppButton variant="secondary" size="md" :disabled="isVoidingPayment" @click="emit('close-void')">
          {{ t.common.cancel }}
        </AppButton>
        <AppButton
          variant="danger"
          size="md"
          data-kb-submit
          data-testid="supplier-payment-void-confirm"
          :disabled="voidPaymentReason.trim().length < 3 || isVoidingPayment"
          :loading="isVoidingPayment"
          @click="emit('confirm-void')"
        >
          {{ isVoidingPayment ? tExt.voiding : tExt.btnVoid }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import ConfirmDialog from "../ConfirmDialog.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import AppButton from "../ui/AppButton.vue";
import { formatMoney } from "../../utils/money";

const batchDeleteVisible = defineModel("batchDeleteVisible", { type: Boolean, default: false });
const singleDeleteVisible = defineModel("singleDeleteVisible", { type: Boolean, default: false });
const unsavedVisible = defineModel("unsavedVisible", { type: Boolean, default: false });
const voidPaymentVisible = defineModel("voidPaymentVisible", { type: Boolean, default: false });
const voidPaymentReason = defineModel("voidPaymentReason", { type: String, default: "" });

defineProps({
  t: { type: Object, required: true },
  tExt: { type: Object, required: true },
  deleteTarget: { type: Object, default: null },
  voidPaymentTarget: { type: Object, default: null },
  currentSupplier: { type: Object, default: null },
  isVoidingPayment: { type: Boolean, default: false },
});
const emit = defineEmits([
  "confirm-batch-delete",
  "confirm-single-delete",
  "cancel-unsaved",
  "confirm-unsaved",
  "close-void",
  "confirm-void",
]);

const cancelUnsaved = () => {
  unsavedVisible.value = false;
  emit("cancel-unsaved");
};
</script>
