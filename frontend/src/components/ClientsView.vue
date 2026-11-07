<!-- src/components/ClientsView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- ==================== 第一层：页面大标题 ==================== -->
    <PageHeader
      :icon="Users"
      :title="t.clients.title"
      :subtitle="'Gestión de clientes y créditos.'"
    />

    <!-- ==================== 第二层：操作工具栏 ==================== -->
    <div
      class="bg-surface p-4 md:p-6 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-4"
    >
      <!-- 左侧：搜索框 -->
      <div class="flex items-center gap-3 w-full md:w-auto">
        <div class="w-full md:w-72">
          <BaseSearchInput
            data-testid="search-clients"
            :model-value="clientSearchQuery"
            @update:model-value="$emit('update:clientSearchQuery', $event)"
            :placeholder="tExt.searchPlaceholder"
          />
        </div>

        <BaseDateRange
          v-model:start-date="clientStartDate"
          v-model:end-date="clientEndDate"
        />
      </div>

      <!-- 右侧：操作按钮组 -->
      <div class="flex items-center gap-3 flex-wrap w-full md:w-auto">
        <!-- 批量删除按钮 -->
        <button
          v-if="selectedIds.length > 0"
          @click="batchDeleteModalVisible = true"
          class="flex items-center gap-2 bg-rose-500/10 dark:bg-rose-950/30 /30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 border px-4 py-2.5 rounded-xl text-xs font-bold shadow-xs transition-all cursor-pointer"
        >
          <span
            >{{ tExt.batchDelete }} ({{ tExt.batchSelected }}
            {{ selectedIds.length }})</span
          >
        </button>

        <button
          @click="$emit('export-clients')"
          class="flex-1 md:flex-none flex items-center justify-center gap-2 bg-emerald-500/10 dark:bg-emerald-950/30 /30 hover:bg-emerald-100 text-emerald-700 dark:text-emerald-400 border px-4 py-2.5 rounded-xl font-bold text-sm shadow-xs transition-all cursor-pointer"
        >
          <FileSpreadsheet :size="16" />
          <span>{{ tExt.exportClients }}</span>
        </button>
        <button
          v-if="hasPermission('clients:manage')" @click.stop="openCreateDrawer"
          class="flex-1 md:flex-none flex items-center justify-center gap-2 bg-accent hover:bg-accent-hover text-white px-5 py-2.5 rounded-xl font-bold text-sm shadow-sm transition-all cursor-pointer"
        >
          <Plus :size="16" />
          <span>{{ t.clients.addBtn }}</span>
        </button>
      </div>
    </div>

    <!-- ==================== 第三层：数据表格 ==================== -->
    <div
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
    >
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px] table-fixed w-full">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider">
              <th class="py-3 px-3 w-12 text-center">
                <input
                  type="checkbox"
                  :checked="isAllSelected"
                  @change="toggleSelectAll"
                  class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </th>
              <th class="py-3 px-3 w-24 cursor-pointer select-none hover:bg-surface-muted transition-colors group" @click="handleSort('client_code')">
                <div class="flex items-center gap-1">
                  Código
                  <component v-if="sortKey === 'client_code'" :is="sortOrder === 'asc' ? ArrowUp : ArrowDown" :size="14" class="text-accent dark:text-accent" />
                </div>
              </th>
              <th class="py-3 px-3 w-[20%] cursor-pointer select-none hover:bg-surface-muted transition-colors group" @click="handleSort('name')">
                <div class="flex items-center gap-1">
                  Cliente / Tienda
                  <component v-if="sortKey === 'name'" :is="sortOrder === 'asc' ? ArrowUp : ArrowDown" :size="14" class="text-accent dark:text-accent" />
                </div>
              </th>
              <th class="py-3 px-3 w-24 cursor-pointer select-none hover:bg-surface-muted transition-colors group" @click="handleSort('client_type')">
                <div class="flex items-center gap-1">
                  Tipo
                  <component v-if="sortKey === 'client_type'" :is="sortOrder === 'asc' ? ArrowUp : ArrowDown" :size="14" class="text-accent dark:text-accent" />
                </div>
              </th>
              <th class="py-3 px-3 w-32">Teléfono</th>
              <th class="py-3 px-3 w-[22%]">Dirección</th>
              <th class="py-3 px-3 w-24">RIF</th>
              <th class="py-3 px-3 w-16 text-center cursor-pointer select-none hover:bg-surface-muted transition-colors group" @click="handleSort('payment_terms')">
                <div class="flex items-center justify-center gap-1">
                  Plazo
                  <component v-if="sortKey === 'payment_terms'" :is="sortOrder === 'asc' ? ArrowUp : ArrowDown" :size="14" class="text-accent dark:text-accent" />
                </div>
              </th>
              <th class="py-3 px-3 w-24 text-right cursor-pointer select-none hover:bg-surface-muted transition-colors group" @click="handleSort('debt')">
                <div class="flex items-center justify-end gap-1">
                  Deuda
                  <component v-if="sortKey === 'debt'" :is="sortOrder === 'asc' ? ArrowUp : ArrowDown" :size="14" class="text-accent dark:text-accent" />
                </div>
              </th>
              <th class="py-3 px-3 w-24 text-center">Acción</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <tr v-if="paginatedClients.length === 0">
              <td colspan="10" class="py-12 text-center text-muted text-sm">
                {{ t.clients.empty }}
              </td>
            </tr>
            <tr
              v-for="c in paginatedClients"
              :key="c.id"
              :class="[
                'transition-colors cursor-pointer group border-l-4 align-middle',
                detailDrawerVisible && currentClient?.id === c.id
                  ? 'bg-accent/5 dark:bg-accent/10 border-l-accent'
                  : 'hover:bg-surface-raised/50 border-l-transparent',
              ]"
              @click.stop="openDetailDrawer(c)"
            >
              <!-- 单选框 -->
              <td class="py-3 px-3 text-center" @click.stop>
                <input
                  type="checkbox"
                  :checked="selectedIds.includes(c.id)"
                  @change="toggleSelect(c.id)"
                  class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </td>

              <!-- 客户编号 -->
              <td class="py-3 px-3 font-mono text-xs text-secondary truncate" :title="c.client_code || '-'">
                {{ c.client_code || '-' }}
              </td>

              <!-- 客户/店铺名 -->
              <td class="py-3 px-3">
                <div class="font-bold text-primary truncate" :title="c.store_name || c.name">
                  {{ c.store_name || c.name }}
                </div>
                <div v-if="c.store_name" class="text-xs text-muted truncate mt-0.5" :title="c.name">
                  {{ c.name }}
                </div>
              </td>

              <!-- 类型 -->
              <td class="py-3 px-3 whitespace-nowrap">
                <span
                  :class="[
                    'inline-flex px-2 py-0.5 rounded-md text-xs font-semibold',
                    c.client_type === 'Mayorista'
                      ? 'bg-purple-500/10 text-purple-600 dark:text-purple-400 dark:text-purple-400 dark:text-purple-400'
                      : c.client_type === 'Taller'
                        ? 'bg-amber-500/10 text-amber-600 dark:text-amber-500 dark:text-amber-500 dark:text-amber-400'
                        : 'bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent',
                  ]"
                >
                  {{ getClientTypeLabel(c.client_type) }}
                </span>
              </td>

              <!-- 电话 -->
              <td class="py-3 px-3 font-mono text-xs text-secondary whitespace-nowrap truncate" :title="c.phone">
                {{ c.phone || "-" }}
              </td>

              <!-- 地址：单行截断，防止撑高 -->
              <td class="py-3 px-3 text-xs text-secondary truncate" :title="c.address">
                {{ c.address || "-" }}
              </td>

              <!-- RIF -->
              <td class="py-3 px-3 font-mono text-xs text-secondary whitespace-nowrap truncate" :title="c.rif_or_cedula">
                {{ c.rif_or_cedula || "-" }}
              </td>

              <!-- 账期 -->
              <td class="py-3 px-3 text-center whitespace-nowrap">
                <span class="font-mono text-xs text-secondary">{{ c.payment_terms || 30 }}</span>
              </td>

              <!-- 欠款 -->
              <td class="py-3 px-3 text-right whitespace-nowrap">
                <span
                  class="font-bold font-mono text-sm"
                  :class="(c.debt || 0) > 0 ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400 dark:text-rose-400 dark:text-rose-500' : 'text-muted'"
                >
                  $ {{ (c.debt || 0).toFixed(2) }}
                </span>
              </td>

              <!-- 操作列 -->
              <td class="py-3 px-3 text-center whitespace-nowrap" @click.stop>
                <!-- 保留原本的操作按钮 -->
                <div class="flex justify-center gap-2">
                  <!-- 原有的打印和删除按钮（需根据你实际代码保留，这里用你截图中的功能示意） -->
                  <button v-if="hasPermission('fiado:pay')"  @click="handleRepayClick(c)" class="text-xs text-emerald-600 dark:text-emerald-400 hover:text-emerald-700 font-bold" title="登记还款">Cobrar</button>
                  <button v-if="hasPermission('clients:view')"  @click="handleStatementClick(c)" class="text-xs text-accent dark:text-accent hover:text-accent-hover" title="对账单">Doc</button>
                  <button v-if="hasPermission('clients:manage')"  @click="$emit('delete-client', c)" class="text-xs text-rose-500 dark:text-rose-400 hover:text-rose-600">Eliminar</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 第四层：分页组件 -->
      <div
        v-if="totalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs"
      >
        <span class="text-muted font-medium">
          {{ "Mostrando" }}
          <strong class="text-primary">{{
            (currentPage - 1) * pageSize + 1
          }}</strong>
          {{ "a" }}
          <strong class="text-primary">{{
            Math.min(currentPage * pageSize, filteredClients.length)
          }}</strong>
          {{ "de" }}
          <strong class="text-primary">{{ filteredClients.length }}</strong
          >{{ "Clientes" }}</span
        >

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ "Ir a" }}</span>
            <input
              type="number"
              min="1"
              :max="totalPages"
              v-model.number="jumpPageInput"
              @keyup.enter="handleJumpPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ totalPages }} {{ tExt.pageSuffix }}</span
            >
            <button
              @click="handleJumpPage"
              class="bg-accent/10 dark:bg-accent/20 /30 hover:bg-blue-100 dark:hover:bg-blue-800 text-accent dark:text-accent dark:text-accent px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ "Ir" }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="currentPage--"
              :disabled="currentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ "Anterior" }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary">
              {{ currentPage }} / {{ totalPages }}
            </span>
            <button
              @click="currentPage++"
              :disabled="currentPage === totalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-raised transition-colors cursor-pointer"
            >
              {{ "Siguiente" }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== 批量删除确认弹窗 ==================== -->
    <ConfirmDialog
      :visible="batchDeleteModalVisible"
      overlay-class="bg-slate-900/40"
      :title="tExt.batchDeleteTitle"
      :message="tExt.batchDeleteMsg"
      :cancel-text="t.common.cancel"
      :confirm-text="t.common.delete"
      @cancel="batchDeleteModalVisible = false"
      @confirm="confirmBatchDelete"
    />

    <!-- ==================== 通用右侧 Drawer ==================== -->
    <SideDrawer
      :overlay="false"
      :visible="detailDrawerVisible"
      :title="
        drawerMode === 'read'
          ? t.clients.title
          : drawerMode === 'create'
            ? 'Nuevo Cliente'
            : drawerMode === 'repay'
              ? tExt.repayTitle
              : tExt.editTitle
      "
      :icon="
        drawerMode === 'read'
          ? User
          : drawerMode === 'create'
            ? Plus
            : drawerMode === 'repay'
              ? DollarSign
              : Edit3
      "
      @close="closeDrawer"
    >
      <template #header-actions>
        <div class="flex items-center gap-2 mr-2">
          <template v-if="drawerMode === 'read'">
            <button
              v-if="hasPermission('clients:manage')" @click.stop="onDeleteFromDrawer"
              class="text-xs bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-4 py-1.5 rounded-lg font-bold transition-colors cursor-pointer mr-1"
            >
              Eliminar
            </button>
            <button
              v-if="hasPermission('clients:manage')" @click.stop="switchToEdit"
              class="text-xs bg-accent/10 dark:bg-accent/20 hover:bg-accent/20 text-accent dark:text-accent px-4 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
            >
              Editar
            </button>
          </template>

          
          <template v-if="drawerMode === 'edit' || drawerMode === 'create'">
            <button
              @click.stop="cancelEditOrCreate"
              class="px-4 py-1.5 bg-surface-muted hover:bg-slate-200 text-secondary rounded-lg text-xs font-bold transition-colors cursor-pointer"
            >
              {{ t.common.cancel }}
            </button>
            <button
              @click.stop="saveClient"
              class="px-4 py-1.5 bg-accent hover:bg-accent-hover text-white rounded-lg text-xs font-bold shadow-sm transition-all cursor-pointer"
            >
              {{ drawerMode === "create" ? "Crear" : tExt.saveChanges }}
            </button>
          </template>
        </div>
      </template>

      <!-- 内容区 -->
      <div class="p-6 pb-24 relative">
        <!-- 只读详情态 -->
        <div v-if="drawerMode === 'read'" class="space-y-5">
          <div
            class="bg-rose-500/10 dark:bg-rose-950/20 dark:bg-rose-950/20 dark:bg-rose-950/30 p-4 rounded-xl border border-rose-100 dark:border-rose-900/50 space-y-1"
          >
            <div class="text-xs text-rose-500 dark:text-rose-400 dark:text-rose-400 dark:text-rose-400 dark:text-rose-500 font-semibold">
              {{ tExt.currentDebt }}
            </div>
            <div class="flex items-baseline gap-2">
              <span class="font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 text-2xl font-mono"
                >$ {{ (currentClient?.debt || 0).toFixed(2) }}</span
              >
              <span class="text-rose-400 dark:text-rose-500 dark:text-rose-500 font-medium text-xs">
                (Bs.
                {{ ((currentClient?.debt || 0) * bcvRate).toFixed(2) }})</span
              >
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4 text-sm">
            
            <!-- 账龄统计面板 -->
            <div v-if="currentAging" class="col-span-2 mt-4 bg-surface-raised rounded-xl border border-line p-4">
              <h4 class="text-xs font-bold text-primary mb-3">Resumen de Antigüedad</h4>
              <div class="grid grid-cols-4 gap-2 text-center">
                <div>
                  <p class="text-[10px] text-muted mb-1">Por Vencer</p>
                  <p class="text-sm font-bold text-primary">${{ currentAging.current.toFixed(2) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">1-30 Días</p>
                  <p class="text-sm font-bold text-amber-500 dark:text-amber-400">${{ currentAging.overdue_1_30.toFixed(2) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">31-60 Días</p>
                  <p class="text-sm font-bold text-rose-500 dark:text-rose-400 dark:text-rose-400 dark:text-rose-400 dark:text-rose-500">${{ currentAging.overdue_31_60.toFixed(2) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">60+ Días</p>
                  <p class="text-sm font-bold text-red-600">${{ currentAging.overdue_60_plus.toFixed(2) }}</p>
                </div>
              </div>
            </div>

            <!-- Código (客户编号) -->
            <div>
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ "Código" }}
              </p>
              <p class="font-mono font-bold text-primary">
                {{ currentClient?.client_code || "-" }}
              </p>
            </div>

            <!-- Tienda (店名) -->
            <div v-if="currentClient?.store_name">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ "Tienda" }}
              </p>
              <p class="font-bold text-primary">
                {{ currentClient?.store_name }}
              </p>
            </div>

            <!-- Nombre (联系人) -->
            <div :class="currentClient?.store_name ? 'col-span-2' : ''">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ "Nombre (Contacto)" }}
              </p>
              <p class="font-bold text-primary">{{ currentClient?.name }}</p>
            </div>
            <div>
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ t.clients.colType }}
              </p>
              <span
                :class="[
                  'inline-flex px-2.5 py-1 rounded-md text-xs font-semibold',
                  currentClient?.client_type === 'Mayorista'
                    ? 'bg-purple-500/10 dark:bg-purple-950/30 /30 text-purple-600 dark:text-purple-400 dark:text-purple-400 '
                    : currentClient?.client_type === 'Taller'
                      ? 'bg-amber-500/10 dark:bg-amber-950/30 /30 text-amber-600 dark:text-amber-500 dark:text-amber-500 '
                      : 'bg-accent/10 dark:bg-accent/20 /30 text-accent dark:text-accent dark:text-accent',
                ]"
              >
                {{ getClientTypeLabel(currentClient?.client_type) }}
              </span>
            </div>
            <div>
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ t.clients.colPhone }}
              </p>
              <p class="font-mono text-primary">
                {{ currentClient?.phone || "-" }}
              </p>
            </div>
            <div class="col-span-2">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ t.clients.colRif }}
              </p>
              <p class="font-mono text-primary">
                {{ currentClient?.rif_or_cedula || "-" }}
              </p>
            </div>
            <div class="col-span-2">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ t.clients.colAddress }}
              </p>
              <p class="text-primary">{{ currentClient?.address || "-" }}</p>
            </div>
            <div
              class="col-span-2 bg-surface-raised dark:bg-surface-raised p-3 rounded-xl border border-line"
            >
              <p class="text-[11px] font-semibold text-muted uppercase mb-1">
                {{ "Plazo de Pago" }}
              </p>
              <p class="text-base font-black text-primary">
                {{ currentClient?.payment_terms || 30 }} {{ "Días" }}
              </p>
            </div>
            <div
              class="col-span-2 bg-accent/10 dark:bg-accent/20 dark:bg-accent/20 p-3 rounded-xl border border-blue-100 /30"
            >
              <p
                class="text-[11px] font-semibold text-blue-500 dark:text-accent uppercase mb-1"
              >
                {{ "Límite de Crédito" }}
              </p>
              <p class="text-lg font-black text-accent dark:text-accent">
                $ {{ (currentClient?.credit_limit || 0).toFixed(2) }}
              </p>
            </div>
            <div class="col-span-2" v-if="currentClient?.notes">
              <p
                class="text-[11px] font-semibold text-muted uppercase mb-1"
              >
                {{ "Notas" }}
              </p>
              <p class="text-primary text-xs">{{ currentClient?.notes }}</p>
            </div>
          </div>
        </div>

        <!-- 编辑态 -->
        <div
          v-else-if="drawerMode === 'edit' || drawerMode === 'create'"
          class="space-y-4"
          @input="isDirty = true"
        >
          <BaseInput
            v-model="editForm.name"
            :label="t.clients.colName + ' *'"
          />
          <BaseInput v-model="editForm.client_code" :label="'Código Cliente (编号)'" />
          <BaseInput v-model="editForm.store_name" :label="'Tienda'" />
          <BaseInput v-model="editForm.phone" :label="t.clients.colPhone" />
          <BaseInput
            v-model="editForm.rif_or_cedula"
            :label="t.clients.colRif"
          />

          <BaseInput
            v-model="editForm.address"
            :label="t.clients.colAddress"
            class="col-span-2"
          />
          <div class="grid grid-cols-2 gap-4">
            <BaseInput
              v-model.number="editForm.credit_limit"
              type="number"
              :label="'Límite de Crédito ($)'"
            />
            <BaseInput
              v-model.number="editForm.payment_terms"
              type="number"
              :label="'Plazo (Días)'"
              placeholder="30"
            />
          </div>

          <!-- 客户类型 -->
          <BaseSelect
            v-model="editForm.client_type"
            :label="t.clients.colType"
            :options="[
              { label: tExt.regular, value: 'Regular' },
              { label: tExt.taller, value: 'Taller' },
              { label: tExt.mayorista, value: 'Mayorista' },
            ]"
          />
        </div>

        <!-- 收款编辑态 -->
        <div v-else-if="drawerMode === 'repay'" class="space-y-5">
          <div class="flex items-end gap-3">
            <div class="flex-1">
              <label class="block text-xs font-semibold text-muted mb-1">{{
                tExt.amountPaid
              }}</label>
              <input
                data-testid="input-repay-amount"
                v-model.number="repayForm.amount_paid"
                type="number"
                step="0.01"
                min="0"
                class="w-full bg-surface border border-line-strong rounded-md px-3 py-1.5 text-lg font-black font-mono text-primary outline-none focus:border-accent focus:ring-0 transition-colors"
              />
            </div>
            <div class="flex bg-surface-muted p-1 rounded-xl shrink-0 mb-0.5">
              <button
                @click="repayForm.currency = 'USD'"
                :class="
                  repayForm.currency === 'USD'
                    ? 'bg-surface  shadow-sm text-accent dark:text-accent dark:text-accent'
                    : 'text-muted  hover:text-primary dark:hover:text-slate-200'
                "
                class="px-4 py-2 rounded-lg text-xs font-bold transition-all cursor-pointer"
              >
                USD ($)
              </button>
              <button
                @click="repayForm.currency = 'BS'"
                :class="
                  repayForm.currency === 'BS'
                    ? 'bg-surface  shadow-sm text-accent dark:text-accent dark:text-accent'
                    : 'text-muted  hover:text-primary dark:hover:text-slate-200'
                "
                class="px-4 py-2 rounded-lg text-xs font-bold transition-all cursor-pointer"
              >
                Bs.
              </button>
            </div>
          </div>

          <div
            class="flex items-center justify-between bg-accent/10 dark:bg-accent/20 dark:bg-accent/20 p-3 rounded-xl border border-blue-100 /50"
          >
            <span class="text-xs text-accent dark:text-accent dark:text-accent font-semibold"
              >{{ tExt.usdEquivalent }}:</span
            >
            <span
              class="text-sm font-black text-accent dark:text-accent dark:text-accent font-mono"
            >
              $
              {{
                repayForm.currency === "USD"
                  ? (repayForm.amount_paid || 0).toFixed(2)
                  : ((repayForm.amount_paid || 0) / bcvRate).toFixed(2)
              }}
            </span>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <BaseSelect
                v-model="repayForm.payment_method"
                :label="tExt.payMethod"
                :options="paymentMethods"
              />
            </div>
            <div>
              <BaseInput
                v-model="repayForm.reference_no"
                :label="tExt.referenceNo"
                :placeholder="tExt.optional"
              />
            </div>
            <div>
              <label class="block text-xs font-semibold text-muted mb-1">{{
                tExt.referenceNo
              }}</label>
              <input
                v-model="repayForm.reference_no"
                type="text"
                :placeholder="tExt.optional"
                class="w-full bg-surface-raised border border-line rounded-md px-3 py-1.5 text-sm font-mono outline-none focus:border-accent focus:ring-0"
              />
            </div>
          </div>
        </div>
      </div>

      <!-- 底部操作区 -->

      <!-- 统一后的底部操作栏 -->
      <div
        v-if="drawerMode === 'read'"
        class="absolute bottom-0 inset-x-0 p-3 bg-surface/95 backdrop-blur-md border-t border-line flex flex-wrap items-center justify-end gap-2 z-50 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)]"
      >

        <button
          @click="downloadStatement(currentClient)"
          class="flex items-center gap-1.5 px-3 py-2 bg-indigo-500/10 dark:bg-indigo-950/30 hover:bg-indigo-100 text-indigo-600 dark:text-indigo-400 dark:text-indigo-400 rounded-xl font-bold text-xs transition-colors cursor-pointer"
        >
          <FileText :size="14" /> Estado de cuenta
        </button>
        <button
          @click="sendWhatsApp(currentClient)"
          class="flex items-center gap-1.5 px-3 py-2 bg-[#25D366]/10 text-[#25D366] hover:bg-[#25D366]/20 rounded-xl font-bold text-xs transition-colors cursor-pointer"
        >
          <MessageCircle :size="16" /> WhatsApp
        </button>
        <button
          v-if="(currentClient?.debt || 0) > 0"
          @click="switchToRepay"
          class="flex items-center gap-1.5 px-4 py-2 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-500 text-white rounded-xl font-black text-xs shadow-sm transition-colors cursor-pointer"
        >
          <Banknote :size="16" data-testid="btn-open-repay" /> Cobro
        </button>
      </div>

      <!-- 收款状态底部操作栏 -->
      <div
        v-if="drawerMode === 'repay'"
        class="absolute bottom-0 inset-x-0 p-4 bg-surface/95 backdrop-blur-md border-t border-line flex items-center justify-end gap-3 z-50 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)]"
      >
        <button
          @click="switchToRead"
          class="px-5 py-2.5 bg-surface-muted hover:bg-surface-raised text-secondary rounded-xl text-xs font-bold transition-colors cursor-pointer"
        >
          {{ t.common.cancel }}
        </button>
        <button
          data-testid="btn-repay-submit"
          @click="submitRepayment"
          :disabled="isRepaying"
          class="px-6 py-2.5 bg-amber-500 hover:bg-amber-600 disabled:bg-amber-300 text-white rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer"
        >
          {{ isRepaying ? "..." : tExt.confirmRepay }}
        </button>
      </div>

    </SideDrawer>

    <!-- 新增：客户历史对账单弹窗 -->
    <div
      v-if="statementModalVisible"
      class="fixed inset-0 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center z-[100] p-4"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-3xl w-full overflow-hidden border border-line flex flex-col max-h-[90vh]"
      >
        <!-- 头部 -->
        <div
          class="p-5 border-b border-line flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <div>
            <h3 class="font-extrabold text-base text-primary">
              {{ "Estado de cuenta histórico" }}
            </h3>
            <p class="text-xs text-muted mt-0.5">
              Cliente: {{ currentClient?.store_name || currentClient?.name }} |
              RIF: {{ currentClient?.rif_or_cedula || "Ninguno" }}
            </p>
          </div>
          <div class="flex items-center gap-2">
            <button
              @click="downloadStatementPdf"
              class="text-xs bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 rounded-lg font-bold shadow-md transition-colors cursor-pointer mr-2"
            >
              Descargar PDF
            </button>
            <button
              @click="printStatement"
              class="text-xs bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded-lg font-bold shadow-md transition-colors cursor-pointer"
            >
              {{ "Imprimir estado" }}
            </button>
            <button
              @click="statementModalVisible = false"
              class="text-muted hover:text-primary dark:hover:text-slate-200 text-lg font-bold p-1 cursor-pointer"
            >
              ×
            </button>
          </div>
        </div>

        <!-- 对账单内容区 -->
        <div class="flex-1 overflow-y-auto p-6" id="statement-print-area">
          <div class="text-center pb-4 border-b border-line mb-4">
            <h2 class="text-xl font-black text-primary">
              {{ "TOS ERP - Estado de Cuenta" }}
            </h2>
            <p class="text-xs text-muted mt-1">
              {{ tExt.generatedTime }} {{ localeDateTime(new Date()) }}
            </p>
          </div>

          <table class="w-full text-left border-collapse text-sm table-fixed w-full">
            <thead>
              <tr
                class="bg-surface-muted border-b border-line text-xs font-bold text-secondary"
              >
                <th class="py-2 px-3">{{ "Fecha" }}</th>
                <th class="py-2 px-3">{{ "Nro." }}</th>
                <th class="py-2 px-3">{{ tExt.payMethodHeader }}</th>
                <th class="py-2 px-3 text-right">{{ "Monto" }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-700">
              <tr
                v-for="tx in clientStatementList"
                :key="tx.orderId || tx.dbId"
                class="hover:bg-surface-raised hover:bg-surface-raised/50"
              >
                <td class="py-2 px-3 font-mono text-xs text-muted">
                  {{ tx.time ? tx.time.split(" ")[0] : "-" }}
                </td>
                <td
                  class="py-2 px-3 font-mono font-bold text-accent dark:text-accent dark:text-accent"
                >
                  {{ tx.orderId || tx.dbId }}
                </td>
                <td class="py-2 px-3 text-xs">{{ tx.paymentMethod }}</td>
                <td
                  class="py-2 px-3 text-right font-mono font-bold"
                  :class="
                    tx.paymentMethod.includes('Fiado')
                      ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400 '
                      : 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 '
                  "
                >
                  $ {{ Number(tx.totalUsd || 0).toFixed(2) }}
                </td>
              </tr>
              <tr v-if="clientStatementList.length === 0">
                <td
                  colspan="4"
                  class="py-10 text-center text-muted text-xs"
                >
                  {{ "Sin historial de transacciones" }}
                </td>
              </tr>
            </tbody>
          </table>

          <!-- 底部汇总 -->
          <div
            class="mt-6 pt-4 border-t-2 border-dashed border-line-strong flex justify-end"
          >
            <div class="text-right space-y-2">
              <p class="text-sm text-secondary">
                {{ "Deuda actual:"
                }}<span class="font-black text-rose-600 dark:text-rose-400 dark:text-rose-400 text-lg font-mono"
                  >$ {{ (currentClient?.debt || 0).toFixed(2) }}</span
                >
              </p>
              <p class="text-xs text-muted font-mono">
                {{ tExt.bcvEquivalent }}: Bs.
                {{ ((currentClient?.debt || 0) * bcvRate).toFixed(2) }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 防丢失弹窗 -->
    <ConfirmDialog
      :visible="unsavedModalVisible"
      title="Cambios sin guardar"
      message="¿Está seguro de que desea salir? Los cambios que ha realizado se perderán."
      icon="⚠"
      :cancel-text="t.common.cancel"
      confirm-text="Salir sin guardar"
      :is-danger="true"
      @cancel="
        unsavedModalVisible = false;
        pendingAction = null;
      "
      @confirm="executePendingAction"
    />
  </div>
</template>

<script setup>
import { usePermissions } from "../composables/usePermissions";
const { hasPermission } = usePermissions();

import BaseDateRange from "./ui/BaseDateRange.vue";

import { matchSmartSearch } from "../utils/searchUtils";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import { ref, computed, watch, toRefs, onMounted, onUnmounted } from "vue";
import { FileSpreadsheet, Users, Search, Banknote, XCircle, Trash2, Printer, Plus, FileText, Edit3, User, DollarSign, ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-vue-next';
import PageHeader from "./ui/PageHeader.vue";
import { useI18n } from "../composables/useI18n";
import { localeDateTime } from "../utils/date";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useInventory } from "../composables/useInventory";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";

const downloadStatement = async (client) => {
  if (!client) return;
  try {
    // 改为请求图片接口
    const res = await apiFetch(`/api/clients/${client.id}/statement-image`);
    if (!res.ok) throw new Error(tExt.value.downloadFailed);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    // 后缀改为 .png
    a.download = `${tExt.value.statementFilename}_${client.name}.png`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    console.error(e);
    alert(tExt.value.statementFailed);
  }
};

const props = defineProps({
  clientsList: Array,
  clientSearchQuery: String,
});
const { clientSearchQuery } = toRefs(props);

const emit = defineEmits([
  "update:clientSearchQuery",
  "open-add-client",
  "export-clients",
  "delete-client",
  "refresh-data",
]);
const { t } = useI18n();
const { showSuccessModal } = useNotifications();
const { bcvRate } = useInventory();

const tExt = computed(() => {
  return {
    exportClients: "Exportar Clientes",
    batchDelete: "Eliminar Lote",
    batchSelected: "seleccionados",
    batchDeleteTitle: "Confirmar Eliminación de Clientes",
    batchDeleteMsg: `¿Eliminar ${selectedIds.value.length} clientes seleccionados? No se puede deshacer.`,
    repay: "Cobrar",
    repayTitle: "Cobro de Deuda",
    currentDebt: "Deuda Actual",
    amountPaid: "Monto a Cobrar",
    usdEquivalent: "Equivalente USD",
    payMethod: "Método de Pago",
    referenceNo: "Nro. Referencia",
    confirmRepay: "Confirmar Cobro",
    optional: "Opcional",
    regular: "Regular",
    taller: "Taller",
    mayorista: "Mayorista",
    toastInvalidAmount: "Ingrese un monto válido",
    toastRepaySuccess: "¡Cobro exitoso!",
    toastRepayFailed: "Cobro fallido",
    toastNetworkError: "Error de conexión",
    searchPlaceholder: "Buscar cliente / teléfono...",
    pageSuffix: "página",
    editTitle: "Editar Cliente",
    saveChanges: "Guardar cambios",
    generatedTime: "Generado:",
    payMethodHeader: "Método de Pago",
    bcvEquivalent: "Equivalente BCV actual",
    downloadFailed: "Error de descarga",
    statementFilename: "Estado_Cuenta_Cliente",
    statementFailed: "Error al generar estado de cuenta, reintente",
    nameRequired: "El nombre no puede estar vacío",
    updateSuccess: "Cliente actualizado",
    updateFailed: "Error al modificar",
    historyFetchFailed: "Error al obtener historial",
    unknownError: "Error desconocido",
  };
});

const paymentMethods = computed(() => {
  return [
    { value: "Cash_USD", label: "Efectivo USD" },
    { value: "Cash_BS", label: "Efectivo Bs." },
    { value: "Pago_Movil", label: "Pago Móvil" },
    { value: "Card_POS", label: "Punto de Venta" },
    { value: "Bank_Transfer", label: "Transferencia" },
    { value: "Zelle", label: "Zelle" },
  ];
});

const getClientTypeLabel = (type) => {
  if (type === "Mayorista") return tExt.value.mayorista;
  if (type === "Taller") return tExt.value.taller;
  return tExt.value.regular;
};

const selectedIds = ref([]);
const batchDeleteModalVisible = ref(false);

// ==================== 分页状态 ====================
const clientStartDate = ref("");
const clientEndDate = ref("");
const currentPage = ref(1);
const pageSize = 20;
const jumpPageInput = ref(1);


const sortKey = ref('');
const sortOrder = ref(null); // 'asc', 'desc', null

const handleSort = (key) => {
  if (sortKey.value === key) {
    if (sortOrder.value === 'asc') {
      sortOrder.value = 'desc';
    } else if (sortOrder.value === 'desc') {
      sortOrder.value = null;
      sortKey.value = '';
    } else {
      sortOrder.value = 'asc';
    }
  } else {
    sortKey.value = key;
    sortOrder.value = 'asc';
  }
};

const filteredClients = computed(() => {
  let result = props.clientsList || [];
  if (clientStartDate.value)
    result = result.filter(
      (c) => c.timestamp && c.timestamp.slice(0, 10) >= clientStartDate.value,
    );
  if (clientEndDate.value)
    result = result.filter(
      (c) => c.timestamp && c.timestamp.slice(0, 10) <= clientEndDate.value,
    );
  // 原有的过滤逻辑保留

  return props.clientsList.filter((c) => {
    const q = props.clientSearchQuery?.toLowerCase() || "";
    return (
      !q ||
      c.name.toLowerCase().includes(q) ||
      (c.store_name && c.store_name.toLowerCase().includes(q)) ||
      (c.rif_or_cedula && c.rif_or_cedula.toLowerCase().includes(q))
    );
  });
});

// 分页计算属性
const totalPages = computed(() => {
  return Math.ceil(filteredClients.value.length / pageSize) || 1;
});


const sortedClients = computed(() => {
  const arr = [...filteredClients.value];
  if (!sortKey.value || !sortOrder.value) return arr;
  
  return arr.sort((a, b) => {
    let valA = a[sortKey.value];
    let valB = b[sortKey.value];
    
    // 处理 null / undefined
    if (valA == null) valA = '';
    if (valB == null) valB = '';
    
    // 数字按大小排，字符串按本地字母排
    if (typeof valA === 'number' && typeof valB === 'number') {
      return sortOrder.value === 'asc' ? valA - valB : valB - valA;
    } else {
      const strA = String(valA).toLowerCase();
      const strB = String(valB).toLowerCase();
      return sortOrder.value === 'asc' 
        ? strA.localeCompare(strB, 'es')
        : strB.localeCompare(strA, 'es');
    }
  });
});

const paginatedClients = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return sortedClients.value.slice(start, start + pageSize);
});

