<script setup>
import { ref } from "vue";
import { ArrowDown, ArrowUp, Copy, Lock, LockOpen, Trash2 } from "lucide-vue-next";

defineProps({
  elementList: { type: Array, default: () => [] },
  elementLimit: { type: Number, default: 80 },
  elementTypeDefs: { type: Array, default: () => [] },
  selectedElementIds: { type: Array, default: () => [] },
  hasUnlockedSelected: { type: Boolean, default: false },
  hasLockedSelected: { type: Boolean, default: false },
  elementSnippets: { type: Array, default: () => [] },
  snippetName: { type: String, default: "" },
  orderedElementRows: { type: Array, default: () => [] },
  elementLabel: { type: Function, required: true },
  isElementLocked: { type: Function, required: true },
});

const emit = defineEmits([
  "add-element",
  "clear-selection",
  "align-selected",
  "distribute-selected",
  "set-selected-locked",
  "remove-selected",
  "update:snippetName",
  "save-snippet",
  "export-snippets",
  "import-snippets-file",
  "insert-snippet",
  "delete-snippet",
  "update-element",
  "select-element",
  "toggle-element-lock",
  "move-element",
  "duplicate-element",
  "remove-element",
]);

const snippetImportInput = ref(null);

function pickSnippetImportFile() {
  snippetImportInput.value?.click();
}
</script>

