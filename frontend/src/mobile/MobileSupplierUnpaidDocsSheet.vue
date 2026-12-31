<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Documentos Pendientes')"
    body-class="space-y-3 p-4"
    @close="emit('close')"
  >
    <div v-if="loading" class="space-y-3">
      <div class="grid grid-cols-3 gap-2">
        <div v-for="i in 3" :key="i" class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
      <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="h-20 animate-pulse rounded-xl bg-surface-muted"></div>
    </div>

    <div v-else-if="loadError" class="rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudo cargar el estado de cuenta del proveedor") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="refetch()">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <template v-else-if="data">
      <div class="rounded-xl border border-line bg-surface p-3">
        <p class="truncate text-sm font-black text-primary">{{ supplier?.name || "—" }}</p>
        <p class="mt-0.5 text-[11px] text-muted">
          {{ $tv("Plazo") }} {{ supplier?.payment_terms || 0 }} {{ $tv("días") }}
          <span v-if="data.as_of" class="ml-1 font-mono">· {{ $tv("Al") }} {{ data.as_of }}</span>
        </p>
      </div>

      <div class="grid grid-cols-3 gap-2">
        <div class="rounded-xl border border-success/25 bg-success/10 p-2.5">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-success">{{ $tv("No Vencido") }}</p>
          <p class="mt-1 truncate font-mono text-sm font-black tabular-nums text-success">{{ formatMoney(data.current_due) }}</p>
        </div>
        <div class="rounded-xl border border-warning/25 bg-warning/10 p-2.5">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-warning">{{ $tv("Vencido 1-30d") }}</p>
          <p class="mt-1 truncate font-mono text-sm font-black tabular-nums text-warning">{{ formatMoney(data.overdue_1_30) }}</p>
        </div>
        <div class="rounded-xl border border-danger/25 bg-danger/10 p-2.5">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-danger">{{ $tv("Vencido 30+d") }}</p>
          <p class="mt-1 truncate font-mono text-sm font-black tabular-nums text-danger">{{ formatMoney(data.overdue_31_plus) }}</p>
        </div>
      </div>

      <MobileEmpty v-if="details.length === 0" :text="$tv('Sin documentos pendientes')" />
      <div v-else class="space-y-2">
        <div
          v-for="doc in details"
          :key="doc.po_no || `${doc.due_date}-${doc.unpaid}`"
          class="rounded-xl border border-line bg-surface p-3"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <p class="truncate font-mono text-xs font-black text-primary">{{ doc.po_no || "—" }}</p>
              <p class="mt-0.5 text-[10px] text-muted">{{ doc.due_date || "—" }}</p>
              <p
                v-if="Number(doc.overdue_days || 0) > 0"
                class="mt-0.5 text-[10px] font-bold"
                :class="Number(doc.overdue_days) > 30 ? 'text-danger' : 'text-warning'"
              >
                {{ $tv("Vencido") }} {{ doc.overdue_days }} {{ $tv("días") }}
              </p>
              <p v-else class="mt-0.5 text-[10px] font-bold text-success">{{ $tv("Al día") }}</p>
            </div>
            <div class="shrink-0 text-right">
              <p class="font-mono text-sm font-black tabular-nums" :class="Number(doc.unpaid || 0) > 0 ? 'text-danger' : 'text-muted'">
                {{ formatMoney(doc.unpaid) }}
              </p>
              <p class="mt-0.5 font-mono text-[10px] text-muted">
                {{ $tv("Total") }} {{ formatMoney(doc.total) }} · {{ $tv("Pagado") }} {{ formatMoney(doc.paid) }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </template>

    <MobileEmpty v-else :text="$tv('Sin documentos pendientes')" />
  </MobileDetailSheet>
</template>

<script setup>
import { computed } from "vue";
import { useQuery } from "@tanstack/vue-query";
import { fetchMobileCached } from "./offline";
import { formatMoney } from "../utils/money";
import { usePermissions } from "../composables/usePermissions";
import { useI18n } from "../composables/useI18n";
import MobileButton from "./ui/MobileButton.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  supplier: { type: Object, default: null },
  asOf: { type: String, default: "" },
});
const emit = defineEmits(["close"]);

const { hasPermission } = usePermissions();
const { currentLang } = useI18n();
const canView = computed(
  () => hasPermission("financial:view") || hasPermission("procurement:pay"),
);

const asOfDate = computed(() => {
  if (props.asOf) return props.asOf;
  void currentLang.value;
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" });
});

const docsQuery = useQuery({
  queryKey: computed(() => [
    "mobile",
    "supplier-unpaid-docs",
    props.supplier?.id ?? null,
    asOfDate.value,
  ]),
  enabled: computed(
    () => props.open && Boolean(props.supplier?.id) && canView.value,
  ),
  staleTime: 30_000,
  queryFn: async () => {
    const params = new URLSearchParams({ as_of: asOfDate.value });
    const res = await fetchMobileCached(`/api/suppliers/aging-report?${params.toString()}`);
    if (!res.ok) throw new Error("supplier_aging_failed");
    const rows = Array.isArray(res.data) ? res.data : [];
    return rows.find((item) => String(item.supplier_id) === String(props.supplier?.id)) || null;
  },
});

const data = computed(() => (props.open ? docsQuery.data.value ?? null : null));
const loading = computed(() => docsQuery.isPending.value && !data.value);
const loadError = computed(() => docsQuery.isError.value && !data.value);
const details = computed(() => data.value?.details || []);
const refetch = () => docsQuery.refetch();
</script>
