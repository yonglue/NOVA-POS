<template>
  <MobileDetailSheet
    :open="Boolean(order)"
    :title="detailTitle"
    body-class="p-4"
    @close="emit('close')"
  >
    <template #actions>
      <template v-if="order?.client_phone">
        <MobileIconButton tag="a" tone="accent" :aria-label="$tv('Llamar')" :href="telHref(order.client_phone)">
          <Phone :size="18" />
        </MobileIconButton>
        <MobileIconButton
          tag="a"
          tone="success"
          aria-label="WhatsApp"
          :href="`https://wa.me/${normalizeWhatsApp(order.client_phone)}`"
          target="_blank"
          rel="noopener"
        >
          <MessageCircle :size="18" />
        </MobileIconButton>
      </template>
      <MobileIconButton
        v-if="!isFiscalOrder(order)"
        tone="solid"
        :aria-label="$tv('Compartir')"
        :disabled="isDownloading || !receiptHtml"
        @click="downloadReceipt"
      >
        <Share2 :size="18" />
      </MobileIconButton>
    </template>

    <!-- 收据区：与 PC 共用同一份 buildOrderReceiptData + 打印模板渲染 HTML -->
    <div
      ref="receiptRef"
      class="receipt-paper force-light relative mx-auto my-auto w-full max-w-[400px] rounded-xl border border-line bg-white p-3 text-primary shadow-sm"
      data-testid="mobile-order-receipt"
    >
      <div
        v-if="order?.status === 'REFUNDED'"
        class="pointer-events-none absolute inset-0 z-10 flex -rotate-12 items-center justify-center opacity-30"
      >
        <span class="rounded-xl border-4 border-danger px-4 py-2 text-4xl font-black uppercase tracking-widest text-danger">
          {{ $tv("ANULADO") }}
        </span>
      </div>
      <iframe
        v-if="receiptHtml"
        ref="receiptFrame"
        :srcdoc="receiptHtml"
        :title="$tv('Pedido')"
        class="block w-full border-0"
        data-testid="mobile-order-receipt-frame"
        @load="syncReceiptFrameHeight"
      />
      <div v-else class="py-16 text-center text-xs text-muted">{{ $tv("Cargando") }}</div>
    </div>

    <template #footer>
      <!-- 税控发票与 PC 一样只提示到 Facturas 补打；普通订单可导出 PDF 或按权限发起退款 -->
      <div class="flex flex-wrap items-center justify-center gap-2">
        <p
          v-if="isFiscalOrder(order)"
          data-testid="mobile-fiscal-reprint-hint"
          class="basis-full px-2 text-center text-xs font-semibold text-warning"
        >
          {{ $tv("Factura fiscal: reimprima desde Facturas emitidas") }}
        </p>
        <MobileButton v-else variant="secondary" :disabled="isDownloadingPdf" @click="downloadOrderPdf">
          <FileDown :size="16" />
          {{ isDownloadingPdf ? processingLabel : "PDF" }}
        </MobileButton>
        <span
          v-if="order?.status === 'REFUNDED'"
          class="inline-flex h-11 items-center justify-center gap-1.5 rounded-xl border border-line bg-surface-muted px-3 text-xs font-bold text-muted"
          data-testid="mobile-order-refunded-badge"
        >
          <CheckCircle2 :size="16" />
          {{ $tv("Devuelto") }}
        </span>
        <MobileButton
          v-else-if="canRefundOrder"
          variant="danger"
          data-testid="mobile-order-refund-btn"
          @click="openRefund"
        >
          <Undo2 :size="16" />
          {{ $tv("Devolver") }}
        </MobileButton>
      </div>
    </template>
  </MobileDetailSheet>

  <MobileRefundSheet
    v-if="order && refundOpen"
    :open="refundOpen"
    :order="order"
    @close="refundOpen = false"
    @refunded="handleRefunded"
  />
</template>

<script setup>
import { computed, ref, watch, nextTick } from "vue";
import { useQuery } from "@tanstack/vue-query";
import { Phone, MessageCircle, Share2, FileDown, Undo2, CheckCircle2 } from "lucide-vue-next";
import { toPng } from "html-to-image";
import { apiFetch, readApiError } from "../utils/api";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { isFiscalOrder, renderOrderReceiptHtml, buildReceiptCaptureFragment } from "../utils/print/orderReceipt";
import { quotationPdfUrl } from "../utils/print/documentLinks";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileRefundSheet from "./MobileRefundSheet.vue";

const props = defineProps({
  order: { type: Object, default: null },
  detailTitle: { type: String, required: true },
  processingLabel: { type: String, required: true },
});

const emit = defineEmits(["close", "refunded"]);

const { showToast } = useNotifications();
const { currentLang } = useI18n();
const { hasPermission } = usePermissions();

const refundOpen = ref(false);
const refundableLines = computed(() =>
  (props.order?.items || []).filter((item) => {
    const quantity = Number(item.quantity || 0);
    const refunded = Number(item.refunded_quantity || 0);
    const refundable =
      item.refundable_quantity !== undefined && item.refundable_quantity !== null
        ? Number(item.refundable_quantity)
        : Math.max(0, quantity - refunded);
    return refundable > 0;
  }),
);
const canRefundOrder = computed(
  () =>
    Boolean(props.order?.dbId) &&
    props.order?.status !== "REFUNDED" &&
    hasPermission("pos:refund") &&
    refundableLines.value.length > 0,
);

function openRefund() {
  if (!canRefundOrder.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: las devoluciones requieren conexión."), "error");
    return;
  }
  refundOpen.value = true;
}