// 跳转处理
const handleJumpPage = () => {
  let target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > totalPages.value) target = totalPages.value;
  currentPage.value = target;
  jumpPageInput.value = target;
};

// 监听搜索变化，重置页码

watch(
  () => props.clientSearchQuery,
  () => {
    currentPage.value = 1;
    jumpPageInput.value = 1;
  },
);

watch(currentPage, (val) => {
  jumpPageInput.value = val;
});

// 全选逻辑：只全选当前页
const isAllSelected = computed(() => {
  if (paginatedClients.value.length === 0) return false;
  return paginatedClients.value.every((item) =>
    selectedIds.value.includes(item.id),
  );
});

const toggleSelectAll = (e) => {
  if (e.target.checked) {
    const currentIds = paginatedClients.value.map((i) => i.id);
    selectedIds.value = Array.from(
      new Set([...selectedIds.value, ...currentIds]),
    );
  } else {
    const currentIds = paginatedClients.value.map((i) => i.id);
    selectedIds.value = selectedIds.value.filter(
      (id) => !currentIds.includes(id),
    );
  }
};

const toggleSelect = (id) => {
  if (selectedIds.value.includes(id)) {
    selectedIds.value = selectedIds.value.filter((i) => i !== id);
  } else {
    selectedIds.value.push(id);
  }
};

