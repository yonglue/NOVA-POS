<template>
  <!-- 新建供应商弹窗 -->
  <BaseModal
    :visible="supplierVisible"
    :title="tExt.newSupTitle"
    size="xl"
    body-class="p-3 sm:p-4"
    panel-class="max-h-[96vh]"
    @update:visible="supplierVisible = $event"
  >
    <SupplierFormFields v-model="newSupplierForm" />

    <template #footer>
      <div class="flex justify-end gap-2">
        <AppButton variant="secondary" size="md" @click="supplierVisible = false">
          {{ t.common.cancel || "Cancelar" }}
        </AppButton>
        <AppButton variant="primary" size="md" write-action data-kb-submit :loading="isSavingSupplier" @click="emit('save-supplier')">
          {{ tExt.saveSupBtn }}
        </AppButton>
      </div>
    </template>
  </BaseModal>

  <!-- 采购价异常确认 / 管理员授权 -->
  <ApprovalPasswordModal
    :visible="priceAnomalyVisible"
    :title="$tv('Precio de compra anormal')"
    :message="priceAnomalyMessage"
    :require-password="priceAnomalyRequiresAdmin"
    :confirm-text="priceAnomalyRequiresAdmin ? $tv('Autorizar recepción') : $tv('Continuar')"
    :cancel-text="$tv('Cancelar')"
    :loading="isReceiving"
    :error="priceAnomalyError"
    @cancel="emit('cancel-price-anomaly')"
    @confirm="emit('confirm-price-anomaly')"
  />

  <!-- 确认弹窗 -->
  <ConfirmDialog
    write-action
    :visible="confirmVisible"
    :title="confirmTitle"
    :message="confirmMessage"
    :cancel-text="t.common?.cancel || 'Cancel'"
    :confirm-text="tExt.confirmBtn"
    @cancel="confirmVisible = false"
    @confirm="emit('confirm')"
  />
</template>

<script setup>
import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import SupplierFormFields from "./SupplierFormFields.vue";
import ApprovalPasswordModal from "../ApprovalPasswordModal.vue";
import ConfirmDialog from "../ConfirmDialog.vue";

const supplierVisible = defineModel("supplierVisible", { type: Boolean, default: false });
const priceAnomalyVisible = defineModel("priceAnomalyVisible", { type: Boolean, default: false });
const confirmVisible = defineModel("confirmVisible", { type: Boolean, default: false });
const newSupplierForm = defineModel("newSupplierForm", { type: Object, required: true });

defineProps({
  t: { type: Object, required: true },
  tExt: { type: Object, required: true },
  isSavingSupplier: { type: Boolean, default: false },
  priceAnomalyMessage: { type: String, default: "" },
  priceAnomalyRequiresAdmin: { type: Boolean, default: false },
  priceAnomalyError: { type: String, default: "" },
  isReceiving: { type: Boolean, default: false },
  confirmTitle: { type: String, default: "" },
  confirmMessage: { type: String, default: "" },
});
const emit = defineEmits([
  "save-supplier",
  "cancel-price-anomaly",
  "confirm-price-anomaly",
  "confirm",
]);
</script>
