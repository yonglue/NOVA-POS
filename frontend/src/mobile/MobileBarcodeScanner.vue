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
        <h3 class="mt-1 text-sm font-black text-primary">{{ cameraErrorTitle }}</h3>
        <p class="text-[11px] leading-relaxed text-muted">{{ cameraErrorDesc }}</p>
        <div class="mt-2 flex flex-wrap items-center justify-center gap-2">
          <MobileButton variant="secondary" size="sm" :disabled="decodingImage" data-testid="barcode-error-image" @click="triggerImagePicker">
            <Loader2 v-if="decodingImage" :size="15" class="animate-spin" />
            <ImageIcon v-else :size="15" />
            {{ decodingImage ? labels.readingImage : labels.pickImage }}
          </MobileButton>
          <MobileButton
            v-if="cameraErrorKind !== 'insecure'"
            variant="secondary"
            size="sm"
            data-testid="barcode-camera-retry"
            @click="retryCamera"
          >
            <RotateCcw :size="15" />
            {{ labels.retryCamera }}
          </MobileButton>
        </div>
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
      <div
        v-if="continuous"
        class="flex items-start gap-2 rounded-xl border border-accent/25 bg-accent/10 px-3 py-2 text-[11px] font-semibold leading-relaxed text-accent"
        data-testid="barcode-continuous-status"
        aria-live="polite"
      >
        <ScanBarcode :size="15" class="mt-0.5 shrink-0" />
        <span>{{ feedback || labels.continuousHint }}</span>
      </div>

      <div @keydown.enter.prevent="submitManual">
        <label for="mobile-barcode-manual" class="text-[10px] font-bold uppercase tracking-wider text-muted">
          {{ labels.manualLabel }}
        </label>
        <div class="mt-1.5 flex items-center gap-2">
          <div class="min-w-0 flex-1">
            <MobileSearchInput
              v-model="manualCode"
              input-id="mobile-barcode-manual"
              :placeholder="labels.manualPlaceholder"
              :clear-label="$tv('Limpiar')"
              data-testid="barcode-manual-input"
              @input="manualError = ''"
            />
          </div>
          <MobileButton :disabled="!manualCode.trim()" data-testid="barcode-manual-submit" @click="submitManual">
            {{ labels.search }}
          </MobileButton>
        </div>
        <p v-if="manualError" class="mt-1.5 text-[11px] font-semibold text-danger">{{ manualError }}</p>
        <p v-else class="mt-1.5 text-[10px] leading-relaxed text-muted">{{ labels.manualHint }}</p>
      </div>

      <p v-if="imageError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-[11px] font-semibold text-danger" data-testid="barcode-image-error">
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
        <MobileButton variant="secondary" block :disabled="decodingImage" data-testid="barcode-pick-image" @click="triggerImagePicker">
          <Loader2 v-if="decodingImage" :size="16" class="animate-spin" />
          <ImageIcon v-else :size="16" />
          {{ decodingImage ? labels.readingImage : labels.pickImage }}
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
import { computed, nextTick, onUnmounted, ref, watch } from "vue";
import { BrowserMultiFormatReader } from "@zxing/browser";
import { BarcodeFormat, DecodeHintType } from "@zxing/library";
import { AlertTriangle, Image as ImageIcon, Loader2, RotateCcw, ScanBarcode, Zap } from "lucide-vue-next";
import { localize, localizeReactive } from "../composables/useI18n";
import { cleanScannedCode, normalizeBarcodeValue } from "./inventoryOps";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  /** 连续扫码：库存入库/出库/盘点模式保持相机打开，同一码离开画面后才可再次触发。 */
  continuous: { type: Boolean, default: false },
  /** 连续模式顶部反馈文案（如“已添加：xxx · 2”），为空时显示连续扫描提示。 */
  feedback: { type: String, default: "" },
});
const emit = defineEmits(["close", "detected"]);

