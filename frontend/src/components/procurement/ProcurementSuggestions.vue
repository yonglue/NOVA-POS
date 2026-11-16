<template>
<!-- ================= 模块二：智能补货 ================= -->
    <div
      
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col"
    >
      <div
        class="p-6 border-b border-line flex flex-wrap items-center justify-between gap-4 bg-surface/50 shrink-0"
      >
        <div class="flex items-center gap-4 flex-wrap">
          

          <transition name="fade">
            <div
              v-if="selectedSuggestionIds.length > 0"
              class="flex items-center gap-3"
            >
              <span
                class="text-xs font-bold text-amber-600   bg-amber-500/10  px-2 py-1 rounded-md border"
                >{{ tExt.selected }} {{ selectedSuggestionIds.length }}</span
              >
              <button
                @click="$emit('generate-po')"
                class="text-xs bg-amber-500 hover:bg-amber-600 text-white px-3.5 py-2 rounded-xl font-bold transition-colors cursor-pointer shadow-sm"
              >
                {{ tExt.addToPo }}
              </button>
              <button
                @click="$emit('update:selectedSuggestionIds', [])"
                class="text-xs text-muted hover:text-secondary underline cursor-pointer transition-colors"
              >
                {{ tExt.deselect }}
              </button>
            </div>
          </transition>
        </div>


      </div>

      <div class="overflow-x-auto flex-1">
        <table class="w-full text-left border-collapse">
        <thead>
          <tr class="bg-surface-raised border-b border-line text-xs text-muted uppercase tracking-wider">
            <th class="py-3 px-3 w-12 text-center border-r border-line/50">
              <input
                type="checkbox"
                :checked="isAllSuggestionsSelected"
                @change="$emit('toggle-select-all', $event)"
                class="rounded border-line-strong text-amber-500 focus:ring-0 w-4 h-4 cursor-pointer"
              />
            </th>
            <th class="py-3 px-4 border-r border-line/50">Producto (OEM & Nombre)</th>
            <th class="py-3 px-4 w-32 text-center border-r border-line/50">Stock Actual</th>
            <th class="py-3 px-4 w-32 text-center border-r border-line/50 text-accent">Cant. Sugerida</th>
            <th class="py-3 px-4 w-32 text-right border-r border-line/50">Último Costo</th>
            <th class="py-3 px-4 w-32 text-right">Costo Estimado</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line/50 text-sm">
          <tr v-if="paginatedSuggestions.length === 0">
            <td colspan="6" class="py-16 text-center text-muted text-xs italic">
              {{ tExt.emptySuggestion }}
            </td>
          </tr>

          <tr
            v-for="item in paginatedSuggestions"
            :key="item.oem"
            @click="$emit('open-drawer', item)"
            :class="[
              'cursor-pointer transition-colors h-12',
              selectedSuggestionIds.includes(item.oem)
                ? 'bg-amber-500/5'
                : 'hover:bg-surface-raised/50'
            ]"
          >
            <td class="py-1 px-3 text-center border-r border-line/50" @click.stop>
              <input
                type="checkbox"
                :checked="selectedSuggestionIds.includes(item.oem)"
                @change="$emit('toggle-select', item.oem)"
                class="rounded border-line-strong text-amber-500 focus:ring-0 w-4 h-4 cursor-pointer"
              />
            </td>
            <td class="py-1 px-4 border-r border-line/50">
              <div class="font-bold text-primary truncate">{{ item.name }}</div>
              <div class="text-[11px] text-accent font-mono truncate">{{ item.oem }}</div>
            </td>
            <td class="py-1 px-4 text-center border-r border-line/50 font-mono font-bold text-rose-500">
              {{ item.current_stock }}
            </td>
            <td class="py-1 px-4 text-center border-r border-line/50 font-mono font-bold text-emerald-600">
              + {{ item.suggested_qty }}
            </td>
            <td class="py-1 px-4 text-right border-r border-line/50 font-mono text-muted">
              $ {{ Number(item.unit_price).toFixed(2) }}
            </td>
            <td class="py-1 px-4 text-right font-mono font-bold text-primary">
              $ {{ Number(item.estimated_cost).toFixed(2) }}
            </td>
          </tr>
        </tbody>
      </table>
      </div>

      <!-- 分页 -->
      <div
        v-if="suggestionsTotalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs shrink-0"
      >
        <span class="text-muted font-medium">
          {{ tExt.showing }}
          <strong class="text-primary">{{
            (suggestionsCurrentPage - 1) * suggestionsPageSize + 1
          }}</strong>
          {{ tExt.to }}
          <strong class="text-primary">{{
            Math.min(
              suggestionsCurrentPage * suggestionsPageSize,
              filteredSuggestions.length,
            )
          }}</strong>
          {{ tExt.of }}
          <strong class="text-primary">{{ filteredSuggestions.length }}</strong>
          {{ tExt.suggestions }}.
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ tExt.jumpTo }}</span>
            <input
              type="number"
              min="1"
              :max="suggestionsTotalPages"
              :value="jumpSuggestionsPageInput" @input="$emit('update:jumpSuggestionsPageInput', Number($event.target.value))"
              @keyup.enter="handleJumpSuggestionsPage"
              class="w-12 text-center font-mono font-bold text-amber-600   bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-amber-500 text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ suggestionsTotalPages }} {{ tExt.page }}</span
            >
            <button
              @click="handleJumpSuggestionsPage"
              class="bg-amber-500/10  hover:bg-amber-100 text-amber-600   px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ tExt.jumpBtn }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="suggestionsCurrentPage--"
              :disabled="suggestionsCurrentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
            >
              {{ $tv('Anterior') }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary"
              >{{ suggestionsCurrentPage }} / {{ suggestionsTotalPages }}</span
            >
            <button
              @click="suggestionsCurrentPage++"
              :disabled="suggestionsCurrentPage === suggestionsTotalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
            >
              {{ $tv('Siguiente') }}
            </button>
          </div>
        </div>
      </div>
    </div>
</template>

<script setup>
const props = defineProps({
  tExt: { type: Object, required: true },
  t: { type: Object, required: true },
  isAllSuggestionsSelected: { type: Boolean, required: true },
  paginatedSuggestions: { type: Array, required: true },
  suggestionsTotalPages: { type: Number, required: true },
  filteredSuggestions: { type: Array, required: true },
  selectedSuggestionIds: { type: Array, default: () => [] },
  suggestionsCurrentPage: { type: Number, default: 1 },
  jumpSuggestionsPageInput: { type: Number, default: 1 },
  suggestionsPageSize: { type: Number, default: 10 },
});

const emit = defineEmits([
  'update:selectedSuggestionIds',
  'update:suggestionsCurrentPage',
  'update:jumpSuggestionsPageInput',
  'generate-po',
  'fetch-suggestions',
  'toggle-select-all',
  'toggle-select',
  'open-drawer',
]);

const handleJumpSuggestionsPage = () => {
  let target = parseInt(props.jumpSuggestionsPageInput);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > props.suggestionsTotalPages) target = props.suggestionsTotalPages;
  emit('update:suggestionsCurrentPage', target);
};
</script>
