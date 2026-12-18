<!-- src/components/pos/PosClientPicker.vue -->
<script setup>
import { computed, nextTick, ref, watch } from "vue";
import { Building2, Pencil, Plus, Search, User, XCircle } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { filterByFuzzySearch } from "../../utils/searchUtils";
import { formatMoney } from "../../utils/money";
import { normalizeTier } from "../../utils/pricing";

const props = defineProps({
  visible: { type: Boolean, default: false },
  clients: { type: Array, default: () => [] },
  selectedClient: { type: Object, default: null },
  selectedName: { type: String, default: "" },
  allowCreate: { type: Boolean, default: false },
  allowEdit: { type: Boolean, default: false },
  allowWalkIn: { type: Boolean, default: true },
  createLabel: { type: String, default: "Crear este cliente" },
  notFoundLabel: { type: String, default: "" },
  searchClients: { type: Function, default: null },
});
const emit = defineEmits(["update:visible", "select", "clear", "create", "edit"]);

const query = ref("");
const selectedIndex = ref(0);
const inputRef = ref(null);
const listRef = ref(null);
const remoteResults = ref([]);
let remoteSearchTimer = null;
let remoteSearchSeq = 0;

const typeLabel = (type) => normalizeTier(type);

const selectedLabel = computed(
  () => props.selectedClient?.store_name || props.selectedClient?.name || props.selectedName || "",
);
const hasSelection = computed(
 () => Boolean(selectedLabel.value && selectedLabel.value !== "Cliente general" && selectedLabel.value !== "Consumidor final"),
);

const rifOf = (c) => c?.rif_or_cedula || c?.rif || "";

const taxAgentKey = (c) => {
  const type = String(c?.tax_agent_type || "NONE").toUpperCase();
  if (type === "SPE") return "Contribuyente Especial";
  if (type === "STATE") return "Ente público";
  if (type === "PRECIOUS_METALS") return "Metales preciosos";
  // 兼容只返回旧布尔字段的旧接口。
  return c?.is_special_taxpayer ? "Contribuyente Especial" : "";
};

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    query.value = hasSelection.value ? selectedLabel.value : "";
    selectedIndex.value = 0;
    remoteResults.value = [];
    nextTick(() => {
      inputRef.value?.focus();
      inputRef.value?.select?.();
    });
  },
);

const filteredClients = computed(() => {
  if (!query.value.trim()) return props.clients;
  if (props.searchClients) return remoteResults.value;
  return filterByFuzzySearch(
    props.clients,
    query.value,
    ["name", "store_name", "phone", "rif", "rif_or_cedula", "client_code", "address"],
    300,
  );
});

const close = () => emit("update:visible", false);

const choose = (client) => {
  emit("select", client);
  close();
};

const chooseWalkIn = () => choose(null);

const clearSelection = () => {
  query.value = "";
  emit("clear");
  close();
};

const requestCreate = () => {
  // 弹窗打开时若已有选中客户，输入框里是客户名；此时点“新建”不能拿它当新客户名。
  const raw = query.value.trim();
  const draftName = hasSelection.value && raw === selectedLabel.value ? "" : raw;
  emit("create", draftName);
  close();
};

const requestEdit = (client) => {
  if (!client) return;
  emit("edit", client);
};

const handleKeydown = (e) => {
  const list = filteredClients.value;
  if (e.key === "Escape") {
    e.preventDefault();
    close();
    return;
  }
  if (e.key === "ArrowDown") {
    e.preventDefault();
    if (list.length) selectedIndex.value = (selectedIndex.value + 1) % list.length;
    return;
  }
  if (e.key === "ArrowUp") {
    e.preventDefault();
    if (list.length) {
      selectedIndex.value = (selectedIndex.value - 1 + list.length) % list.length;
    }
    return;
  }
  if (e.key === "Enter") {
    e.preventDefault();
    if (list.length) {
      choose(list[selectedIndex.value] || list[0]);
    } else if (props.allowCreate) {
      requestCreate();
    }
  }
};

/**
 * 键盘上下移动时，高亮行必须跟着滚进可视区。
 * 以前只改 selectedIndex，列表不动，看起来就像「方向键没反应」。
 */
const scrollSelectedIntoView = () => {
  const container = listRef.value;
  if (!container) return;
  const row = container.querySelector(`[data-client-index="${selectedIndex.value}"]`);
  if (!row) return;
  row.scrollIntoView({ block: "nearest" });
};