const labels = localizeReactive({
  title: "Escanear producto",
  startingCamera: "Iniciando cámara...",
  cameraErrorTitle: "No se pudo abrir la cámara",
  cameraErrorDesc: "Revisa el permiso de cámara o usa el código manual / una foto del código de barras.",
  insecureTitle: "Se necesita HTTPS para usar la cámara",
  insecureDesc: "Abre la aplicación con https:// o localhost. En HTTP de red local puedes escribir el código o elegir una imagen.",
  permissionTitle: "Permiso de cámara denegado",
  permissionDesc: "Permite el acceso a la cámara en el navegador o usa el código manual / una imagen.",
  noCameraTitle: "No se encontró una cámara disponible",
  noCameraDesc: "Conecta o habilita una cámara y vuelve a intentar.",
  busyTitle: "La cámara está ocupada",
  busyDesc: "Otra aplicación puede estar usando la cámara. Ciérrala e inténtalo de nuevo.",
  timeoutTitle: "La cámara tardó demasiado en iniciar",
  timeoutDesc: "Revisa el permiso de cámara e inténtalo de nuevo, o usa el código manual / una imagen.",
  retryCamera: "Reintentar cámara",
  continuousHint: "Escaneo continuo activo. Acerca el siguiente código.",
  readingImage: "Leyendo imagen...",
  placeBarcode: "Coloca el código de barras dentro del marco",
  manualLabel: "Código manual",
  manualPlaceholder: "OEM, código o referencia...",
  manualHint: "Si el código no se ve bien, escríbelo o usa una foto.",
  search: "Buscar",
  pickImage: "Elegir imagen",
  torch: "Linterna",
});

const CAMERA_START_TIMEOUT_MS = 12000;
const CAMERA_ABSENCE_RESET_MS = 500;
const IMAGE_MAX_SIDE = 1600;
const IMAGE_MAX_BYTES = 15 * 1024 * 1024;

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
const cameraErrorKind = ref("");
const hasTorch = ref(false);
const torchOn = ref(false);
const manualCode = ref("");
const manualError = ref("");
const imageError = ref("");
const decodingImage = ref(false);

let controls = null;
let startToken = 0;
let startTimer = null;
let lastCode = "";
let lastDetectedAt = 0;
let activeCode = "";
let absentSince = 0;

const cameraErrorTitle = computed(() => {
  switch (cameraErrorKind.value) {
    case "insecure":
      return labels.insecureTitle;
    case "permission":
      return labels.permissionTitle;
    case "no_camera":
      return labels.noCameraTitle;
    case "busy":
      return labels.busyTitle;
    case "timeout":
      return labels.timeoutTitle;
    default:
      return labels.cameraErrorTitle;
  }
});

const cameraErrorDesc = computed(() => {
  switch (cameraErrorKind.value) {
    case "insecure":
      return labels.insecureDesc;
    case "permission":
      return labels.permissionDesc;
    case "no_camera":
      return labels.noCameraDesc;
    case "busy":
      return labels.busyDesc;
    case "timeout":
      return labels.timeoutDesc;
    default:
      return labels.cameraErrorDesc;
  }
});

function clearStartTimer() {
  if (startTimer) {
    clearTimeout(startTimer);
    startTimer = null;
  }
}

function classifyCameraError(error) {
  if (typeof window !== "undefined" && window.isSecureContext === false) return "insecure";
  const name = String(error?.name || "");
  if (name === "NotAllowedError" || name === "SecurityError" || name === "PermissionDeniedError") return "permission";
  if (name === "NotFoundError" || name === "DevicesNotFoundError" || name === "OverconstrainedError") return "no_camera";
  if (name === "NotReadableError" || name === "TrackStartError" || name === "AbortError") return "busy";
  return "unknown";
}

function stopCamera() {
  startToken += 1;
  clearStartTimer();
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
  activeCode = "";
  absentSince = 0;
  decodingImage.value = false;
}

function handleDetected(rawCode) {
  const code = cleanScannedCode(rawCode);
  if (!code || !props.open) return "";
  emit("detected", code);
  return code;
}

