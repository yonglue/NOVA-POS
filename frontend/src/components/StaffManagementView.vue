<!-- src/components/StaffManagementView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-12">
    <!-- 第一层：页面大标题 -->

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
        <AppButton variant="primary" size="md" :icon="Plus" write-action @click="openDrawer('create')">{{ $tv('Nuevo Empleado') }}</AppButton>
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
              :placeholder="$tv('Ej: maria')"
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
              @change="handleRoleChange"
            />
            <p class="text-[11px] leading-relaxed text-muted -mt-2">
              {{ localize("La plantilla del puesto se aplica automáticamente; puede ajustar las excepciones abajo.") }}
            </p>
          </div>
        </div>

        <!-- 权限矩阵区 -->
        <div class="space-y-4">
          <h4 class="text-xs font-black text-primary uppercase tracking-wider border-b border-line pb-2">{{ $tv('Permisos') }}</h4>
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
                    class="mt-0.5 h-4 w-4 shrink-0 cursor-pointer"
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
          <AppButton
            type="button"
            variant="secondary"
            size="md"
            class="flex-1"
            @click="drawerVisible = false"
          >
            {{ t.common.cancel || $tv('Cancelar') }}
          </AppButton>
          <AppButton
            type="submit"
            form="staff-form"
            variant="primary"
            size="md"
            class="flex-1"
            write-action
            :loading="isSubmittingStaff"
          >
            <div v-if="isSubmittingStaff" class="w-3.5 h-3.5 border-2 border-white/40 border-t-white rounded-full animate-spin"></div>
            {{ drawerMode === 'create' ? $tv("Crear Empleado") : $tv("Guardar Cambios") }}
          </AppButton>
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
      <BaseTable
        :columns="staffColumns"
        :data="safeFilteredList"
        embedded
        min-width="min-w-[700px]"
        :empty-text="t.staff.empty"
        :empty-icon="Users"
      >
        <template #cell-id="{ row: s }">
          <span class="font-mono text-xs text-muted">#{{ s.id }}</span>
        </template>

        <template #cell-username="{ row: s }">
          <span class="font-bold text-primary">{{ s.username }}</span>
        </template>

        <template #cell-role="{ row: s }">
          <span
            class="whitespace-nowrap px-2 py-0.5 rounded-sm font-bold text-[11px] border"
            :class="getRoleColorClass(s.role)"
          >{{ getRoleLabel(s.role) }}</span>
        </template>

        <template #cell-permissions="{ row: s }">
          <span
            class="whitespace-nowrap inline-flex items-center gap-1 px-2 py-0.5 rounded-sm border border-accent/25 bg-accent/10 text-[11px] font-mono font-semibold text-accent"
          >
            {{ s.permissions ? s.permissions.length : 0 }} {{ t.staff.permissionCount }}
          </span>
        </template>

        <template #cell-created_at="{ row: s }">
          <span class="font-mono text-xs text-muted">{{ s.created_at }}</span>
        </template>

        <template #cell-actions="{ row: s }">
          <div class="flex items-center justify-end gap-1.5">
            <AppButton size="xs" variant="secondary" write-action @click.stop="openDrawer('edit', s)">
              {{ $tv('Editar') }}
            </AppButton>
            <AppButton
              size="xs"
              variant="danger-soft"
              write-action
              @click.stop="openDeleteStaffModal(s)"
            >
              {{ t.common.delete }}
            </AppButton>
          </div>
        </template>
      </BaseTable>
    </div>

    <!-- 删除确认弹窗 -->
    <ConfirmDialog
      write-action
      :visible="deleteStaffModalVisible"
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
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";