<template>
  <div class="space-y-2 border-t border-line pt-4" data-testid="print-elements-section">
    <div class="flex items-center justify-between gap-2">
      <p class="text-xs font-bold uppercase tracking-wide text-muted">{{ $tv("Elementos libres (A4)") }}</p>
      <span class="text-[10px] text-muted">{{ elementList.length }}/{{ elementLimit }}</span>
    </div>
    <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Añada textos, campos, líneas, fondos y contenedores; arrastre en la vista previa para colocarlos.") }}</p>
    <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Mantenga Mayús o Ctrl y haga clic, o mantenga Mayús y arrastre sobre el lienzo para seleccionar varios elementos.") }}</p>
    <p class="text-[11px] leading-relaxed text-muted">{{ $tv("Flechas mueven la selección (Mayús acelera); Supr elimina, Esc deselecciona y Ctrl+D duplica.") }}</p>
    <div class="grid grid-cols-2 gap-1">
      <button
        v-for="typeDef in elementTypeDefs"
        :key="typeDef.key"
        type="button"
        class="rounded-lg border border-line bg-surface px-2 py-1.5 text-[11px] font-bold text-muted transition-colors hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
        :disabled="elementList.length >= elementLimit"
        :data-testid="`print-element-add-${typeDef.key}`"
        @click="emit('add-element', typeDef.key)"
      >+ {{ $tv(typeDef.label) }}</button>
    </div>
    <div v-if="selectedElementIds.length > 1" class="space-y-1.5 rounded-lg border border-accent/30 bg-accent/5 p-2" data-testid="print-element-batch">
      <div class="flex items-center justify-between gap-2">
        <span class="text-[11px] font-bold text-primary">{{ $tv("Seleccionados") }}: {{ selectedElementIds.length }}</span>
        <button type="button" class="rounded px-1.5 py-0.5 text-[10px] font-semibold text-muted hover:bg-surface hover:text-primary" data-testid="print-element-batch-clear" @click="emit('clear-selection')">{{ $tv("Limpiar selección") }}</button>
      </div>
      <div class="grid grid-cols-2 gap-1">
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-left" @click="emit('align-selected', 'left')">{{ $tv("Alinear izquierda") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-hcenter" @click="emit('align-selected', 'hcenter')">{{ $tv("Centrar horizontal") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-right" @click="emit('align-selected', 'right')">{{ $tv("Alinear derecha") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-top" @click="emit('align-selected', 'top')">{{ $tv("Alinear arriba") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-vcenter" @click="emit('align-selected', 'vcenter')">{{ $tv("Centrar vertical") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-align-bottom" @click="emit('align-selected', 'bottom')">{{ $tv("Alinear abajo") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-distribute-h" @click="emit('distribute-selected', 'h')">{{ $tv("Distribuir horizontal") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1.5 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" data-testid="print-element-distribute-v" @click="emit('distribute-selected', 'v')">{{ $tv("Distribuir vertical") }}</button>
      </div>
      <div class="grid grid-cols-3 gap-1">
        <button type="button" class="rounded border border-line bg-surface px-1 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" :disabled="!hasUnlockedSelected" data-testid="print-element-batch-lock" @click="emit('set-selected-locked', true)">{{ $tv("Bloquear") }}</button>
        <button type="button" class="rounded border border-line bg-surface px-1 py-1 text-[10px] font-semibold text-primary hover:border-accent disabled:opacity-40" :disabled="!hasLockedSelected" data-testid="print-element-batch-unlock" @click="emit('set-selected-locked', false)">{{ $tv("Desbloquear") }}</button>
        <button type="button" class="rounded border border-danger/30 bg-surface px-1 py-1 text-[10px] font-semibold text-danger hover:bg-danger/10 disabled:opacity-40" :disabled="!hasUnlockedSelected" data-testid="print-element-batch-delete" @click="emit('remove-selected')">{{ $tv("Eliminar") }}</button>
      </div>
    </div>
    <div class="space-y-1.5 rounded-lg border border-line bg-surface-raised p-2" data-testid="print-element-snippets">
      <div class="flex items-center justify-between gap-2">
        <p class="text-[11px] font-bold text-muted">{{ $tv("Fragmentos de diseño") }}</p>
        <span class="text-[10px] text-muted">{{ elementSnippets.length }}/20</span>
      </div>
      <div class="flex items-center gap-1">
        <input
          :value="snippetName"
          type="text"
          maxlength="30"
          :placeholder="$tv('Nombre del fragmento')"
          class="h-7 min-w-0 flex-1 rounded-lg border border-line bg-surface px-2 text-[11px] text-primary outline-none focus:border-accent"
          data-testid="print-snippet-name"
          @input="emit('update:snippetName', $event.target.value)"
        />
        <button
          type="button"
          class="h-7 shrink-0 rounded-lg border border-accent bg-accent px-2 text-[10px] font-bold text-white disabled:cursor-not-allowed disabled:opacity-40"
          :disabled="!selectedElementIds.length || !snippetName.trim()"
          data-testid="print-snippet-save"
          @click="emit('save-snippet')"
        >{{ $tv("Guardar selección") }}</button>
      </div>
      <div class="flex items-center gap-1">
        <button
          type="button"
          class="h-6 flex-1 rounded-lg border border-line bg-surface px-2 text-[10px] font-semibold text-muted hover:border-accent hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
          :disabled="!elementSnippets.length"
          data-testid="print-snippet-export"
          @click="emit('export-snippets')"
        >{{ $tv("Exportar fragmentos") }}</button>
        <button
          type="button"
          class="h-6 flex-1 rounded-lg border border-line bg-surface px-2 text-[10px] font-semibold text-muted hover:border-accent hover:text-primary"
          data-testid="print-snippet-import"
          @click="pickSnippetImportFile"
        >{{ $tv("Importar fragmentos") }}</button>
        <input
          ref="snippetImportInput"
          type="file"
          accept=".json,application/json"
          class="hidden"
          data-testid="print-snippet-import-input"
          @change="emit('import-snippets-file', $event)"
        />
      </div>
      <p v-if="!elementSnippets.length" class="text-[10px] leading-relaxed text-muted">{{ $tv("Guarde los elementos seleccionados para reutilizarlos en cualquier plantilla.") }}</p>
      <div v-else class="max-h-28 space-y-1 overflow-auto">
        <div v-for="snip in elementSnippets" :key="snip.id" class="flex items-center gap-1 rounded-lg border border-line bg-surface px-1.5 py-1">
          <button type="button" class="min-w-0 flex-1 truncate text-left text-[11px] font-semibold text-primary" :title="$tv('Insertar fragmento')" :data-testid="`print-snippet-insert-${snip.id}`" @click="emit('insert-snippet', snip.id)">{{ snip.name }} · {{ snip.elements.length }}</button>
          <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-danger/10 hover:text-danger" :title="$tv('Eliminar')" :aria-label="$tv('Eliminar')" :data-testid="`print-snippet-delete-${snip.id}`" @click="emit('delete-snippet', snip.id)"><Trash2 class="h-3 w-3" /></button>
        </div>
      </div>
    </div>
    <p v-if="!elementList.length" class="rounded-lg border border-dashed border-line bg-surface-raised px-2.5 py-2 text-[11px] leading-relaxed text-muted">
      {{ $tv("Sin elementos libres. El diseño actual usa solo los bloques de arriba.") }}
    </p>
    <div v-else class="space-y-1">
      <div
        v-for="row in orderedElementRows"
        :key="row.el.id"
        class="flex items-center gap-1 rounded-lg border px-1.5 py-1 transition-colors"
        :class="[selectedElementIds.includes(row.el.id) ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised', row.isChild ? 'ml-3' : '']"
        :data-testid="`print-element-item-${row.el.id}`"
      >
        <input
          type="checkbox"
          class="h-4 w-4 shrink-0 accent-accent"
          :checked="row.el.enabled !== false"
          :aria-label="$tv('Visible')"
          @change="emit('update-element', row.el.id, 'enabled', $event.target.checked)"
        />
        <button
          type="button"
          class="min-w-0 flex-1 truncate text-left text-[11px] font-semibold"
          :class="row.el.enabled === false ? 'text-muted line-through' : 'text-primary'"
          :title="elementLabel(row.el)"
          :data-testid="`print-element-select-${row.el.id}`"
          @click="emit('select-element', row.el.id, $event)"
        >{{ elementLabel(row.el) }}</button>
        <button v-if="!row.isChild" type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded" :class="row.el.locked ? 'text-warning' : 'text-muted hover:bg-surface hover:text-primary'" :title="row.el.locked ? $tv('Desbloquear') : $tv('Bloquear')" :aria-label="row.el.locked ? $tv('Desbloquear') : $tv('Bloquear')" :aria-pressed="Boolean(row.el.locked)" :data-testid="`print-element-lock-${row.el.id}`" @click="emit('toggle-element-lock', row.el.id)"><LockOpen v-if="row.el.locked" class="h-3 w-3" /><Lock v-else class="h-3 w-3" /></button>
        <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-surface hover:text-primary" :title="$tv('Subir')" :aria-label="$tv('Subir')" @click="emit('move-element', row.el.id, -1)"><ArrowUp class="h-3 w-3" /></button>
        <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-surface hover:text-primary" :title="$tv('Bajar')" :aria-label="$tv('Bajar')" @click="emit('move-element', row.el.id, 1)"><ArrowDown class="h-3 w-3" /></button>
        <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-surface hover:text-primary" :title="$tv('Duplicar')" :aria-label="$tv('Duplicar')" :data-testid="`print-element-duplicate-${row.el.id}`" @click="emit('duplicate-element', row.el.id)"><Copy class="h-3 w-3" /></button>
        <button type="button" class="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted hover:bg-danger/10 hover:text-danger disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:bg-transparent disabled:hover:text-muted" :disabled="isElementLocked(row.el)" :title="$tv('Eliminar')" :aria-label="$tv('Eliminar')" :data-testid="`print-element-delete-${row.el.id}`" @click="emit('remove-element', row.el.id)"><Trash2 class="h-3 w-3" /></button>
      </div>
    </div>
  </div>
</template>
