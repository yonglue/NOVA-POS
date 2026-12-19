<!-- src/components/FiscalBindingsCard.vue -->
<template>
  <div class="rounded-xl border border-line bg-surface-raised p-4">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <p class="text-sm font-black text-primary">{{ $tv("Caja y terminal fiscal") }}</p>
        <p class="mt-1 text-xs leading-relaxed text-muted">
          {{ $tv("Cada caja puede usar su propio terminal. Sin vínculo se usa el terminal por defecto de la tienda.") }}
        </p>
      </div>
      <span
        class="rounded-md px-2 py-0.5 text-[11px] font-black"
        :class="myTerminal ? 'bg-success/10 text-success' : 'bg-surface text-secondary'"
        :data-testid="'my-terminal-' + (myTerminal ? 'bound' : 'default')"
      >
        {{ myTerminal ? myTerminal.code : $tv("Terminal por defecto") }}
      </span>
    </div>

    <div class="mt-3 grid gap-2 md:grid-cols-[1.1fr_0.9fr_1fr_1.1fr_auto]">
      <BaseInput
        v-model="bindingForm.terminal_id"
        :label="$tv('Caja (equipo)')"
        size="sm"
        :placeholder="$tv('Se llena solo con esta caja')"
      />
      <BaseInput v-model="bindingForm.label" :label="$tv('Nombre')" size="sm" />
      <BaseSelect
        v-model="bindingForm.priority"
        :label="$tv('Rol')"
        :options="priorityOptions"
        size="sm"
      />
      <BaseSelect
        v-model="bindingForm.fiscal_terminal_id"
        :label="$tv('Terminal fiscal')"
        :options="terminalOptions"
        size="sm"
        :placeholder="$tv('Elija el terminal')"
      />
      <div class="flex items-end">
        <AppButton
          variant="primary"
          size="sm"
          :loading="bindingSaving"
          data-testid="fiscal-bind-save"
          @click="saveBinding"
        >
          {{ $tv("Vincular") }}
        </AppButton>
      </div>
    </div>

    <div class="mt-3">
      <BaseTable
        :columns="bindingColumns"
        :data="bindings"
        row-key="terminal_id"
        :empty-text="$tv('Todavía ninguna caja tiene terminal propio')"
        min-width="min-w-[560px]"
      >
        <template #cell-terminal_id="{ row }">
          <span class="font-mono text-xs text-secondary">{{ row.terminal_id }}</span>
        </template>
        <template #cell-priority="{ row }">
          <span
            class="rounded-md px-2 py-0.5 text-[11px] font-black"
            :class="row.priority === 2 ? 'bg-surface text-secondary' : 'bg-primary/10 text-primary'"
          >
            {{ row.priority === 2 ? $tv("Respaldo") : $tv("Principal") }}
          </span>
        </template>
        <template #cell-label="{ row }">
          <span class="text-xs font-semibold text-primary">{{ row.label || "-" }}</span>
        </template>
        <template #cell-fiscal_terminal_code="{ row }">
          <span class="font-mono text-xs text-primary">{{ row.fiscal_terminal_code || "-" }}</span>
        </template>
        <template #cell-fiscal_terminal_status="{ row }">
          <span
            class="rounded-md px-2 py-0.5 text-[11px] font-black"
            :class="row.fiscal_terminal_enabled
              ? (row.fiscal_terminal_status === 'READY' ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning')
              : 'bg-danger/10 text-danger'"
          >
            {{ row.fiscal_terminal_enabled ? terminalStatusLabel(row.fiscal_terminal_status) : $tv("Deshabilitado") }}
          </span>
        </template>
        <template #cell-actions="{ row }">
          <AppButton
            variant="ghost"
            size="xs"
            :data-testid="'fiscal-unbind-' + row.terminal_id + '-' + row.priority"
            @click="removeBinding(row)"
          >
            {{ $tv("Desvincular") }}
          </AppButton>
        </template>
      </BaseTable>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import AppButton from "./ui/AppButton.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseTable from "./ui/BaseTable.vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const emit = defineEmits(["updated"]);
const { showToast } = useNotifications();

const terminals = ref([]);
const myTerminal = ref(null);
const bindings = ref([]);
const bindingSaving = ref(false);
const bindingForm = ref({ terminal_id: "", label: "", fiscal_terminal_id: "", priority: 1 });
const terminalStatusLabel = (status) => {
  const value = String(status || "").toUpperCase();
  if (value === "READY") return localize("Listo");
  if (value === "OFFLINE") return localize("OFFLINE");
  if (value === "MISSING") return localize("Sin asignar");
  return status || "-";
};

const priorityOptions = computed(() => [
  { value: 1, label: localize("Principal") },
  { value: 2, label: localize("Respaldo") },
]);
const terminalOptions = computed(() =>
  terminals.value.map((terminal) => ({
    value: terminal.id,
    label: `${terminal.code} · ${terminal.name}${terminal.enabled ? "" : ` (${localize("Deshabilitado").toLowerCase()})`}`,
    disabled: !terminal.enabled,
  })),
);
const bindingColumns = computed(() => [
  { key: "terminal_id", label: localize("Caja (equipo)") },
  { key: "priority", label: localize("Rol"), align: "center" },
  { key: "label", label: localize("Nombre") },
  { key: "fiscal_terminal_code", label: localize("Terminal fiscal") },
  { key: "fiscal_terminal_status", label: localize("Estado"), align: "center" },
  { key: "actions", label: "", align: "right" },
]);

const loadTerminals = async () => {
  try {
    const res = await apiFetch("/api/fiscal/terminals");
    if (res.ok) {
      const data = await res.json();
      terminals.value = data.items || [];
    }
  } catch (e) {
    terminals.value = [];
  }
};

const loadMyTerminal = async () => {
  try {
    const res = await apiFetch("/api/fiscal/my-terminal");
    if (!res.ok) {
      myTerminal.value = null;
      return;
    }
    const data = await res.json();
    myTerminal.value = data.error ? null : data;
  } catch (e) {
    myTerminal.value = null;
  }
};

const loadBindings = async () => {
  try {
    const res = await apiFetch("/api/fiscal/bindings");
    if (res.ok) {
      const data = await res.json();
      bindings.value = data.items || [];
    }
  } catch (e) {
    bindings.value = [];
  }
};

const reload = async () => {
  await Promise.all([loadTerminals(), loadMyTerminal(), loadBindings()]);
};

const saveBinding = async () => {
  const workstation = (bindingForm.value.terminal_id || "").trim();
  const fiscalId = Number(bindingForm.value.fiscal_terminal_id);
  if (!workstation || !fiscalId) {
    showToast(localize("Elija la caja y el terminal fiscal"), "error");
    return;
  }
  bindingSaving.value = true;
  try {
    const res = await apiFetch("/api/fiscal/bindings", {
      method: "POST",
      body: JSON.stringify({
        terminal_id: workstation,
        fiscal_terminal_id: fiscalId,
        label: bindingForm.value.label || "",
        priority: Number(bindingForm.value.priority) || 1,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Caja vinculada"), "success");
    await reload();
    emit("updated");
  } catch (e) {
    showToast(e.message || localize("Error de red"), "error");
  } finally {
    bindingSaving.value = false;
  }
};

const removeBinding = async (row) => {
  try {
    const query = row.priority ? `?priority=${row.priority}` : "";
    const res = await apiFetch(
      `/api/fiscal/bindings/${encodeURIComponent(row.terminal_id)}${query}`,
      { method: "DELETE" },
    );
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Caja desvinculada"), "success");
    await reload();
    emit("updated");
  } catch (e) {
    showToast(e.message || localize("Error de red"), "error");
  }
};

onMounted(reload);
</script>
