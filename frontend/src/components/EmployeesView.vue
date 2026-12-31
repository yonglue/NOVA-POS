<!-- src/components/EmployeesView.vue -->
<!-- 员工主数据：HR 档案与登录账号解耦；无账号员工也可建档发薪。 -->
<template>
  <div class="space-y-4">
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="font-bold text-sm text-primary">{{ $tv('Empleados') }}</h3>
          <p class="text-[11px] text-muted mt-0.5">
            {{ $tv('El empleado es la ficha de nómina; el usuario del sistema es solo para iniciar sesión.') }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <span class="text-[11px] font-mono text-muted">
            {{ activeCount }} / {{ employees.length }} {{ $tv('activos') }}
          </span>
          <AppButton
            v-if="canManage"
            variant="primary"
            size="sm"
            :icon="UserPlus"
            data-testid="employee-create-btn"
            @click="openCreate"
          >{{ $tv('Nuevo empleado') }}</AppButton>
        </div>
      </div>

      <BaseTable
        :columns="columns"
        :data="employees"
        embedded
        row-key="id"
        min-width="min-w-[980px]"
        :empty-text="$tv('No hay empleados registrados')"
        :empty-icon="Users"
        :row-attrs="(row) => ({ 'data-testid': `employee-row-${row.id}` })"
        :is-row-active="(row) => row.id === editing?.id"
        @row-click="openEdit"
      >
        <template #cell-employee="{ row }">
          <div class="flex items-center gap-2">
            <div class="w-7 h-7 rounded-full bg-accent/10 border border-accent/20 flex items-center justify-center text-[10px] font-black text-accent">
              {{ initials(row) }}
            </div>
            <div class="min-w-0">
              <p class="font-bold text-primary truncate">{{ row.full_name }}</p>
              <p class="text-[10px] font-mono text-muted">{{ row.employee_code }}</p>
            </div>
          </div>
        </template>
        <template #cell-job="{ row }">
          <p class="text-xs text-secondary">{{ row.position || '—' }}</p>
          <p class="text-[10px] text-muted">{{ row.department || $tv('Sin departamento') }}</p>
        </template>
        <template #cell-contact="{ row }">
          <p class="text-xs text-secondary">{{ row.phone || '—' }}</p>
          <p class="text-[10px] text-muted truncate max-w-[200px]">{{ row.email || row.id_number || '—' }}</p>
        </template>
        <template #cell-login="{ row }">
          <span v-if="row.linked_username" class="px-2 py-0.5 rounded-sm text-[10px] font-bold border bg-accent/10 text-accent border-accent/30">
            @{{ row.linked_username }}
          </span>
          <span v-else class="text-[10px] text-muted">{{ $tv('Sin cuenta') }}</span>
        </template>
        <template #cell-status="{ row }">
          <span class="px-2 py-0.5 rounded-sm text-[10px] font-bold border" :class="statusClass(row.status)">
            {{ statusLabel(row.status) }}
          </span>
        </template>
        <template #cell-arrow>
          <div class="flex justify-end">
            <Pencil v-if="canManage" :size="15" class="text-faint" />
            <span v-else class="text-[10px] text-muted">{{ $tv('Solo lectura') }}</span>
          </div>
        </template>
      </BaseTable>
    </div>

    <BaseModal
      :visible="editVisible"
      :title="editing ? $tv('Editar empleado') : $tv('Nuevo empleado')"
      size="xl"
      body-class="p-3 sm:p-4"
      panel-class="max-h-[96vh]"
      @close="editVisible = false"
    >
      <div class="grid grid-cols-1 items-start gap-3 xl:grid-cols-2">
        <FormSection :icon="User" :title="$tv('Identificación')" class="xl:col-span-2">
          <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2 xl:grid-cols-3">
            <BaseInput v-model="form.employee_code" :label="$tv('Código de empleado')" :placeholder="$tv('Se genera automáticamente si se deja vacío')" />
            <BaseInput v-model="form.full_name" :label="$tv('Nombre completo')" />
            <BaseInput v-model="form.id_number" :label="$tv('Cédula / RIF')" placeholder="V-12345678" />
          </div>
        </FormSection>

        <FormSection :icon="Briefcase" :title="$tv('Datos laborales')">
          <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
            <BaseInput v-model="form.hire_date" type="date" :label="$tv('Fecha de ingreso')" />
            <BaseInput v-model="form.position" :label="$tv('Cargo')" />
            <BaseInput v-model="form.department" :label="$tv('Departamento')" />
            <BaseSelect v-model="form.status" :options="statusOptions" :label="$tv('Estado')" />
            <div class="sm:col-span-2">
              <BaseSelect v-model="form.user_id" :options="userOptions" :label="$tv('Cuenta de sistema (opcional)')" />
            </div>
          </div>
        </FormSection>

        <FormSection :icon="Phone" :title="$tv('Contacto')">
          <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
            <BaseInput v-model="form.phone" :label="$tv('Teléfono')" placeholder="+58 412-0000000" />
            <BaseInput v-model="form.email" :label="$tv('Correo')" placeholder="nombre@correo.com" />
            <BaseInput v-model="form.emergency_contact_name" :label="$tv('Contacto de emergencia')" />
            <BaseInput v-model="form.emergency_contact_phone" :label="$tv('Teléfono de emergencia')" />
            <div class="sm:col-span-2">
              <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Dirección') }}</label>
              <textarea
                v-model="form.address"
                rows="2"
                class="w-full resize-y rounded-md border border-line bg-surface px-2.5 py-2 text-[13px] leading-relaxed text-primary outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20"
              ></textarea>
            </div>
            <div class="sm:col-span-2">
              <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv('Nota (opcional)') }}</label>
              <textarea
                v-model="form.notes"
                rows="2"
                class="w-full resize-y rounded-md border border-line bg-surface px-2.5 py-2 text-[13px] leading-relaxed text-primary outline-none transition-colors focus:border-accent focus:ring-2 focus:ring-accent/20"
              ></textarea>
            </div>
          </div>
          <p class="mt-2.5 text-[11px] leading-relaxed text-muted">
            {{ $tv('La cuenta de sistema es opcional: puede vincularse después o quedar solo como ficha de nómina.') }}
          </p>
        </FormSection>

        <FormSection v-if="canManageUsers" :icon="Building2" :title="$tv('Tiendas autorizadas')" class="xl:col-span-2">
          <p v-if="!form.user_id" class="text-[11px] leading-relaxed text-muted">
            {{ $tv('Vincule una cuenta de sistema para asignar tiendas autorizadas.') }}
          </p>
          <template v-else>
            <div class="space-y-2">
              <div
                v-for="store in stores"
                :key="store.id"
                class="rounded-lg border px-3 py-2 transition-colors"
                :class="assignedStoreIds.includes(store.id) ? 'border-accent bg-accent/5' : 'border-line bg-surface-raised'"
              >
                <label class="flex cursor-pointer items-center gap-2 text-xs font-semibold text-secondary">
                  <input v-model="assignedStoreIds" type="checkbox" :value="store.id" class="shrink-0" @change="syncStoreDrafts" />
                  <span class="font-mono">{{ store.code }}</span>
                  <span>{{ store.name }}</span>
                </label>
                <div v-if="assignedStoreIds.includes(store.id) && storeDrafts[store.id]" class="mt-2 space-y-2 pl-6">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="text-[11px] font-semibold text-muted">{{ $tv('Rol en esta tienda') }}</span>
                    <BaseSelect
                      v-model="storeDrafts[store.id].role"
                      :options="storeRoleOptions"
                      :placeholder="$tv('Igual que la cuenta')"
                      size="sm"
                      clearable
                      class="min-w-[180px]"
                      @change="storeDrafts[store.id].roleTouched = true"
                    />
                  </div>
                  <details class="text-[11px]">
                    <summary class="cursor-pointer font-semibold text-muted">
                      {{ $tv('Permisos en esta tienda') }} ({{ (storeDrafts[store.id].permissions || []).length }})
                    </summary>
                    <div class="mt-2 space-y-2 rounded-md border border-line bg-surface p-2">
                      <div v-for="group in permissionGroups" :key="group.title">
                        <p class="mb-1 text-[10px] font-bold uppercase tracking-wide text-muted">{{ group.title }}</p>
                        <div class="flex flex-wrap gap-x-3 gap-y-1">
                          <label v-for="perm in group.permissions" :key="perm.key" class="flex cursor-pointer items-center gap-1 text-secondary">
                            <input
                              v-model="storeDrafts[store.id].permissions"
                              type="checkbox"
                              :value="perm.key"
                              class="shrink-0"
                              @change="storeDrafts[store.id].permTouched = true"
                            />
                            <span>{{ perm.label }}</span>
                          </label>
                        </div>
                      </div>
                    </div>
                  </details>
                </div>
              </div>
            </div>
            <p class="mt-2 text-[11px] leading-relaxed text-muted">
              {{ $tv('Sin tiendas marcadas, el usuario solo podrá operar la tienda principal S01.') }}
            </p>
          </template>
        </FormSection>
      </div>

      <template #footer>
        <div class="flex items-center justify-between gap-3 w-full">
          <AppButton
            v-if="editing && canManage"
            variant="danger"
            size="md"
            data-testid="employee-delete-btn"
            @click="removeEmployee"
          >{{ $tv('Eliminar') }}</AppButton>
          <div class="flex items-center gap-3 ml-auto">
            <AppButton variant="secondary" size="md" @click="editVisible = false">{{ t.common.cancel }}</AppButton>
            <AppButton
              variant="primary"
              size="md"
              write-action
              :loading="saving"
              data-testid="employee-save-btn"
              @click="saveEmployee"
            >{{ $tv('Guardar empleado') }}</AppButton>
          </div>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import FormSection from "./ui/FormSection.vue";
