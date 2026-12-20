<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="!p-0"
    @close="close"
  >
    <div class="relative flex h-[50dvh] max-h-[440px] min-h-[240px] w-full shrink-0 items-center justify-center overflow-hidden bg-surface-sunken">
      <video
        v-show="isCameraReady && !hasCameraError"
        ref="videoRef"
        autoplay
        playsinline
        muted
        class="absolute inset-0 h-full w-full object-cover"
      ></video>

      <div
        v-if="!isCameraReady && !hasCameraError"
        class="relative z-10 flex flex-col items-center gap-2 text-secondary"
        data-testid="barcode-camera-loading"
      >
        <Loader2 :size="26" class="animate-spin text-accent" />
        <p class="text-xs font-semibold">{{ labels.startingCamera }}</p>
      </div>

      <div
        v-if="hasCameraError"
        class="relative z-10 flex w-full max-w-sm flex-col items-center gap-2 px-6 text-center"
        data-testid="barcode-camera-error"
      >
        <div class="flex h-14 w-14 items-center justify-center rounded-full bg-warning/15 text-warning">
          <AlertTriangle :size="26" />
        </div>
        <h3 class="mt-1 text-sm font-black text-primary">{{ labels.cameraErrorTitle }}</h3>
        <p class="text-[11px] leading-relaxed text-muted">{{ labels.cameraErrorDesc }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" @click="triggerImagePicker">
          <ImageIcon :size="15" />
          {{ labels.pickImage }}
        </MobileButton>
      </div>

      <div
        v-if="isCameraReady && !hasCameraError"
        class="pointer-events-none absolute inset-0 z-10 flex flex-col items-center justify-center"
      >
        <div class="relative h-40 w-64 max-w-[78vw] overflow-hidden rounded-2xl border border-white/30 shadow-[0_0_0_9999px_rgba(0,0,0,0.55)]">
          <span class="absolute left-0 top-0 h-7 w-7 rounded-tl-2xl border-l-4 border-t-4 border-accent"></span>
          <span class="absolute right-0 top-0 h-7 w-7 rounded-tr-2xl border-r-4 border-t-4 border-accent"></span>
          <span class="absolute bottom-0 left-0 h-7 w-7 rounded-bl-2xl border-b-4 border-l-4 border-accent"></span>
          <span class="absolute bottom-0 right-0 h-7 w-7 rounded-br-2xl border-b-4 border-r-4 border-accent"></span>
          <span class="scanner-line absolute left-2 right-2 h-0.5 rounded-full bg-accent"></span>
        </div>
        <p class="mt-5 px-6 text-center text-xs font-semibold tracking-wide text-white/90">
          {{ labels.placeBarcode }}
        </p>
      </div>
    </div>

    <div class="flex-1 space-y-3 p-4">
      <div>
        <label for="mobile-barcode-manual" class="text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ labels.manualLabel }}
        </label>
        <div class="mt-1.5 flex items-center gap-2">
          <div class="min-w-0 flex-1">
            <MobileSearchInput
              v-model="manualCode"
              :placeholder="labels.manualPlaceholder"
              :clear-label="$tv('Limpiar')"
              data-testid="barcode-manual-input"
              @input="manualError = ''"
            />
          </div>
          <MobileButton :disabled="!manualCode.trim()" @click="submitManual">
            {{ labels.search }}
          </MobileButton>
        </div>
        <p v-if="manualError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ manualError }}</p>
        <p v-else class="mt-1.5 text-[10px] leading-relaxed text-muted">{{ labels.manualHint }}</p>
      </div>

      <p v-if="imageError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-[11px] font-semibold text-danger">
        {{ imageError }}
      </p>
    </div>

    <input
      ref="fileInput"
      type="file"
      accept="image/*"
      class="hidden"
      data-testid="barcode-image-input"
      @change="handleImageSelected"
    />

    <template v-if="!hasCameraError || hasTorch" #footer>
      <div :class="hasTorch ? 'grid grid-cols-2 gap-2' : ''">
        <MobileButton variant="secondary" block @click="triggerImagePicker">
          <ImageIcon :size="16" />
          {{ labels.pickImage }}
        </MobileButton>
        <MobileButton v-if="hasTorch" variant="secondary" block @click="toggleTorch">
          <Zap :size="16" :class="torchOn ? 'fill-current text-warning' : ''" />
          {{ labels.torch }}
        </MobileButton>
      </div>
    </template>
  </MobileDetailSheet>
</template>

<script setup>
import { nextTick, onUnmounted, ref, watch } from "vue";
import { BrowserMultiFormatReader } from "@zxing/browser";
import { BarcodeFormat, DecodeHintType } from "@zxing/library";
import { AlertTriangle, Image as ImageIcon, Loader2, Zap } from "lucide-vue-next";
import { localize, localizeReactive } from "../composables/useI18n";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "detected"]);