function handleRefunded(payload) {
  refundOpen.value = false;
  emit("refunded", payload);
}

const receiptRef = ref(null);
const receiptFrame = ref(null);
const receiptHtml = ref("");
const isDownloading = ref(false);
const isDownloadingPdf = ref(false);
let receiptRequestId = 0;

const settingsQuery = useQuery({
  queryKey: ["mobile", "settings-company"],
  staleTime: 5 * 60_000,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/settings");
    if (!res.ok) return null;
    return res.data || null;
  },
});

const syncReceiptFrameHeight = () => {
  const frame = receiptFrame.value;
  if (!frame) return;
  try {
    const doc = frame.contentDocument;
    const height = Math.max(
      Number(doc?.documentElement?.scrollHeight || 0),
      Number(doc?.body?.scrollHeight || 0),
    );
    if (height > 0) frame.style.height = `${height + 2}px`;
  } catch (error) {
    /* 跨域或 iframe 尚未加载完成时跳过，load 后会再次同步 */
  }
};

watch(
  [() => props.order, () => settingsQuery.data.value],
  async ([order]) => {
    const requestId = ++receiptRequestId;
    receiptHtml.value = "";
    if (!order) {
      refundOpen.value = false;
      return;
    }
    try {
      const html = await renderOrderReceiptHtml(order, {
        systemConfig: settingsQuery.data.value || {},
      });
      if (requestId !== receiptRequestId) return;
      receiptHtml.value = html;
      await nextTick();
      syncReceiptFrameHeight();
    } catch (error) {
      if (requestId === receiptRequestId) {
        showToast(localize("No se pudo generar"), "error");
      }
    }
  },
  { immediate: true },
);

const normalizeWhatsApp = (phone) => {
  const digits = String(phone || "").replace(/\D/g, "");
  if (!digits) return "";
  return digits.startsWith("58") ? digits : `58${digits.replace(/^0/, "")}`;
};

const telHref = (phone) => `tel:${String(phone || "").replace(/[^\d+]/g, "")}`;

const RECEIPT_CAPTURE_SCOPE = "nova-receipt-capture-body";

const buildReceiptCaptureNode = () => {
  const source = receiptRef.value;
  const html = receiptHtml.value;
  if (!source || !html) return null;
  const frame = source.querySelector('[data-testid="mobile-order-receipt-frame"]');
  if (!frame) return null;

  const clone = source.cloneNode(true);
  clone.removeAttribute("data-testid");
  const clonedFrame = clone.querySelector('[data-testid="mobile-order-receipt-frame"]');
  const { css, bodyHtml } = buildReceiptCaptureFragment(html, RECEIPT_CAPTURE_SCOPE);
  const content = document.createElement("div");
  content.className = RECEIPT_CAPTURE_SCOPE;
  content.innerHTML = bodyHtml;
  clonedFrame.replaceWith(content);

  const style = document.createElement("style");
  style.textContent = css;
  clone.prepend(style);

  const rect = source.getBoundingClientRect();
  clone.style.position = "fixed";
  clone.style.left = "-10000px";
  clone.style.top = "0";
  clone.style.width = `${Math.ceil(rect.width || 360)}px`;
  clone.style.maxWidth = "none";
  clone.style.margin = "0";
  clone.style.pointerEvents = "none";
  clone.setAttribute("aria-hidden", "true");
  document.body.appendChild(clone);
  return clone;
};

const downloadReceipt = async () => {
  if (!receiptRef.value || !props.order || isDownloading.value) return;
  if (isFiscalOrder(props.order)) return;
  if (!receiptHtml.value) {
    showToast(localize("No se pudo generar"), "error");
    return;
  }
  isDownloading.value = true;
  let captureNode = null;
  try {
    captureNode = buildReceiptCaptureNode();
    if (!captureNode) throw new Error("receipt_capture_failed");
    if (document.fonts?.ready) await document.fonts.ready;
    captureNode.getBoundingClientRect();
    const dataUrl = await toPng(captureNode, {
      pixelRatio: 2,
      backgroundColor: "#ffffff",
      style: { position: "static", left: "auto", top: "auto", margin: "0", maxWidth: "none" },
    });
    const filename = `Pedido_${props.order.orderId}.png`;
    const blob = await (await fetch(dataUrl)).blob();
    const file = new File([blob], filename, { type: "image/png" });

    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: filename });
      return;
    }

    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.download = filename;
    link.href = href;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  } catch (e) {
    if (e?.name !== "AbortError") {
      showToast(localize("No se pudo generar"), "error");
    }
  } finally {
    captureNode?.remove();
    isDownloading.value = false;
  }
};

const downloadOrderPdf = async () => {
  const order = props.order;
  if (!order || isDownloadingPdf.value) return;
  if (isFiscalOrder(order)) return;
  if (!order.dbId) {
    showToast(localize("No se pudo generar el PDF."), "error");
    return;
  }
  isDownloadingPdf.value = true;
  try {
    void currentLang.value;
    const res = await apiFetch(
      quotationPdfUrl(order.dbId, { source: "order", lang: currentLang.value || "es" }),
    );
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const filename = `Pedido_${order.orderId || order.dbId}.pdf`;
    const file = new File([blob], filename, { type: "application/pdf" });

    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: filename });
      return;
    }

    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  } catch (e) {
    if (e?.name !== "AbortError") {
      showToast(e?.message || localize("Error al generar PDF"), "error");
    }
  } finally {
    isDownloadingPdf.value = false;
  }
};
</script>
