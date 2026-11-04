<!-- src/components/StaffManagementView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-12">
    <!-- 第一层：页面大标题 -->
    <PageHeader
      :icon="ShieldCheck"
      :title="t.staff.title"
      :subtitle="t.staff.subtitle"
      variant="page"
    />

    <!-- 第二层：统一操作栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <BaseSearchInput
            v-model="staffSearchQuery"
            placeholder="Buscar usuario..."
          />
        </div>
        <BaseDateRange
          v-model:start-date="staffStartDate"
          v-model:end-date="staffEndDate"
        />
      </div>
      <div class="flex items-center gap-3 shrink-0"></div>
    </div>

    <!-- 新增员工表单 -->
    <form
      @submit.prevent="handleCreateStaff"
      class="bg-surface p-6 rounded-xl shadow-xs border border-line/80 space-y-6 transition-colors"
    >
      <h3
        class="font-bold text-sm text-primary uppercase tracking-wider flex items-center gap-2 border-b border-line pb-3"
      >
        <span></span> {{ t.staff.addTitle }}
      </h3>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
        <BaseInput
          v-model="newStaff.username"
          :label="t.staff.usernameLabel"
          :placeholder="tExt.phUsername"
          autocomplete="off"
        />

        <BaseInput
          v-model="newStaff.password"
          type="password"
          :label="t.staff.passwordLabel"
          placeholder="••••••••"
          autocomplete="new-password"
        />

        <BaseSelect
          v-model="newStaff.role"
          :label="t.staff.roleLabel"
          :options="roleOptions"
        />
      </div>

      <!-- 权限矩阵 -->
      <div class="space-y-4 pt-2">
        <label
          class="block text-xs font-bold text-primary uppercase tracking-wider flex items-center gap-2"
        >
          {{ t.staff.colPermissions }}
        </label>

        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          <div
            v-for="group in permissionGroups"
            :key="group.title"
            class="bg-surface-raised/50 border border-line/80 rounded-xl p-4 space-y-3 shadow-2xs hover:shadow-sm transition-all"
          >
            <div
              class="flex items-center justify-between border-b border-line/60 pb-2"
            >
              <span class="text-xs font-black text-primary">{{
                group.title
              }}</span>
              <button
                type="button"
                @click="toggleGroup(group.permissions)"
                class="text-[10px] text-accent dark:text-accent dark:text-accent hover:text-blue-800 dark:hover:text-blue-300 hover:underline font-bold cursor-pointer transition-colors"
              >
                {{
                  isGroupAllSelected(group.permissions)
                    ? t.common.clearAll
                    : t.common.selectAll
                }}
              </button>
            </div>
            <div class="space-y-2.5">
              <label
                v-for="p in group.permissions"
                :key="p.key"
                class="flex items-start gap-2.5 text-xs text-primary cursor-pointer select-none group"
              >
                <input
                  type="checkbox"
                  :checked="newStaff.permissions.includes(p.key)"
                  @change="(e) => handleCheckboxChange(p.key, e.target.checked)"
                  class="mt-0.5 rounded border-line-strong bg-surface text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer transition-all"
                />
                <span
                  class="font-medium group-hover:text-accent dark:text-accent dark:group-hover:text-blue-400 transition-colors leading-tight"
                  >{{ p.label }}</span
                >
              </label>
            </div>
          </div>
        </div>
      </div>

      <!-- 提交操作 -->
      <div class="flex items-center justify-between pt-4 border-t border-line">
        <div>
          <p
            v-if="errorMessage"
            class="text-xs font-semibold text-rose-600 dark:text-rose-400 dark:text-rose-400 flex items-center gap-1"
          >
            <span></span> {{ errorMessage }}
          </p>
          <p
            v-if="successMessage"
            class="text-xs font-semibold text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 flex items-center gap-1"
          >
            <span></span> {{ successMessage }}
          </p>
        </div>
        <button
          type="submit"
          class="px-6 py-3 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold text-xs shadow-sm transition-all cursor-pointer flex items-center gap-2"
        >
          {{ t.staff.createBtn }}
        </button>
      </div>
    </form>

    <!-- 员工列表 -->
    <div
      class="bg-surface rounded-xl shadow-xs border border-line/80 overflow-hidden transition-colors"
    >
      <div class="px-6 py-4 border-b border-line bg-surface-raised/50">
        <h3 class="font-bold text-sm text-primary">{{ t.staff.listTitle }}</h3>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[700px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-[11px] font-bold text-muted uppercase tracking-wider"
            >
              <th class="px-6 py-3 w-16">{{ t.staff.colId }}</th>
              <th class="px-6 py-3">{{ t.staff.colUser }}</th>
              <th class="px-6 py-3">{{ t.staff.colRole }}</th>
              <th class="px-6 py-3">{{ t.staff.colPermissions }}</th>
              <th class="px-6 py-3">{{ t.staff.colTime }}</th>
              <th class="px-6 py-3 text-right">{{ t.common.actions }}</th>
            </tr>
          </thead>
          <tbody
            class="divide-y divide-slate-100 dark:divide-slate-700 text-xs"
          >
            <tr
              v-for="s in staffList"
              :key="s.id"
              class="hover:bg-accent/10 dark:bg-accent/20 hover:bg-surface-raised/50 transition-colors"
            >
              <td class="px-6 py-4 font-mono text-muted">
                #{{ s.id }}
              </td>
              <td class="px-6 py-4 font-bold text-primary text-sm">
                {{ s.username }}
              </td>
              <td class="px-6 py-4">
                <span
                  class="px-2.5 py-1 rounded-lg font-bold text-[10px] border"
                  :class="getRoleColorClass(s.role)"
                >
                  {{ getRoleLabel(s.role) }}
                </span>
              </td>
              <td class="px-6 py-4">
                <span
                  class="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-indigo-600 dark:text-indigo-400 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-950/30 dark:bg-indigo-950/30 /30 border border-indigo-100 px-2.5 py-1 rounded-md"
                >
                  <span></span> {{ s.permissions ? s.permissions.length : 0 }}
                  {{ t.staff.permissionCount }}
                </span>
              </td>
              <td class="px-6 py-4 font-mono text-muted">{{ s.created_at }}</td>
              <td class="px-6 py-4 text-right">
                <button
                  @click="openDeleteStaffModal(s)"
                  class="px-3 py-1.5 bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 /30 hover:bg-rose-100 dark:hover:bg-rose-900/50 text-rose-600 dark:text-rose-400 dark:text-rose-400 border border-rose-100 rounded-lg font-bold transition-colors cursor-pointer"
                >
                  {{ t.common.delete }}
                </button>
              </td>
            </tr>
            <tr v-if="staffList.length === 0">
              <td
                colspan="6"
                class="px-6 py-12 text-center text-muted"
              >
                {{ t.staff.empty }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 删除确认弹窗 -->
    <ConfirmDialog
      :visible="deleteStaffModalVisible"
      overlay-class="bg-slate-900/40"
      :title="t.common.confirm"
      :message="
        targetStaffForDelete
          ? `${t.messages.confirmDeleteStaff} [${targetStaffForDelete.username}]`
          : t.messages.confirmDeleteStaff
      "
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="deleteStaffModalVisible = false"
      @confirm="confirmDeleteStaff"
    />
  </div>
</template>

<script setup>
const staffStartDate = ref("");
const staffEndDate = ref("");
const staffSearchQuery = ref("");

import BaseDateRange from "./ui/BaseDateRange.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";

import {
  Users,
  Key,
  XCircle,
  Trash2,
  Plus,
  CheckCircle2,
  ShieldCheck,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import { ref, computed, onMounted } from "vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";

import { useI18n } from "../composables/useI18n";
import { apiFetch } from "../utils/api";
import ConfirmDialog from "./ConfirmDialog.vue";
import { useNotifications } from "../composables/useNotifications";

const { t } = useI18n();
const { showSuccessModal } = useNotifications();
const staffList = ref([]);

// 局部翻译字典（补充专业性措辞）
const tExt = computed(() => {
  return {
    phUsername: "Ej: maria",
  };
});

/**
 * 权限矩阵定义：专业的行业术语映射
 */
const permissionGroups = computed(() => {
  return [
    {
      title: t.value.staff.permGroupPos || "POS & Caja",
      permissions: [
        { key: "pos:access", label: "Acceder a Caja" },
        { key: "pos:checkout", label: "Cobrar y Facturar" },
        { key: "pos:refund", label: "Procesar Devoluciones" },
        { key: "pos:hold", label: "Retener/Recuperar Pedidos" },
        { key: "pos:discount", label: "Descuentos y Cambios de Precio" },
      ],
    },
    {
      title: t.value.staff.permGroupInventory || "Inventario",
      permissions: [
        { key: "parts:view", label: "Ver Inventario" },
        { key: "parts:manage", label: "Editar Productos" },
        { key: "parts:import", label: "Importar/Exportar CSV" },
      ],
    },
    {
      title: t.value.staff.permGroupClients || "Clientes",
      permissions: [
        { key: "clients:view", label: "Ver Clientes" },
        { key: "clients:manage", label: "Editar Clientes" },
        { key: "fiado:pay", label: "Cobrar Crédito (Fiado)" },
      ],
    },
    {
      title: t.value.staff.permGroupQuotations || "Cotizaciones",
      permissions: [
        { key: "quotations:export", label: "Exportar PDF Cotizaciones" },
        { key: "procurement:view", label: "Gestión de Compras" },
      ],
    },
    {
      title: t.value.staff.permGroupFinancial || "Finanzas",
      permissions: [
        { key: "financial:view", label: "Ver Finanzas" },
        { key: "shift:report", label: "Cierre de Caja (Z)" },
        { key: "transactions:history", label: "Historial de Movimientos" },
      ],
    },
    {
      title: t.value.staff.permGroupSettings || "Sistema",
      permissions: [
        { key: "settings:manage", label: "Configuración de Empresa" },
        { key: "db:maintenance", label: "Mantenimiento de DB" },
        { key: "users:manage", label: "Gestión de Personal" },
      ],
    },
  ];
});

// 角色下拉框彻底去英文混排，采用专业名称
const roleOptions = computed(() => [
  { value: "staff", label: "Empleado" },
  { value: "cashier", label: "Cajero" },
  { value: "warehouse", label: "Almacén" },
  { value: "manager", label: "Gerente" },
]);

const getRoleLabel = (roleVal) => {
  const role = roleOptions.value.find((r) => r.value === roleVal);
  return role ? role.label : roleVal.toUpperCase();
};

const getRoleColorClass = (roleVal) => {
  if (roleVal === "cashier")
    return "bg-amber-50 dark:bg-amber-950/30 dark:bg-amber-950/30 /30 text-amber-700  border-amber-200 ";
  if (roleVal === "warehouse")
    return "bg-emerald-50 dark:bg-emerald-950/30 dark:bg-emerald-950/30 /30 text-emerald-700 dark:text-emerald-400  border-emerald-200 ";
  if (roleVal === "manager")
    return "bg-purple-50 dark:bg-purple-950/30 dark:bg-purple-950/30 /30 text-purple-700  border-purple-200 ";
  return "bg-accent/10 dark:bg-accent/20 /30 text-accent dark:text-accent dark:text-accent border-blue-200 ";
};

const newStaff = ref({
  username: "",
  password: "",
  role: "staff",
  permissions: ["pos:access", "pos:checkout", "parts:view"],
});

const errorMessage = ref("");
const successMessage = ref("");

const deleteStaffModalVisible = ref(false);
const targetStaffForDelete = ref(null);

const fetchStaff = async () => {
  try {
    const res = await apiFetch("/api/staff");
    if (res.ok) {
      staffList.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
};

const isGroupAllSelected = (groupPermissions) => {
  if (groupPermissions.length === 0) return false;
  return groupPermissions.every((p) =>
    newStaff.value.permissions.includes(p.key),
  );
};

const toggleGroup = (groupPermissions) => {
  const allSelected = isGroupAllSelected(groupPermissions);
  let currentPerms = [...newStaff.value.permissions];

  if (allSelected) {
    const keysToRemove = groupPermissions.map((p) => p.key);
    currentPerms = currentPerms.filter((k) => !keysToRemove.includes(k));
  } else {
    groupPermissions.forEach((p) => {
      if (!currentPerms.includes(p.key)) {
        currentPerms.push(p.key);
      }
    });
  }
  newStaff.value.permissions = currentPerms;
};

const handleCheckboxChange = (key, checked) => {
  let perms = [...newStaff.value.permissions];
  if (checked) {
    if (!perms.includes(key)) perms.push(key);
  } else {
    perms = perms.filter((k) => k !== key);
  }
  newStaff.value.permissions = perms;
};

const handleCreateStaff = async () => {
  errorMessage.value = "";
  successMessage.value = "";
  if (!newStaff.value.username || !newStaff.value.password) {
    errorMessage.value = t.value.messages.errorRequired;
    return;
  }

  try {
    const res = await apiFetch("/api/staff", {
      method: "POST",
      body: JSON.stringify(newStaff.value),
    });

    if (res.ok) {
      const msg = `[${newStaff.value.username}] ${t.value.messages.staffSuccessMsg}`;
      successMessage.value = msg;
      showSuccessModal(msg);
      newStaff.value = {
        username: "",
        password: "",
        role: "staff",
        permissions: ["pos:access", "pos:checkout", "parts:view"],
      };
      fetchStaff();
    } else {
      const err = await res.json();
      errorMessage.value = err.detail || t.value.common.error;
    }
  } catch (e) {
    errorMessage.value = t.value.common.error;
  }
};

const openDeleteStaffModal = (staff) => {
  targetStaffForDelete.value = staff;
  deleteStaffModalVisible.value = true;
};

const confirmDeleteStaff = async () => {
  if (!targetStaffForDelete.value) return;
  try {
    const res = await apiFetch(`/api/staff/${targetStaffForDelete.value.id}`, {
      method: "DELETE",
    });
    if (res.ok) {
      deleteStaffModalVisible.value = false;
      showSuccessModal("" + t.value.common.success);
      targetStaffForDelete.value = null;
      fetchStaff();
    } else {
      const err = await res.json();
      showSuccessModal(`${t.value.common.error}: ${err.detail || "Unknown"}`);
    }
  } catch (e) {
    console.error(e);
    showSuccessModal("" + t.value.common.error);
  }
};

onMounted(() => {
  fetchStaff();
});

// ================= 安全注入的过滤逻辑 =================
const safeFilteredList = computed(() => {
  let result = staffList.value || [];
  if (staffSearchQuery.value) {
    const q = staffSearchQuery.value.toLowerCase();
    result = result.filter((item) => {
      return item.username && item.username.toLowerCase().includes(q);
    });
  }
  if (staffStartDate.value)
    result = result.filter(
      (item) =>
        item.created_at && item.created_at.slice(0, 10) >= staffStartDate.value,
    );
  if (staffEndDate.value)
    result = result.filter(
      (item) =>
        item.created_at && item.created_at.slice(0, 10) <= staffEndDate.value,
    );
  return result;
});
// ====================================================
</script>
