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
});

const svgContainer = ref(null);

function render() {
  if (!svgContainer.value) return;
  svgContainer.value.innerHTML = "";
  if (!isValidEan13(props.value)) return;

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svgContainer.value.appendChild(svg);
  try {
    JsBarcode(svg, props.value, {
      format: "EAN13",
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
  () => [props.value, props.height, props.width],
  () => nextTick(render),
);
onMounted(() => nextTick(render));
</script>
