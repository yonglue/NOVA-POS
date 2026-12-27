<template>
  <div class="border-t border-line px-4 py-2">
    <!-- 操作：主操作靠右，低频/危险操作收进更多菜单 -->
    <div class="flex flex-wrap items-center gap-2">
      <div class="relative">
        <div v-if="moreMenuOpen" class="fixed inset-0 z-20" @click="$emit('more-menu-change', false)"></div>
        <AppButton
          variant="ghost"
          size="sm"
          :icon="MoreHorizontal"
          :aria-expanded="moreMenuOpen"
          data-testid="print-template-more"
          @click="$emit('more-menu-change', !moreMenuOpen)"
        >{{ $tv("Más") }}</AppButton>
        <div
          v-if="moreMenuOpen"
          class="absolute bottom-full left-0 z-30 mb-2 w-60 rounded-xl border border-line bg-surface p-1.5 shadow-xl"
          data-testid="print-template-more-menu"
        >
          <button
            type="button"
            class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
            :disabled="!draft"
            data-testid="print-template-export"
            @click="closeMenuAndEmit('export-json')"
          >{{ $tv("Exportar JSON") }}</button>
          <button
            type="button"
            class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
            :disabled="!draft"
            data-testid="print-template-import"
            @click="closeMenuAndEmit('import-json')"
          >{{ $tv("Importar JSON") }}</button>
          <div
            v-if="draftVersions.length || current.source === 'custom'"
            class="my-1 border-t border-line"
          ></div>
          <button
            v-if="draftVersions.length"
            type="button"
            class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-danger hover:bg-danger/10 disabled:cursor-not-allowed disabled:opacity-40"
            :disabled="saving || resetting || deletingDraft"
            data-testid="print-template-delete-draft"
            @click="closeMenuAndEmit('delete-draft')"
          >{{ $tv("Eliminar borrador") }}</button>
          <button
            v-if="current.source === 'custom'"
            type="button"
            class="flex w-full items-center rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-danger hover:bg-danger/10 disabled:cursor-not-allowed disabled:opacity-40"
            :disabled="saving || resetting"
            data-testid="print-template-reset"
            @click="closeMenuAndEmit('reset-default')"
          >{{ $tv("Restablecer predeterminado") }}</button>
        </div>
        <input
          :ref="setImportInputElement"
          type="file"
          accept=".json,application/json"
          class="hidden"
          data-testid="print-template-import-input"
          @change="$emit('import-file', $event)"
        />
      </div>
      <span class="flex-1"></span>
      <AppButton
        variant="secondary"
        size="sm"
        :loading="saving"
        :disabled="saving || resetting"
        data-testid="print-template-save-draft"
        @click="$emit('save', false)"
      >{{ $tv("Guardar borrador") }}</AppButton>
      <AppButton
        variant="primary"
        size="sm"
        :loading="saving"
        :disabled="saving || resetting"
        data-testid="print-template-publish"
        @click="$emit('save', true)"
      >{{ $tv("Guardar y publicar") }}</AppButton>
    </div>
  </div>
</template>

<script setup>
import { MoreHorizontal } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

const emit = defineEmits([
  "more-menu-change",
  "export-json",
  "import-json",
  "import-file",
  "delete-draft",
  "reset-default",
  "save",
]);

defineProps({
  draft: { type: Object, default: null },
  moreMenuOpen: { type: Boolean, default: false },
  draftVersions: { type: Array, default: () => [] },
  current: { type: Object, required: true },
  saving: { type: Boolean, default: false },
  resetting: { type: Boolean, default: false },
  deletingDraft: { type: Boolean, default: false },
  setImportInputElement: { type: Function, required: true },
});

function closeMenuAndEmit(eventName) {
  emit("more-menu-change", false);
  emit(eventName);
}
</script>