watch(selectedIndex, () => {
  nextTick(scrollSelectedIntoView);
});

watch(
  () => filteredClients.value.length,
  () => {
    if (selectedIndex.value >= filteredClients.value.length) selectedIndex.value = 0;
    nextTick(scrollSelectedIntoView);
  },
);

watch(query, (value) => {
  selectedIndex.value = 0;
  if (!props.searchClients) return;
  if (remoteSearchTimer) clearTimeout(remoteSearchTimer);
  if (!value.trim()) {
    remoteResults.value = [];
    return;
  }
  const seq = ++remoteSearchSeq;
  remoteSearchTimer = setTimeout(async () => {
    try {
      const rows = await props.searchClients(value.trim());
      if (seq === remoteSearchSeq) remoteResults.value = rows || [];
    } catch (e) {
      if (seq === remoteSearchSeq) remoteResults.value = [];
    }
  }, 250);
});
</script>

<template>
  <BaseModal
    :visible="visible"
    size="xl"
    panel-class="!h-[589px] !w-[94vw] !max-w-[1180px] !max-h-[88vh]"
    body-class="p-0"
    :title="$tv('Seleccionar cliente')"
    @update:visible="$emit('update:visible', $event)"
  >
    <template #header>
      <div class="flex min-w-0 items-center gap-3">
        <h3 class="truncate text-base font-extrabold text-primary">{{ $tv("Seleccionar cliente") }}</h3>
        <span class="hidden whitespace-nowrap rounded-full bg-surface-muted px-2.5 py-0.5 font-mono text-[11px] text-muted sm:inline">
          {{ $tv("↑↓ moverse · Enter elegir · Esc cerrar") }}
        </span>
      </div>
    </template>

    <div class="flex h-full min-h-0 flex-col">
      <div class="shrink-0 space-y-3 border-b border-line px-5 py-4">
        <div class="flex items-center gap-2">
          <div class="relative min-w-0 flex-1">
            <div class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3.5">
              <Search class="h-5 w-5 text-muted" />
            </div>
            <input
              ref="inputRef"
              v-model="query"
              type="text"
              data-autofocus
              :placeholder="$tv('Buscar por nombre, código o tienda…')"
              class="h-12 w-full rounded-xl border border-line bg-surface pl-11 pr-4 text-sm font-bold text-primary shadow-sm outline-none transition-all placeholder:text-muted focus:border-accent focus:ring-2 focus:ring-accent/20"
              @keydown="handleKeydown"
            />
          </div>
          <AppButton
            v-if="allowCreate"
            variant="secondary"
            size="md"
            :icon="Plus"
            class="h-12 shrink-0"
            data-testid="pos-client-create"
            @click="requestCreate"
          >
            {{ $tv("Nuevo cliente") }}
          </AppButton>
        </div>

        <div class="flex items-center justify-between px-1">
          <AppButton
            v-if="allowWalkIn"
            variant="ghost"
            size="sm"
            class="bg-success/10 text-success ring-1 ring-success/25 hover:bg-success/15"
            @click="chooseWalkIn"
          >
            {{ $tv("Consumidor final") }}
          </AppButton>
          <span v-else class="text-xs font-bold text-muted">{{ $tv("Factura fiscal: cliente registrado obligatorio") }}</span>

          <div v-if="hasSelection" class="flex items-center gap-2 text-sm">
            <span class="font-medium text-muted">
              {{ $tv("Seleccionado:") }}
              <strong class="text-primary">{{ $tv(selectedLabel) }}</strong>
            </span>
            <AppButton
              variant="ghost"
              size="xs"
              class="text-danger hover:bg-danger/10"
              :icon="XCircle"
              data-testid="pos-client-clear"
              @click="clearSelection"
            >
              {{ $tv("Limpiar") }}
            </AppButton>
          </div>
        </div>
      </div>

      <div ref="listRef" class="min-h-0 flex-1 space-y-3 overflow-y-auto px-6 py-4">
        <div
          v-for="(c, idx) in filteredClients"
          :key="c.id"
          :data-testid="'pos-client-item-' + c.id"
          :data-client-index="idx"
          :class="[
            selectedIndex === idx
              ? 'border-accent bg-accent/5 ring-2 ring-accent/20'
              : 'border-line/80 bg-surface',
            'flex cursor-pointer items-center justify-between gap-6 rounded-xl border p-4 transition-all hover:border-accent hover:shadow-md',
          ]"
          @click="choose(c)"
          @mouseenter="selectedIndex = idx"
        >
          <div class="flex w-[35%] shrink-0 items-center gap-4">
            <div class="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-surface-muted">
              <Building2 :size="20" class="text-muted" />
            </div>
            <div class="flex min-w-0 flex-col">
              <span class="truncate text-base font-bold text-primary">{{ c.store_name || c.name }}</span>
              <span class="mt-1 flex flex-wrap gap-2 text-xs font-medium text-muted">
                <span v-if="c.store_name" class="truncate">{{ c.name }}</span>
                <span v-if="c.phone" class="truncate">{{ c.phone }}</span>
                <span v-if="rifOf(c)" class="truncate font-mono">ID: {{ rifOf(c) }}</span>
              </span>
            </div>
          </div>

          <div class="flex min-w-0 flex-1 flex-col border-l border-line/50 pl-6">
            <div class="mb-1 flex flex-wrap gap-1.5">
              <span class="rounded bg-surface-muted px-2 py-0.5 text-[10px] font-bold text-secondary">
                {{ typeLabel(c.client_type) }}
              </span>
              <span
                v-if="taxAgentKey(c)"
                class="rounded border border-warning/30 bg-warning/10 px-2 py-0.5 text-[10px] font-bold text-warning"
              >
                {{ $tv(taxAgentKey(c)) }}
              </span>
            </div>
            <span class="truncate text-xs text-muted">{{ c.address || $tv("No hay dirección") }}</span>
          </div>

          <div class="flex w-[26%] shrink-0 items-center justify-end gap-4 border-l border-line/50 pl-6">
            <div class="flex flex-col items-end gap-0.5">
              <span class="text-[10px] font-bold uppercase tracking-wider text-muted">
                {{ Number(c.debt) > 0 ? $tv("Saldo pendiente") : $tv("Cliente al día") }}
              </span>
              <span
                :class="Number(c.debt) > 0 ? 'text-danger' : 'text-success'"
                class="font-mono text-base font-black"
              >
                {{ formatMoney(c.debt || 0) }}
              </span>
            </div>
            <AppButton
              v-if="allowEdit"
              variant="ghost"
              size="sm"
              class="shrink-0 text-muted hover:bg-accent/10 hover:text-accent"
              :icon="Pencil"
              :title="$tv('Editar datos del cliente')"
              data-testid="pos-client-edit"
              @click.stop="requestEdit(c)"
            >
              {{ $tv("Editar") }}
            </AppButton>
            <AppButton variant="primary" size="sm" class="shrink-0" @click.stop="choose(c)">
              {{ selectedIndex === idx ? $tv("Enter") : $tv("Elegir") }}
            </AppButton>
          </div>
        </div>

        <div
          v-if="filteredClients.length === 0"
          class="flex min-h-[220px] flex-col items-center justify-center gap-3 py-8 text-sm font-bold text-muted"
        >
          <div class="flex h-14 w-14 items-center justify-center rounded-2xl bg-surface-muted">
            <User :size="26" class="text-muted/60" />
          </div>
          <span v-if="query.trim()">{{ notFoundLabel || $tv("No encontramos ese cliente. Puede crearlo ahora.") }}</span>
          <div v-else class="text-center">
            <p class="text-primary">{{ $tv("No hay clientes registrados") }}</p>
            <p class="mt-1 text-xs font-medium text-muted">{{ $tv("Elija cliente general o cree un cliente nuevo.") }}</p>
          </div>
          <AppButton
            v-if="allowCreate"
            variant="primary"
            size="md"
            :icon="Plus"
            @click="requestCreate"
          >
            {{ query.trim() ? `${createLabel} (Enter)` : $tv("Crear cliente nuevo") }}
          </AppButton>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="flex w-full items-center justify-between gap-6">
        <span class="font-mono text-xs font-bold text-secondary">
          {{ $tv("Encontrados:") }}
          <strong class="text-primary">{{ filteredClients.length }}</strong>
        </span>
        <AppButton variant="secondary" size="md" title="Esc" @click="close">
          {{ $tv("Cancelar") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>
