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
            :placeholder="$tv('Buscar usuario...')"
          />
        </div>
      </div>
      <div class="flex items-center gap-3 shrink-0">
        <button
          @click="openDrawer('create')"
          class="px-4 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold text-xs shadow-sm transition-all flex items-center gap-2 cursor-pointer"
        >
          <span class="text-base leading-none">+</span> {{ $tv('Nuevo Empleado') }} </button>
      </div>
    </div>


    <!-- 抽屉式新增/编辑表单 -->
    <!-- 透明遮罩：点击空白处关闭抽屉 -->
    <div
      v-if="drawerVisible"
      @click="drawerVisible = false"
      class="fixed inset-0 z-[80]"
    ></div>

    <SideDrawer
      :overlay="false"
      :visible="drawerVisible"
      :title="drawerMode === 'create' ? $tv('Nuevo Empleado') : $tv('Editar Empleado')"
      @close="drawerVisible = false"
    >
      <form id="staff-form" @submit.prevent="handleSubmitStaff" class="p-6 space-y-8">
        
        <!-- 基础信息区 -->
        <div class="space-y-4">
          <h4 class="text-xs font-black text-primary uppercase tracking-wider border-b border-line pb-2">{{ $tv("Información Básica") }}</h4>
          <div class="grid grid-cols-1 gap-4">
            <BaseInput
              v-model="newStaff.username"
              :disabled="drawerMode === 'edit'"
              :label="t.staff.usernameLabel"
              placeholder="Ej: maria"
              autocomplete="off"
            />
            <BaseInput
              v-model="newStaff.password"
              type="password"
              :label="drawerMode === 'edit' ? $tv('Nueva Contraseña (opcional)') : t.staff.passwordLabel"
              placeholder="••••••••"
              autocomplete="new-password"
            />
            <BaseSelect
              v-model="newStaff.role"
              :label="t.staff.roleLabel"
              :options="roleOptions"
            />
          </div>
        </div>

        <!-- 权限矩阵区 -->
        <div class="space-y-4">
          <h4 class="text-xs font-black text-primary uppercase tracking-wider border-b border-line pb-2">Permisos</h4>
          <div class="grid grid-cols-1 gap-4">
            <div
              v-for="group in permissionGroups"
              :key="group.title"
              class="bg-surface-raised/40 border border-line/80 rounded-xl p-4 space-y-3"
            >
              <div class="flex items-center justify-between border-b border-line/60 pb-2">
                <span class="text-xs font-black text-primary">{{ group.title }}</span>
                <button
                  type="button"
                  @click="toggleGroup(group.permissions)"
                  class="text-[10px] text-accent hover:text-accent-hover hover:underline font-bold transition-colors"
                >
                  {{ isGroupAllSelected(group.permissions) ? t.common.clearAll : t.common.selectAll }}
                </button>
              </div>
              <div class="space-y-2">
                <label
                  v-for="p in group.permissions"
                  :key="p.key"
                  class="flex items-start gap-3 text-xs text-primary cursor-pointer select-none group"
                >
                  <input
                    type="checkbox"
                    :checked="newStaff.permissions.includes(p.key)"
                    @change="(e) => handleCheckboxChange(p.key, e.target.checked)"
                    class="mt-0.5 rounded border-line-strong bg-surface text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                  />
                  <span class="font-medium group-hover:text-accent transition-colors leading-tight">{{ p.label }}</span>
                </label>
              </div>
            </div>
          </div>
        </div>
        

      </form>

      <template #footer>
        <div class="p-4 border-t border-line bg-surface shrink-0 flex gap-3">
          <button
            type="button"
            @click="drawerVisible = false"
            class="flex-1 py-2.5 bg-surface-raised hover:bg-surface-muted text-secondary rounded-xl font-bold text-xs transition-colors"
          >
            {{ t.common.cancel || $tv('Cancelar') }}
          </button>
          <button
            type="submit"
            form="staff-form"
            :disabled="isSubmittingStaff"
            class="flex-1 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold text-xs shadow-sm transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-70 disabled:cursor-not-allowed"
          >
            <div v-if="isSubmittingStaff" class="w-3.5 h-3.5 border-2 border-white/40 border-t-white rounded-full animate-spin"></div>
            {{ drawerMode === 'create' ? $tv("Crear Empleado") : $tv("Guardar Cambios") }}
          </button>
        </div>
      </template>
    </SideDrawer>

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
                  class="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-indigo-600 dark:text-indigo-400 dark:text-indigo-400 bg-indigo-500/10 dark:bg-indigo-950/30 /30 border border-indigo-100 px-2.5 py-1 rounded-md"
                >
                  <span></span> {{ s.permissions ? s.permissions.length : 0 }}
                  {{ t.staff.permissionCount }}
                </span>
              </td>
              <td class="px-6 py-4 font-mono text-muted">{{ s.created_at }}</td>
              <td class="px-6 py-4 text-right">
                <div class="flex items-center justify-end gap-2">
                  <button
                    @click.stop="openDrawer('edit', s)"
                    class="px-3 py-1.5 bg-blue-500/10 dark:bg-blue-950/30 hover:bg-blue-100 dark:hover:bg-blue-900/50 text-blue-600 dark:text-blue-400 border border-blue-100 rounded-lg font-bold transition-colors cursor-pointer"
                  > {{ $tv('Editar') }} </button>
                  <button
                    @click.stop="openDeleteStaffModal(s)"
                    class="px-3 py-1.5 bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 dark:hover:bg-rose-900/50 text-rose-600 dark:text-rose-400 border border-rose-100 rounded-lg font-bold transition-colors cursor-pointer"
                  >
                    {{ t.common.delete }}
                  </button>
                </div>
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
import SideDrawer from "./SideDrawer.vue";

