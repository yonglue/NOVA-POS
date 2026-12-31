<template>
  <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
    <div class="flex items-center justify-between gap-2">
      <MobileSectionTitle :title="labels.images" />
      <span class="text-[10px] font-semibold text-muted">{{ displayImages.length }}/{{ maxImages }}</span>
    </div>
    <div class="grid grid-cols-3 gap-2">
      <div
        v-for="image in displayImages"
        :key="image.key"
        class="group relative aspect-square overflow-hidden rounded-xl border border-line bg-surface-muted"
      >
        <img :src="image.src" alt="" decoding="async" loading="lazy" class="h-full w-full object-cover" />
        <span
          v-if="image.kind === 'new'"
          class="absolute left-1 top-1 rounded-md bg-accent px-1.5 py-0.5 text-[10px] font-black uppercase text-white"
        >{{ labels.newImage }}</span>
        <button
          type="button"
          :aria-label="image.kind === 'new' ? labels.removeNewImage : labels.removeImage"
          class="absolute right-0.5 top-0.5 flex h-9 w-9 items-center justify-center rounded-full bg-danger text-white shadow-md active:scale-90"
          @click="emit('remove', image)"
        >
          <Trash2 :size="14" />
        </button>
      </div>
      <button
        v-if="displayImages.length < maxImages"
        type="button"
        class="flex aspect-square flex-col items-center justify-center gap-1 rounded-xl border-2 border-dashed border-line bg-surface-raised text-muted transition-colors active:bg-surface-muted"
        data-testid="edit-product-add-image"
        @click="fileInput?.click()"
      >
        <Camera :size="22" />
        <span class="text-[10px] font-bold">{{ labels.addImage }}</span>
      </button>
    </div>
    <p class="text-[10px] text-muted">{{ maxImagesLabel }}</p>
    <input ref="fileInput" type="file" accept="image/*" multiple class="hidden" @change="emit('files-selected', $event)" />
  </section>
</template>

<script setup>
import { ref } from "vue";
import { Camera, Trash2 } from "lucide-vue-next";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";

defineProps({
  displayImages: { type: Array, required: true },
  maxImages: { type: Number, required: true },
  maxImagesLabel: { type: String, required: true },
  labels: { type: Object, required: true },
});

const emit = defineEmits(["remove", "files-selected"]);
const fileInput = ref(null);
</script>
