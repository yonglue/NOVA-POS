<template>
  <ConfirmDialog
    write-action
    :visible="showLogoRemove"
    :title="$tv('Eliminar logo')"
    :message="$tv('El archivo del logo se borrará del servidor y la pantalla de venta volverá a mostrar el nombre de la tienda. Esta acción no se puede deshacer.')"
    :cancel-text="cancelText"
    :confirm-text="$tv('Eliminar')"
    @cancel="showLogoRemove = false"
    @confirm="emit('confirm-logo-remove')"
  />

  <ConfirmDialog
    write-action
    :visible="showCleanup"
    :title="tExt.confirmCleanupTitle"
    :message="tExt.confirmCleanupMsg"
    :cancel-text="cancelText"
    :confirm-text="tExt.btnCleanup"
    @cancel="showCleanup = false"
    @confirm="emit('confirm-cleanup')"
  />

  <ConfirmDialog
    write-action
    :visible="showUpload"
    :title="$tv('ADVERTENCIA CRÍTICA')"
    :message="$tv('¿Estás seguro de que deseas reemplazar TODA la base de datos actual con el archivo que estás subiendo? Esta acción es irreversible y desconectará a todos los usuarios.')"
    :cancel-text="cancelText"
    :confirm-text="$tv('Sí, reemplazar')"
    @cancel="cancelUpload"
    @confirm="emit('confirm-upload-restore')"
  />

  <ConfirmDialog
    write-action
    :visible="showRestore"
    :title="$tv('Confirmar Restauración')"
    :message="$tv('ADVERTENCIA: Esto reemplazará TODOS los datos actuales. Esta acción no se puede deshacer. ¿Está seguro?')"
    :cancel-text="cancelText"
    :confirm-text="$tv('Restaurar')"
    @cancel="showRestore = false"
    @confirm="emit('confirm-restore')"
  />

  <ConfirmDialog
    write-action
    :visible="showUpdateInstall"
    :title="$tv('Instalar actualización ahora')"
    :message="$tv('El servicio se detendrá y la aplicación se cerrará unos minutos. El instalador crea una copia de seguridad automática antes de actualizar. ¿Continuar?')"
    :cancel-text="cancelText"
    :confirm-text="$tv('Instalar ahora')"
    @cancel="showUpdateInstall = false"
    @confirm="emit('confirm-install-update')"
  />
</template>

<script setup>
import ConfirmDialog from "../ConfirmDialog.vue";

const showLogoRemove = defineModel("showLogoRemove", { type: Boolean, default: false });
const showCleanup = defineModel("showCleanup", { type: Boolean, default: false });
const showUpload = defineModel("showUpload", { type: Boolean, default: false });
const showRestore = defineModel("showRestore", { type: Boolean, default: false });
const showUpdateInstall = defineModel("showUpdateInstall", { type: Boolean, default: false });

defineProps({
  cancelText: { type: String, default: "" },
  tExt: { type: Object, required: true },
});
const emit = defineEmits([
  "confirm-logo-remove",
  "confirm-cleanup",
  "confirm-upload-restore",
  "confirm-restore",
  "confirm-install-update",
  "cancel-upload",
]);
const cancelUpload = () => {
  showUpload.value = false;
  emit("cancel-upload");
};
</script>
