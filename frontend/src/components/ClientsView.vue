<!-- src/components/ClientsView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6">
    <!-- ==================== 第一层：页面大标题 ==================== -->

    <!-- ==================== 第二层：操作工具栏 ==================== -->
    <div
      class="bg-surface p-4 md:p-6 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-4"
    >
      <!-- 左侧：搜索框 + 客户类型区分 -->
      <div class="flex flex-wrap items-center gap-3 w-full md:w-auto">
        <div class="w-full md:w-72">
          <BaseSearchInput
            data-testid="search-clients"
            :model-value="clientSearchQuery"
            @update:model-value="$emit('update:clientSearchQuery', $event)"
            :placeholder="tExt.searchPlaceholder"
          />
        </div>
        <AppSegmented
          v-model="clientTypeFilter"
          :items="[
            { value: 'ALL', label: $tv('Todos') },
            { value: 'Regular', label: tExt.regular },
            { value: 'Mayorista', label: tExt.mayorista },
          ]"
        />
      </div>

      <!-- 右侧：操作按钮组 -->
      <div class="flex items-center gap-3 flex-wrap w-full md:w-auto">
        <!-- 批量删除按钮 -->
        <AppButton
          v-if="selectedIds.length > 0"
          variant="danger-soft"
          size="md"
          write-action
          :icon="Trash2"
          @click="batchDeleteModalVisible = true"
        >
          {{ tExt.batchDelete }} ({{ tExt.batchSelected }} {{ selectedIds.length }})
        </AppButton>

        <AppButton
          v-if="hasPermission('clients:pii')"
          variant="secondary"
          size="md"
          :icon="FileSpreadsheet"
          @click="exportDialogVisible = true"
        >
          {{ tExt.exportClients }}
        </AppButton>
        <AppButton
          v-if="hasPermission('clients:manage')"
          variant="secondary"
          size="md"
          :icon="Upload"
          write-action
          @click="bulkImportVisible = true"
        >
          {{ tExt.importClients }}
        </AppButton>
        <AppButton
          v-if="hasPermission('clients:manage')"
          variant="primary"
          size="md"
          :icon="Plus"
          write-action
          @click.stop="openCreateDrawer"
        >
          {{ t.clients.addBtn }}
        </AppButton>
      </div>
    </div>

    <!-- 应收账款账龄（截至日期） -->
    <div class="bg-surface p-4 md:p-5 rounded-xl border border-line/80 shadow-xs">
      <div class="flex flex-col md:flex-row md:items-center md:justify-between gap-3 mb-4">
        <div>
          <h3 class="erp-card-title">{{ tExt.portfolioTitle }}</h3>
          <p class="text-[11px] text-muted mt-0.5">{{ tExt.portfolioHint }}</p>
        </div>
        <BaseDateRange
          v-model:start-date="agingAsOf"
          mode="single"
          size="sm"
          :clearable="false"
          test-id="client-aging-as-of"
          @change="loadPortfolioAging"
        />
      </div>
      <div class="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div class="bg-surface-raised/60 border border-line rounded-lg p-3">
          <div class="text-[10px] font-medium text-primary">{{ tExt.portfolioTotal }}</div>
          <div class="font-mono font-bold text-primary text-lg mt-1">{{ formatMoney(portfolioAging.total_debt) }}</div>
        </div>
        <div class="bg-success/10 border border-success/20 rounded-lg p-3">
          <div class="text-[10px] font-medium text-success">{{ tExt.portfolioCurrent }}</div>
          <div class="font-mono font-bold text-success text-lg mt-1">{{ formatMoney(portfolioAging.current) }}</div>
        </div>
        <div class="bg-warning/10 border border-warning/20 rounded-lg p-3">
          <div class="text-[10px] font-medium text-warning">{{ tExt.portfolio1to30 }}</div>
          <div class="font-mono font-bold text-warning text-lg mt-1">{{ formatMoney(portfolioAging.overdue_1_30) }}</div>
        </div>
        <div class="bg-danger/10 border border-danger/20 rounded-lg p-3">
          <div class="text-[10px] font-medium text-danger">{{ tExt.portfolio31to60 }}</div>
          <div class="font-mono font-bold text-danger text-lg mt-1">{{ formatMoney(portfolioAging.overdue_31_60) }}</div>
        </div>
        <div class="bg-danger/15 border border-danger/30 rounded-lg p-3">
          <div class="text-[10px] font-medium text-danger">{{ tExt.portfolio60plus }}</div>
          <div class="font-mono font-bold text-danger text-lg mt-1">{{ formatMoney(portfolioAging.overdue_60_plus) }}</div>
        </div>
      </div>
    </div>

    <!-- ==================== 第三层：数据表格 ==================== -->
    <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col">
      <BaseTable
        class="border-0 shadow-none rounded-none flex-1"
        :columns="clientColumns"
        :data="paginatedClients"
        :selectable="true"
        sticky-first-column
        :selectedIds="selectedIds"
        @update:selectedIds="selectedIds = $event"
        rowKey="id"
        :emptyText="t.clients.empty"
        :sortKey="sortKey"
        :sortOrder="sortOrder"
        @sort="({ key, order }) => { sortKey = key; sortOrder = order; }"
        :isRowActive="(c) => detailDrawerVisible && currentClient?.id === c.id"
        @row-click="openDetailDrawer"
        minWidth="min-w-full table-fixed"
      >
        <template #cell-client_code="{ row: c }">
          {{ c.client_code || '-' }}
        </template>
        
        <template #cell-name="{ row: c }">
          <div class="flex items-center gap-2 min-w-0">
            <div class="font-bold text-primary truncate" :title="c.store_name || c.name">
              {{ c.store_name || c.name }}
            </div>
            <span
              class="shrink-0 inline-flex rounded px-1.5 py-0.5 text-[10px] font-bold"
              :class="c.client_type === 'Mayorista'
                ? 'bg-wholesale-soft text-wholesale'
                : 'bg-surface-muted text-secondary'"
            >
              {{ getClientTypeLabel(c.client_type) }}
            </span>
          </div>
          <div v-if="c.store_name" class="text-xs text-muted truncate mt-0.5" :title="c.name">
            {{ c.name }}
          </div>
        </template>
        
        <template #cell-client_type="{ row: c }">
          <span
            :class="[
              'inline-flex rounded-md px-2 py-0.5 text-[11px] font-medium',
              c.client_type === 'Mayorista'
                ? 'bg-wholesale-soft text-wholesale'
                : 'bg-surface-muted text-secondary',
            ]"
          >
            {{ getClientTypeLabel(c.client_type) }}
          </span>
        </template>
        
        <template #cell-phone="{ row: c }">
          {{ c.phone || '-' }}
        </template>
        
        <template #cell-address="{ row: c }">
          {{ c.address || '-' }}
        </template>
        
        <template #cell-rif="{ row: c }">
          {{ c.rif_or_cedula || '-' }}
        </template>
        
        <template #cell-discount_percent="{ row: c }">
          <span class="font-mono text-xs" :class="Number(c.discount_percent || 0) > 0 ? 'text-accent font-bold' : 'text-muted'">
            {{ formatNumber(Number(c.discount_percent || 0), 2) }}%
          </span>
        </template>

        <template #cell-payment_terms="{ row: c }">
          <span class="font-mono text-xs text-secondary">{{ c.payment_terms || 30 }}</span>
        </template>
        
        <template #cell-debt="{ row: c }">
          <span
            class="font-bold font-mono text-sm"
            :class="(c.debt || 0) > 0 ? 'text-danger ' : 'text-muted'"
          >
            {{ formatMoney(c.debt) }}
          </span>
        </template>
        
        <template #cell-action="{ row: c }">
          <div class="flex items-center justify-center gap-2" @click.stop>
            <AppButton
              v-if="hasPermission('fiado:pay')"
              variant="ghost"
              size="xs"
              icon-only
              class="text-success hover:bg-success/10"
              :icon="Banknote"
              tooltip="Cobrar"
              @click="handleRepayClick(c)"
            />
            <AppButton
              v-if="canViewClientLedger"
              variant="ghost"
              size="xs"
              icon-only
              :icon="FileText"
              tooltip="Estado de cuenta"
              @click="handleStatementClick(c)"
            />
            <AppButton
              v-if="hasPermission('clients:manage')"
              variant="ghost"
              size="xs"
              icon-only
              class="text-danger/80 hover:bg-danger/10 hover:text-danger"
              :icon="Trash2"
              tooltip="Eliminar"
              @click="$emit('delete-client', c)"
            />
          </div>
        </template>
      </BaseTable>

      <!-- 分页 -->
      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="filteredClients.length"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total}', {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, filteredClients.length),
              total: filteredClients.length,
            }) + ' ' + $tv('Clientes')
          "
          @change-page="currentPage = $event"
        />
      </div>
    </div>

    <!-- ==================== 批量删除确认弹窗 ==================== -->
    <ConfirmDialog
      write-action
      :visible="batchDeleteModalVisible"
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
            ? $tv('Nuevo Cliente')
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
            <AppButton
              v-if="hasPermission('clients:manage')"
              variant="danger"
              size="sm"
              class="mr-1"
              write-action
              @click.stop="onDeleteFromDrawer"
            >{{ $tv('Eliminar') }}</AppButton>
            <AppButton
              v-if="hasPermission('clients:manage')"
              variant="secondary"
              size="sm"
              write-action
              @click.stop="switchToEdit"
            >{{ $tv('Editar') }}</AppButton>
          </template>

          
          <template v-if="drawerMode === 'edit' || drawerMode === 'create'">
            <AppButton variant="secondary" size="sm" @click.stop="cancelEditOrCreate">{{ t.common.cancel }}</AppButton>
            <AppButton variant="primary" size="sm" write-action @click.stop="saveClient">
              {{ drawerMode === "create" ? "Crear" : tExt.saveChanges }}
            </AppButton>
          </template>
        </div>
      </template>

      <!-- 内容区 -->
      <div class="p-6 pb-24 relative">
        <!-- 只读详情态 -->
        <div v-if="drawerMode === 'read'" class="space-y-5">
          <div
            class="bg-danger/10   p-4 rounded-xl border border-danger  space-y-1"
          >
            <div class="text-xs text-danger   font-semibold">
              {{ tExt.currentDebt }}
            </div>
            <div class="flex items-baseline gap-2">
              <span class="font-bold text-danger text-2xl font-mono"
                >{{ formatMoney(currentClient?.debt) }}</span
              >
              <span class="text-danger  font-medium text-xs">
                ({{ formatBsAmount((currentClient?.debt || 0) * bcvRate) }})</span
              >
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4 text-sm">
            
            <!-- 账龄统计面板 -->
            <div v-if="currentAging" class="col-span-2 mt-4 bg-surface-raised rounded-xl border border-line p-4">
              <div class="flex items-center justify-between gap-3 mb-3">
                <h4 class="text-xs font-bold text-primary">{{ $tv('Resumen de Antigüedad') }}</h4>
                <BaseDateRange
                  v-model:start-date="agingAsOf"
                  mode="single"
                  size="sm"
                  :clearable="false"
                  test-id="client-aging-drawer-as-of"
                  @change="currentClient?.id && fetchAging(currentClient.id)"
                />
              </div>
              <div class="grid grid-cols-4 gap-2 text-center">
                <div>
                  <p class="text-[10px] text-muted mb-1">{{ $tv('Por Vencer') }}</p>
                  <p class="text-sm font-bold text-primary">{{ formatMoney(currentAging.current) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">{{ $tv("1-30 Días") }}</p>
                  <p class="text-sm font-bold text-warning ">{{ formatMoney(currentAging.overdue_1_30) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">{{ $tv("31-60 Días") }}</p>
                  <p class="text-sm font-bold text-danger  ">{{ formatMoney(currentAging.overdue_31_60) }}</p>
                </div>
                <div>
                  <p class="text-[10px] text-muted mb-1">{{ $tv("60+ Días") }}</p>
                  <p class="text-sm font-bold text-red-600">{{ formatMoney(currentAging.overdue_60_plus) }}</p>
                </div>
              </div>
            </div>

            <!-- Código (客户编号) -->
            <div>
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ $tv('Código') }}
              </p>
              <p class="font-mono font-bold text-primary">
                {{ currentClient?.client_code || "-" }}
              </p>
            </div>

            <!-- Tienda (店名) -->
            <div v-if="currentClient?.store_name">
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ $tv("Tienda") }}
              </p>
              <p class="font-bold text-primary">
                {{ currentClient?.store_name }}
              </p>
            </div>

            <!-- Nombre (联系人) -->
            <div :class="currentClient?.store_name ? 'col-span-2' : ''">
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ $tv('Nombre') }}
              </p>
              <p class="font-bold text-primary">{{ currentClient?.name }}</p>
            </div>
            <div>
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ t.clients.colType }}
              </p>
              <span
                :class="[
                  'whitespace-nowrap inline-flex px-2 py-0.5 rounded-sm text-[11px] font-semibold',
                  currentClient?.client_type === 'Mayorista'
                    ? 'bg-purple-500/10 dark:bg-purple-950/30 text-purple-600 dark:text-purple-400'
                    : 'bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent',
                ]"
              >
                {{ getClientTypeLabel(currentClient?.client_type) }}
              </span>
            </div>
            <div>
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ t.clients.colPhone }}
              </p>
              <p class="font-mono text-primary">
                {{ currentClient?.phone || "-" }}
              </p>
            </div>
            <div class="col-span-2">
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ t.clients.colRif }}
              </p>
              <p class="font-mono text-primary">
                {{ currentClient?.rif_or_cedula || "-" }}
              </p>
            </div>
            <div class="col-span-2">
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ t.clients.colAddress }}
              </p>
              <p class="text-primary">{{ currentClient?.address || "-" }}</p>
            </div>
            <div
              class="bg-surface-raised dark:bg-surface-raised p-3 rounded-xl border border-line"
            >
              <p class="block text-[11px] font-medium text-muted mb-1">
                {{ $tv("Plazo de Pago") }}
              </p>
              <p class="text-base font-bold text-primary">
                {{ currentClient?.payment_terms || 30 }} {{ $tv('Días') }}
              </p>
            </div>
            <div
              class="bg-surface-raised dark:bg-surface-raised p-3 rounded-xl border border-line"
            >
              <p class="block text-[11px] font-medium text-muted mb-1">
                {{ $tv("Descuento Cliente") }}
              </p>
              <p class="text-base font-bold text-primary">
                {{ formatNumber(Number(currentClient?.discount_percent || 0), 2) }} %
              </p>
            </div>
            <div
              class="col-span-2 bg-accent/10 dark:bg-accent/20 p-3 rounded-xl border border-accent"
            >
              <p
                class="text-[11px] font-medium text-accent dark:text-accent mb-1"
              >
                {{ $tv('Límite de Crédito') }}
              </p>
              <p class="text-lg font-bold text-accent dark:text-accent">
                {{ formatMoney(currentClient?.credit_limit) }}
              </p>
            </div>
            <div class="col-span-2" v-if="currentClient?.notes">
              <p
                class="block text-[11px] font-medium text-muted mb-1"
              >
                {{ $tv("Notas") }}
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
          <BaseInput v-model="editForm.client_code" :label="$tv('Código Cliente')" />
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
              :label="$tv('Límite de Crédito ($)')"
            />
            <BaseInput
              v-model.number="editForm.payment_terms"
              type="number"
              :label="$tv('Plazo (Días)')"
              placeholder="30"
            />
          </div>
          <BaseInput
            v-model.number="editForm.discount_percent"
            type="number"
            min="0"
            max="100"
            step="0.01"
            :label="$tv('Descuento Cliente (%)')"
            placeholder="0.00"
          />

          <!-- 客户类型 -->
          <BaseSelect
            v-model="editForm.client_type"
            :label="t.clients.colType"
            :options="[
              { label: tExt.regular, value: 'Regular' },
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
                class="w-full bg-surface border border-line-strong rounded-md px-3 py-1.5 text-lg font-bold font-mono text-primary outline-none focus:border-accent focus:ring-0 transition-colors"
              />
            </div>
            <div class="flex bg-surface-muted p-1 rounded-xl shrink-0 mb-0.5">
              <AppSegmented
                :model-value="repayForm.currency"
                :items="repayCurrencyItems"
                @update:model-value="setRepayCurrency($event)"
              />
            </div>
          </div>

          <!-- 手输汇率：这笔实际按哪个价收（BCV 或黑市），只有经手人知道 -->
          <div v-if="repayForm.currency === 'BS'" class="flex items-end gap-3">
            <div class="flex-1">
              <label class="block text-xs font-semibold text-muted mb-1">{{
                $tv('Tasa aplicada (Bs / USD)')
              }}</label>
              <input
                data-testid="input-repay-rate"
                v-model.number="repayForm.bcv_rate"
                type="number"
                step="0.01"
                min="0"
                class="w-full bg-surface border border-line-strong rounded-md px-3 py-1.5 text-base font-bold font-mono text-primary outline-none focus:border-accent focus:ring-0 transition-colors"
                @change="onRepayRateChange"
              />
            </div>
            <div class="mb-1.5 text-[11px] leading-tight text-muted">
              <div>{{ $tv('BCV hoy') }}</div>
              <span class="font-mono">{{ formatMoney(Number(bcvRate) || 0, { withSymbol: false }) }}</span>
            </div>
          </div>

          <div
            class="flex items-center justify-between bg-accent/10 dark:bg-accent/20 p-3 rounded-xl border border-accent"
          >
            <span class="text-xs text-accent dark:text-accent font-semibold"
              >{{ tExt.usdEquivalent }}:</span
            >
            <span
              class="text-sm font-bold text-accent dark:text-accent font-mono"
            >
              {{
                formatMoney(repayPreview.usd)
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

        <AppButton
          v-if="canViewClientLedger"
          variant="secondary"
          size="sm"
          :icon="FileText"
          @click="downloadStatement(currentClient)"
        >
          {{ $tv('Estado de cuenta') }}
        </AppButton>
        <AppButton
          variant="ghost"
          size="sm"
          class="text-[#25D366] bg-[#25D366]/10 hover:bg-[#25D366]/15"
          :icon="MessageCircle"
          @click="sendWhatsApp(currentClient)"
        >WhatsApp</AppButton>
        <AppButton
          v-if="(currentClient?.debt || 0) > 0"
          variant="success"
          size="md"
          :icon="Banknote"
          data-testid="btn-open-repay"
          write-action
          @click="switchToRepay"
        >{{ $tv('Cobro') }}</AppButton>
      </div>

      <!-- 收款状态底部操作栏 -->
      <div
        v-if="drawerMode === 'repay'"
        class="absolute bottom-0 inset-x-0 px-4 py-3 bg-surface/95 backdrop-blur-md border-t border-line flex items-center justify-between gap-3 z-50 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)]"
      >
        <div class="min-w-0">
          <div class="flex flex-wrap items-baseline gap-x-2">
            <span class="text-[11px] font-black uppercase tracking-wide text-muted">{{ $tv('A cobrar') }}</span>
            <span class="whitespace-nowrap font-mono text-base font-black text-primary">
              {{ repayPreview.primary }}
            </span>
            <span class="font-mono text-xs font-bold text-muted">{{ repayPreview.secondary }}</span>
          </div>
          <div class="mt-0.5 text-xs font-bold text-muted">
            {{ $tv('Deuda') }}
            <span class="font-mono text-warning">{{ formatBsAmount((currentClient?.debt || 0) * bcvRate) }}</span>
            <span class="font-mono text-[11px]"> / $ {{ formatMoney(currentClient?.debt || 0, { withSymbol: false }) }}</span>
          </div>
        </div>
        <div class="flex shrink-0 items-center gap-2">
          <AppButton variant="secondary" size="sm" @click="switchToRead">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            class="min-w-[170px]"
            data-testid="btn-repay-submit"
            write-action
            :loading="isRepaying"
            @click="submitRepayment"
          >
            {{ tExt.confirmRepay }}
          </AppButton>
        </div>
      </div>

    </SideDrawer>

    <!-- 新增客户：与新增商品统一为居中弹窗 -->
    <BaseModal
      :visible="createModalVisible"
      :title="drawerMode === 'create' ? $tv('Nuevo Cliente') : $tv('Editar Cliente')"
      size="xl"
      body-class="p-0"
      @close="requestCloseCreate"
    >
      <div class="space-y-7 p-6 sm:p-8" @input="isDirty = true">
        <section class="space-y-4">
          <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
            <User :size="16" class="text-accent" />
            {{ $tv('Identificación') }}
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <BaseInput v-model="editForm.name" :label="t.clients.colName + ' *'" />
            <BaseInput v-model="editForm.client_code" :label="$tv('Código Cliente')" />
            <BaseInput v-model="editForm.store_name" :label="'Tienda'" />
            <BaseInput v-model="editForm.rif_or_cedula" :label="t.clients.colRif" />
          </div>
        </section>

        <section class="space-y-4 border-t border-line/60 pt-6">
          <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
            <Phone :size="16" class="text-accent" />
            {{ $tv('Contacto') }}
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <BaseInput v-model="editForm.phone" :label="t.clients.colPhone" />
            <div class="sm:col-span-2">
              <BaseInput v-model="editForm.address" :label="t.clients.colAddress" />
            </div>
          </div>
        </section>

        <section class="space-y-4 border-t border-line/60 pt-6">
          <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
            <DollarSign :size="16" class="text-accent" />
            {{ $tv('Crédito') }}
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <BaseInput
              v-model.number="editForm.credit_limit"
              type="number"
              :label="$tv('Límite de Crédito ($)')"
            />
            <BaseInput
              v-model.number="editForm.discount_percent"
              type="number"
              min="0"
              max="100"
              step="0.01"
              :label="$tv('Descuento Cliente (%)')"
              placeholder="0.00"
            />
            <BaseInput
              v-model.number="editForm.payment_terms"
              type="number"
              :label="$tv('Plazo (Días)')"
              placeholder="30"
            />
            <BaseSelect
              v-model="editForm.client_type"
              :label="t.clients.colType"
              :options="[
                { label: tExt.regular, value: 'Regular' },
                { label: tExt.mayorista, value: 'Mayorista' },
              ]"
            />
          </div>
        </section>
      </div>

      <template #footer>
        <div class="flex justify-end gap-3">
          <AppButton variant="secondary" size="md" @click="requestCloseCreate">
            {{ t.common.cancel }}
          </AppButton>
          <AppButton
            variant="primary"
            size="md"
            write-action
            :loading="isSavingEdit"
            @click="saveClient"
          >
            {{ drawerMode === 'create' ? $tv('Crear Cliente') : tExt.saveChanges }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <ClientStatementModal
      v-model:visible="statementModalVisible"
      :client="currentClient"
      :statement-data="clientStatementData"
      :loading="statementLoading"
      :t-ext="tExt"
      @download-pdf="downloadStatementPdf"
      @print="printStatement"
    />

    <!-- 防丢失弹窗 -->
    <ConfirmDialog
      :visible="unsavedModalVisible"
      :title="$tv('Cambios sin guardar')"
      :message="$tv('¿Está seguro de que desea salir? Los cambios que ha realizado se perderán.')"
      icon="⚠"
      :cancel-text="t.common.cancel"
      :confirm-text="$tv('Salir sin guardar')"
      :is-danger="true"
      @cancel="
        unsavedModalVisible = false;
        pendingAction = null;
      "
      @confirm="executePendingAction"
    />

    <BulkImportDrawer
      :visible="bulkImportVisible"
      kind="clients"
      @close="bulkImportVisible = false"
      @imported="$emit('refresh-data'); loadPortfolioAging()"
    />

    <ExportDialog
      :visible="exportDialogVisible"
      :default-lang="exportLang"
      default-format="xlsx"
      @cancel="exportDialogVisible = false"
      @confirm="confirmExport"
    />
  </div>
</template>

<script setup>
import { usePermissions } from "../composables/usePermissions";
const { hasPermission } = usePermissions();
const canViewClientLedger = computed(
  () =>
    hasPermission("sales:history_all") ||
    hasPermission("financial:view") ||
    hasPermission("clients:manage"),
);
const canViewClientPii = computed(() => hasPermission("clients:pii"));
const exportDialogVisible = ref(false);
const exportLang = computed(() => getLanguage());
const confirmExport = ({ lang, format }) => {
  exportDialogVisible.value = false;
  emit("export-clients", { lang, format });
};

import BaseDateRange from "./ui/BaseDateRange.vue";
import ExportDialog from "./ui/ExportDialog.vue";
import { getLanguage } from "../composables/useI18n";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import { ref, computed, watch, toRefs, onMounted, onUnmounted, getCurrentInstance } from "vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import { FileSpreadsheet, Users, Search, Banknote, XCircle, Trash2, Printer, Plus, FileText, Edit3, User, DollarSign, ArrowUpDown, ArrowUp, ArrowDown, MessageCircle, Upload, Phone } from 'lucide-vue-next';
import PageHeader from "./ui/PageHeader.vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { localeDateTime } from "../utils/date";
import { apiFetch, readApiError } from "../utils/api";
import { filterByFuzzySearch } from "../utils/searchUtils";
import { formatMoney, formatBsAmount, formatNumber } from "../utils/money";
import { useNotifications } from "../composables/useNotifications";
import { useInventory } from "../composables/useInventory";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";
import BaseModal from "./ui/BaseModal.vue";
import BulkImportDrawer from "./BulkImportDrawer.vue";
import ClientStatementModal from "./ClientStatementModal.vue";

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
    showToast(tExt.value.statementFailed, 'error');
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
const { proxy } = getCurrentInstance();
const { showToast } = useNotifications();
const { bcvRate, bcvRateMeta } = useInventory();

const tExt = computed(() => {
  return localize({
    exportClients: "Exportar Clientes",
    importClients: "Importar Clientes",
    batchDelete: "Eliminar Lote",
    batchSelected: "seleccionados",
    batchDeleteTitle: "Confirmar Eliminación de Clientes",
    batchDeleteMsg: localizeTemplate("¿Eliminar {n} clientes seleccionados? No se puede deshacer.", { n: selectedIds.value.length }),
    repay: "Cobrar",
    repayTitle: "Cobro de Deuda",
    currentDebt: "Deuda Actual",
    amountPaid: "Monto a Cobrar",
    usdEquivalent: "Equivalente USD",
    payMethod: "Método de Pago",
    referenceNo: "Nro. Referencia",
    confirmRepay: "Confirmar Cobro",
    optional: "Opcional",
    regular: "Normal",
    especial: "Especial",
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
    portfolioTitle: "Antigüedad de Cartera",
    portfolioHint: "Saldos pendientes a la fecha de corte",
    portfolioTotal: "Total Pendiente",
    portfolioCurrent: "Por Vencer",
    portfolio1to30: "1-30 Días",
    portfolio31to60: "31-60 Días",
    portfolio60plus: "60+ Días",
  });
});

const paymentMethods = computed(() => {
  return [
    { value: "Cash_USD", label: localize("Efectivo USD") },
    { value: "Cash_BS", label: localize("Efectivo Bs.") },
    { value: "Pago_Movil", label: localize("Pago Móvil") },
    { value: "Card_POS", label: localize("Punto de Venta") },
    { value: "Bank_Transfer", label: localize("Transferencia") },
    { value: "Zelle", label: "Zelle" },
  ];
});

const getClientTypeLabel = (type) => {
  if (type === "Mayorista") return tExt.value.mayorista;
  return tExt.value.regular;
};

const selectedIds = ref([]);
const bulkImportVisible = ref(false);
const batchDeleteModalVisible = ref(false);

// ==================== 分页状态 ====================
const agingAsOf = ref(new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }));
const portfolioAging = ref({
  total_debt: 0,
  current: 0,
  overdue_1_30: 0,
  overdue_31_60: 0,
  overdue_60_plus: 0,
});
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

