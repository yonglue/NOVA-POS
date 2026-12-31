<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="p-4"
    @close="$emit('close')"
  >
    <template #actions>
      <MobileIconButton
        tone="outline"
        :aria-label="$tv('Actualizar')"
        :disabled="loading"
        data-testid="btn-mobile-archived-refresh"
        @click="loadArchived()"
      >
        <RefreshCw :size="18" :class="loading ? 'animate-spin' : ''" />
      </MobileIconButton>
    </template>

    <div class="space-y-3">
      <p
        v-if="!isMobileOnline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span>{{ labels.offlineNote }}</span>
      </p>

      <p class="rounded-xl border border-line bg-surface px-3 py-2.5 text-[11px] leading-relaxed text-muted shadow-sm">
        {{ labels.note }}
      </p>

      <div class="flex items-center justify-between gap-2 px-0.5">
        <MobileSectionTitle :title="labels.listTitle" />
        <span class="font-mono text-[11px] font-bold text-muted">{{ labels.total }}: {{ archivedParts.length }}</span>
      </div>

      <div v-if="loading && archivedParts.length === 0" class="flex flex-col items-center gap-2 py-10 text-muted">
        <Loader2 :size="20" class="animate-spin" />
        <span class="text-xs font-semibold">{{ labels.loading }}</span>
      </div>

      <div
        v-else-if="errorMessage && archivedParts.length === 0"
        class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center"
      >
        <p class="text-xs font-semibold text-danger">{{ errorMessage }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" @click="loadArchived()">
          <RotateCcw :size="14" />
          {{ labels.retry }}
        </MobileButton>
      </div>

      <MobileEmpty v-else-if="archivedParts.length === 0" :text="labels.empty" />

      <template v-else>
        <article
          v-for="part in archivedParts"
          :key="part.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="mobile-archived-row"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-1.5">
                <MobileBadge v-if="part.category" tone="neutral">{{ part.category }}</MobileBadge>
                <span class="truncate font-mono text-[11px] text-muted">{{ part.code }}</span>
              </div>
              <p class="mt-1.5 break-words text-sm font-bold text-primary">{{ part.name }}</p>
            </div>
            <p class="shrink-0 font-mono text-sm font-black tabular-nums text-accent">{{ formatMoney(part.price) }}</p>
          </div>

          <div class="mt-2.5 flex items-center justify-between gap-2 rounded-lg bg-surface-raised px-2.5 py-2">
            <span class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.stock }}</span>
            <span class="truncate font-mono text-xs font-bold tabular-nums text-primary">{{ formatStockBreakdown(part) }}</span>
          </div>

          <div v-if="canManage" class="mt-2.5">
            <MobileButton
              variant="secondary"
              size="sm"
              block
              :disabled="restoringId === part.id || !isMobileOnline"
              data-testid="mobile-archived-restore"
              @click="askRestore(part)"
            >
              <Loader2 v-if="restoringId === part.id" :size="14" class="animate-spin" />
              <RotateCcw v-else :size="14" />
              {{ restoringId === part.id ? labels.restoring : labels.restore }}
            </MobileButton>
          </div>
        </article>
      </template>
    </div>

    <MobileConfirmDialog
      :visible="!!restoreTarget"
      :title="labels.restoreTitle"
      :message="restoreMessage"
      :cancel-text="labels.cancel"
      :confirm-text="labels.restore"
      @cancel="restoreTarget = null"
      @confirm="confirmRestore"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onDeactivated, ref, watch } from "vue";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { Loader2, RefreshCw, RotateCcw, WifiOff } from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney } from "../utils/money";
import { formatStockBreakdown } from "../utils/packaging";
import { fetchMobileCached, isMobileOnline } from "./offline";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "restored"]);

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canManage = computed(() => hasPermission("parts:manage"));

const labels = localizeReactive({
  title: "Productos archivados",
  listTitle: "Archivados",
  note: "Los productos archivados no aparecen en el catálogo ni en el POS. Restaurar no borra su historial.",
  stock: "Stock",
  total: "Total",
  restore: "Restaurar",
  restoring: "Restaurando...",
  restoreTitle: "Restaurar producto",
  cancel: "Cancelar",
  loading: "Cargando...",
  retry: "Reintentar",
  empty: "No hay productos archivados.",
  offlineNote: "Sin conexión: los productos archivados son de solo lectura.",
  loadError: "No se pudo cargar la lista de archivados",
});

const queryClient = useQueryClient();
const restoreTarget = ref(null);
const restoringId = ref(null);

const restoreMessage = computed(() =>
  localizeTemplate('¿Restaurar el producto "{name}"? Volverá al inventario y al catálogo.', {
    name: restoreTarget.value?.name || "",
  }),
);

const archivedQuery = useQuery({
  queryKey: ["mobile", "archived-products"],
  enabled: computed(() => props.open),
  staleTime: 0,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/products/archived", { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    return Array.isArray(res.data) ? res.data : [];
  },
});

const archivedParts = computed(() => archivedQuery.data.value || []);
const loading = computed(() => archivedQuery.isFetching.value);
const errorMessage = computed(() => {
  if (!archivedQuery.isError.value) return "";
  const err = archivedQuery.error.value;
  return typeof err?.message === "string" && err.message
    ? err.message
    : localize("No se pudo cargar la lista de archivados");
});

function loadArchived() {
  return archivedQuery.refetch();
}

function askRestore(part) {
  if (!part?.id || restoringId.value || !isMobileOnline.value) return;
  restoreTarget.value = part;
}

async function confirmRestore() {
  const part = restoreTarget.value;
  restoreTarget.value = null;
  if (!part?.id || restoringId.value) return;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: los productos archivados son de solo lectura."), "error");
    return;
  }
  restoringId.value = part.id;
  try {
    const res = await apiFetch(`/api/products/${part.id}/restore`, { method: "POST", silent: true });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    queryClient.setQueryData(["mobile", "archived-products"], (old) =>
      Array.isArray(old) ? old.filter((row) => row.id !== part.id) : [],
    );
    showToast(localize("Producto restaurado"), "success");
    emit("restored", part);
  } catch {
    showToast(localize("No se pudo restaurar el producto"), "error");
  } finally {
    restoringId.value = null;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      restoreTarget.value = null;
      return;
    }
    restoreTarget.value = null;
  },
  { immediate: true },
);

onDeactivated(() => {
  if (!restoringId.value) emit("close");
});
</script>