const labels = localizeReactive({
  title: "Escanear producto",
  startingCamera: "Iniciando cámara...",
  cameraErrorTitle: "No se pudo abrir la cámara",
  cameraErrorDesc: "Revisa el permiso de cámara o usa el código manual / una foto del código de barras.",
  placeBarcode: "Coloca el código de barras dentro del marco",
  manualLabel: "Código manual",
  manualPlaceholder: "OEM, código o referencia...",
  manualHint: "Si el código no se ve bien, escríbelo o usa una foto.",
  search: "Buscar",
  pickImage: "Elegir imagen",
  torch: "Linterna",
});

const hints = new Map();
hints.set(DecodeHintType.POSSIBLE_FORMATS, [
  BarcodeFormat.QR_CODE,
  BarcodeFormat.EAN_13,
  BarcodeFormat.EAN_8,
  BarcodeFormat.CODE_128,
  BarcodeFormat.CODE_39,
  BarcodeFormat.UPC_A,
  BarcodeFormat.UPC_E,
]);
const reader = new BrowserMultiFormatReader(hints);

const videoRef = ref(null);
const fileInput = ref(null);
const isCameraReady = ref(false);
const hasCameraError = ref(false);
const hasTorch = ref(false);
const torchOn = ref(false);
const manualCode = ref("");
const manualError = ref("");
const imageError = ref("");

let controls = null;
let startToken = 0;
let lastCode = "";
let lastDetectedAt = 0;

function stopCamera() {
  startToken += 1;
  try {
    controls?.stop?.();
  } catch (error) {
    /* ignore */
  }
  controls = null;
  const video = videoRef.value;
  const stream = video?.srcObject;
  try {
    stream?.getTracks?.().forEach((track) => track.stop());
  } catch (error) {
    /* ignore */
  }
  if (video) video.srcObject = null;
  isCameraReady.value = false;
  hasTorch.value = false;
  torchOn.value = false;
}

function handleDetected(rawCode) {
  const code = String(rawCode || "").trim();
  if (!code) return;
  const now = Date.now();
  if (code === lastCode && now - lastDetectedAt < 1500) return;
  lastCode = code;
  lastDetectedAt = now;
  emit("detected", code);
}

async function startCamera() {
  stopCamera();
  hasCameraError.value = false;
  manualError.value = "";
  imageError.value = "";
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    hasCameraError.value = true;
    return;
  }
  const token = startToken;
  await nextTick();
  if (!props.open || token !== startToken) return;
  try {
    const nextControls = await reader.decodeFromConstraints(
      {
        audio: false,
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
      },
      videoRef.value,
      (result) => {
        if (result) handleDetected(result.getText());
      },
    );
    if (!props.open || token !== startToken) {
      nextControls?.stop?.();
      return;
    }
    controls = nextControls;
    isCameraReady.value = true;
    setTimeout(() => {
      if (!props.open || token !== startToken) return;
      try {
        const stream = videoRef.value?.srcObject;
        const track = stream?.getVideoTracks?.()[0];
        const capabilities = track?.getCapabilities?.();
        hasTorch.value = Boolean(capabilities?.torch && nextControls?.switchTorch);
      } catch (error) {
        hasTorch.value = false;
      }
    }, 300);
  } catch (error) {
    if (!props.open || token !== startToken) return;
    console.warn("Camera scanner unavailable", error);
    hasCameraError.value = true;
    isCameraReady.value = false;
  }
}

async function toggleTorch() {
  if (!controls?.switchTorch) return;
  const next = !torchOn.value;
  try {
    await controls.switchTorch(next);
    torchOn.value = next;
  } catch (error) {
    torchOn.value = false;
  }
}

function triggerImagePicker() {
  imageError.value = "";
  fileInput.value?.click();
}

async function decodeImageFile(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = reject;
    });
    const result = await reader.decodeFromImageElement(img);
    const code = result?.getText?.();
    if (!code) throw new Error("empty_barcode");
    handleDetected(code);
  } catch (error) {
    imageError.value = localize("No se pudo reconocer el código en la imagen. Intenta con una foto más clara.");
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function handleImageSelected(event) {
  const file = event.target?.files?.[0];
  if (event.target) event.target.value = "";
  if (!file) return;
  imageError.value = "";
  await decodeImageFile(file);
}

function submitManual() {
  const code = manualCode.value.trim();
  if (!code) {
    manualError.value = localize("Ingresa un código para buscar.");
    return;
  }
  manualError.value = "";
  handleDetected(code);
}

function close() {
  emit("close");
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      manualCode.value = "";
      manualError.value = "";
      imageError.value = "";
      lastCode = "";
      lastDetectedAt = 0;
      startCamera();
      return;
    }
    stopCamera();
  },
  { immediate: true },
);

onUnmounted(stopCamera);
</script>

<style scoped>
.scanner-line {
  top: 12%;
  animation: mobile-scanner-sweep 2.2s ease-in-out infinite;
}
@keyframes mobile-scanner-sweep {
  0%,
  100% {
    top: 12%;
    opacity: 0.55;
  }
  50% {
    top: 86%;
    opacity: 1;
  }
}
@media (prefers-reduced-motion: reduce) {
  .scanner-line {
    animation: none;
    top: 50%;
  }
}
</style>