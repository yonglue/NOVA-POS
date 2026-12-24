<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Lista de etiquetas')"
    size="xl"
    panel-class="max-h-[90vh]"
    @update:visible="$emit('update:visible', $event)"
  >
    <div data-testid="label-queue-modal" class="space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p v-if="items.length" class="text-xs font-semibold text-secondary">
          {{ $tv("Productos en la lista") }}: <span class="font-mono font-black text-primary">{{ items.length }}</span>
          <span class="mx-1 text-muted">·</span>
          {{ $tv("Etiquetas") }}: <span class="font-mono font-black text-primary" data-testid="label-queue-total">{{ totalLabels }}</span>
        </p>
        <span v-else class="text-xs font-semibold text-muted">{{ $tv("Lista de etiquetas") }}</span>
        <div class="flex items-center gap-2">
          <AppButton variant="secondary" size="sm" :icon="Upload" data-testid="label-queue-open-list" @click="$emit('open-list')">
            {{ $tv("Por lista / Excel") }}
          </AppButton>
          <AppButton v-if="items.length" variant="ghost" size="sm" :icon="Trash2" data-testid="label-queue-clear" @click="$emit('clear')">
            {{ $tv("Vaciar lista") }}
          </AppButton>
        </div>
      </div>

      <div
        v-if="!items.length"
        class="flex flex-col items-center gap-3 rounded-xl border border-dashed border-line bg-surface-raised px-4 py-8 text-center"
      >
        <span class="flex h-12 w-12 items-center justify-center rounded-full bg-accent/10 text-accent">
          <Tag :size="22" />
        </span>
        <div class="space-y-1">
          <p class="text-sm font-bold text-primary">{{ $tv("La lista de etiquetas está vacía.") }}</p>
          <p class="mx-auto max-w-md text-xs font-medium leading-relaxed text-muted">
            {{ $tv("Agregue productos desde el icono de etiqueta de la columna Acciones.") }}
          </p>
        </div>
      </div>

      <template v-else>

        <div class="max-h-[min(56vh,460px)] overflow-y-auto rounded-xl border border-line bg-surface">
          <div
            v-for="item in items"
            :key="item.part.id"
            :data-testid="`label-queue-item-${item.part.code}`"
            class="flex items-center gap-3 border-b border-line px-3 py-2.5 last:border-b-0"
          >
            <div class="min-w-0 flex-1">
              <div class="flex min-w-0 items-center gap-2">
                <span class="truncate font-mono text-[11px] font-bold text-muted">{{ item.part.code }}</span>
                <span v-if="hasBrand(item.part)" class="truncate rounded-md bg-accent/10 px-1.5 py-0.5 text-[10px] font-bold text-accent">
                  {{ item.part.brand }}
                </span>
              </div>
              <p class="mt-0.5 truncate text-sm font-semibold text-primary">{{ item.part.name }}</p>
            </div>

            <div class="flex h-8 shrink-0 items-center overflow-hidden rounded-lg border border-line bg-surface">
              <button
                type="button"
                class="flex h-full w-8 items-center justify-center text-secondary transition-colors hover:bg-surface-muted hover:text-primary"
                :aria-label="$tv('Quitar una copia')"
                :data-testid="`label-queue-minus-${item.part.code}`"
                @click="$emit('decrement', item.part.id)"
              >
                <Minus :size="14" />
              </button>
              <input
                :value="item.copies"
                type="number"
                min="1"
                max="99"
                class="h-full w-10 border-0 bg-transparent text-center font-mono text-xs font-black text-primary outline-none [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
                :aria-label="$tv('Copias por producto')"
                :data-testid="`label-queue-copies-${item.part.code}`"
                @change="$emit('set-copies', item.part.id, $event.target.value)"
              />
              <button
                type="button"
                class="flex h-full w-8 items-center justify-center text-secondary transition-colors hover:bg-surface-muted hover:text-primary"
                :aria-label="$tv('Agregar una copia')"
                :data-testid="`label-queue-plus-${item.part.code}`"
                @click="$emit('increment', item.part.id)"
              >
                <Plus :size="14" />
              </button>
            </div>

            <button
              type="button"
              class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-muted transition-colors hover:bg-danger/10 hover:text-danger"
              :aria-label="$tv('Quitar de la lista')"
              :data-testid="`label-queue-remove-${item.part.code}`"
              @click="$emit('remove', item.part.id)"
            >
              <X :size="16" />
            </button>
          </div>
        </div>
      </template>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <AppButton variant="secondary" size="md" @click="$emit('update:visible', false)">
          {{ $tv("Cerrar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          :icon="Printer"
          :disabled="!items.length"
          data-testid="label-queue-print"
          @click="$emit('print')"
        >
          {{ $tv("Imprimir etiqueta") }} ({{ totalLabels }})
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed } from "vue";
import { Minus, Plus, Printer, Tag, Trash2, Upload, X } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  items: { type: Array, default: () => [] },
});

defineEmits([
  "update:visible",
  "increment",
  "decrement",
  "set-copies",
  "remove",
  "clear",
  "print",
  "open-list",
]);

const totalLabels = computed(() =>
  props.items.reduce((sum, item) => sum + Math.max(1, Number(item.copies) || 1), 0),
);

const hasBrand = (part) => {
  const brand = String(part?.brand || "").trim();
  return brand && brand.toUpperCase() !== "GENERAL";
};
</script>