import { ref, computed, onMounted, onUnmounted } from "vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";

import { useI18n, localize } from "../composables/useI18n";
import { apiFetch, readApiError } from "../utils/api";
import ConfirmDialog from "./ConfirmDialog.vue";
import { useNotifications } from "../composables/useNotifications";

const { t } = useI18n();
const { showToast } = useNotifications();
const staffList = ref([]);

// 局部翻译字典（补充专业性措辞）
const tExt = computed(() => {
  return localize({
    phUsername: "Ej: maria",
  });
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
        { key: "pos:refund", label: localize("Procesar descargas de inventario") },
        { key: "pos:hold", label: localize("Retener/Recuperar Pedidos") },
        { key: "pos:discount", label: localize("Descuentos y Cambios de Precio") },
      ],
    },
    {
      title: t.value.staff.permGroupInventory || "Inventario",
      permissions: [
        { key: "parts:view", label: localize("Ver Inventario") },
        { key: "parts:manage", label: localize("Editar Productos") },
        { key: "parts:import", label: "Importar/Exportar CSV" },
      ],
    },
    {
      title: t.value.staff.permGroupClients || "Clientes",
      permissions: [
        { key: "clients:view", label: localize("Ver Clientes") },
        { key: "clients:manage", label: localize("Editar Clientes") },
        { key: "fiado:pay", label: localize("Cobrar Crédito (Fiado)") },
      ],
    },
    {
      title: t.value.staff.permGroupQuotations || "Cotizaciones",
      permissions: [
        { key: "quotations:export", label: "Exportar PDF Cotizaciones" },
        { key: "procurement:view", label: localize("Gestión de Compras") },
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
        { key: "settings:manage", label: localize("Configuración de Empresa") },
        { key: "db:maintenance", label: "Mantenimiento de DB" },
        { key: "users:manage", label: localize("Gestión de Personal") },
      ],
    },
  ];
});

// 角色下拉框彻底去英文混排，采用专业名称
const roleOptions = computed(() => [
  { value: "staff", label: "Empleado" },
  { value: "cashier", label: "Cajero" },
  { value: "warehouse", label: localize("Almacén") },
  { value: "manager", label: "Gerente" },
]);

const getRoleLabel = (roleVal) => {
  const role = roleOptions.value.find((r) => r.value === roleVal);
  return role ? role.label : roleVal.toUpperCase();
};