const confirmBatchDelete = async () => {
  try {
    for (const id of selectedIds.value) {
      await apiFetch(`/api/clients/${id}`, { method: "DELETE" });
    }
    batchDeleteModalVisible.value = false;
    selectedIds.value = [];
    showSuccessModal("" + t.value.common.success);
    emit("refresh-data");
  } catch (e) {
    batchDeleteModalVisible.value = false;
    showSuccessModal("" + t.value.common.error);
  }
};

const detailDrawerVisible = ref(false);
const drawerMode = ref("read");
const currentClient = ref(null)
const currentAging = ref(null);
watch(() => currentClient.value?.id, (newId) => {
  if (newId) {
    fetchAging(newId);
  } else {
    currentAging.value = null;
  }
});

const isRepaying = ref(false);
const isSavingEdit = ref(false);

// 编辑表单状态 (加入 store_name)
const editForm = ref({
  client_code: "",
  name: "",
  store_name: "",
  client_type: "Regular",
  phone: "",
  address: "",
  rif_or_cedula: "",
  notes: "",
  credit_limit: 500,
  payment_terms: 30,
  is_special_taxpayer: false,
});

const repayForm = ref({
  amount_paid: 0,
  currency: "USD",
  payment_method: "Cash_USD",
  reference_no: "",
  notes: "",
});

