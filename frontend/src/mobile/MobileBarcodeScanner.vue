<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    immersive
    body-class="!p-0 !overflow-hidden"
    @close="close"
  >
    <div
      class="relative flex min-h-0 flex-1 flex-col overflow-hidden bg-black"
      data-testid="barcode-scanner-stage"
    >
      <!-- 相机铺满整个扫码页 -->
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
        class="absolute inset-0 z-10 flex flex-col items-center justify-center gap-2.5 px-6 text-center text-white/85"
        data-testid="barcode-camera-loading"
      >
        <Loader2 :size="28" class="animate-spin text-accent" />
        <p class="text-xs font-semibold">{{ labels.startingCamera }}</p>
      </div>

      <!-- 相机异常：黑色背景上放标准卡片，浅色/深色主题都能保持语义色可读 -->
      <div
        v-if="hasCameraError"
        class="absolute inset-0 z-10 flex items-center justify-center overflow-y-auto px-5 py-[calc(84px+env(safe-area-inset-top))]"
      >
        <div
          class="w-full max-w-sm rounded-2xl border border-line bg-surface p-5 text-center shadow-2xl"
          data-testid="barcode-camera-error"
        >
          <div class="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-warning/15 text-warning">
            <AlertTriangle :size="26" />
          </div>
          <h2 class="mt-3 text-sm font-black text-primary">{{ cameraErrorTitle }}</h2>
          <p class="mt-1.5 text-[11px] leading-relaxed text-muted">{{ cameraErrorDesc }}</p>
          <div class="mt-4 flex flex-wrap items-center justify-center gap-2">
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
      </div>

      <div
        v-if="isCameraReady && !hasCameraError"
        class="pointer-events-none absolute inset-0 z-10 flex flex-col items-center justify-center px-6"
      >
        <div class="relative h-44 w-72 max-w-[78vw] overflow-hidden rounded-2xl border border-white/45 shadow-[0_0_0_9999px_rgba(0,0,0,0.52)]">
          <span class="absolute left-0 top-0 h-7 w-7 rounded-tl-2xl border-l-4 border-t-4 border-white"></span>
          <span class="absolute right-0 top-0 h-7 w-7 rounded-tr-2xl border-r-4 border-t-4 border-white"></span>
          <span class="absolute bottom-0 left-0 h-7 w-7 rounded-bl-2xl border-b-4 border-l-4 border-white"></span>
          <span class="absolute bottom-0 right-0 h-7 w-7 rounded-br-2xl border-b-4 border-r-4 border-white"></span>
          <span class="scanner-line absolute left-2 right-2 h-0.5 rounded-full bg-white/95 shadow-[0_0_12px_rgba(255,255,255,0.9)]"></span>
        </div>
        <p class="relative mt-5 max-w-xs text-center text-xs font-semibold tracking-wide text-white/95">
          {{ labels.placeBarcode }}
        </p>
      </div>

      <!-- 顶部只保留关闭和手电筒 -->
      <div class="pointer-events-none absolute inset-x-0 top-0 z-20 flex items-start justify-between gap-3 px-4 pt-[calc(12px+env(safe-area-inset-top))]">
        <MobileIconButton
          tone="overlay"
          :aria-label="$tv('Cerrar')"
          data-testid="btn-barcode-close"
          class="pointer-events-auto"
          @click="close"
        >
          <X :size="20" />
        </MobileIconButton>
        <MobileIconButton
          v-if="isCameraReady && !hasCameraError && hasTorch"
          tone="overlay"
          :aria-label="labels.torch"
          :aria-pressed="torchOn"
          data-testid="btn-barcode-torch"
          class="pointer-events-auto"
          @click="toggleTorch"
        >
          <Zap :size="18" :class="torchOn ? 'fill-warning text-warning' : ''" />
        </MobileIconButton>
      </div>

      <!-- 连续扫码反馈只用于库存作业模式 -->
      <div
        v-if="continuous"
        class="pointer-events-none absolute inset-x-0 top-[calc(72px+env(safe-area-inset-top))] z-20 flex justify-center px-4"
        data-testid="barcode-continuous-status"
        aria-live="polite"
      >
        <div class="inline-flex max-w-full items-center gap-2 rounded-full border border-white/15 bg-black/65 px-3.5 py-2 text-[11px] font-semibold text-white shadow-lg backdrop-blur-sm">
          <ScanBarcode :size="14" class="shrink-0" />
          <span class="truncate">{{ feedback || labels.continuousHint }}</span>
        </div>
      </div>

      <p
        v-if="imageError"
        class="absolute inset-x-4 bottom-[calc(84px+env(safe-area-inset-bottom))] z-40 rounded-xl border border-danger/30 bg-surface px-3 py-2.5 text-center text-[11px] font-semibold text-danger shadow-xl"
        data-testid="barcode-image-error"
      >
        {{ imageError }}
      </p>

      <!-- 底部悬浮：相册 + 默认收起的手动输入入口 -->
      <div
        v-if="!manualOpen"
        class="pointer-events-none absolute inset-x-0 bottom-0 z-20 flex items-center justify-center gap-3 px-4 pb-[calc(20px+env(safe-area-inset-bottom))]"
      >
        <MobileIconButton
          v-if="!hasCameraError"
          tone="overlay"
          :aria-label="decodingImage ? labels.readingImage : labels.pickImage"
          :disabled="decodingImage"
          data-testid="barcode-pick-image"
          class="pointer-events-auto"
          @click="triggerImagePicker"
        >
          <Loader2 v-if="decodingImage" :size="18" class="animate-spin" />
          <ImageIcon v-else :size="18" />
        </MobileIconButton>
        <MobileButton
          variant="overlay"
          size="sm"
          class="pointer-events-auto"
          data-testid="barcode-manual-toggle"
          :aria-label="labels.manualLabel"
          @click="openManualPanel"
        >
          <Keyboard :size="15" />
          {{ labels.manualLabel }}
        </MobileButton>
      </div>

      <!-- 手动输入面板：默认收起，点击“手动输入”后从底部弹出 -->
      <Transition name="scanner-manual">
        <div
          v-if="manualOpen"
          class="absolute inset-0 z-30 flex flex-col justify-end bg-black/55"
          data-testid="barcode-manual-panel"
          @click.self="closeManualPanel"
        >
          <div
            class="rounded-t-3xl border-t border-line bg-surface px-4 pb-[calc(16px+env(safe-area-inset-bottom))] pt-4 shadow-2xl"
            @click.stop
          >
            <div class="flex items-center justify-between gap-3">
              <h2 class="text-sm font-bold text-primary">{{ labels.manualLabel }}</h2>
              <MobileIconButton
                :aria-label="$tv('Cerrar')"
                data-testid="barcode-manual-close"
                @click="closeManualPanel"
              >
                <X :size="18" />
              </MobileIconButton>
            </div>
            <div class="mt-2" @keydown.enter.prevent="submitManual">
              <div class="flex items-center gap-2">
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
              <p v-if="manualError" class="mt-2 text-[11px] font-semibold text-danger">{{ manualError }}</p>
              <p v-else class="mt-2 text-[11px] leading-relaxed text-muted">{{ labels.manualHint }}</p>
            </div>
          </div>
        </div>
      </Transition>

      <input
        ref="fileInput"
        type="file"
        accept="image/*"
        class="hidden"
        data-testid="barcode-image-input"
        @change="handleImageSelected"
      />
    </div>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, nextTick, onUnmounted, ref, watch } from "vue";
