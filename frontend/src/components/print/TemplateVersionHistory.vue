<template>
  <div class="space-y-2 border-t border-line pt-4">
    <button
      type="button"
      class="flex w-full items-center justify-between gap-2 text-left"
      data-testid="print-versions-toggle"
      :aria-expanded="openVersions"
      @click="$emit('update:openVersions', !openVersions)"
    >
      <span class="text-xs font-bold uppercase tracking-wide text-muted">
        {{ $tv("Historial de versiones") }}
        <template v-if="versions.length">· {{ versions.length }}</template>
      </span>
      <ChevronDown class="h-4 w-4 text-muted transition-transform" :class="openVersions ? '' : '-rotate-90'" />
    </button>
    <p v-if="!versions.length" class="text-xs text-muted">{{ $tv("Sin versiones personalizadas todavía.") }}</p>
    <ul v-else-if="openVersions" class="space-y-1.5">
      <li
        v-for="ver in versions"
        :key="ver.version"
        class="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs"
      >
        <span class="font-bold text-primary">v{{ ver.version }}</span>
        <span class="rounded-full px-2 py-0.5 text-[10px] font-bold" :class="statusClass(ver.status)">{{ statusLabel(ver.status) }}</span>
        <span class="min-w-0 max-w-full flex-1 truncate text-muted">
          {{ ver.name || "—" }}<template v-if="ver.note"> · {{ ver.note }}</template>
        </span>
        <span class="w-full text-[10px] text-muted sm:w-auto">{{ ver.updated_at || ver.created_at }} · {{ ver.updated_by || "—" }}</span>
        <button
          type="button"
          class="rounded px-2 py-1 font-semibold text-accent hover:bg-accent/10"
          @click="$emit('load', ver.version)"
        >{{ $tv("Cargar") }}</button>
        <button
          type="button"
          class="rounded px-2 py-1 font-semibold text-accent hover:bg-accent/10"
          data-testid="print-template-diff-btn"
          @click="$emit('diff', ver.version)"
        >{{ $tv("Comparar") }}</button>
        <button
          v-if="ver.status !== 'active'"
          type="button"
          class="rounded px-2 py-1 font-semibold text-accent hover:bg-accent/10 disabled:opacity-40"
          :disabled="activating === ver.version"
          @click="$emit('activate', ver.version)"
        >{{ $tv("Publicar") }}</button>
        <button
          v-if="ver.status === 'draft'"
          type="button"
          class="rounded px-2 py-1 font-semibold text-danger hover:bg-danger/10 disabled:opacity-40"
          :disabled="deletingDraftVersion === ver.version"
          :data-testid="`print-version-delete-draft-${ver.version}`"
          @click="$emit('delete-draft', ver.version)"
        >{{ $tv("Eliminar") }}</button>
      </li>
    </ul>
    <div
      v-if="diffOpen"
      class="space-y-1.5 rounded-lg border border-line bg-surface px-3 py-2 text-xs"
      data-testid="print-template-diff"
    >
      <div class="flex items-center justify-between gap-2">
        <p class="font-bold text-primary">{{ $tv("Diferencias con la versión") }} v{{ diffVersion }}</p>
        <button type="button" class="text-[11px] text-muted underline" @click="$emit('update:diffOpen', false)">{{ $tv("Cerrar") }}</button>
      </div>
      <p v-if="!diffRows.length" class="text-muted">{{ $tv("Sin diferencias") }}</p>
      <ul v-else class="space-y-1">
        <li v-for="row in diffRows" :key="row.label" class="flex flex-wrap gap-x-2 text-muted">
          <span class="font-mono text-primary">{{ row.label }}</span>
          <span class="line-through">{{ row.from }}</span>
          <span>→</span>
          <span class="font-semibold text-primary">{{ row.to }}</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { ChevronDown } from "lucide-vue-next";

defineProps({
  openVersions: { type: Boolean, default: false },
  versions: { type: Array, default: () => [] },
  activating: { type: [Number, String, null], default: null },
  deletingDraftVersion: { type: [Number, String, null], default: null },
  diffOpen: { type: Boolean, default: false },
  diffVersion: { type: [Number, String], default: 0 },
  diffRows: { type: Array, default: () => [] },
  statusClass: { type: Function, required: true },
  statusLabel: { type: Function, required: true },
});

defineEmits([
  "update:openVersions",
  "update:diffOpen",
  "load",
  "diff",
  "activate",
  "delete-draft",
]);
</script>