// 切换到编辑态 (加入 store_name)
const switchToEdit = () => {
  if (!currentClient.value) return;
  editForm.value = {
    name: currentClient.value.name || "",
    store_name: currentClient.value.store_name || "",
    client_type: currentClient.value.client_type || "Regular",
    phone: currentClient.value.phone || "",
    address: currentClient.value.address || "",
    credit_limit: currentClient.value.credit_limit || 500.0,
    payment_terms: currentClient.value.payment_terms || 30,
    rif_or_cedula: currentClient.value.rif_or_cedula || "",
    notes: currentClient.value.notes || "",
  };
  drawerMode.value = "edit";
};

// 保存编辑
const saveClient = async () => {
  if (!editForm.value.name) {
    showSuccessModal(tExt.value.nameRequired);
    return;
  }

  isSavingEdit.value = true;
  try {
    const isCreate = drawerMode.value === "create";
    const url = isCreate ? "/api/clients" : `/api/clients/${currentClient.value.id}`;
    const method = isCreate ? "POST" : "PUT";
    
    const res = await apiFetch(url, {
      method: method,
      body: JSON.stringify(editForm.value),
    });

    if (res.ok) {
      const updated = await res.json();
      isDirty.value = false; // 保存成功后，先重置脏数据标记
      if (isCreate) {
        showSuccessModal(tExt.value.createSuccess || "Cliente creado con éxito");
        closeDrawer(true); // 强制关闭，跳过拦截
        emit("refresh-data");
      } else {
        currentClient.value = { ...updated };
        showSuccessModal(tExt.value.updateSuccess);
        drawerMode.value = "read";
        emit("refresh-data");
      }
    } else {
      const err = await res.json().catch(() => ({}));
      const errorMsg =
        typeof err.detail === "string"
          ? err.detail
          : JSON.stringify(err.detail || tExt.value.unknownError);
      showSuccessModal(`${tExt.value.updateFailed}: ${errorMsg}`);
    }
  } catch (e) {
    console.error(e);
    showSuccessModal(t.value.common.error);
  } finally {
    isSavingEdit.value = false;
  }
};