const getRoleColorClass = (roleVal) => {
  if (roleVal === "cashier")
    return "bg-amber-500/10 dark:bg-amber-950/30 /30 text-amber-700 dark:text-amber-400  border-transparent ";
  if (roleVal === "warehouse")
    return "bg-emerald-500/10 dark:bg-emerald-950/30 /30 text-emerald-700 dark:text-emerald-400  border-transparent ";
  if (roleVal === "manager")
    return "bg-purple-500/10 dark:bg-purple-950/30 /30 text-purple-700 dark:text-purple-400  border-transparent ";
  return "bg-accent/10 dark:bg-accent/20 /30 text-accent dark:text-accent dark:text-accent border-transparent ";
};

const newStaff = ref({
  username: "",
  password: "",
  role: "staff",
  permissions: ["pos:access", "pos:checkout", "parts:view"],
});

const drawerVisible = ref(false);
const drawerMode = ref("create");
const editingStaffId = ref(null);

onUnmounted(() => {
  window.removeEventListener('keydown', handleEsc);
});

const openDrawer = (mode, staff = null) => {
  console.log("openDrawer triggered:", mode, staff); // 调试日志
  drawerMode.value = mode;
  if (mode === 'create') {
    newStaff.value = {
      username: "",
      password: "",
      role: "staff",
      permissions: ["pos:access", "pos:checkout", "parts:view"],
    };
    editingStaffId.value = null;
  } else {
    newStaff.value = {
      username: staff.username,
      password: "", // 编辑时密码留空代表不修改
      role: staff.role,
      permissions: [...(staff.permissions || [])],
    };
    editingStaffId.value = staff.id;
  }
  drawerVisible.value = true;
};

const isSubmittingStaff = ref(false);

const handleSubmitStaff = async () => {
  if (isSubmittingStaff.value) return;
  
  // 前端拦截：基础校验 (必须在开启 loading 前)
  const uname = newStaff.value.username?.trim();
  const pword = newStaff.value.password;
  
  if (!uname) {
    showToast(t.staff_extra.usernameRequired, "error");
    return;
  }
  if (drawerMode.value === 'create' && !pword) {
    showToast(t.staff_extra.passwordRequired, "error");
    return;
  }
  
  isSubmittingStaff.value = true;
  try {
    const url = drawerMode.value === 'create' 
      ? '/api/staff' 
      : `/api/staff/${editingStaffId.value}`;
      
    const method = drawerMode.value === 'create' ? 'POST' : 'PUT';
    
    // 构建纯净的 payload（防止 Vue Proxy 干扰 JSON.stringify）
    const payload = {
      username: uname,
      role: newStaff.value.role || "staff",
      permissions: Array.isArray(newStaff.value.permissions) ? [...newStaff.value.permissions] : [],
    };
    // 只有在编辑模式下且用户确实输入了新密码时，才将 password 发送给后端
    if (pword) {
      payload.password = pword;
    }

    const res = await apiFetch(url, {
      method,
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      showToast(drawerMode.value === 'create' ? localize("Empleado creado") : localize("Empleado actualizado"), "success");
      await fetchStaff(); // 修正函数名，并加上 await 确保列表刷新完成
      setTimeout(() => { drawerVisible.value = false; }, 1000);
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(t.common_extra.connectionError, "error");
  } finally {
    isSubmittingStaff.value = false;
  }
};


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


const openDeleteStaffModal = (staff) => {
  drawerVisible.value = false; // 先关抽屉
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
      showToast(t.value.common.success, "success");
      targetStaffForDelete.value = null;
      fetchStaff();
    } else {
      showToast(`${t.value.common.error}: ${await readApiError(res)}`, "error");
    }
  } catch (e) {
    console.error(e);
    showToast(t.value.common.error, "error");
  }
};

const handleEsc = (e) => {
  if (e.key === 'Escape' && drawerVisible.value) {
    drawerVisible.value = false;
  }
};

onMounted(() => {
  window.addEventListener('keydown', handleEsc);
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
