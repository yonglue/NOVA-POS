<template>
  <section class="rounded-2xl border border-line bg-surface-raised p-3">
    <template v-if="mode === 'thermal'">
      <div class="flex flex-col items-center gap-2 py-1">
        <div
          class="flex flex-col justify-between overflow-hidden rounded-md bg-white/95 shadow-md"
          data-testid="mobile-label-preview"
          :style="{
            width: `${preset.w}mm`,
            height: `${preset.h}mm`,
            padding: `${preset.padding}mm`,
            color: '#111',
          }"
        >
          <div
            v-if="showName"
            class="overflow-hidden text-center font-extrabold leading-tight"
            :style="thermalNameStyle"
          >{{ firstPart?.name || "—" }}</div>
          <div v-if="showBarcode && firstPart?.code" class="flex min-h-0 flex-1 items-center justify-center overflow-hidden">
            <BarcodeSvg
              :value="firstPart.code"
              :height="preset.previewBarcodeH"
              :width="preset.previewBarcodeW"
              :font-size="7"
              fallback-format="CODE128"
            />
          </div>
          <div class="flex flex-col gap-0.5 leading-none">
            <span
              v-if="showProductCode"
              class="truncate font-mono"
              :style="{ fontSize: `${preset.codeSize}pt`, color: '#333' }"
            >{{ firstPart?.code || "" }}</span>
            <div class="text-right">
              <span
                v-if="showPriceType"
                class="block font-black tracking-wide"
                :style="{ fontSize: `${preset.typeSize}pt`, color: '#444' }"
              >{{ typeLabel }}</span>
              <span class="block font-black" :style="{ fontSize: `${preset.priceSize}pt` }">{{ firstPrice.primary }}</span>
              <span
                v-if="firstPrice.secondary"
                class="mt-0.5 block font-bold"
                :style="{ fontSize: `${Math.max(6, preset.codeSize)}pt` }"
              >{{ firstPrice.secondary }}</span>
            </div>
          </div>
        </div>
        <p class="text-[10px] font-medium text-muted">
          {{ labels.previewFirstLabel }} · {{ preset.w }} × {{ preset.h }} mm
        </p>
      </div>
    </template>

    <template v-else>
      <div class="mx-auto w-full max-w-[340px]">
        <div
          class="rounded-lg bg-white/95 p-[3.8%] shadow-lg"
          style="aspect-ratio: 210 / 297"
          data-testid="mobile-label-a4-preview"
        >
          <div
            class="grid h-full w-full"
            :style="{
              gridTemplateColumns: `repeat(${preset.a4Cols}, minmax(0, 1fr))`,
              gridTemplateRows: `repeat(${preset.a4Rows}, minmax(0, 1fr))`,
              columnGap: `${preset.gapX}mm`,
              rowGap: `${preset.gapY}mm`,
            }"
          >
            <div
              v-for="(part, index) in a4Slots.slots"
              :key="index"
              class="flex min-h-0 flex-col justify-between overflow-hidden border border-dashed border-line/80 p-0.5"
              style="color: #111"
              :data-testid="`mobile-label-a4-slot-${index}`"
            >
              <template v-if="part">
                <span
                  v-if="showName"
                  class="line-clamp-2 text-center text-[5px] font-extrabold leading-[1.05]"
                >{{ part.name }}</span>
                <div
                  v-if="showBarcode && part.code"
                  class="flex min-h-0 flex-1 items-center justify-center overflow-hidden"
                >
                  <BarcodeSvg
                    :value="part.code"
                    :height="Math.round(preset.previewBarcodeH * 0.55)"
                    :width="preset.previewBarcodeW * 0.8"
                    :font-size="4"
                    fallback-format="CODE128"
                  />
                </div>
                <div class="flex flex-col leading-none">
                  <span v-if="showProductCode" class="truncate font-mono text-[5px]">{{ part.code }}</span>
                  <div class="text-right">
                    <span v-if="showPriceType" class="block text-[5px] font-black">{{ typeLabel }}</span>
                    <span class="block font-black" :style="{ fontSize: `${Math.max(7, preset.priceSize - 3.2)}pt` }">{{ a4Price(part).primary }}</span>
                    <span
                      v-if="a4Price(part).secondary"
                      class="block text-[5px] font-bold"
                    >{{ a4Price(part).secondary }}</span>
                  </div>
                </div>
              </template>
              <span v-else class="m-auto text-[8px] font-bold" style="color: #999">{{ index + 1 }}</span>
            </div>
          </div>
        </div>
        <p class="mt-2 text-center text-[10px] font-medium text-muted">
          {{ labels.previewFirstSheet }} · A4 {{ preset.a4Cols }} × {{ preset.a4Rows }} · {{ preset.w }} × {{ preset.h }} mm
        </p>
      </div>
    </template>
  </section>
</template>

<script setup>
import BarcodeSvg from "../components/ui/BarcodeSvg.vue";

defineProps({
  mode: { type: String, required: true },
  preset: { type: Object, required: true },
  firstPart: { type: Object, default: null },
  firstPrice: { type: Object, required: true },
  a4Slots: { type: Object, required: true },
  a4Price: { type: Function, required: true },
  typeLabel: { type: String, required: true },
  thermalNameStyle: { type: Object, required: true },
  showName: { type: Boolean, default: true },
  showBarcode: { type: Boolean, default: true },
  showProductCode: { type: Boolean, default: true },
  showPriceType: { type: Boolean, default: true },
  labels: { type: Object, required: true },
});
</script>