const handleRepayClick = (client) => {
  openDetailDrawer(client);
  switchToRepay();
};

const handleStatementClick = (client) => {
  currentClient.value = { ...client };
  openStatementModal();
};

const switchToRepay = () => {
  repayForm.value = {
    amount_paid: currentClient.value?.debt || 0,
    currency: "USD",
    payment_method: "Cash_USD",
    reference_no: "",
    notes: "",
  };
  drawerMode.value = "repay";
};

const switchToRead = () => {
  drawerMode.value = "read";
};

const onDeleteFromDrawer = () => {
  emit("delete-client", currentClient.value);
  closeDrawer();
};

const submitRepayment = async () => {
  if (repayForm.value.amount_paid <= 0) {
    showSuccessModal(tExt.value.toastInvalidAmount);
    return;
  }

  isRepaying.value = true;
  try {
    const payload = {
      client_name: currentClient.value.name,
      amount_paid: repayForm.value.amount_paid,
      currency: repayForm.value.currency,
      payment_method: repayForm.value.payment_method,
      reference_no: repayForm.value.reference_no,
      notes: repayForm.value.notes,
    };

    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      const data = await res.json();
      showSuccessModal(
        `${tExt.value.toastRepaySuccess} Equivalente $${data.amount_usd_equivalent.toFixed(2)}, saldo pendiente $${data.remaining_debt.toFixed(2)}`,
      );

      if (currentClient.value) {
        currentClient.value.debt = data.remaining_debt;
      }

      drawerMode.value = "read";
      emit("refresh-data");
    } else {
      const err = await res.json().catch(() => ({}));
      showSuccessModal(
        `${tExt.value.toastRepayFailed}: ${err.detail || t.common.error}`,
      );
    }
  } catch (e) {
    console.error(e);
    showSuccessModal("" + tExt.value.toastNetworkError);
  } finally {
    isRepaying.value = false;
  }
};

