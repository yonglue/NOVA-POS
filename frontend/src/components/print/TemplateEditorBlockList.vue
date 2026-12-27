<template>
  <!-- 区块 -->
  <div class="space-y-1.5">
    <div class="flex items-center justify-between gap-2">
      <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Bloques del documento") }}</p>
      <button
        type="button"
        class="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary"
        :title="$tv(anyBlockOpen ? 'Contraer todo' : 'Expandir todo')"
        :aria-label="$tv(anyBlockOpen ? 'Contraer todo' : 'Expandir todo')"
        :aria-expanded="anyBlockOpen"
        data-testid="print-blocks-toggle-all"
        @click="blockApi.toggleAllBlocks()"
      ><component :is="anyBlockOpen ? ChevronsDownUp : ChevronsUpDown" class="h-4 w-4" /></button>
    </div>
    <div
      v-for="(block, index) in draft.blocks"
      :key="block.type"
      class="relative rounded-lg border bg-surface-raised transition-colors"
      :class="dragOverIndex === index || flashBlock === block.type ? 'border-accent ring-1 ring-accent/50' : 'border-line'"
      :data-testid="`print-block-${block.type}`"
      @dragover.prevent="blockApi.onDragOver(index, $event)"
      @drop.prevent="blockApi.onDrop(index)"
    >
      <div class="flex items-center gap-1.5 px-2 py-1.5">
        <span
          class="inline-flex h-7 w-6 shrink-0 cursor-grab select-none items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary active:cursor-grabbing"
          draggable="true"
          :title="$tv('Arrastrar para ordenar')"
          :aria-label="$tv('Arrastrar para ordenar')"
          :data-testid="`print-block-drag-${block.type}`"
          @dragstart="blockApi.onDragStart(index, $event)"
          @dragend="blockApi.resetDrag"
        ><GripVertical class="h-4 w-4" /></span>
        <input
          :id="`print-block-on-${block.type}`"
          v-model="block.enabled"
          type="checkbox"
          class="h-[18px] w-[18px] shrink-0 accent-accent"
          :aria-label="$tv(blockApi.blockLabel(block.type))"
        />
        <button
          type="button"
          class="min-w-0 flex-1 py-0.5 text-left text-xs font-semibold leading-snug"
          :class="[block.enabled ? 'text-primary' : 'text-muted line-through', block.enabled && blockApi.blockOptions(block.type).length ? 'cursor-pointer hover:text-accent' : 'cursor-default']"
          :disabled="!block.enabled || !blockApi.blockOptions(block.type).length"
          :aria-expanded="blockApi.blockOptions(block.type).length ? openBlocks[block.type] === true : undefined"
          :data-testid="`print-block-label-${block.type}`"
          @click="toggleBlockAndClearMenu(block.type)"
        >
          <span class="break-words">{{ $tv(blockApi.blockLabel(block.type)) }}</span>
          <ChevronRight
            v-if="block.enabled && blockApi.blockOptions(block.type).length"
            class="ml-1 inline-block h-3.5 w-3.5 align-[-2px] text-muted transition-transform"
            :class="openBlocks[block.type] === true ? 'rotate-90' : ''"
            aria-hidden="true"
          />
        </button>
        <button
          type="button"
          class="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted hover:bg-surface hover:text-primary"
          :title="$tv('Acciones')"
          :aria-label="$tv('Acciones')"
          :aria-expanded="blockMenuType === block.type"
          :data-testid="`print-block-menu-${block.type}`"
          @click.stop="setBlockMenu(blockMenuType === block.type ? '' : block.type)"
        ><MoreHorizontal class="h-4 w-4" /></button>
        <div v-if="blockMenuType === block.type" class="fixed inset-0 z-20" @click="setBlockMenu('')"></div>
        <div
          v-if="blockMenuType === block.type"
          class="absolute right-1 z-30 w-48 rounded-lg border border-line bg-surface p-1 shadow-xl"
          :class="index >= draft.blocks.length - 2 ? 'bottom-9' : 'top-9'"
        >
          <button
            v-if="block.enabled && blockApi.blockOptions(block.type).length"
            type="button"
            class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised"
            :data-testid="`print-block-toggle-${block.type}`"
            @click="toggleBlockAndClearMenu(block.type)"
          ><component :is="openBlocks[block.type] === true ? ChevronDown : ChevronRight" class="h-3.5 w-3.5 text-muted" /> {{ $tv(openBlocks[block.type] === true ? 'Contraer' : 'Expandir') }}</button>
          <button
            v-if="blockApi.blockOptions(block.type).length"
            type="button"
            class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised"
            :data-testid="`print-block-reset-${block.type}`"
            @click="resetBlockAndClearMenu(block)"
          ><RotateCcw class="h-3.5 w-3.5 text-muted" /> {{ $tv("Restablecer opciones del bloque") }}</button>
          <button
            type="button"
            class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35"
            :disabled="index === 0"
            @click="moveBlockAndClearMenu(index, -1)"
          ><ArrowUp class="h-3.5 w-3.5 text-muted" /> {{ $tv("Subir") }}</button>
          <button
            type="button"
            class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[11px] font-semibold text-primary hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-35"
            :disabled="index === draft.blocks.length - 1"
            @click="moveBlockAndClearMenu(index, 1)"
          ><ArrowDown class="h-3.5 w-3.5 text-muted" /> {{ $tv("Bajar") }}</button>
        </div>
      </div>
      <div
        v-if="block.enabled && blockApi.blockOptions(block.type).length && openBlocks[block.type] === true"
        class="space-y-1.5 border-t border-line px-2 py-2"
      >
        <div
          v-for="opt in blockApi.genericBlockOptions(block.type)"
          :key="opt.key"
          :class="opt.type === 'bool' ? 'flex items-start justify-between gap-2' : 'flex flex-wrap items-center justify-between gap-2'"
        >
          <label
            :for="`opt-${block.type}-${opt.key}`"
            class="text-xs text-muted"
            :class="opt.type === 'bool' ? 'min-w-0 flex-1 leading-snug' : ''"
          >{{ $tv(opt.label) }}</label>
          <input
            v-if="opt.type === 'bool'"
            :id="`opt-${block.type}-${opt.key}`"
            v-model="block.options[opt.key]"
            type="checkbox"
            class="mt-0.5 h-4 w-4 shrink-0 accent-accent"
          />
          <input
            v-else-if="opt.type === 'int' || opt.type === 'float'"
            :id="`opt-${block.type}-${opt.key}`"
            v-model.number="block.options[opt.key]"
            type="number"
            :step="opt.step || (opt.type === 'float' ? 0.5 : 1)"
            :min="opt.min"
            :max="opt.max"
            class="w-20 rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
          />
          <select
            v-else-if="opt.type === 'enum'"
            :id="`opt-${block.type}-${opt.key}`"
            v-model="block.options[opt.key]"
            class="max-w-[130px] rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
          >
            <option v-for="choice in opt.choices" :key="choice" :value="choice">{{ $tv(blockApi.layoutChoiceName(choice)) }}</option>
          </select>
          <span v-else-if="opt.type === 'color'" class="flex items-center gap-2">
            <input
              :id="`opt-${block.type}-${opt.key}`"
              type="color"
              :value="block.options[opt.key] || '#000000'"
              class="h-8 w-10 cursor-pointer rounded border border-line bg-surface"
              @input="block.options[opt.key] = $event.target.value"
            />
            <button
              type="button"
              class="text-[11px] text-muted underline hover:text-primary"
              @click="block.options[opt.key] = ''"
            >{{ $tv("Quitar color") }}</button>
          </span>
          <input
            v-else
            :id="`opt-${block.type}-${opt.key}`"
            v-model="block.options[opt.key]"
            type="text"
            :maxlength="opt.max_len || 200"
            class="min-w-0 flex-1 rounded-lg border border-line bg-surface px-1.5 py-1 text-xs text-primary outline-none focus:border-accent"
          />
        </div>
        <div
          v-if="block.type === 'items' && tableColumnDefs.length"
          class="mt-2 space-y-1.5 rounded-lg border border-line bg-surface p-2"
          data-testid="print-items-columns"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="text-[11px] font-bold text-primary">{{ $tv("Columnas de la tabla") }}</span>
            <span class="text-[10px] text-muted">{{ $tv("Arrastrar para ordenar") }}</span>
          </div>
          <div
            v-for="col in blockApi.blockColumnEntries(block)"
            :key="col.key"
            class="rounded-md border bg-surface-raised p-1.5 transition-colors"
            :class="columnDragKey && columnDropKey === col.key && columnDragKey !== col.key ? 'border-accent ring-1 ring-accent/40' : 'border-line'"
            :data-testid="`print-column-${col.key}`"
            @dragover.prevent="blockApi.onColumnDragOver(col.key, $event)"
            @drop.prevent="blockApi.onColumnDrop(block, col.key)"
          >
            <div class="flex items-center gap-1.5">
              <span
                class="inline-flex h-6 w-5 shrink-0 cursor-grab select-none items-center justify-center rounded text-muted hover:bg-surface hover:text-primary active:cursor-grabbing"
                draggable="true"
                :title="$tv('Arrastrar para ordenar')"
                :aria-label="$tv('Arrastrar para ordenar')"
                :data-testid="`print-column-drag-${col.key}`"
                @dragstart="blockApi.onColumnDragStart(col.key, $event)"
                @dragend="blockApi.resetColumnDrag"
              ><GripVertical class="h-3.5 w-3.5" /></span>
              <input
                :id="`col-on-${block.type}-${col.key}`"
                type="checkbox"
                class="h-4 w-4 shrink-0 accent-accent"
                :checked="blockApi.columnVisible(block, col)"
                :data-testid="`print-column-visible-${col.key}`"
                @change="blockApi.setColumnVisible(block, col, $event.target.checked)"
              />
              <label
                :for="`col-on-${block.type}-${col.key}`"
                class="min-w-0 flex-1 cursor-pointer select-none truncate text-[11px] font-semibold text-primary"
              >{{ $tv(blockApi.columnDefFor(col.key).label) }}</label>
              <input
                type="number"
                min="0"
                max="60"
                step="1"
                :value="col.width || 0"
                :title="$tv('Ancho relativo (0 = automático)')"
                :aria-label="$tv('Ancho relativo (0 = automático)')"
                class="w-11 rounded border border-line bg-surface px-1 py-0.5 text-[11px] text-primary outline-none focus:border-accent"
                :data-testid="`print-column-width-${col.key}`"
                @input="col.width = Math.max(0, Math.min(60, Number($event.target.value) || 0))"
              />
            </div>
            <div class="mt-1 grid grid-cols-[minmax(0,1fr)_82px] gap-1">
              <input
                type="text"
                maxlength="30"
                :value="col.label || ''"
                :placeholder="$tv(blockApi.columnDefFor(col.key).label)"
                class="min-w-0 rounded border border-line bg-surface px-1.5 py-0.5 text-[11px] text-primary outline-none focus:border-accent"
                :data-testid="`print-column-label-${col.key}`"
                @input="blockApi.setColumnLabel(block, col, $event.target.value)"
              />
              <select
                :value="col.align || 'auto'"
                class="min-w-0 rounded border border-line bg-surface px-1 py-0.5 text-[11px] text-primary outline-none focus:border-accent"
                :data-testid="`print-column-align-${col.key}`"
                @change="col.align = $event.target.value"
              >
                <option value="auto">{{ $tv("Automático") }}</option>
                <option value="left">{{ $tv("Izquierda") }}</option>
                <option value="center">{{ $tv("Centro") }}</option>
                <option value="right">{{ $tv("Derecha") }}</option>
              </select>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown, GripVertical, MoreHorizontal, RotateCcw } from "lucide-vue-next";

const props = defineProps({
  draft: { type: Object, required: true },
  anyBlockOpen: { type: Boolean, default: false },
  openBlocks: { type: Object, default: () => ({}) },
  blockMenuType: { type: String, default: "" },
  dragOverIndex: { type: Number, default: -1 },
  flashBlock: { type: String, default: "" },
  columnDragKey: { type: String, default: "" },
  columnDropKey: { type: String, default: "" },
  tableColumnDefs: { type: Array, default: () => [] },
  blockApi: { type: Object, required: true },
});

const emit = defineEmits(["block-menu-change"]);

function setBlockMenu(value) {
  emit("block-menu-change", value);
}

function toggleBlockAndClearMenu(type) {
  emit("block-menu-change", "");
  props.blockApi.toggleBlock(type);
}

function resetBlockAndClearMenu(block) {
  emit("block-menu-change", "");
  props.blockApi.resetBlock(block);
}

function moveBlockAndClearMenu(index, delta) {
  emit("block-menu-change", "");
  props.blockApi.moveBlock(index, delta);
}
</script>