async function startCamera() {
  stopCamera();
  hasCameraError.value = false;
  cameraErrorKind.value = "";
  manualError.value = "";
  imageError.value = "";
  lastCode = "";
  lastDetectedAt = 0;
  if (typeof window !== "undefined" && window.isSecureContext === false) {
    cameraErrorKind.value = "insecure";
    hasCameraError.value = true;
    return;
  }
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    cameraErrorKind.value = "unsupported";
    hasCameraError.value = true;
    return;
  }
  const token = startToken;
  await nextTick();
  if (!props.open || token !== startToken) return;

  let pendingControls = null;
  startTimer = setTimeout(() => {
    if (!props.open || token !== startToken || isCameraReady.value) return;
    startTimer = null;
    try {
      pendingControls?.stop?.();
    } catch (error) {
      /* ignore */
    }
    stopCamera();
    if (!props.open) return;
    cameraErrorKind.value = "timeout";
    hasCameraError.value = true;
  }, CAMERA_START_TIMEOUT_MS);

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
      (result, error) => {
        if (!props.open || token !== startToken) return;
        const now = Date.now();
        if (!result) {
          // 连续模式：同一编码持续在画面内时忽略；离开画面约 500ms 后才允许再次扫描。
          if (activeCode) {
            if (!absentSince) absentSince = now;
            else if (now - absentSince >= CAMERA_ABSENCE_RESET_MS) {
              activeCode = "";
              absentSince = 0;
            }
          }
          return;
        }
        absentSince = 0;
        const code = cleanScannedCode(result.getText?.());
        if (!code) return;
        if (props.continuous) {
          if (code === activeCode) return;
          activeCode = code;
          emit("detected", code);
          return;
        }
        if (code === lastCode && now - lastDetectedAt < 1500) return;
        lastCode = code;
        lastDetectedAt = now;
        emit("detected", code);
      },
    );
    pendingControls = nextControls;
    if (!props.open || token !== startToken) {
      nextControls?.stop?.();
      return;
    }
    clearStartTimer();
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
    clearStartTimer();
    console.warn("Camera scanner unavailable", error);
    cameraErrorKind.value = classifyCameraError(error);
    hasCameraError.value = true;
    isCameraReady.value = false;
  }
}

function retryCamera() {
  if (!props.open) return;
  startCamera();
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
  if (decodingImage.value) return;
  imageError.value = "";
  fileInput.value?.click();
}

function loadImageElement(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("image_load_failed"));
    img.src = src;
  });
}

async function decodeImageFile(file) {
  if (decodingImage.value || !props.open) return;
  const token = startToken;
  decodingImage.value = true;
  imageError.value = "";
  const url = URL.createObjectURL(file);
  try {
    if (!String(file.type || "").startsWith("image/")) {
      imageError.value = localize("Solo se admiten imágenes.");
      return;
    }
    if (Number(file.size || 0) > IMAGE_MAX_BYTES) {
      imageError.value = localize("La imagen es demasiado grande. Intenta con una más ligera.");
      return;
    }
    const original = await loadImageElement(url);
    if (token !== startToken || !props.open) return;
    const width = original.naturalWidth || original.width || 0;
    const height = original.naturalHeight || original.height || 0;
    let source = original;
    const maxSide = Math.max(width, height);
    if (maxSide > IMAGE_MAX_SIDE) {
      const scale = IMAGE_MAX_SIDE / maxSide;
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      if (!ctx) throw new Error("canvas_unavailable");
      ctx.drawImage(original, 0, 0, canvas.width, canvas.height);
      source = await loadImageElement(canvas.toDataURL("image/jpeg", 0.9));
      if (token !== startToken || !props.open) return;
    }
    const result = await reader.decodeFromImageElement(source);
    if (token !== startToken || !props.open) return;
    const code = cleanScannedCode(result?.getText?.());
    if (!code) throw new Error("empty_barcode");
    handleDetected(code);
  } catch (error) {
    if (token !== startToken || !props.open) return;
    console.warn("Image barcode decode failed", error);
    imageError.value = localize("No se pudo reconocer el código en la imagen. Intenta con una foto más clara.");
  } finally {
    URL.revokeObjectURL(url);
    if (token === startToken) decodingImage.value = false;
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
  const normalized = normalizeBarcodeValue(manualCode.value);
  if (!normalized) {
    manualError.value = localize("Ingresa un código para buscar.");
    return;
  }
  const code = cleanScannedCode(normalized);
  if (!code) {
    manualError.value = localize("El código es demasiado largo.");
    return;
  }
  manualError.value = "";
  const emitted = handleDetected(code);
  if (emitted && props.continuous) manualCode.value = "";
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
      cameraErrorKind.value = "";
      hasCameraError.value = false;
      lastCode = "";
      lastDetectedAt = 0;
      startCamera();
      return;
    }
    stopCamera();
  },
  { immediate: true },
);

onUnmounted(() => {
  clearStartTimer();
  stopCamera();
});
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