import {
  Users,
  Key,
  XCircle,
  Trash2,
  Plus,
  CheckCircle2,
  ShieldCheck,
  X,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";
import SideDrawer from "./SideDrawer.vue";

import { ref, computed, onMounted, onUnmounted } from "vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";

import { useI18n, localize } from "../composables/useI18n";
import { ROLE_TEMPLATES, expandLegacyPermissions } from "../utils/staffPermissions";
import { apiFetch, readApiError } from "../utils/api";
import ConfirmDialog from "./ConfirmDialog.vue";
import { useNotifications } from "../composables/useNotifications";

const { t } = useI18n();

const staffColumns = computed(() => [
  { key: "id", label: t.value.staff.colId, headerClass: "px-3 w-16", cellClass: "px-3" },
  { key: "username", label: t.value.staff.colUser, headerClass: "px-3", cellClass: "px-3" },
  { key: "role", label: t.value.staff.colRole, headerClass: "px-3", cellClass: "px-3" },
  { key: "permissions", label: t.value.staff.colPermissions, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { key: "created_at", label: t.value.staff.colTime, headerClass: "px-3", cellClass: "px-3" },
  { stickyRight: true, key: "actions", label: t.value.common.actions, align: "right", headerClass: "px-3", cellClass: "px-3" },
]);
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
      title: t.value.staff.permGroupPos || "Facturación y Caja",
      permissions: [
        { key: "pos:access", label: localize("Acceder a Facturación") },
        { key: "pos:checkout", label: localize("Cobrar y Facturar") },
        { key: "pos:refund", label: localize("Procesar devoluciones y reembolsos") },
        { key: "pos:hold", label: localize("Retener y recuperar pedidos") },
        { key: "pos:discount", label: localize("Aplicar descuentos y cambios de precio") },
      ],
    },
    {
      title: t.value.staff.permGroupInventory || "Inventario",
      permissions: [
        { key: "parts:view", label: localize("Ver inventario") },
        { key: "parts:manage", label: localize("Editar productos y precios") },
        { key: "parts:stock_adjust", label: localize("Ajustar stock y movimientos") },
        { key: "parts:import", label: localize("Importar y exportar CSV") },
      ],
    },
    {
      title: t.value.staff.permGroupClients || "Clientes",
      permissions: [
        { key: "clients:view", label: localize("Ver clientes") },
        { key: "clients:manage", label: localize("Editar clientes") },
        { key: "fiado:pay", label: localize("Cobrar crédito (fiado)") },
      ],
    },
    {
      title: localize("Compras"),
      permissions: [
        { key: "procurement:view", label: localize("Ver compras y proveedores") },
        { key: "procurement:create", label: localize("Crear órdenes de compra") },
        { key: "procurement:receive", label: localize("Recibir mercancía") },
        { key: "procurement:cancel", label: localize("Anular órdenes de compra") },
        { key: "procurement:pay", label: localize("Pagar proveedores") },
        { key: "procurement:suppliers", label: localize("Crear y editar proveedores") },
      ],
    },
    {
      title: t.value.staff.permGroupQuotations || "Cotizaciones",
      permissions: [
        { key: "quotations:export", label: localize("Exportar cotizaciones en PDF") },
      ],
    },
    {
      title: t.value.staff.permGroupFinancial || "Finanzas",
      permissions: [
        { key: "financial:view", label: localize("Ver finanzas") },
        { key: "financial:manage", label: localize("Gestionar gastos") },
        { key: "shift:report", label: localize("Cierre de caja (Z)") },
        { key: "transactions:history", label: localize("Historial de movimientos") },
      ],
    },
    {
      title: localize("Datos sensibles"),
      permissions: [
        { key: "data:cost_view", label: localize("Ver costos y precios de compra") },
        { key: "data:profit_view", label: localize("Ver ganancias y utilidad") },
      ],
    },
    {
      title: t.value.staff.permGroupSettings || "Sistema",
      permissions: [
        { key: "settings:manage", label: localize("Configuración de empresa") },
        { key: "settings:rate_manage", label: localize("Actualizar tasa BCV") },
        { key: "db:maintenance", label: localize("Mantenimiento de base de datos") },
        { key: "users:manage", label: localize("Gestión de personal") },
      ],
    },
  ];
});

// 角色下拉框彻底去英文混排，采用专业名称
const roleOptions = computed(() => [
  { value: "staff", label: localize("Empleado") },
  { value: "cashier", label: localize("Cajero") },
  { value: "warehouse", label: localize("Almacén") },
  { value: "manager", label: localize("Gerente") },
  { value: "accountant", label: localize("Contador") },
]);

const getRoleLabel = (roleVal) => {
  const role = roleOptions.value.find((r) => r.value === roleVal);
  if (role) return role.label;
  const fallback = {
    super_admin: localize("Superadministrador"),
    admin: localize("Administrador"),
  };
  return fallback[roleVal] || roleVal.toUpperCase();
};

const getRoleColorClass = (roleVal) => {
  if (roleVal === "cashier")
    return "bg-warning/10 text-warning border-warning";
  if (roleVal === "warehouse")
    return "bg-success/10 text-success border-success";
  if (roleVal === "manager")
    return "bg-purple-500/10 text-purple-700 border-purple-500/20";
  if (roleVal === "accountant")
    return "bg-sky-500/10 text-sky-700 border-sky-500/20";
  return "bg-accent/10 text-accent border-accent/20";
};

const newStaff = ref({
  username: "",
  password: "",
  role: "staff",
  permissions: [...ROLE_TEMPLATES.staff],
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
      permissions: [...ROLE_TEMPLATES.staff],
    };
    editingStaffId.value = null;
  } else {
    newStaff.value = {
      username: staff.username,
      password: "", // 编辑时密码留空代表不修改
      role: staff.role,
      permissions: expandLegacyPermissions([...(staff.permissions || [])]),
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

const handleRoleChange = (role) => {
  newStaff.value.permissions = [...(ROLE_TEMPLATES[role] || ROLE_TEMPLATES.staff)];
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