// 对账单逻辑
const statementModalVisible = ref(false);
const clientStatementList = ref([]);

const openStatementModal = async () => {
  if (!currentClient.value) return;
  statementModalVisible.value = true;

  try {
    const res = await apiFetch("/api/pos/orders");
    if (res.ok) {
      const allOrders = await res.json();
      clientStatementList.value = allOrders.filter(
        (o) =>
          o.clientName === currentClient.value.name ||
          o.clientName === currentClient.value.store_name ||
          o.client_id === currentClient.value.id,
      );
      clientStatementList.value.sort((a, b) =>
        (b.time || "").localeCompare(a.time || ""),
      );
    }
  } catch (e) {
    console.error(e);
    showSuccessModal(tExt.value.historyFetchFailed);
  }
};

const downloadStatementPdf = async () => {
  if (!currentClient.value || !currentClient.value.id) return;
  try {
    const res = await apiFetch(`/api/clients/${currentClient.value.id}/statement`);
    if (!res.ok) throw new Error("Error al descargar PDF");
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `client_statement_${currentClient.value.id}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    console.error(e);
    showSuccessModal("Error al generar el PDF");
  }
};

const printStatement = () => {
  window.print();
};

// ================= 客户抽屉核心拦截逻辑 =================
const isDirty = ref(false);
const pendingAction = ref(null);
const unsavedModalVisible = ref(false);

const openCreateDrawer = () => {
  isDirty.value = false;
  currentClient.value = { id: null };
  editForm.value = {
    id: null,
    name: "",
    store_name: "",
    client_type: "Regular",
    phone: "",
    address: "",
    rif_or_cedula: "",
    credit_limit: 0,
    payment_terms: 0,
  };
  drawerMode.value = "create";
  detailDrawerVisible.value = true;
};

const openDetailDrawer = (client, force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => openDetailDrawer(client, true);
    unsavedModalVisible.value = true;
    return;
  }
  isDirty.value = false;
  currentClient.value = { ...client };
  editForm.value = { ...client };
  drawerMode.value = "read";
  detailDrawerVisible.value = true;
};

const cancelEditOrCreate = () => {
  if (drawerMode.value === "create") {
    closeDrawer();
  } else {
    drawerMode.value = "read";
    isDirty.value = false;
  }
};

const closeDrawer = (force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => closeDrawer(true);
    unsavedModalVisible.value = true;
    return;
  }
  detailDrawerVisible.value = false;
  drawerMode.value = "read";
  isDirty.value = false;
};

const executePendingAction = () => {
  unsavedModalVisible.value = false;
  if (pendingAction.value) {
    pendingAction.value();
    pendingAction.value = null;
  }
};

const handleDocumentClick = (e) => {
  if (!detailDrawerVisible.value) return;
  if (e.target.closest("#side-drawer-panel")) return;
  if (
    e.target.closest("tr") ||
    e.target.closest("button") ||
    e.target.closest("input") ||
    e.target.closest("select")
  )
    return;
  closeDrawer();
};

const handleKeydown = (e) => {
  if (e.key === "Escape") {
    if (detailDrawerVisible.value) closeDrawer();
  }
};



const sendWhatsApp = (client) => {
  if (!client) return;
  let phone = (client.phone || "").replace(/[^0-9]/g, "");
  if (!phone) {
    showSuccessModal("El cliente no tiene número de teléfono registrado.");
    return;
  }
  if (phone.startsWith("0")) {
    phone = "58" + phone.substring(1);
  } else if (!phone.startsWith("58")) {
    phone = "58" + phone;
  }
  const storeName = client.store_name || client.name;
  const debtStr = (client.debt || 0).toFixed(2);
  const message = `*Estimado(a) ${client.name},*%0A%0A` +
    `Le saluda *TOS-ERP*.%0A` +
    `Le escribimos para recordarle su estado de cuenta actual.%0A%0A` +
    `*Cliente:* ${storeName}%0A` +
    `*Saldo Pendiente:* $${debtStr}%0A%0A` +
    `Si ya realizó el pago, por favor ignore este mensaje. Adjuntaremos su factura detallada a la brevedad.%0A%0A` +
    `¡Muchas gracias por su preferencia!`;
  window.open(`https://wa.me/${phone}?text=${message}`, "_blank");
};

const fetchAging = async (clientId) => {
  try {
    const res = await apiFetch(`/api/clients/${clientId}/aging`);
    if (res && res.ok) {
      currentAging.value = await res.json();
    }
  } catch (e) {
    console.error("获取账龄失败", e);
  }
};

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
  document.addEventListener("mousedown", handleDocumentClick);
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
  document.removeEventListener("mousedown", handleDocumentClick);
});
// =======================================================
</script>

<style scoped>
/* 打印对账单专用样式 */
@media print {
  body * {
    visibility: hidden;
  }
  #statement-print-area,
  #statement-print-area * {
    visibility: visible;
  }
  #statement-print-area {
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    padding: 20px;
    background: white;
  }
  .fixed > div > .p-5.border-b {
    display: none !important;
  }
}
</style>