const remoteClients = ref([]);
let remoteSearchTimer = null;
let remoteSearchSeq = 0;

const clientTypeFilter = ref("ALL");
const byClientType = (list) => {
  if (clientTypeFilter.value === "ALL") return list;
  if (clientTypeFilter.value === "Mayorista") {
    return list.filter((c) => c.client_type === "Mayorista");
  }
  return list.filter((c) => c.client_type !== "Mayorista");
};
const filteredClients = computed(() => {
  const query = props.clientSearchQuery?.trim();
  if (!query) return byClientType(props.clientsList || []);
  // 无 clients:pii 时，电话/RIF 已脱敏；改为服务端最小资料搜索，仍可按电话/RIF 找人。
  if (!canViewClientPii.value) return byClientType(remoteClients.value);
  return byClientType(
    filterByFuzzySearch(
      props.clientsList || [],
      query,
      ["name", "store_name", "rif_or_cedula", "phone", "client_code", "address"],
    ),
  );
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


const clientColumns = computed(() => [
  { key: 'client_code', label: proxy.$tv('Código'), headerClass: 'px-3 w-[10%]', cellClass: 'px-3 font-mono text-xs text-secondary truncate', sortable: true },
  { key: 'name', label: proxy.$tv('Cliente'), headerClass: 'px-3 w-[20%]', cellClass: 'px-3', sortable: true },
  { key: 'address', label: proxy.$tv('Dirección'), headerClass: 'px-3 w-[28%]', cellClass: 'px-3 text-xs text-secondary truncate', sortable: true },
  { key: 'rif', label: 'RIF', headerClass: 'px-3 w-[13%]', cellClass: 'px-3 font-mono text-xs text-secondary truncate' },
  { key: 'phone', label: proxy.$tv('Teléfono'), headerClass: 'px-3 w-[13%]', cellClass: 'px-3 font-mono text-xs text-secondary truncate' },
  { key: 'debt', label: proxy.$tv('Deuda'), headerClass: 'px-3 w-[8%] text-right', cellClass: 'px-3 text-right whitespace-nowrap', sortable: true, align: 'right' },
  { key: 'action', label: proxy.$tv('Acción'), headerClass: 'px-3 w-[8%] text-center', cellClass: 'px-3 text-center whitespace-nowrap', align: 'center' },
])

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

watch(clientTypeFilter, () => {
  currentPage.value = 1;
  jumpPageInput.value = 1;
});

watch(
  () => props.clientSearchQuery,
  (query) => {
    currentPage.value = 1;
    jumpPageInput.value = 1;
    if (remoteSearchTimer) clearTimeout(remoteSearchTimer);
    if (!query?.trim() || canViewClientPii.value) {
      remoteClients.value = [];
      return;
    }
    const seq = ++remoteSearchSeq;
    remoteSearchTimer = setTimeout(async () => {
      try {
        const res = await apiFetch(
          `/api/clients/lookup?q=${encodeURIComponent(query.trim())}&limit=100`,
        );
        if (!res.ok) {
          if (seq === remoteSearchSeq) remoteClients.value = [];
          return;
        }
        const data = await res.json();
        if (seq === remoteSearchSeq) remoteClients.value = data.items || [];
      } catch (e) {
        console.error("搜索客户失败", e);
        if (seq === remoteSearchSeq) remoteClients.value = [];
      }
    }, 300);
  },
  { immediate: true },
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
    showToast("" + t.value.common.success);
    emit("refresh-data");
  } catch (e) {
    batchDeleteModalVisible.value = false;
    showToast("" + t.value.common.error);
  }
};

const detailDrawerVisible = ref(false);
const createModalVisible = ref(false);
const drawerMode = ref("read");
const currentClient = ref(null)
const currentAging = ref(null);
watch(() => currentClient.value?.id, (newId) => {
  if (newId && canViewClientLedger.value) {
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
  discount_percent: 0,
  payment_terms: 30,
  is_special_taxpayer: false,
});

const repayCurrencyItems = [
  { value: "USD", label: "USD ($)" },
  { value: "BS", label: "Bs." },
];

const repayForm = ref({
  amount_paid: 0,
  currency: "BS",
  payment_method: "Cash_BS",
  reference_no: "",
  notes: "",
  // 本次还款实际使用的汇率（Bs / USD），默认带出当日 BCV，可手改。
  bcv_rate: 0,
});
const repayRequestId = ref("");
const makeClientRequestId = () => {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return `repay-${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

// 切换到编辑态 (加入 store_name)
const switchToEdit = () => {
  if (!currentClient.value) return;
  editForm.value = {
    client_code: currentClient.value.client_code || "",
    name: currentClient.value.name || "",
    store_name: currentClient.value.store_name || "",
    client_type:
      currentClient.value.client_type === "Mayorista" ? "Mayorista" : "Regular",
    phone: currentClient.value.phone || "",
    address: currentClient.value.address || "",
    credit_limit: currentClient.value.credit_limit ?? 500.0,
    discount_percent: currentClient.value.discount_percent || 0,
    payment_terms: currentClient.value.payment_terms || 30,
    rif_or_cedula: currentClient.value.rif_or_cedula || "",
    notes: currentClient.value.notes || "",
    is_special_taxpayer: Boolean(currentClient.value.is_special_taxpayer),
  };
  isDirty.value = false;
  drawerMode.value = "edit";
  detailDrawerVisible.value = false;
  createModalVisible.value = true;
};

// 保存编辑
const saveClient = async () => {
  if (!editForm.value.name) {
    showToast(tExt.value.nameRequired);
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
        showToast(tExt.value.createSuccess || localize("Cliente creado con éxito"));
        createModalVisible.value = false;
        detailDrawerVisible.value = false;
        drawerMode.value = "read";
        currentClient.value = null;
        isDirty.value = false;
        emit("refresh-data");
      } else {
        currentClient.value = { ...updated };
        showToast(tExt.value.updateSuccess);
        createModalVisible.value = false;
        drawerMode.value = "read";
        detailDrawerVisible.value = true;
        emit("refresh-data");
      }
    } else {
      showToast(`${tExt.value.updateFailed}: ${await readApiError(res)}`);
    }
  } catch (e) {
    console.error(e);
    showToast(t.value.common.error);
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

/** 切换还款币种时同步换算金额，避免把 USD 数字原样当成 Bs 收。 */
const setRepayCurrency = (currency) => {
  if (!currency || repayForm.value.currency === currency) return;
  const rate = Number(repayForm.value.bcv_rate) || Number(bcvRate.value) || 0;
  const amount = Number(repayForm.value.amount_paid) || 0;
  if (rate > 0) {
    repayForm.value.amount_paid =
      currency === "BS"
        ? Math.round(amount * rate * 100) / 100
        : Math.round((amount / rate) * 100) / 100;
  }
  repayForm.value.currency = currency;
  const method = repayForm.value.payment_method;
  if (method === "Cash_USD" || method === "Cash_BS") {
    repayForm.value.payment_method = currency === "BS" ? "Cash_BS" : "Cash_USD";
  }
};

const switchToRepay = () => {
  // 欠款以 USD 记账；默认 Bs 时必须先换算，否则 $100 会被当成 100 Bs 收。
  const rate = Number(bcvRate.value) || 0;
  const debt = Number(currentClient.value?.debt) || 0;
  const useBs = rate > 0 && bcvRateMeta.value?.stale !== true;
  repayForm.value = {
    amount_paid: useBs ? Math.round(debt * rate * 100) / 100 : debt,
    currency: useBs ? "BS" : "USD",
    payment_method: useBs ? "Cash_BS" : "Cash_USD",
    reference_no: "",
    notes: "",
    bcv_rate: rate,
  };
  repayRequestId.value = makeClientRequestId();
  drawerMode.value = "repay";
};

/** 手改汇率后，按新汇率重算「还清全部欠款需付多少 Bs」。 */
const onRepayRateChange = () => {
  if (repayForm.value.currency !== "BS") return;
  const rate = Number(repayForm.value.bcv_rate) || 0;
  const debt = Number(currentClient.value?.debt) || 0;
  if (rate > 0) {
    repayForm.value.amount_paid = Math.round(debt * rate * 100) / 100;
  }
};

const switchToRead = () => {
  drawerMode.value = "read";
};

const onDeleteFromDrawer = () => {
  emit("delete-client", currentClient.value);
  closeDrawer();
};

const repayPreview = computed(() => {
  const amount = Number(repayForm.value.amount_paid) || 0;
  const isUsd = repayForm.value.currency === "USD";
  const rate = Number(repayForm.value.bcv_rate) || 0;
  const usd = isUsd ? amount : rate > 0 ? amount / rate : 0;
  const bs = isUsd ? (rate > 0 ? amount * rate : 0) : amount;
  return {
    usd,
    primary: formatBsAmount(bs),
    secondary: `$ ${formatMoney(usd, { withSymbol: false })}`,
  };
});

const submitRepayment = async () => {
  if (repayForm.value.amount_paid <= 0) {
    showToast(tExt.value.toastInvalidAmount);
    return;
  }
  // Bs 收款必须有汇率：收银员填的就是这笔实际成交价（BCV 或黑市），
  // 不再要求今日行情新鲜，但必须大于 0。
  if (
    repayForm.value.currency === "BS" &&
    !(Number(repayForm.value.bcv_rate) > 0)
  ) {
    showToast(
      localize("Indique la tasa aplicada para cobrar en bolívares."),
    );
    return;
  }

  isRepaying.value = true;
  try {
    if (!repayRequestId.value) repayRequestId.value = makeClientRequestId();
    const payload = {
      // 优先用 ID，避免同名客户把钱核销到别人账上。
      client_id: currentClient.value?.id || null,
      client_name: currentClient.value.name,
      amount_paid: repayForm.value.amount_paid,
      currency: repayForm.value.currency,
      payment_method: repayForm.value.payment_method,
      reference_no: repayForm.value.reference_no,
      notes: repayForm.value.notes,
      bcv_rate: Number(repayForm.value.bcv_rate) || null,
      request_id: repayRequestId.value || makeClientRequestId(),
    };

    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    if (res.ok) {
      const data = await res.json();
      showToast(
        `${tExt.value.toastRepaySuccess} Equivalente ${formatMoney(data.amount_usd_equivalent)}, saldo pendiente ${formatMoney(data.remaining_debt)}`,
        "success"
      );

      if (currentClient.value) {
        currentClient.value.debt = data.remaining_debt;
      }

      drawerMode.value = "read";
      repayRequestId.value = "";
      emit("refresh-data");
    } else {
      showToast(
        `${tExt.value.toastRepayFailed}: ${await readApiError(res)}`,
      );
    }
  } catch (e) {
    console.error(e);
    showToast("" + tExt.value.toastNetworkError);
  } finally {
    isRepaying.value = false;
  }
};

// 对账单逻辑
const statementModalVisible = ref(false);
const clientStatementData = ref(null);
const statementLoading = ref(false);

const openStatementModal = async () => {
  if (!currentClient.value?.id) return;
  statementModalVisible.value = true;
  clientStatementData.value = null;
  statementLoading.value = true;
  try {
    const res = await apiFetch(
      `/api/clients/${currentClient.value.id}/statement-data`,
    );
    if (!res.ok) throw new Error(await readApiError(res));
    clientStatementData.value = await res.json();
  } catch (e) {
    console.error(e);
    showToast(tExt.value.historyFetchFailed);
  } finally {
    statementLoading.value = false;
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
    showToast(t.common_extra.pdfError);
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
    client_code: "",
    store_name: "",
    client_type: "Regular",
    phone: "",
    address: "",
    rif_or_cedula: "",
    notes: "",
    credit_limit: 0,
    discount_percent: 0,
    payment_terms: 0,
  };
  drawerMode.value = "create";
  detailDrawerVisible.value = false;
  createModalVisible.value = true;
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
  if (createModalVisible.value) {
    requestCloseCreate();
    return;
  }
  drawerMode.value = "read";
  isDirty.value = false;
};

const forceCloseCreate = () => {
  const wasEdit = drawerMode.value === "edit";
  createModalVisible.value = false;
  drawerMode.value = "read";
  isDirty.value = false;
  if (wasEdit && currentClient.value?.id) {
    detailDrawerVisible.value = true;
  } else {
    currentClient.value = null;
  }
};

const requestCloseCreate = () => {
  if (!createModalVisible.value) return;
  if (isDirty.value) {
    pendingAction.value = forceCloseCreate;
    unsavedModalVisible.value = true;
    return;
  }
  forceCloseCreate();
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
    showToast(t.clients_extra.noPhone);
    return;
  }
  if (phone.startsWith("0")) {
    phone = "58" + phone.substring(1);
  } else if (!phone.startsWith("58")) {
    phone = "58" + phone;
  }
  const storeName = client.store_name || client.name;
  const debtStr = formatMoney(client.debt, { withSymbol: false });
  const message = `*Estimado(a) ${client.name},*%0A%0A` +
    `Le saluda *TOS-ERP*.%0A` +
    `Le escribimos para recordarle su estado de cuenta actual.%0A%0A` +
    `*Cliente:* ${storeName}%0A` +
    `*Saldo Pendiente:* $ ${debtStr}%0A%0A` +
    `Si ya realizó el pago, por favor ignore este mensaje. Adjuntaremos su factura detallada a la brevedad.%0A%0A` +
    `¡Muchas gracias por su preferencia!`;
  window.open(`https://wa.me/${phone}?text=${message}`, "_blank");
};

const fetchAging = async (clientId) => {
  try {
    const params = new URLSearchParams({ as_of: agingAsOf.value });
    const res = await apiFetch(`/api/clients/${clientId}/aging?${params.toString()}`);
    if (res && res.ok) {
      currentAging.value = await res.json();
    }
  } catch (e) {
    console.error("获取账龄失败", e);
  }
};

const loadPortfolioAging = async () => {
  try {
    const params = new URLSearchParams({ side: "ar", as_of: agingAsOf.value });
    const res = await apiFetch(`/api/finance/aging-summary?${params.toString()}`);
    if (res && res.ok) {
      const data = await res.json();
      portfolioAging.value = {
        total_debt: data.total_debt || 0,
        current: data.current || 0,
        overdue_1_30: data.overdue_1_30 || 0,
        overdue_31_60: data.overdue_31_60 || 0,
        overdue_60_plus: data.overdue_60_plus || 0,
      };
    }
  } catch (e) {
    console.error("获取应收账龄失败", e);
  }
};

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
  document.addEventListener("mousedown", handleDocumentClick);
  loadPortfolioAging();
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
