<!-- src/components/UsersView.vue -->
<!--
  用户账号管理（原 Personal / 员工页）。
  列表与页内可折叠教程并列；账号详情、新建与编辑都走居中弹窗。
  内部 key 仍是 `staff`，权限码仍是 `users:manage`，接口仍是 /api/staff。
-->
<template>
  <div :class="props.embedded ? 'space-y-6 pb-4' : 'w-full min-w-0 space-y-6'">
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
        <div class="w-44 shrink-0">
          <BaseSelect
            v-model="roleFilter"
            :options="roleOptions"
            :placeholder="$tv('Todos los roles')"
            clearable
            size="md"
          />
        </div>
        <span class="text-[11px] font-mono font-semibold text-muted">
          {{ safeFilteredList.length }} / {{ staffList.length }}
        </span>
      </div>
      <div class="flex items-center gap-3 shrink-0">
        <AppButton
          variant="primary"
          size="md"
          :icon="Plus"
          write-action
          data-testid="user-create-btn"
          @click="startCreate"
        >{{ $tv('Nuevo usuario') }}</AppButton>
      </div>
    </div>

    <div
      class="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_20rem] xl:grid-cols-[minmax(0,1fr)_22rem] gap-4 items-start"
    >
      <!-- 左：账号列表 -->
      <div
        class="bg-surface rounded-xl shadow-xs border border-line/80 overflow-hidden transition-colors"
      >
        <div
          class="px-6 py-4 border-b border-line bg-surface-raised/50 flex items-center justify-between"
        >
          <h3 class="font-bold text-sm text-primary">{{ $tv('Cuentas registradas') }}</h3>
          <span class="text-[11px] font-mono text-muted">{{ safeFilteredList.length }}</span>
        </div>
        <BaseTable
          :columns="staffColumns"
          :data="safeFilteredList"
          embedded
          row-key="id"
          min-width="min-w-[640px]"
          :is-row-active="isActiveRow"
          :empty-text="$tv('Sin usuarios registrados')"
          :empty-icon="Users"
          :row-attrs="(row) => ({ 'data-testid': `user-row-${row.id}` })"
          @row-click="selectStaff"
        >
          <template #cell-id="{ row: s }">
            <span class="font-mono text-xs text-muted">#{{ s.id }}</span>
          </template>

          <template #cell-username="{ row: s }">
            <div class="min-w-0">
              <p class="font-bold text-primary truncate">{{ s.username }}</p>
              <p v-if="s.full_name" class="text-[11px] text-muted truncate">{{ s.full_name }}</p>
            </div>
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

          <template #cell-arrow="{ row: s }">
            <div class="flex justify-end">
              <ChevronRight
                :size="16"
                class="transition-colors"
                :class="isActiveRow(s) ? 'text-accent' : 'text-faint'"
              />
            </div>
          </template>
        </BaseTable>
      </div>

      <!-- 右：教程（默认展开；改动后果的警告常显） -->
      <aside class="min-w-0 space-y-4 lg:sticky lg:top-4" data-testid="users-guide">
        <AppDisclosure default-open surface :summary="$tv('Guía rápida: cuenta → puesto → permisos')">
          <ol class="space-y-3 text-xs leading-relaxed text-muted">
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Cree la cuenta con usuario y contraseña; la ficha de empleado se genera sola.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Elija el puesto: la plantilla trae los permisos habituales y puede ajustarlos.") }}</span></li>
            <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Haga clic en una fila para abrir el detalle de la cuenta.") }}</span></li>
          </ol>

          <div class="mt-4 border-t border-line/60 pt-3">
            <p class="text-xs font-bold text-primary">{{ $tv("Qué puedes hacer") }}</p>
            <ul class="mt-2 space-y-2 text-xs leading-relaxed text-muted">
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Crear, editar y eliminar cuentas de usuario.") }}</span></li>
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Ajustar permisos por grupo y buscar por nombre de permiso.") }}</span></li>
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Abrir la ficha de empleado en Nómina para completar datos personales.") }}</span></li>
            </ul>
          </div>
        </AppDisclosure>

        <div class="rounded-xl border border-warning/20 bg-warning/10 p-4 text-xs leading-relaxed text-warning">
          {{ $tv("Los cambios de cuenta y permisos se aplican al guardar. Si el usuario está en línea, deberá volver a iniciar sesión para refrescar el menú.") }}
        </div>
      </aside>
    </div>

    <!-- 账号详情：居中弹窗；页面右栏保留可折叠教程 -->
    <BaseModal
      :visible="detailModalVisible"
      :title="selectedStaff ? $tv('Detalle de la cuenta') : $tv('Cuenta de usuario')"
      size="2xl"
      body-class="p-0"
      panel-class="max-h-[92vh]"
      @close="detailModalVisible = false"
    >
      <div
        v-if="selectedStaff"
        data-testid="user-detail-panel"
        class="grid grid-cols-1 lg:grid-cols-[34rem_minmax(0,1fr)] lg:divide-x lg:divide-line"
      >
        <div class="divide-y divide-line custom-scrollbar lg:max-h-[calc(92vh-9rem)] lg:overflow-y-auto">
          <div class="px-5 py-3 flex items-start gap-3">
            <div class="w-11 h-11 shrink-0 rounded-full bg-accent/10 border border-accent/25 flex items-center justify-center text-base font-black text-accent uppercase">
              {{ initialOf(selectedStaff.full_name || selectedStaff.username) }}
            </div>
            <div class="min-w-0">
              <p class="text-base font-black text-primary truncate">
                {{ selectedStaff.full_name || selectedStaff.username }}
              </p>
              <p class="text-[11px] font-mono text-muted truncate">@{{ selectedStaff.username }}</p>
              <div class="mt-1 flex flex-wrap items-center gap-2">
                <span class="whitespace-nowrap px-2 py-0.5 rounded-sm font-bold text-[11px] border" :class="getRoleColorClass(selectedStaff.role)">
                  {{ getRoleLabel(selectedStaff.role) }}
                </span>
                <span class="text-[11px] font-mono text-muted">ID #{{ selectedStaff.id }}</span>
              </div>
            </div>
          </div>

          <div class="px-5 py-4">
            <h4 class="text-[10px] font-black text-primary uppercase tracking-wider pb-2">
              {{ $tv("Información de la cuenta") }}
            </h4>
            <div>
              <div class="flex items-baseline justify-between gap-3 py-1 border-b border-line/60">
                <span class="text-[11px] font-semibold text-muted">{{ $tv("Rol") }}</span>
                <span class="text-xs font-bold text-primary text-right">{{ getRoleLabel(selectedStaff.role) }}</span>
              </div>
              <div class="flex items-baseline justify-between gap-3 py-1 border-b border-line/60">
                <span class="text-[11px] font-semibold text-muted">{{ $tv("Creado") }}</span>
                <span class="text-xs font-mono text-primary text-right">{{ selectedStaff.created_at || '—' }}</span>
              </div>
              <div class="flex items-baseline justify-between gap-3 py-1 border-b border-line/60">
                <span class="text-[11px] font-semibold text-muted">{{ $tv("Permisos") }}</span>
                <span class="text-xs font-mono text-primary text-right">
                  {{ selectedStaff.permissions ? selectedStaff.permissions.length : 0 }}
                  {{ t.staff.permissionCount }}
                </span>
              </div>
              <div class="flex items-baseline justify-between gap-3 py-1">
                <span class="text-[11px] font-semibold text-muted">{{ $tv("Estado") }}</span>
                <span class="inline-flex items-center gap-1 text-[11px] font-bold text-success">
                  <CheckCircle2 :size="12" />{{ $tv("Activo") }}
                </span>
              </div>
            </div>
          </div>

          <div v-if="canSeeProfile" class="px-5 py-4">
            <div class="flex items-center justify-between gap-3 pb-1.5">
              <h4 class="text-[10px] font-black text-primary uppercase tracking-wider">
                {{ $tv("Datos del empleado") }}
              </h4>
              <button
                v-if="canManageEmployees"
                type="button"
                class="shrink-0 whitespace-nowrap text-[10px] font-bold text-accent hover:underline"
                data-testid="user-manage-employees-btn"
                @click="goToEmployees"
              >{{ $tv("Gestionar en Empleados") }}</button>
            </div>
            <p v-if="!hasProfileData" class="text-[11px] text-muted py-2">
              {{ $tv("Sin datos personales registrados") }}
            </p>
            <div v-else>
              <div
                v-for="row in profileRows"
                :key="row.label"
                class="flex items-baseline justify-between gap-3 py-0.5 border-b border-line/60 last:border-b-0"
              >
                <span class="text-[11px] font-semibold text-muted shrink-0">{{ row.label }}</span>
                <span class="text-xs text-primary text-right break-words">{{ row.value }}</span>
              </div>
            </div>
          </div>
        </div>

        <div class="px-5 py-4 custom-scrollbar lg:max-h-[calc(92vh-9rem)] lg:overflow-y-auto">
          <h4 class="text-[10px] font-black text-primary uppercase tracking-wider pb-2">
            {{ $tv("Permisos asignados") }}
          </h4>
          <p v-if="grantedGroups.length === 0" class="text-[11px] text-muted py-2">
            {{ $tv("Sin permisos asignados") }}
          </p>
          <div v-else class="space-y-3">
            <div v-for="g in grantedGroups" :key="g.title" class="space-y-1.5">
              <p class="text-[10px] font-black text-secondary uppercase tracking-wider">{{ g.title }}</p>
              <div class="flex flex-wrap gap-1">
                <span v-for="p in g.items" :key="p.key" class="px-1.5 py-0.5 rounded border border-accent/20 bg-accent/10 text-[10px] font-semibold text-accent">
                  {{ p.label }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="flex w-full items-center justify-between gap-3">
          <AppButton variant="ghost" size="md" @click="detailModalVisible = false">{{ $tv('Cerrar') }}</AppButton>
          <div class="flex items-center gap-2">
            <AppButton variant="secondary" size="md" :icon="Pencil" write-action data-testid="user-edit-btn" @click="startEdit">
              {{ t.common.edit }}
            </AppButton>
            <AppButton variant="danger-soft" size="md" :icon="Trash2" write-action data-testid="user-delete-btn" @click="openDeleteStaffModal(selectedStaff)">
              {{ t.common.delete }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 新建 / 编辑：居中两栏弹窗 -->
    <BaseModal
      :visible="formVisible"
      :title="isCreate ? $tv('Nuevo usuario') : $tv('Editar usuario')"
      size="2xl"
      body-class="p-0"
      panel-class="max-h-[92vh]"
      data-testid="user-form-modal"
      @close="requestCloseForm"
    >
      <div class="grid grid-cols-1 lg:grid-cols-[24rem_minmax(0,1fr)] lg:divide-x lg:divide-line">
        <!-- 左：账号 + 员工档案 -->
        <div class="px-6 py-5 space-y-6 lg:max-h-[calc(92vh-9rem)] lg:overflow-y-auto">
          <section class="space-y-3">
            <h4 class="text-[10px] font-black text-primary uppercase tracking-wider border-b border-line pb-2">
              {{ $tv('Cuenta') }}
            </h4>
            <div class="relative">
              <BaseInput
                v-model="draft.username"
                :disabled="!isCreate"
                :label="t.staff.usernameLabel"
                :placeholder="$tv('Ej: maria')"
                :error="usernameError"
                autocomplete="off"
                data-testid="user-username-input"
                @blur="validateUsername"
              />
            </div>
            <div class="relative">
              <BaseInput
                v-model="draft.password"
                :type="showPassword ? 'text' : 'password'"
                :label="isCreate ? t.staff.passwordLabel : $tv('Nueva Contraseña (opcional)')"
                :placeholder="isCreate ? $tv('Mín. 8 caracteres') : $tv('Dejar vacío para no cambiar')"
                :hint="
                  isCreate
                    ? $tv('Mínimo 8 caracteres. Debe repetirse abajo para confirmar.')
                    : $tv('Solo se cambia si escribes una nueva.')
                "
                autocomplete="new-password"
                data-testid="user-password-input"
                @keydown.enter.prevent
                @blur="validatePassword"
              />
              <button
                type="button"
                class="absolute right-3 top-8 p-1 rounded text-muted hover:text-primary"
                :aria-label="showPassword ? $tv('Ocultar contraseña') : $tv('Mostrar contraseña')"
                @click="showPassword = !showPassword"
              >
                <EyeOff v-if="showPassword" :size="15" />
                <Eye v-else :size="15" />
              </button>
            </div>
            <BaseInput
              v-if="isCreate"
              v-model="draft.passwordConfirm"
              type="password"
              :label="$tv('Confirmar contraseña')"
              placeholder="••••••••"
              :hint="$tv('Debe coincidir con la contraseña de arriba.')"
              :error="passwordConfirmError"
              data-testid="user-password-confirm"
              autocomplete="new-password"
              @keydown.enter.prevent
              @blur="validatePassword"
            />
            <BaseSelect
              v-model="draft.role"
              data-testid="user-role-select"
              :label="t.staff.roleLabel"
              :options="roleOptions"
              @change="handleRoleChange"
            />
            <p class="text-[11px] leading-relaxed text-muted">
              {{ $tv('La plantilla del puesto se aplica automáticamente; puedes ajustar las excepciones a la derecha.') }}
            </p>
          </section>

          <section v-if="canSeeProfile" class="space-y-3">
            <div class="flex items-center justify-between gap-3 border-b border-line pb-2">
              <h4 class="text-[10px] font-black text-primary uppercase tracking-wider">
                {{ $tv('Datos del empleado') }}
              </h4>
              <span class="text-[10px] font-mono text-muted">{{ $tv('Nómina → Empleados') }}</span>
            </div>

            <p v-if="isCreate" class="rounded-xl border border-line bg-surface-raised/50 px-3 py-2.5 text-[11px] leading-relaxed text-muted">
              {{ $tv('Al crear la cuenta se genera automáticamente su ficha de empleado. Los datos personales se completan en Nómina → Empleados.') }}
            </p>

            <template v-else>
              <div v-if="hasProfileData" class="grid grid-cols-2 gap-x-4 gap-y-2 rounded-xl border border-line bg-surface-raised/50 p-3">
                <div v-for="row in profileRows" :key="row.label" class="min-w-0">
                  <p class="text-[10px] font-bold text-muted">{{ row.label }}</p>
                  <p class="mt-0.5 truncate text-[11px] text-primary" :title="row.value">{{ row.value }}</p>
                </div>
              </div>
              <p v-else class="rounded-xl border border-line bg-surface-raised/50 px-3 py-2.5 text-[11px] leading-relaxed text-muted">
                {{ $tv('Sin datos personales registrados. Complétalos en Nómina → Empleados.') }}
              </p>
              <button
                v-if="canManageEmployees"
                type="button"
                class="w-full rounded-lg border border-accent/30 bg-accent/10 px-3 py-2 text-[11px] font-bold text-accent transition-colors hover:bg-accent/15"
                data-testid="user-open-employee-btn"
                @click="goToEmployees"
              >{{ $tv('Abrir ficha en Empleados') }}</button>
            </template>
          </section>
        </div>

        <!-- 右：权限矩阵 -->
        <div class="px-6 py-5 flex flex-col min-h-0 lg:max-h-[calc(92vh-9rem)]">
          <div class="shrink-0 space-y-3 pb-3 border-b border-line">
            <div class="flex items-center justify-between gap-3">
              <h4 class="text-[10px] font-black text-primary uppercase tracking-wider">
                {{ $tv('Permisos') }}
              </h4>
              <span data-testid="user-perm-count" class="text-[10px] font-mono font-bold text-accent">
                {{ draft.permissions.length }} / {{ totalPermissionCount }}
              </span>
            </div>
            <div class="flex items-center gap-2">
              <div class="flex-1 min-w-0">
                <BaseSearchInput
                  v-model="permSearch"
                  :placeholder="$tv('Buscar permiso...')"
                  data-testid="user-perm-search"
                />
              </div>
              <button
                type="button"
                class="shrink-0 px-2.5 py-2 rounded-lg border text-[11px] font-bold transition-colors"
                :class="onlySelected
                  ? 'border-accent/40 bg-accent/10 text-accent'
                  : 'border-line bg-surface text-muted hover:text-primary'"
                @click="onlySelected = !onlySelected"
              >{{ $tv('Solo seleccionados') }}</button>
            </div>
            <div class="flex items-center justify-between gap-3">
              <p class="text-[11px] text-muted">
                {{ $tv('Plantilla') }}: <span class="font-bold text-secondary">{{ getRoleLabel(appliedRole) }}</span>
                <span v-if="permissionsModified" class="ml-1 text-warning font-bold">· {{ $tv('ajustada manualmente') }}</span>
              </p>
              <button
                type="button"
                class="text-[11px] font-bold text-accent hover:underline"
                @click="resetToTemplate"
              >{{ $tv('Restablecer plantilla') }}</button>
            </div>
          </div>

          <div class="flex-1 min-h-0 overflow-y-auto py-3 space-y-3">
            <p v-if="visiblePermissionGroups.length === 0" class="text-xs text-muted py-6 text-center">
              {{ $tv('Ningún permiso coincide con el filtro') }}
            </p>
            <div
              v-for="group in visiblePermissionGroups"
              :key="group.title"
              class="bg-surface-raised/40 border border-line/80 rounded-xl p-3 space-y-2"
            >
              <div class="flex items-center justify-between border-b border-line/60 pb-1.5 gap-3">
                <span class="text-[11px] font-black text-primary truncate">{{ group.title }}</span>
                <div class="flex items-center gap-2 shrink-0">
                  <span class="text-[10px] font-mono text-muted">{{ groupSelectedCount(group) }}/{{ group.permissions.length }}</span>
                  <button
                    type="button"
                    class="text-[10px] text-accent hover:underline font-bold transition-colors"
                    @click="toggleGroup(group.permissions)"
                  >
                    {{ isGroupAllSelected(group.permissions) ? t.common.clearAll : t.common.selectAll }}
                  </button>
                </div>
              </div>
              <div class="space-y-1.5">
                <label
                  v-for="p in group.permissions"
                  :key="p.key"
                  class="flex items-start gap-2.5 text-xs text-primary cursor-pointer select-none group"
                >
                  <input
                    type="checkbox"
                    :data-testid="`user-perm-${p.key.replace(':', '-')}`"
                    :checked="draft.permissions.includes(p.key)"
                    class="mt-0.5 h-4 w-4 shrink-0 cursor-pointer"
                    @change="(e) => handleCheckboxChange(p.key, e.target.checked)"
                  />
                  <span class="font-medium group-hover:text-accent transition-colors leading-tight">{{ p.label }}</span>
                </label>
              </div>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="flex items-center justify-between gap-3 w-full">
          <p class="text-[11px] text-muted hidden lg:block">
            {{ isCreate ? $tv('Se crea la cuenta y su ficha de empleado.') : $tv('Los cambios de cuenta y permisos se aplican al guardar.') }}
          </p>
          <div class="flex items-center gap-3 ml-auto">
            <AppButton type="button" variant="secondary" size="md" @click="requestCloseForm">
              {{ t.common.cancel }}
            </AppButton>
            <AppButton
              type="button"
              variant="primary"
              size="md"
              write-action
              data-testid="user-save-btn"
              :loading="isSubmitting"
              @click="submitStaff"
            >
              {{ isCreate ? $tv('Crear usuario') : $tv('Guardar cambios') }}
            </AppButton>
          </div>
        </div>
      </template>
    </BaseModal>

    <!-- 关闭脏表单确认 -->
    <ConfirmDialog
      :visible="discardVisible"
      :title="t.common.confirm"
      :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Descartar')"
      @cancel="discardVisible = false"
      @confirm="discardAndClose"
    />

    <!-- 角色切换确认 -->
    <ConfirmDialog
      :visible="roleChangeVisible"
      :title="t.common.confirm"
      :message="$tv('Cambiar el puesto reemplaza los permisos ajustados manualmente. ¿Continuar?')"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Reemplazar permisos')"
      @cancel="cancelRoleChange"
      @confirm="confirmRoleChange"
    />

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
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppDisclosure from "./ui/AppDisclosure.vue";
import ConfirmDialog from "./ConfirmDialog.vue";

import {
  Users,
  Plus,
  Pencil,
  Trash2,
  ChevronRight,
  CheckCircle2,
  Eye,
  EyeOff,
} from "lucide-vue-next";

import { ref, computed, onMounted } from "vue";
import { useI18n, localize } from "../composables/useI18n";
import {
  ROLE_TEMPLATES,
  expandLegacyPermissions,
  filterReservedPermissions,
} from "../utils/staffPermissions";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";

/** embedded=true：作为「Sistema」页签使用，不再自带整页宽度与底边距 */
const props = defineProps({
  embedded: { type: Boolean, default: false },
});

const { t } = useI18n();
const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const emit = defineEmits(["navigate"]);

const PROFILE_KEYS = [
  "full_name",
  "id_number",
  "phone",
  "email",
  "position",
  "department",
  "hire_date",
  "address",
  "emergency_contact_name",
  "emergency_contact_phone",
  "notes",
];

const staffList = ref([]);
const staffSearchQuery = ref("");
const roleFilter = ref(null);
const selectedId = ref(null);
const detailModalVisible = ref(false);
const isSubmitting = ref(false);

const formVisible = ref(false);
const isCreate = ref(true);
const showPassword = ref(false);
const usernameError = ref("");
const passwordError = ref("");
const passwordConfirmError = ref("");
const permSearch = ref("");
const onlySelected = ref(false);
const discardVisible = ref(false);
const roleChangeVisible = ref(false);
const pendingRole = ref(null);
/** 已确认生效的岗位：BaseSelect 的 @change 触发时 v-model 已是新值，需单独记住旧值 */
const appliedRole = ref("staff");
let initialSnapshot = "";

const emptyDraft = () => ({
  username: "",
  password: "",
  passwordConfirm: "",
  role: "staff",
  permissions: [...ROLE_TEMPLATES.staff],
});

const draft = ref(emptyDraft());

const selectedStaff = computed(
  () => staffList.value.find((s) => s.id === selectedId.value) || null,
);

/** 员工档案里的个人资料只对拥有用户管理权限的账号可见。 */
const canSeeProfile = computed(() => hasPermission("users:manage"));
const canManageEmployees = computed(() => hasPermission("payroll:manage"));

const goToEmployees = () => {
  emit("navigate", { tab: "payroll", sub: "employees" });
};

const staffColumns = computed(() => [
  { key: "id", label: t.value.staff.colId, headerClass: "px-3 w-16", cellClass: "px-3" },
  { key: "username", label: t.value.staff.colUser, headerClass: "px-3", cellClass: "px-3" },
  { key: "role", label: t.value.staff.colRole, headerClass: "px-3", cellClass: "px-3" },
  { key: "permissions", label: t.value.staff.colPermissions, headerClass: "px-3", cellClass: "px-3 whitespace-nowrap" },
  { key: "created_at", label: t.value.staff.colTime, headerClass: "px-3", cellClass: "px-3" },
  { key: "arrow", label: "", headerClass: "px-2 w-10", cellClass: "px-2", align: "right" },
]);

/**
 * 权限矩阵定义：专业的行业术语映射
 */
const permissionGroups = computed(() => {
  return [
    {
      title: t.value.staff.permGroupPos || "Detal y Caja",
      permissions: [
        { key: "pos:access", label: localize("Acceder a Detal") },
        { key: "pos:checkout", label: localize("Cobrar y Facturar") },
        { key: "pos:refund", label: localize("Iniciar devoluciones (requiere aprobación admin)") },
        { key: "pos:hold", label: localize("Retener y recuperar pedidos") },
        { key: "pos:discount", label: localize("Aplicar descuentos") },
        { key: "pos:price_override", label: localize("Autorizar cambios de precio") },
        { key: "sales:history_all", label: localize("Ver historial de ventas de toda la tienda") },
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
        { key: "clients:manage", label: localize("Gestionar clientes (crear, eliminar, crédito)") },
        { key: "clients:edit", label: localize("Editar datos del cliente en caja") },
        { key: "fiado:pay", label: localize("Cobrar crédito") },
        { key: "clients:pii", label: localize("Ver teléfono, RIF y dirección del cliente en ventas") },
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
        { key: "shift:manage", label: localize("Gestionar cajas y turnos de otros usuarios") },
        { key: "transactions:history", label: localize("Historial de movimientos") },
        { key: "payroll:view", label: localize("Consultar nómina") },
        { key: "payroll:manage", label: localize("Gestionar nómina") },
        { key: "payroll:approve", label: localize("Aprobar y reabrir nómina") },
        { key: "payroll:pay", label: localize("Registrar pagos de nómina") },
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
      title: localize("Facturación fiscal"),
      permissions: [
        { key: "fiscal:manage", label: localize("Gestionar modo fiscal y terminales") },
        { key: "fiscal:manual", label: localize("Registrar facturas fiscales manualmente") },
        { key: "fiscal:internal_sale", label: localize("Emitir recibos internos (histórico, sin efecto)") },
      ],
    },
    {
      title: localize("Contabilidad"),
      permissions: [
        { key: "accounting:view", label: localize("Ver libros de IVA y retenciones") },
        { key: "accounting:manage", label: localize("Generar borradores y bloquear libros") },
        { key: "accounting:reissue", label: localize("Reemitir un libro bloqueado") },
        { key: "accounting:export", label: localize("Exportar libros en PDF, TXT o XML") },
      ],
    },
    {
      title: t.value.staff.permGroupSettings || "Sistema",
      permissions: [
        { key: "settings:manage", label: localize("Configuración de empresa") },
        { key: "settings:rate_manage", label: localize("Actualizar tasa BCV") },
        { key: "db:maintenance", label: localize("Mantenimiento de base de datos") },
        { key: "users:manage", label: localize("Gestión de usuarios") },
      ],
    },
  ];
});

const totalPermissionCount = computed(
  () => permissionGroups.value.reduce((n, g) => n + g.permissions.length, 0),
);

const permLabels = computed(() => {
  const map = {};
  for (const g of permissionGroups.value) {
    for (const p of g.permissions) map[p.key] = p.label;
  }
  return map;
});

/** 搜索 + 只看已选：右侧矩阵的可见分组 */
const visiblePermissionGroups = computed(() => {
  const q = (permSearch.value || "").trim().toLowerCase();
  return permissionGroups.value
    .map((group) => {
      const items = group.permissions.filter((p) => {
        if (onlySelected.value && !draft.value.permissions.includes(p.key)) return false;
        if (!q) return true;
        return (
          p.label.toLowerCase().includes(q) ||
          p.key.toLowerCase().includes(q)
        );
      });
      return { ...group, permissions: items };
    })
    .filter((group) => group.permissions.length > 0);
});

/** 详情只列已授予权限，按分组折叠；不在矩阵里的历史权限归到「Otros」 */
const grantedGroups = computed(() => {
  const granted = filterReservedPermissions(selectedStaff.value?.permissions || []);
  const groups = permissionGroups.value
    .map((g) => ({
      title: g.title,
      items: g.permissions.filter((p) => granted.includes(p.key)),
    }))
    .filter((g) => g.items.length > 0);

  const known = new Set(Object.keys(permLabels.value));
  const rest = granted.filter((k) => !known.has(k));
  if (rest.length > 0) {
    groups.push({
      title: localize("Otros"),
      items: rest.map((k) => ({ key: k, label: k })),
    });
  }
  return groups;
});

const hasProfileData = computed(
  () => !!selectedStaff.value && PROFILE_KEYS.some((key) => selectedStaff.value[key]),
);

const PROFILE_LABELS = {
  full_name: "Nombre completo",
  id_number: "Cédula / RIF",
  phone: "Teléfono",
  email: "Correo",
  position: "Cargo",
  department: "Departamento",
  hire_date: "Fecha de ingreso",
  address: "Dirección",
  emergency_contact_name: "Contacto de emergencia",
  emergency_contact_phone: "Teléfono de emergencia",
  notes: "Notas",
};

const profileRows = computed(() => {
  if (!selectedStaff.value) return [];
  return PROFILE_KEYS
    .filter((key) => selectedStaff.value[key])
    .map((key) => ({
      label: localize(PROFILE_LABELS[key]),
      value: selectedStaff.value[key],
    }));
});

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
    return "bg-warning/10 text-warning border-warning/40";
  if (roleVal === "warehouse")
    return "bg-success/10 text-success border-success/40";
  if (roleVal === "manager")
    return "bg-accent/10 text-accent border-accent/30";
  if (roleVal === "accountant")
    return "bg-surface-raised text-secondary border-line-strong";
  return "bg-accent/10 text-accent border-accent/20";
};

const initialOf = (name) =>
  name ? String(name).trim().charAt(0).toUpperCase() : "?";

const isActiveRow = (row) => row.id === selectedId.value;

const selectStaff = (row) => {
  selectedId.value = row.id;
  detailModalVisible.value = true;
};

// 岗位预设以后端为准：前端本地那份只在前端先跑、接口没回来时兜底。
// 两边不一致时（例如后端新加了一条 cashier 权限），以接口返回覆盖本地。
const roleTemplates = ref({ ...ROLE_TEMPLATES });

async function loadRoleTemplates() {
  try {
    const res = await apiFetch("/api/staff/role-templates");
    if (!res.ok) return;
    const payload = await res.json();
    if (payload?.data && typeof payload.data === "object") {
      roleTemplates.value = { ...ROLE_TEMPLATES, ...payload.data };
    }
  } catch (e) {
    // 拉不到就用本地模板，不阻断建账号
  }
}

/** 当前草稿是否与岗位模板不同 */
const permissionsModified = computed(() => {
  const template = new Set(roleTemplates.value[appliedRole.value] || []);
  const current = new Set(draft.value.permissions);
  if (template.size !== current.size) return true;
  for (const key of template) if (!current.has(key)) return true;
  return false;
});

const snapshot = () => JSON.stringify({
  username: draft.value.username,
  role: draft.value.role,
  permissions: [...draft.value.permissions].sort(),
});

const isDirty = () => formVisible.value && snapshot() !== initialSnapshot;

const openForm = (mode, staff = null) => {
  isCreate.value = mode === "create";
  usernameError.value = "";
  passwordError.value = "";
  passwordConfirmError.value = "";
  permSearch.value = "";
  onlySelected.value = false;
  showPassword.value = false;

  appliedRole.value = staff?.role || "staff";
  if (staff) {
    draft.value = {
      username: staff.username,
      password: "",
      passwordConfirm: "",
      role: staff.role,
      permissions: filterReservedPermissions(
        expandLegacyPermissions([...(staff.permissions || [])]),
      ),
    };
  } else {
    draft.value = emptyDraft();
  }
  initialSnapshot = snapshot();
  formVisible.value = true;
  if (!isCreate.value) selectedId.value = staff?.id ?? selectedId.value;
};

const startCreate = () => {
  detailModalVisible.value = false;
  selectedId.value = null;
  openForm("create");
};

const startEdit = () => {
  if (!selectedStaff.value) return;
  detailModalVisible.value = false;
  openForm("edit", selectedStaff.value);
};

const requestCloseForm = () => {
  if (isSubmitting.value) return;
  if (isDirty()) {
    discardVisible.value = true;
    return;
  }
  closeForm();
};

const closeForm = () => {
  formVisible.value = false;
  discardVisible.value = false;
  draft.value = emptyDraft();
  initialSnapshot = "";
};

const discardAndClose = () => closeForm();

const fetchStaff = async () => {
  try {
    const res = await apiFetch("/api/staff");
    if (res.ok) {
      staffList.value = await res.json();
      if (
        selectedId.value &&
        !staffList.value.some((s) => s.id === selectedId.value)
      ) {
        selectedId.value = null;
      }
    }
  } catch (e) {
    console.error(e);
  }
};

const validateUsername = () => {
  const uname = draft.value.username?.trim();
  if (!uname) {
    usernameError.value = t.value.staff_extra.usernameRequired;
    return false;
  }
  if (!/^[a-zA-Z0-9._-]+$/.test(uname)) {
    usernameError.value = localize("Solo letras, números, punto, guion y guion bajo");
    return false;
  }
  if (isCreate.value) {
    const exists = staffList.value.some(
      (s) => s.username?.toLowerCase() === uname.toLowerCase(),
    );
    if (exists) {
      usernameError.value = localize("Ese usuario ya existe");
      return false;
    }
  }
  usernameError.value = "";
  return true;
};

const validatePassword = () => {
  passwordError.value = "";
  passwordConfirmError.value = "";
  const pwd = draft.value.password || "";
  if (isCreate.value && !pwd) {
    passwordError.value = t.value.staff_extra.passwordRequired;
    return false;
  }
  if (pwd && pwd.length < 8) {
    passwordError.value = localize("Mínimo 8 caracteres");
    return false;
  }
  if (isCreate.value && draft.value.passwordConfirm !== pwd) {
    passwordConfirmError.value = localize("Las contraseñas no coinciden");
    return false;
  }
  return true;
};

const submitStaff = async () => {
  if (isSubmitting.value) return;
  const unameOk = validateUsername();
  const pwdOk = validatePassword();
  if (!unameOk || !pwdOk) return;

  isSubmitting.value = true;
  const uname = draft.value.username.trim();
  try {
    const res = await apiFetch(
      isCreate.value ? "/api/staff" : `/api/staff/${selectedStaff.value?.id}`,
      {
        method: isCreate.value ? "POST" : "PUT",
        body: JSON.stringify({
          username: uname,
          role: draft.value.role || "staff",
          permissions: [...draft.value.permissions],
          ...(draft.value.password ? { password: draft.value.password } : {}),
        }),
      },
    );

    if (res.ok) {
      closeForm();
      await fetchStaff();
      const saved = staffList.value.find(
        (s) => s.username?.toLowerCase() === uname.toLowerCase(),
      );
      if (saved) selectedId.value = saved.id;
      showToast(
        isCreate.value ? localize("Usuario creado") : localize("Usuario actualizado"),
        "success",
      );
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(t.value.common_extra.connectionError, "error");
  } finally {
    isSubmitting.value = false;
  }
};

const groupSelectedCount = (group) =>
  group.permissions.filter((p) => draft.value.permissions.includes(p.key)).length;

const isGroupAllSelected = (groupPermissions) => {
  if (groupPermissions.length === 0) return false;
  return groupPermissions.every((p) =>
    draft.value.permissions.includes(p.key),
  );
};

const toggleGroup = (groupPermissions) => {
  const allSelected = isGroupAllSelected(groupPermissions);
  let currentPerms = [...draft.value.permissions];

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
  draft.value.permissions = currentPerms;
};

const applyRoleTemplate = (role) => {
  draft.value.role = role;
  appliedRole.value = role;
  draft.value.permissions = [...(roleTemplates.value[role] || roleTemplates.value.staff)];
};

/** 手动改过权限时，切换岗位需要先确认，避免静默覆盖 */
const handleRoleChange = (role) => {
  if (role === appliedRole.value) return;
  if (!permissionsModified.value) {
    applyRoleTemplate(role);
    return;
  }
  pendingRole.value = role;
  roleChangeVisible.value = true;
};

const cancelRoleChange = () => {
  roleChangeVisible.value = false;
  // BaseSelect 已经把显示值改了，回写已确认岗位让 UI 与草稿一致
  draft.value.role = appliedRole.value;
  pendingRole.value = null;
};

const confirmRoleChange = () => {
  if (pendingRole.value) applyRoleTemplate(pendingRole.value);
  pendingRole.value = null;
  roleChangeVisible.value = false;
};

const resetToTemplate = () => {
  applyRoleTemplate(draft.value.role);
};

const handleCheckboxChange = (key, checked) => {
  let perms = [...draft.value.permissions];
  if (checked) {
    if (!perms.includes(key)) perms.push(key);
  } else {
    perms = perms.filter((k) => k !== key);
  }
  draft.value.permissions = perms;
};

const deleteStaffModalVisible = ref(false);
const targetStaffForDelete = ref(null);

const openDeleteStaffModal = (staff) => {
  detailModalVisible.value = false;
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
      const deletedId = targetStaffForDelete.value.id;
      deleteStaffModalVisible.value = false;
      targetStaffForDelete.value = null;
      if (selectedId.value === deletedId) selectedId.value = null;
      detailModalVisible.value = false;
      showToast(t.value.common.success, "success");
      fetchStaff();
    } else {
      showToast(`${t.value.common.error}: ${await readApiError(res)}`, "error");
    }
  } catch (e) {
    console.error(e);
    showToast(t.value.common.error, "error");
  }
};

onMounted(() => {
  loadRoleTemplates();
  fetchStaff();
});

// ================= 列表过滤 =================
const safeFilteredList = computed(() => {
  let result = staffList.value || [];
  const q = (staffSearchQuery.value || "").trim().toLowerCase();
  if (q) {
    result = result.filter(
      (item) =>
        (item.username && item.username.toLowerCase().includes(q)) ||
        (item.full_name && item.full_name.toLowerCase().includes(q)),
    );
  }
  if (roleFilter.value) {
    result = result.filter((item) => item.role === roleFilter.value);
  }
  return result;
});
</script>