import { AlertTriangle, Image as ImageIcon, Keyboard, Loader2, RotateCcw, ScanBarcode, X, Zap } from "lucide-vue-next";
import { localize, localizeReactive } from "../composables/useI18n";
import { cleanScannedCode, normalizeBarcodeValue } from "./inventoryOps";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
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
  manualPlaceholder: "Código, referencia o descripción...",
  manualHint: "Si el código no se ve bien, escríbelo o usa una foto.",
  search: "Buscar",
  pickImage: "Elegir imagen",
  torch: "Linterna",
});

const CAMERA_START_TIMEOUT_MS = 12000;
const CAMERA_ABSENCE_RESET_MS = 500;
const IMAGE_MAX_SIDE = 1600;
const IMAGE_MAX_BYTES = 15 * 1024 * 1024;

let readerPromise = null;
async function getReader() {
  if (!readerPromise) {
    readerPromise = Promise.all([
      import("@zxing/browser"),
      import("@zxing/library"),
      import("./scanFormats"),
    ])
      .then(([{ BrowserMultiFormatReader }, { DecodeHintType }, { SCAN_FORMATS }]) => {
        const hints = new Map();
        hints.set(DecodeHintType.POSSIBLE_FORMATS, SCAN_FORMATS);
        return new BrowserMultiFormatReader(hints);
      })
      .catch((error) => {
        readerPromise = null;
        throw error;
      });
  }
  return readerPromise;
}

const videoRef = ref(null);
const fileInput = ref(null);
const isCameraReady = ref(false);
const hasCameraError = ref(false);
const cameraErrorKind = ref("");
const hasTorch = ref(false);
const torchOn = ref(false);
const manualOpen = ref(false);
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
    const reader = await getReader();
    if (!props.open || token !== startToken) return;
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
          // 连续模式：同一编码持续在画面内时忽略，离开画面约 500ms（CAMERA_ABSENCE_RESET_MS）后
          // 才允许再次扫描；非连续模式另有 1.5 秒同码冷却（见下方 lastDetectedAt 判断）。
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
        if (manualOpen.value) return;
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
    const reader = await getReader();
    if (token !== startToken || !props.open) return;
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

function openManualPanel() {
  if (!props.open) return;
  manualError.value = "";
  imageError.value = "";
  manualOpen.value = true;
  nextTick(() => {
    const input = document.getElementById("mobile-barcode-manual");
    input?.focus({ preventScroll: true });
  });
}

function closeManualPanel() {
  manualOpen.value = false;
  manualError.value = "";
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
  if (!emitted) return;
  manualOpen.value = false;
  if (props.continuous) manualCode.value = "";
}

function close() {
  manualOpen.value = false;
  emit("close");
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      manualOpen.value = false;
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
    manualOpen.value = false;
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
.scanner-manual-enter-active,
.scanner-manual-leave-active {
  transition: opacity 0.18s ease;
}
.scanner-manual-enter-active > div,
.scanner-manual-leave-active > div {
  transition: transform 0.22s cubic-bezier(0.16, 1, 0.3, 1);
}
.scanner-manual-enter-from,
.scanner-manual-leave-to {
  opacity: 0;
}
.scanner-manual-enter-from > div,
.scanner-manual-leave-to > div {
  transform: translateY(100%);
}
@media (prefers-reduced-motion: reduce) {
  .scanner-line {
    animation: none;
    top: 50%;
  }
  .scanner-manual-enter-active,
  .scanner-manual-leave-active,
  .scanner-manual-enter-active > div,
  .scanner-manual-leave-active > div {
    transition: none;
  }
}
</style>