<template>
  <div ref="svgContainer" class="inline-block"></div>
</template>

<script setup>
import { ref, watch, onMounted, nextTick } from "vue";
import JsBarcode from "jsbarcode";
import { isValidEan13 } from "../../utils/barcode";

const props = defineProps({
  value: { type: String, default: "" },
  height: { type: Number, default: 40 },
  width: { type: Number, default: 1.4 },
  fontSize: { type: Number, default: 12 },
  displayValue: { type: Boolean, default: true },
  fallbackFormat: { type: String, default: "" },
});

const svgContainer = ref(null);

function render() {
  if (!svgContainer.value) return;
  svgContainer.value.innerHTML = "";
  if (!isValidEan13(props.value) && !props.fallbackFormat) return;
  const format = isValidEan13(props.value) ? "EAN13" : props.fallbackFormat;

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.style.maxWidth = "100%";
  svg.style.height = "auto";
  svgContainer.value.appendChild(svg);
  try {
    JsBarcode(svg, props.value, {
      format,
      height: props.height,
      width: props.width,
      fontSize: props.fontSize,
      displayValue: props.displayValue,
      margin: 4,
    });
  } catch (e) {
    console.error("Barcode render failed", e);
  }
}

watch(
  () => [props.value, props.height, props.width, props.fallbackFormat],
  () => nextTick(render),
);
onMounted(() => nextTick(render));
</script>