import { Briefcase, Building2, Pencil, Phone, User, Users, UserPlus } from "lucide-vue-next";
import { useI18n, localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";
import { buildPermissionGroups, buildRoleOptions } from "./usersConfig";

const props = defineProps({
  canManage: { type: Boolean, default: false },
  canManageUsers: { type: Boolean, default: false },
});
const emit = defineEmits(["changed"]);

const { t } = useI18n();
const { showToast } = useNotifications();

const employees = ref([]);
const staffUsers = ref([]);
const editVisible = ref(false);
const editing = ref(null);
const saving = ref(false);
const stores = ref([]);
const assignedStoreIds = ref([]);
const storeDrafts = ref({});
const storeRoleOptions = computed(() => buildRoleOptions());
const permissionGroups = computed(() => buildPermissionGroups(t));

const ensureStoreDraft = (storeId) => {
  if (!storeDrafts.value[storeId]) {
    storeDrafts.value[storeId] = {
      role: "",
      permissions: [],
      roleTouched: false,
      permTouched: false,
    };
  }
  return storeDrafts.value[storeId];
};

const syncStoreDrafts = () => {
  assignedStoreIds.value.forEach((id) => ensureStoreDraft(id));
};

watch(assignedStoreIds, syncStoreDrafts, { deep: true });

const columns = computed(() => [
  { key: "employee", label: localize("Empleado / Código"), headerClass: "px-3", cellClass: "px-3" },
  { key: "job", label: localize("Cargo / Departamento"), headerClass: "px-3", cellClass: "px-3" },
  { key: "contact", label: localize("Contacto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "login", label: localize("Cuenta de sistema"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), headerClass: "px-3 w-28", cellClass: "px-3 w-28" },
  { key: "arrow", label: "", headerClass: "px-2 w-16", cellClass: "px-2", align: "right" },
]);

const statusOptions = computed(() => [
  { value: "ACTIVE", label: localize("Activo") },
  { value: "INACTIVE", label: localize("Inactivo") },
  { value: "ON_LEAVE", label: localize("Con permiso") },
  { value: "TERMINATED", label: localize("Retirado") },
]);

const activeCount = computed(
  () => employees.value.filter((row) => row.status === "ACTIVE").length,
);

const userOptions = computed(() => {
  const linkedElsewhere = new Set(
    employees.value
      .filter((row) => row.user_id && row.id !== editing.value?.id)
      .map((row) => row.user_id),
  );
  return [
    { value: "", label: localize("Sin cuenta de sistema") },
    ...staffUsers.value
      .filter((user) => !linkedElsewhere.has(user.id))
      .map((user) => ({
        value: user.id,
        label: `${user.username}${user.full_name ? ` · ${user.full_name}` : ""}`,
      })),
  ];
});

const form = ref({
  employee_code: "",
  full_name: "",
  id_number: "",
  phone: "",
  email: "",
  position: "",
  department: "",
  hire_date: "",
  address: "",
  emergency_contact_name: "",
  emergency_contact_phone: "",
  status: "ACTIVE",
  user_id: "",
  notes: "",
});

const statusLabel = (value) =>
  statusOptions.value.find((option) => option.value === value)?.label || value || "—";

const statusClass = (status) => {
  if (status === "ACTIVE") return "bg-success/10 text-success border-success/40";
  if (status === "ON_LEAVE") return "bg-warning/10 text-warning border-warning/40";
  if (status === "TERMINATED") return "bg-danger/10 text-danger border-danger/40";
  return "bg-surface-raised text-muted border-line";
};

const initials = (row) => {
  const name = (row.full_name || row.employee_code || "?").trim();
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
};

const fetchEmployees = async () => {
  try {
    const res = await apiFetch("/api/employees");
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    if (!Array.isArray(payload)) throw new Error(localize("Respuesta inválida del servidor"));
    employees.value = payload;
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const fetchStaffUsers = async () => {
  if (!props.canManageUsers) return;
  try {
    const res = await apiFetch("/api/staff");
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    staffUsers.value = Array.isArray(payload) ? payload : [];
  } catch {
    staffUsers.value = [];
  }
};

const openCreate = () => {
  editing.value = null;
  form.value = {
    employee_code: "",
    full_name: "",
    id_number: "",
    phone: "",
    email: "",
    position: "",
    department: "",
    hire_date: "",
    address: "",
    emergency_contact_name: "",
    emergency_contact_phone: "",
    status: "ACTIVE",
    user_id: "",
    notes: "",
  };
  assignedStoreIds.value = [];
  editVisible.value = true;
};

const openEdit = (row) => {
  if (!props.canManage) return;
  editing.value = row;
  form.value = {
    employee_code: row.employee_code || "",
    full_name: row.full_name || "",
    id_number: row.id_number || "",
    phone: row.phone || "",
    email: row.email || "",
    position: row.position || "",
    department: row.department || "",
    hire_date: row.hire_date || "",
    address: row.address || "",
    emergency_contact_name: row.emergency_contact_name || "",
    emergency_contact_phone: row.emergency_contact_phone || "",
    status: row.status || "ACTIVE",
    user_id: row.user_id ?? "",
    notes: row.notes || "",
  };
  editVisible.value = true;
  loadStoreAccess(row);
};

const fetchStores = async () => {
  try {
    const res = await apiFetch("/api/stores", { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    stores.value = data.items || [];
  } catch {
    stores.value = [];
  }
};

const loadStoreAccess = async (row) => {
  assignedStoreIds.value = [];
  storeDrafts.value = {};
  if (!props.canManageUsers || !row?.id || !row?.user_id) return;
  try {
    const res = await apiFetch(`/api/employees/${row.id}/stores`, { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    const nextDrafts = {};
    (data.stores || []).forEach((st) => {
      if (st.assigned) {
        nextDrafts[st.id] = {
          role: st.role || "",
          permissions: Array.isArray(st.permissions) ? [...st.permissions] : [],
          roleTouched: false,
          permTouched: false,
        };
      }
    });
    storeDrafts.value = nextDrafts;
    assignedStoreIds.value = Array.isArray(data.store_ids) ? [...data.store_ids] : [];
    syncStoreDrafts();
  } catch {
    assignedStoreIds.value = [];
    storeDrafts.value = {};
  }
};

const saveEmployee = async () => {
  if (saving.value) return;
  if (!form.value.full_name.trim()) {
    showToast(localize("Indica el nombre del empleado"), "error");
    return;
  }
  saving.value = true;
  try {
    const body = {
      ...form.value,
      employee_code: form.value.employee_code.trim() || null,
      user_id: form.value.user_id === "" ? null : Number(form.value.user_id),
      hire_date: form.value.hire_date || null,
    };
    const url = editing.value ? `/api/employees/${editing.value.id}` : "/api/employees";
    const res = await apiFetch(url, {
      method: editing.value ? "PUT" : "POST",
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const saved = await res.json().catch(() => null);
    if (props.canManageUsers && saved?.id && saved?.user_id) {
      const grants = assignedStoreIds.value.map((id) => {
        const d = ensureStoreDraft(id);
        const grant = { store_id: id };
        if (d.roleTouched && d.role) grant.role = d.role;
        if (d.permTouched) grant.permissions = [...(d.permissions || [])];
        return grant;
      });
      const storesRes = await apiFetch(`/api/employees/${saved.id}/stores`, {
        method: "PUT",
        body: JSON.stringify({ store_ids: assignedStoreIds.value, stores: grants }),
      });
      if (!storesRes.ok) throw new Error(await readApiError(storesRes));
    }
    editVisible.value = false;
    await fetchEmployees();
    emit("changed");
    showToast(localize("Empleado guardado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

onMounted(fetchStores);

const removeEmployee = async () => {
  if (!editing.value || saving.value) return;
  if (!window.confirm(localize("¿Eliminar este empleado? Esta acción no se puede deshacer."))) return;
  saving.value = true;
  try {
    const res = await apiFetch(`/api/employees/${editing.value.id}`, { method: "DELETE" });
    if (!res.ok) throw new Error(await readApiError(res));
    editVisible.value = false;
    await fetchEmployees();
    emit("changed");
    showToast(localize("Empleado eliminado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

fetchEmployees();
fetchStaffUsers();
</script>
