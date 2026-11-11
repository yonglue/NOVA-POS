<!-- src/components/ProcurementCenterView.vue -->
<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 第一层：页面大标题 -->
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 class="text-xl font-bold text-primary flex items-center gap-2">
          <ShoppingCart :size="20" class="text-accent dark:text-accent" /> {{ $tv('Compras') }} </h2>
        <p class="text-xs text-muted mt-1"> {{ $tv('Gestione órdenes de compra y proveedores.') }} </p>
      </div>
    </div>

    <!-- 第二层：一级导航 (Underline Tabs) -->
    <div class="flex items-center gap-6 border-b border-line pb-px">
      <button
        @click="
          activeTab = 'orders';
          resetOrderPagination();
        "
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'orders'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        {{ tExt.tabOrders }}
      </button>
      <button data-testid="tab-suppliers"
        @click="activeTab = 'suppliers'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'suppliers'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        {{ tExt.tabSuppliers }}
      </button>
      <button
        data-testid="tab-suggestions"
        @click="
          activeTab = 'suggestions';
          resetSuggestionPagination();
        "
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          activeTab === 'suggestions'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        {{ tExt.tabSuggestions }}
      </button>
    </div>

    <!-- 第三层：统一操作栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <!-- 左侧：筛选、搜索、日期 -->
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <input
            data-testid="search-procurement"
            v-model="orderSearchQuery"
            type="text"
            :placeholder="
              activeTab === 'orders'
                ? $tv('Buscar orden...')
                : activeTab === 'suggestions'
                  ? $tv('Buscar producto...')
                  : $tv('Buscar proveedor...')
            "
            class="w-full h-10 bg-surface border border-line rounded-xl px-3 text-xs font-bold outline-none focus:border-accent"
          />
        </div>

        <!-- 订单专属筛选 (子Tab) -->
        <div
          v-if="activeTab === 'orders'"
          class="flex items-center gap-1 bg-surface-muted p-1 rounded-lg border border-line shrink-0"
        >
          <button
            @click="
              orderSubTab = 'current';
              resetOrderPagination();
              clearOrderSelection();
            "
            :class="[
              'px-3 py-1.5 rounded-md text-xs font-bold transition-all cursor-pointer',
              orderSubTab === 'current'
                ? 'bg-surface text-accent dark:text-accent shadow-sm'
                : 'text-muted hover:text-primary',
            ]"
          >
            {{ tExt.subTabCurrent }}
          </button>
          <button
            @click="
              orderSubTab = 'history';
              resetOrderPagination();
              clearOrderSelection();
            "
            :class="[
              'px-3 py-1.5 rounded-md text-xs font-bold transition-all cursor-pointer',
              orderSubTab === 'history'
                ? 'bg-surface text-accent dark:text-accent shadow-sm'
                : 'text-muted hover:text-primary',
            ]"
          >
            {{ tExt.subTabHistory }}
          </button>
        </div>

        <BaseDateRange
          v-model:start-date="orderStartDate"
          v-model:end-date="orderEndDate"
        />
      </div>

      <!-- 右侧：按钮 -->
      <div class="flex items-center gap-3 shrink-0">
        <!-- 批量操作 -->
        <transition name="fade">
          <div
            v-if="activeTab === 'orders' && selectedOrderIds.length > 0"
            class="flex items-center gap-2"
          >
            <span
              class="text-xs font-bold text-accent dark:text-accent bg-accent/10 dark:bg-accent/20 px-2 py-1 rounded-md"
              >{{ selectedOrderIds.length }}</span
            >
            <button
              @click="batchCancelOrders"
              class="h-10 bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 border px-3 rounded-xl font-bold text-xs cursor-pointer"
            >
              {{ tExt.batchVoid }}
            </button>
            <button
              @click="clearOrderSelection"
              class="text-xs text-muted hover:text-secondary underline cursor-pointer"
            >
              {{ tExt.deselect }}
            </button>
          </div>
        </transition>

        <button
          v-if="activeTab === 'orders'"
          @click="fetchOrders"
          class="flex items-center justify-center gap-2 h-10 bg-surface border border-line hover:bg-surface-raised text-primary px-4 rounded-xl text-xs font-bold transition-all cursor-pointer"
        >
          <RefreshCw :size="14" /> {{ t.common.refresh }}
        </button>

        <button
          @click="openCreateModal"
          class="flex items-center justify-center gap-2 h-10 bg-accent hover:bg-accent-hover text-white px-5 rounded-xl font-bold text-sm shadow-sm transition-all cursor-pointer"
        >
          <Plus :size="16" /> {{ tExt.newPo }}
        </button>
      </div>
    </div>

    <!-- ================= 模块一：采购订单列表 ================= -->
    <div
      v-if="activeTab === 'orders'"
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col mt-4"
    >
      <div class="overflow-x-auto flex-1">
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr
              class="bg-transparent border-b border-line text-xs font-black text-secondary uppercase tracking-wider"
            >
              <th class="py-2 px-3 w-12 text-center">
                <input
                  type="checkbox"
                  :checked="isAllOrdersSelected"
                  @change="toggleSelectAllOrders"
                  class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </th>
              <th class="py-2 px-3">{{ tExt.colPoNo }}</th>
              <th class="py-2 px-3">{{ tExt.colSupplier }}</th>
              <th class="py-2 px-3 text-rose-600 dark:text-rose-400 dark:text-rose-400">
                {{ tExt.colSupplierDebt }}
              </th>
              <th class="py-2 px-3">{{ tExt.colItems }}</th>
              <th class="py-2 px-3">{{ tExt.colStatus }}</th>
              <th class="py-2 px-3">{{ tExt.colTime }}</th>
              <th class="py-2 px-3 text-right">{{ t.common.actions }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-sm">
            <tr v-if="paginatedOrders.length === 0">
              <td colspan="8" class="py-16 text-center text-muted text-xs">
                {{
                  orderSubTab === "current"
                    ? tExt.emptyCurrent
                    : tExt.emptyHistory
                }}
              </td>
            </tr>

            <tr
              v-for="order in paginatedOrders"
              :key="order.id"
              @click="openOrderDrawer(order)"
              :class="[
                'transition-colors cursor-pointer',
                selectedOrderIds.includes(order.id)
                  ? 'bg-accent/10 dark:bg-accent/20 border-transparent'
                  : 'hover:bg-surface-raised/80',
              ]"
            >
              <td class="py-2 px-3 text-center" @click.stop>
                <input
                  type="checkbox"
                  :checked="selectedOrderIds.includes(order.id)"
                  @change="toggleSelectOrder(order)"
                  class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </td>
              <td class="py-2 px-3 font-mono font-bold text-accent dark:text-accent">
                {{ order.po_no }}
              </td>
              <td class="py-2 px-3 font-bold text-primary">
                {{ getSupplierName(order.supplier_id) }}
              </td>
              <td class="py-2 px-3 font-mono font-bold text-rose-500 dark:text-rose-400 dark:text-rose-400">
                $ {{ getSupplierDebt(order.supplier_id).toFixed(2) }}
              </td>
              <td class="py-2 px-3 text-secondary">
                {{ getItemsCount(order.items_json) }} SKUs
              </td>
              <td class="py-2 px-3">
                <span
                  :class="{
                    'bg-emerald-500/10 dark:bg-emerald-950/30 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400':
                      order.status === 'received',
                    'bg-amber-500/10 dark:bg-amber-950/30 text-amber-600 dark:text-amber-500 dark:text-amber-500': order.status === 'PENDING',
                    'bg-surface-muted text-muted': order.status === 'CANCELLED',
                  }"
                  class="px-2.5 py-1 rounded-lg text-xs font-bold"
                >
                  {{
                    order.status === "received"
                      ? tExt.stReceived
                      : order.status === "PENDING"
                        ? tExt.stPending
                        : tExt.stCancelled
                  }}
                </span>
              </td>
              <td class="py-2 px-3 text-muted font-mono text-xs">
                {{ formatDate(order.created_at) }}
              </td>
              <td class="py-2 px-3 text-right space-x-2" @click.stop>
                <button
                  @click="openOrderDrawer(order)"
                  class="text-xs bg-surface-muted hover:bg-slate-200 text-primary px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                >
                  {{ tExt.btnDetail }}
                </button>
                <button
                  v-if="order.status === 'PENDING'"
                  @click="cancelOrder(order.id)"
                  class="text-xs bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                >
                  {{ tExt.btnVoid }}
                </button>
                <button
                  v-if="order.status === 'PENDING'"
                  @click="receiveOrder(order.id)"
                  class="text-xs bg-accent hover:bg-accent-hover text-white px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                >
                  {{ tExt.btnReceive }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页 -->
      <div
        v-if="ordersTotalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs shrink-0"
      >
        <span class="text-muted font-medium">
          {{ tExt.showing }}
          <strong class="text-primary">{{
            (ordersCurrentPage - 1) * ordersPageSize + 1
          }}</strong>
          {{ tExt.to }}
          <strong class="text-primary">{{
            Math.min(ordersCurrentPage * ordersPageSize, displayedOrders.length)
          }}</strong>
          {{ tExt.of }}
          <strong class="text-primary">{{ displayedOrders.length }}</strong>
          {{ tExt.items }}.
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ tExt.jumpTo }}</span>
            <input
              type="number"
              min="1"
              :max="ordersTotalPages"
              v-model.number="jumpOrdersPageInput"
              @keyup.enter="handleJumpOrdersPage"
              class="w-12 text-center font-mono font-bold text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ ordersTotalPages }} {{ tExt.page }}</span
            >
            <button
              @click="handleJumpOrdersPage"
              class="bg-accent/10 dark:bg-accent/20 hover:bg-blue-100 text-accent dark:text-accent px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ tExt.jumpBtn }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="ordersCurrentPage--"
              :disabled="ordersCurrentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
            >
              {{ "Anterior" }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary"
              >{{ ordersCurrentPage }} / {{ ordersTotalPages }}</span
            >
            <button
              @click="ordersCurrentPage++"
              :disabled="ordersCurrentPage === ordersTotalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
            >
              {{ "Siguiente" }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ================= 模块二：智能补货 ================= -->
    <div
      v-if="activeTab === 'suggestions'"
      class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden flex flex-col"
    >
      <div
        class="p-6 border-b border-line flex flex-wrap items-center justify-between gap-4 bg-surface/50 shrink-0"
      >
        <div class="flex items-center gap-4 flex-wrap">
          <div>
            <h3 class="font-bold text-primary text-base">
              {{ tExt.suggestionTitle }}
            </h3>
            <p class="text-xs text-muted mt-1">{{ tExt.suggestionSubtitle }}</p>
          </div>

          <transition name="fade">
            <div
              v-if="selectedSuggestionIds.length > 0"
              class="flex items-center gap-3"
            >
              <span
                class="text-xs font-bold text-amber-600 dark:text-amber-500 dark:text-amber-500 bg-amber-500/10 dark:bg-amber-950/30 px-2 py-1 rounded-md border"
                >{{ tExt.selected }} {{ selectedSuggestionIds.length }}</span
              >
              <button
                @click="generatePOFromSuggestions"
                class="text-xs bg-amber-500 hover:bg-amber-600 text-white px-3.5 py-2 rounded-xl font-bold transition-colors cursor-pointer shadow-sm"
              >
                {{ tExt.addToPo }}
              </button>
              <button
                @click="selectedSuggestionIds = []"
                class="text-xs text-muted hover:text-secondary underline cursor-pointer transition-colors"
              >
                {{ tExt.deselect }}
              </button>
            </div>
          </transition>
        </div>

        <button
          @click="fetchSuggestions"
          class="flex items-center gap-2 bg-surface border border-line hover:bg-surface-raised text-primary px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer"
        >
          {{ t.common.refresh }}
        </button>
      </div>

      <div class="overflow-x-auto flex-1">
        <table class="w-full text-left border-collapse min-w-[800px]">
          <thead>
            <tr
              class="bg-transparent border-b border-line text-xs font-black text-secondary uppercase tracking-wider"
            >
              <th class="py-2 px-3 w-12 text-center">
                <input
                  type="checkbox"
                  :checked="isAllSuggestionsSelected"
                  @change="toggleSelectAllSuggestions"
                  class="rounded border-line-strong text-amber-500 dark:text-amber-400 focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </th>
              <th class="py-2 px-3">{{ tExt.colPart }}</th>
              <th class="py-2 px-3">{{ tExt.colStock }}</th>
              <th class="py-2 px-3">{{ tExt.colSuggestQty }}</th>
              <th class="py-2 px-3">{{ tExt.colLastPrice }}</th>
              <th class="py-2 px-3">{{ tExt.colEstCost }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-sm">
            <tr v-if="paginatedSuggestions.length === 0">
              <td colspan="6" class="py-16 text-center text-muted text-xs">
                {{ tExt.emptySuggestion }}
              </td>
            </tr>

            <tr
              v-for="item in paginatedSuggestions"
              :key="item.oem"
              @click="openSuggestionDrawer(item)"
              :class="[
                'cursor-pointer transition-colors',
                selectedSuggestionIds.includes(item.oem)
                  ? 'bg-amber-500/10 border-transparent'
                  : 'hover:bg-amber-500/10',
              ]"
            >
              <td class="py-2 px-3 text-center" @click.stop>
                <input
                  type="checkbox"
                  :checked="selectedSuggestionIds.includes(item.oem)"
                  @change="toggleSuggestionSelect(item.oem)"
                  class="rounded border-line-strong text-amber-500 dark:text-amber-400 focus:ring-0 w-4 h-4 cursor-pointer"
                />
              </td>
              <td class="py-2 px-3">
                <div class="font-bold text-primary">{{ item.name }}</div>
                <div class="text-xs text-accent dark:text-accent font-mono">{{ item.oem }}</div>
              </td>
              <td class="py-2 px-3">
                <span
                  class="bg-rose-500/10 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-2.5 py-1 rounded-lg text-xs font-bold"
                  >{{ item.current_stock }} {{ tExt.unit }}</span
                >
              </td>
              <td class="py-2 px-3 font-mono font-bold text-emerald-600 dark:text-emerald-400 dark:text-emerald-400">
                + {{ item.suggested_qty }}
              </td>
              <td class="py-2 px-3 font-mono text-secondary">
                $ {{ Number(item.unit_price).toFixed(2) }}
              </td>
              <td class="py-2 px-3 font-mono font-bold text-primary">
                $ {{ Number(item.estimated_cost).toFixed(2) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页 -->
      <div
        v-if="suggestionsTotalPages > 1"
        class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs shrink-0"
      >
        <span class="text-muted font-medium">
          {{ tExt.showing }}
          <strong class="text-primary">{{
            (suggestionsCurrentPage - 1) * suggestionsPageSize + 1
          }}</strong>
          {{ tExt.to }}
          <strong class="text-primary">{{
            Math.min(
              suggestionsCurrentPage * suggestionsPageSize,
              filteredSuggestions.length,
            )
          }}</strong>
          {{ tExt.of }}
          <strong class="text-primary">{{ filteredSuggestions.length }}</strong>
          {{ tExt.suggestions }}.
        </span>

        <div class="flex items-center gap-3">
          <div
            class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
          >
            <span class="text-muted text-[11px]">{{ tExt.jumpTo }}</span>
            <input
              type="number"
              min="1"
              :max="suggestionsTotalPages"
              v-model.number="jumpSuggestionsPageInput"
              @keyup.enter="handleJumpSuggestionsPage"
              class="w-12 text-center font-mono font-bold text-amber-600 dark:text-amber-500 dark:text-amber-500 bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-amber-500 text-xs"
            />
            <span class="text-muted text-[11px]"
              >/ {{ suggestionsTotalPages }} {{ tExt.page }}</span
            >
            <button
              @click="handleJumpSuggestionsPage"
              class="bg-amber-500/10 dark:bg-amber-950/30 hover:bg-amber-100 text-amber-600 dark:text-amber-500 dark:text-amber-500 px-2.5 py-1 rounded-lg font-bold transition-colors cursor-pointer text-[11px]"
            >
              {{ tExt.jumpBtn }}
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              @click="suggestionsCurrentPage--"
              :disabled="suggestionsCurrentPage === 1"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
            >
              {{ "Anterior" }}
            </button>
            <span class="px-3 py-1 font-mono font-bold text-primary"
              >{{ suggestionsCurrentPage }} / {{ suggestionsTotalPages }}</span
            >
            <button
              @click="suggestionsCurrentPage++"
              :disabled="suggestionsCurrentPage === suggestionsTotalPages"
              class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted transition-colors cursor-pointer"
            >
              {{ "Siguiente" }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ================= 模块三：供应商管理 ================= -->
    <SuppliersView
      v-if="activeTab === 'suppliers'"
      v-model:search="orderSearchQuery"
    />

    <!-- 订单详情 Drawer -->
    <SideDrawer
      :visible="isOrderDrawerVisible"
      :title="tExt.orderDetailTitle"
      icon="Doc"
      @close="isOrderDrawerVisible = false"
    >
      <div class="p-6 space-y-6" v-if="currentOrderDetail">
        <div class="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colSupplier }}
            </p>
            <p class="font-bold text-primary">
              {{ getSupplierName(currentOrderDetail.supplier_id) }}
            </p>
          </div>
          <div>
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colStatus }}
            </p>
            <p class="font-bold text-primary">
              {{
                currentOrderDetail.status === "PENDING"
                  ? tExt.stPending
                  : currentOrderDetail.status === "received"
                    ? tExt.stReceived
                    : tExt.stCancelled
              }}
            </p>
          </div>
          <div>
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colTime }}
            </p>
            <p class="font-mono text-primary">
              {{ formatDate(currentOrderDetail.created_at) }}
            </p>
          </div>
          <div>
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              PO NO.
            </p>
            <p class="font-mono font-bold text-accent dark:text-accent">
              {{ currentOrderDetail.po_no }}
            </p>
          </div>
        </div>

        <div
          class="bg-surface-raised/50 p-4 rounded-xl border border-line space-y-3"
        >
          <div
            v-for="(item, idx) in parsedDetailItems"
            :key="idx"
            class="flex justify-between items-center text-sm border-b border-line last:border-0 pb-2 last:pb-0"
          >
            <div>
              <div class="font-bold text-primary">{{ item.name }}</div>
              <div class="text-xs font-mono text-muted">
                {{ item.oem }} × {{ item.quantity }}
              </div>
            </div>
            <div class="font-mono font-bold text-emerald-600 dark:text-emerald-400 dark:text-emerald-400">
              ${{ (item.quantity * item.unit_price).toFixed(2) }}
            </div>
          </div>
        </div>

        <div
          class="flex justify-between items-center pt-4 border-t border-line"
        >
          <span class="text-sm font-bold text-primary">{{
            tExt.totalAmount
          }}</span>
          <span class="text-xl font-black font-mono text-accent dark:text-accent"
            >$ {{ currentOrderDetail.total_amount_usd.toFixed(2) }}</span
          >
        </div>
      </div>
      <template #footer>
        <div
          class="px-6 py-4 border-t border-line flex items-center justify-between gap-3 bg-surface-raised/50"
        >
          <!-- 新增的 A4 打印按钮 -->
          <button
            @click="printA4PurchaseOrder(currentOrderDetail)"
            class="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer flex items-center gap-2"
          >
            {{ tExt.btnPrintA4 }}
          </button>
          <div
            v-if="currentOrderDetail?.status === 'PENDING'"
            class="flex items-center gap-3"
          >
            <button
              @click="cancelOrder(currentOrderDetail.id)"
              class="px-5 py-2.5 bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 rounded-xl text-xs font-bold transition-colors cursor-pointer"
            >
              {{ tExt.btnVoid }}
            </button>
            <button
              @click="receiveOrder(currentOrderDetail.id)"
              class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer"
            >
              {{ tExt.btnReceive }}
            </button>
          </div>
        </div>
      </template>
    </SideDrawer>

    <!-- 补货详情 Drawer -->
    <SideDrawer
      :visible="isSuggestionDrawerVisible"
      :title="tExt.suggestionDetailTitle"
      icon="⚡"
      @close="isSuggestionDrawerVisible = false"
    >
      <div class="p-6 space-y-5" v-if="currentSuggestion">
        <div
          class="bg-amber-500/10 p-4 rounded-xl border border-amber-100 space-y-1 text-center"
        >
          <div class="text-xs text-amber-600 dark:text-amber-500 dark:text-amber-500 font-semibold">
            {{ tExt.colSuggestQty }}
          </div>
          <div class="font-black text-amber-600 dark:text-amber-500 dark:text-amber-500 text-3xl font-mono">
            + {{ currentSuggestion.suggested_qty }}
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4 text-sm">
          <div class="col-span-2">
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colPart }}
            </p>
            <p class="font-bold text-primary">{{ currentSuggestion.name }}</p>
            <p class="font-mono text-accent dark:text-accent text-xs mt-1">
              {{ currentSuggestion.oem }}
            </p>
          </div>
          <div>
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colStock }}
            </p>
            <p class="font-bold text-rose-600 dark:text-rose-400 dark:text-rose-400">
              {{ currentSuggestion.current_stock }}
            </p>
          </div>
          <div>
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colLastPrice }}
            </p>
            <p class="font-mono font-bold text-primary">
              $ {{ Number(currentSuggestion.unit_price).toFixed(2) }}
            </p>
          </div>
          <div class="col-span-2">
            <p class="text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colEstCost }}
            </p>
            <p class="font-mono font-bold text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 text-lg">
              $ {{ Number(currentSuggestion.estimated_cost).toFixed(2) }}
            </p>
          </div>
        </div>
      </div>
      <template #footer>
        <div
          class="px-6 py-4 border-t border-line flex items-center justify-end gap-3"
        >
          <button
            @click="addSuggestionToCart"
            class="px-6 py-2.5 bg-amber-500 hover:bg-amber-600 text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer"
          >
            {{ tExt.addToPo }}
          </button>
        </div>
      </template>
    </SideDrawer>

    <!-- 新建采购单弹窗 -->
    <div
      v-if="isCreateModalVisible"
      @click.self="isCreateModalVisible = false"
      class="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-50 p-4 transition-all"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl w-[90vw] max-w-[1000px] h-[85vh] max-h-[850px] border border-line flex flex-col overflow-visible"
      >
        <div
          class="flex items-center justify-between border-b border-line/60 p-6 pb-4 shrink-0 bg-surface-raised/50 rounded-t-3xl"
        >
          <div class="flex items-center gap-2">
            <span class="text-xl"></span>
            <h3 class="font-bold text-primary text-base">
              {{ tExt.createPoTitle }}
            </h3>
          </div>
          <button
            @click="isCreateModalVisible = false"
            class="text-muted hover:text-primary text-lg font-bold cursor-pointer"
          >
            ×
          </button>
        </div>
        <div class="flex-1 p-6 flex flex-col min-h-0 bg-surface">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4 shrink-0 mb-6">
            <!-- 供应商选择 -->
            <div class="relative">
              <div class="flex gap-2 items-end">
                <div class="relative flex-1">
                  <BaseInput
                    v-model="poForm.supplier_name"
                    @focus="handleSupplierFocus"
                    :label="tExt.colSupplier"
                    :placeholder="tExt.phSupplier"
                  />
                  <div
                    v-if="showSupplierDropdown"
                    class="absolute top-full left-0 mt-1 w-full bg-surface border border-line rounded-xl shadow-xl z-50 py-1 max-h-48 overflow-y-auto"
                  >
                    <div
                      v-for="sup in filteredSuppliers"
                      :key="sup.id"
                      @mousedown.prevent="selectSupplier(sup)"
                      class="px-4 py-2.5 hover:bg-accent/10 dark:bg-accent/20 hover:bg-surface-raised cursor-pointer transition-colors flex items-center justify-between border-b border-slate-50 last:border-0"
                    >
                      <div class="text-sm font-bold text-primary">
                        {{ sup.name }}
                      </div>
                      <div class="text-[10px] text-muted font-mono">
                        {{ tExt.colSupplierDebt }}: ${{ sup.debt_usd || 0 }}
                      </div>
                    </div>
                    <div
                      v-if="
                        poForm.supplier_name.trim() &&
                        filteredSuppliers.length === 0
                      "
                      class="px-4 py-3 text-center text-xs text-muted"
                    >
                      {{ tExt.noSupplierFound }}
                    </div>
                  </div>
                </div>
                <button
                  @click="openSupplierModal"
                  type="button"
                  class="px-4 py-2.5 mb-0.5 bg-accent/10 dark:bg-accent/20 /30 hover:bg-blue-100 text-accent dark:text-accent dark:text-accent border rounded-xl text-xs font-bold transition-colors cursor-pointer shrink-0"
                >
                  {{ tExt.newSupBtn }}
                </button>
              </div>
            </div>

            <!-- 单号 -->
            <div>
              <BaseInput
                v-model="poForm.po_no"
                :label="tExt.poRefLabel"
                :placeholder="tExt.poRefPlaceholder"
              />
            </div>
          </div>

          <div class="flex-1 flex flex-col min-h-0">
            <div
              class="flex items-center justify-between border-b border-line pb-2 shrink-0 mb-3"
            >
              <label class="block text-xs font-bold text-muted uppercase">{{
                tExt.poItemsLabel
              }}</label>
              <div class="flex items-center gap-3">
                <button
                  @click="$emit('navigate', 'parts')"
                  class="text-xs text-amber-600 dark:text-amber-500 dark:text-amber-500 hover:text-amber-700 dark:text-amber-400 hover:underline cursor-pointer"
                >
                  {{ tExt.findPartLink }}
                </button>
                <button
                  @click="addPOLine"
                  class="text-xs bg-accent/10 dark:bg-accent/20 /30 hover:bg-blue-100 text-accent dark:text-accent dark:text-accent px-3 py-1.5 rounded-lg font-bold transition-colors cursor-pointer"
                >
                  {{ tExt.addLineBtn }}
                </button>
              </div>
            </div>

            <div class="flex-1 overflow-y-auto space-y-3 pr-2 pb-10">
              <div
                v-for="(item, index) in poForm.items"
                :key="index"
                class="grid grid-cols-12 gap-3 items-start bg-surface-raised/50 p-3 rounded-xl border border-line/60 relative"
              >
                <div class="col-span-5 relative">
                  <div
                    @click="openPartDropdown(item)"
                    class="w-full bg-surface border border-line rounded-lg px-3 py-2 text-sm font-medium outline-none cursor-pointer flex items-center justify-between hover:border-blue-400 transition-colors"
                  >
                    <span v-if="item.oem" class="truncate text-primary"
                      >{{ item.oem }} - {{ item.name }}</span
                    >
                    <span v-else class="text-muted">{{
                      tExt.searchPartPlaceholder
                    }}</span>
                    <svg
                      class="w-4 h-4 text-muted shrink-0"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        stroke-linecap="round"
                        stroke-linejoin="round"
                        stroke-width="2"
                        d="M19 9l-7 7-7-7"
                      ></path>
                    </svg>
                  </div>
                  <div
                    v-if="item.showDropdown"
                    class="absolute top-full left-0 mt-1 w-[500px] bg-surface border border-line rounded-xl shadow-2xl z-[100] p-2 space-y-2"
                  >
                    <BaseSearchInput
                      v-model="item.searchQuery"
                      :placeholder="tExt.searchPartDropdown"
                    />
                    <div class="max-h-64 overflow-y-auto space-y-1">
                      <div
                        v-for="p in getFilteredParts(item.searchQuery)"
                        :key="p.id"
                        @click="selectPartForItem(item, p)"
                        class="p-2 rounded-lg hover:bg-accent/10 dark:bg-accent/20 hover:bg-surface-raised cursor-pointer transition-colors border hover:border-transparent"
                      >
                        <div class="text-sm font-bold text-primary">
                          {{ p.oem }} - {{ p.name }}
                        </div>
                        <div class="text-[10px] text-muted font-mono">
                          {{ tExt.stockLabel }}: {{ p.stock }} |
                          {{ tExt.lastPriceLabel }}: ${{ p.cost_price || 0 }}
                        </div>
                      </div>
                      <div
                        v-if="getFilteredParts(item.searchQuery).length === 0"
                        class="text-center py-4 text-xs text-muted"
                      >
                        {{ tExt.noPartFound }}
                      </div>
                    </div>
                  </div>
                </div>

                <div class="col-span-2">
                  <BaseInput
                    v-model.number="item.quantity"
                    type="number"
                    min="1"
                    :placeholder="tExt.qtyLabel"
                  />
                </div>

                <div class="col-span-2">
                  <BaseInput
                    v-model.number="item.unit_price"
                    type="number"
                    step="0.01"
                    min="0"
                    :placeholder="tExt.priceLabel"
                  />
                </div>

                <div
                  class="col-span-2 text-right font-mono font-bold text-primary mt-2"
                >
                  $
                  {{
                    ((item.quantity || 0) * (item.unit_price || 0)).toFixed(2)
                  }}
                </div>
                <div class="col-span-1 text-center mt-2">
                  <button
                    @click="removePOLine(index)"
                    class="text-rose-500 dark:text-rose-400 dark:text-rose-400 hover:bg-rose-500/10 dark:bg-rose-950/30 dark:hover:bg-rose-900/30 p-1.5 rounded-lg transition-colors cursor-pointer"
                  ></button>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div
          class="flex items-center justify-between border-t border-line/60 p-6 pt-4 bg-surface-raised/50 shrink-0 rounded-b-3xl"
        >
          <div class="text-sm text-secondary">
            {{ tExt.poTotalLabel }}:
            <span
              class="font-black text-accent dark:text-accent dark:text-accent text-xl font-mono"
              >$ {{ totalPOAmount.toFixed(2) }}</span
            >
          </div>
          <div class="flex items-center gap-3">
            <button
              @click="isCreateModalVisible = false"
              class="px-5 py-2.5 bg-slate-200 hover:bg-slate-300 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
            >
              {{ t.common.cancel }}
            </button>
            <button
              @click="submitPO"
              :disabled="isSubmittingPO"
              class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-sm font-bold shadow-sm transition-all cursor-pointer disabled:opacity-50"
            >
              {{ isSubmittingPO ? tExt.creating : tExt.createPoBtn }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 新建供应商弹窗 -->
    <div
      v-if="isSupplierModalVisible"
      @click.self="isSupplierModalVisible = false"
      class="fixed inset-0 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center z-[60] p-6"
    >
      <div
        class="bg-surface rounded-xl shadow-2xl max-w-md w-full overflow-hidden border border-line flex flex-col animate-in zoom-in-95 duration-150"
      >
        <div
          class="p-5 border-b border-line/60 flex items-center justify-between bg-surface-raised/50 shrink-0"
        >
          <h3 class="font-extrabold text-base text-primary">
            {{ tExt.newSupTitle }}
          </h3>
          <button
            @click="isSupplierModalVisible = false"
            class="text-muted hover:text-primary font-bold text-base p-1 cursor-pointer"
          >
            ×
          </button>
        </div>
        <div class="p-5 space-y-4">
          <div class="space-y-4">
            <BaseInput
              v-model="newSupplierForm.name"
              :label="tExt.colSupplier + ' *'"
              :placeholder="tExt.phSupplier"
            />
            <div class="grid grid-cols-2 gap-4">
              <BaseInput
                v-model="newSupplierForm.contact_person"
                :label="tExt.contactLabel"
                :placeholder="tExt.phContact"
              />
              <BaseInput
                v-model="newSupplierForm.phone"
                :label="tExt.phoneLabel"
                :placeholder="tExt.phPhone"
              />
            </div>
            <BaseInput
              v-model="newSupplierForm.address"
              :label="tExt.addressLabel"
              :placeholder="tExt.optional"
            />
          </div>
        </div>

        <!-- 底部按钮区 -->
        <div
          class="p-5 border-t border-line/60 flex justify-end gap-3 bg-surface-raised/50"
        >
          <button
            @click="isSupplierModalVisible = false"
            class="px-5 py-2.5 bg-slate-200 hover:bg-slate-300 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ t.common.cancel }}
          </button>
          <button
            @click="saveNewSupplier"
            :disabled="isSavingSupplier"
            class="px-6 py-2.5 bg-accent hover:bg-accent-hover text-white rounded-xl text-xs font-bold shadow-sm transition-all cursor-pointer disabled:opacity-50"
          >
            {{ isSavingSupplier ? "..." : tExt.saveSupBtn }}
          </button>
        </div>
      </div>
    </div>

    <!-- 确认弹窗 -->
    <ConfirmDialog
      :visible="isConfirmVisible"
      overlay-class="bg-slate-950/60"
      :title="confirmTitle"
      :message="confirmMessage"
      :cancel-text="t.common.cancel"
      :confirm-text="tExt.confirmBtn"
      @cancel="isConfirmVisible = false"
      @confirm="executeConfirm"
    />
  </div>

  <!-- A4 打印区域 -->
  <Teleport to="body">
    <div v-if="a4PrintData" class="a4-print-only" id="a4-print-section">
      <div class="a4-header">
        <div class="company-info">
          <h1>TOSTIYK (TK)</h1>
          <p>RIF: J-31234567-8</p>
          <p>Valera, Estado Trujillo - Venezuela</p>
          <p>Tel: +58 412-0000000</p>
        </div>
        <div class="document-info">
          <h2>{{ $tv("Carga de inventario") }}</h2>
          <p>
            <strong>{{ "Nro:" }}</strong> {{ a4PrintData.po_no }}
          </p>
          <p>
            <strong>{{ $tv('Fecha:') }}</strong>
            {{ formatDate(a4PrintData.created_at) }}
          </p>
        </div>
      </div>

      <div class="a4-parties">
        <div class="supplier-box">
          <h3>{{ $tv('Info Proveedor') }}</h3>
          <p>
            <strong>{{ $tv('Nombre:') }}</strong>
            {{ getSupplierName(a4PrintData.supplier_id) }}
          </p>
          <p>
            <strong>{{ $tv('Estado:') }}</strong>
            {{
              a4PrintData.status === "PENDING"
                ? "Pendiente"
                : a4PrintData.status === "received"
                  ? $tv("Cargado al inventario")
                  : "Anulado"
            }}
          </p>
        </div>
      </div>

      <table class="a4-table">
        <thead>
          <tr>
            <th width="5%">#</th>
            <th width="40%">{{ $tv('Nombre / Descripción') }}</th>
            <th width="20%">{{ $tv('Código OEM') }}</th>
            <th width="10%">{{ $tv('Cantidad') }}</th>
            <th width="12%">{{ tExt.colUnitPrice }}</th>
            <th width="13%">{{ tExt.colSubtotal }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in parsedA4DetailItems" :key="index">
            <td>{{ index + 1 }}</td>
            <td>{{ item.name }}</td>
            <td>{{ item.oem }}</td>
            <td>{{ item.quantity }}</td>
            <td>${{ Number(item.unit_price || 0).toFixed(2) }}</td>
            <td>
              ${{ Number(item.quantity * item.unit_price || 0).toFixed(2) }}
            </td>
          </tr>
        </tbody>
      </table>

      <div class="a4-totals">
        <div class="total-box">
          <p>
            {{ $tv('Monto total (USD):')
            }}<strong
              >${{
                Number(a4PrintData.total_amount_usd || 0).toFixed(2)
              }}</strong
            >
          </p>
          <p>
            {{ $tv('Monto total (VES):')
            }}<strong
              >Bs.
              {{
                Number((a4PrintData.total_amount_usd || 0) * bcvRate).toFixed(2)
              }}</strong
            >
          </p>
        </div>
      </div>

      <div class="a4-signatures">
        <div class="sign-box">
          <p>{{ $tv('Firma quien entrega:') }}</p>
          <div class="sign-line"></div>
        </div>
        <div class="sign-box">
          <p>{{ $tv('Firma / Sello receptor:') }}</p>
          <div class="sign-line"></div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed, watch } from "vue";
import {
  Package,
  Search,
  XCircle,
  Trash2,
  Printer,
  Plus,
  ShoppingCart,
  Zap,
  CheckCircle2,
  RefreshCw,
  FileText,
  Building2,
} from "lucide-vue-next";
import { useI18n, localize } from "../composables/useI18n";
import { useInventory } from "../composables/useInventory";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";
import SuppliersView from "./SuppliersView.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";

const { t } = useI18n();
const { showToast } = useNotifications();
const { partsList, fetchParts, bcvRate } = useInventory();

const emit = defineEmits(["navigate"]);

const tExt = computed(() => {
  return localize({
    tabOrders: "Órdenes de Compra",
    tabSuggestions: "Reabastecimiento",
    tabSuppliers: "Proveedores",
    newPo: "Nueva Orden",
    subTabCurrent: "Pendientes",
    subTabHistory: "Historial",
    selected: "Seleccionados",
    batchVoid: "Anular Lote",
    deselect: "Deseleccionar",
    colPoNo: "Nro. Orden",
    colSupplier: "Proveedor",
    colSupplierDebt: "Deuda Proveedor",
    colItems: "Detalle",
    colStatus: "Estado",
    colTime: "Hora",
    emptyCurrent: "No hay órdenes pendientes",
    emptyHistory: "No hay historial de órdenes",
    stReceived: "Cargado al inventario",
    stPending: "Pendiente",
    stCancelled: "Anulado",
    btnDetail: "Detalle",
    btnVoid: "Anular",
    btnReceive: "Carga de inventario",
    showing: "Mostrando",
    to: "a",
    of: "de",
    items: "registros",
    jumpTo: "Ir a",
    page: "Página",
    jumpBtn: "Ir",
    prevPage: "Anterior",
    nextPage: "Siguiente",
    suggestionTitle: "Sugerencias de Reabastecimiento",
    suggestionSubtitle: "Sistema filtra productos con stock menor a 5",
    addToPo: "Añadir a Orden",
    colPart: "Producto (OEM & Nombre)",
    colStock: "Stock Actual",
    colSuggestQty: "Cant. Sugerida",
    colLastPrice: "Último Costo",
    colEstCost: "Costo Estimado",
    searchOrderSupplier: "Buscar orden/proveedor...",
    colUnitPrice: "P. Unitario (USD)",
    colSubtotal: "Subtotal (USD)",
    emptySuggestion: "¡Stock saludable, no hay sugerencias!",
    unit: "uds",
    suggestions: "sugerencias",
    orderDetailTitle: "Detalle de Orden",
    totalAmount: "Costo Total",
    suggestionDetailTitle: "Detalle de Reabastecimiento",
    createPoTitle: "Nueva Orden de Compra (PO)",
    phSupplier: "Buscar o seleccionar proveedor...",
    noSupplierFound: 'No encontrado, use "+Nuevo"',
    newSupBtn: "Nuevo",
    poRefLabel: "Nro. de Orden (Ref)",
    poRefPlaceholder: "Dejar vacío para autogenerar",
    poItemsLabel: "Detalle de Productos",
    findPartLink: "¿No encuentra? Ir a inventario",
    addLineBtn: "Añadir línea",
    searchPartPlaceholder: "Buscar y seleccionar...",
    searchPartDropdown: "Buscar por OEM o nombre...",
    stockLabel: "Stock",
    lastPriceLabel: "Costo",
    noPartFound: "No se encontraron productos",
    qtyLabel: "Cantidad",
    priceLabel: "Precio Costo",
    poTotalLabel: "Costo Total",
    creating: "Creando...",
    createPoBtn: "Confirmar Orden",
    newSupTitle: "Nuevo Proveedor",
    contactLabel: "Contacto",
    phoneLabel: "Teléfono",
    addressLabel: "Dirección",
    optional: "Opcional",
    phContact: "Ej: Juan",
    phPhone: "Ej: +58 412...",
    saving: "Guardando...",
    saveSupBtn: "Guardar Proveedor",
    confirmBtn: "Confirmar",
    btnPrintA4: "Imprimir A4",
    confirmVoidTitle: "Confirmar Anulación",
    confirmVoidMsg: "¿Anular esta orden? No se puede deshacer.",
    confirmReceiveTitle: "Confirmar carga de inventario",
    confirmReceiveMsg: "¿Confirmar carga de inventario? El inventario aumentará.",
    toastNoName: "Ingrese el nombre del proveedor",
    toastSupCreated: "Proveedor creado",
    toastOrderVoided: "Orden anulada",
    toastReceiveSuccess: "Carga de inventario exitosa",
    toastPoCreated: "Orden creada",
    toastBatchVoided: "Anulados",
  });
});

const activeTab = ref("orders");
const orderSearchQuery = ref("");
const orderStartDate = ref("");
const orderEndDate = ref("");
const ordersList = ref([]);
const suppliersList = ref([]);

// 订单状态与分页
const orderSubTab = ref("current");
const selectedOrderIds = ref([]);
const ordersCurrentPage = ref(1);
const ordersPageSize = 10;
const jumpOrdersPageInput = ref(1);

const displayedOrders = computed(() => {
  let result = ordersList.value;

  // 1. 子Tab过滤
  if (orderSubTab.value === "current") {
    result = result.filter((o) => o.status === "PENDING");
  } else {
    result = result.filter(
      (o) => o.status === "received" || o.status === "CANCELLED",
    );
  }

  // 2. 搜索词过滤 (单号或供应商名)
  const q = orderSearchQuery.value?.toLowerCase() || "";
  if (q) {
    result = result.filter(
      (o) =>
        o.po_no?.toLowerCase().includes(q) ||
        o.supplier_name?.toLowerCase().includes(q) ||
        (o.supplier && o.supplier.toLowerCase().includes(q)),
    );
  }

  // 3. 日期过滤
  if (orderStartDate.value)
    result = result.filter(
      (o) => o.created_at && o.created_at.slice(0, 10) >= orderStartDate.value,
    );
  if (orderEndDate.value)
    result = result.filter(
      (o) => o.created_at && o.created_at.slice(0, 10) <= orderEndDate.value,
    );

  return result;
});

const displayedSuppliers = computed(() => {
  let result = suppliersList.value || [];
  const q = orderSearchQuery.value?.toLowerCase() || "";
  if (q) {
    result = result.filter(
      (s) =>
        s.name?.toLowerCase().includes(q) ||
        s.contact_person?.toLowerCase().includes(q) ||
        s.phone?.includes(q),
    );
  }
  // 供应商数据通常没有精确的创建日期，这里我们暂时跳过日期过滤，或者如果后端有 created_at 可以加上
  return result;
});

const ordersTotalPages = computed(
  () => Math.ceil(displayedOrders.value.length / ordersPageSize) || 1,
);
const paginatedOrders = computed(() => {
  const start = (ordersCurrentPage.value - 1) * ordersPageSize;
  return displayedOrders.value.slice(start, start + ordersPageSize);
});

const resetOrderPagination = () => {
  ordersCurrentPage.value = 1;
  jumpOrdersPageInput.value = 1;
};

const handleJumpOrdersPage = () => {
  let target = parseInt(jumpOrdersPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > ordersTotalPages.value) target = ordersTotalPages.value;
  ordersCurrentPage.value = target;
};

const isAllOrdersSelected = computed(() => {
  if (paginatedOrders.value.length === 0) return false;
  return paginatedOrders.value.every((o) =>
    selectedOrderIds.value.includes(o.id),
  );
});

const toggleSelectAllOrders = (e) => {
  if (e.target.checked) {
    const currentIds = paginatedOrders.value.map((o) => o.id);
    selectedOrderIds.value = Array.from(
      new Set([...selectedOrderIds.value, ...currentIds]),
    );
  } else {
    const currentIds = paginatedOrders.value.map((o) => o.id);
    selectedOrderIds.value = selectedOrderIds.value.filter(
      (id) => !currentIds.includes(id),
    );
  }
};

const toggleSelectOrder = (order) => {
  if (selectedOrderIds.value.includes(order.id)) {
    selectedOrderIds.value = selectedOrderIds.value.filter(
      (id) => id !== order.id,
    );
  } else {
    selectedOrderIds.value.push(order.id);
  }
};

const clearOrderSelection = () => {
  selectedOrderIds.value = [];
};

watch(ordersCurrentPage, (val) => {
  jumpOrdersPageInput.value = val;
});

const batchCancelOrders = () => {
  const pendingIds = selectedOrderIds.value.filter((id) => {
    const order = ordersList.value.find((o) => o.id === id);
    return order && order.status === "PENDING";
  });
  if (pendingIds.length === 0)
    return showToast("" + tExt.value.emptyCurrent);
  showConfirm(
    tExt.value.confirmVoidTitle,
    tExt.value.confirmVoidMsg,
    async () => {
      let successCount = 0;
      for (const id of pendingIds) {
        try {
          const res = await apiFetch(`/api/purchase-orders/${id}/cancel`, {
            method: "PUT",
          });
          if (res.ok) successCount++;
        } catch (e) {}
      }
      showToast(`${tExt.value.toastBatchVoided} ${successCount}`);
      selectedOrderIds.value = [];
      fetchOrders();
    },
  );
};

// 智能补货状态与分页
const suggestionsList = ref([]);
const selectedSuggestionIds = ref([]);
const suggestionsCurrentPage = ref(1);
const suggestionsPageSize = 10;
const jumpSuggestionsPageInput = ref(1);

const filteredSuggestions = computed(() => {
  const query = orderSearchQuery.value.trim().toLowerCase();
  if (!query) return suggestionsList.value;
  return suggestionsList.value.filter(
    (item) =>
      item.oem?.toLowerCase().includes(query) ||
      item.name?.toLowerCase().includes(query) ||
      item.brand?.toLowerCase().includes(query),
  );
});
const suggestionsTotalPages = computed(
  () => Math.ceil(filteredSuggestions.value.length / suggestionsPageSize) || 1,
);
const paginatedSuggestions = computed(() => {
  const start = (suggestionsCurrentPage.value - 1) * suggestionsPageSize;
  return filteredSuggestions.value.slice(start, start + suggestionsPageSize);
});

const resetSuggestionPagination = () => {
  suggestionsCurrentPage.value = 1;
  jumpSuggestionsPageInput.value = 1;
};

watch(orderSearchQuery, () => {
  if (activeTab.value === "suggestions") resetSuggestionPagination();
});

const handleJumpSuggestionsPage = () => {
  let target = parseInt(jumpSuggestionsPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > suggestionsTotalPages.value)
    target = suggestionsTotalPages.value;
  suggestionsCurrentPage.value = target;
};

const isAllSuggestionsSelected = computed(() => {
  if (paginatedSuggestions.value.length === 0) return false;
  return paginatedSuggestions.value.every((item) =>
    selectedSuggestionIds.value.includes(item.oem),
  );
});

const toggleSelectAllSuggestions = (e) => {
  if (e.target.checked) {
    const currentOems = paginatedSuggestions.value.map((item) => item.oem);
    selectedSuggestionIds.value = Array.from(
      new Set([...selectedSuggestionIds.value, ...currentOems]),
    );
  } else {
    const currentOems = paginatedSuggestions.value.map((item) => item.oem);
    selectedSuggestionIds.value = selectedSuggestionIds.value.filter(
      (oem) => !currentOems.includes(oem),
    );
  }
};

const toggleSuggestionSelect = (oem) => {
  if (selectedSuggestionIds.value.includes(oem))
    selectedSuggestionIds.value = selectedSuggestionIds.value.filter(
      (id) => id !== oem,
    );
  else selectedSuggestionIds.value.push(oem);
};

watch(suggestionsCurrentPage, (val) => {
  jumpSuggestionsPageInput.value = val;
});

// 抽屉与弹窗状态
const isOrderDrawerVisible = ref(false);
const currentOrderDetail = ref(null);

const isSuggestionDrawerVisible = ref(false);
const currentSuggestion = ref(null);

const isCreateModalVisible = ref(false);
const isSubmittingPO = ref(false);
const poForm = ref({ supplier_name: "", po_no: "", items: [] });
const showSupplierDropdown = ref(false);

const isSupplierModalVisible = ref(false);
const isSavingSupplier = ref(false);
const newSupplierForm = ref({
  name: "",
  contact_person: "",
  phone: "",
  address: "",
});

const isConfirmVisible = ref(false);
const confirmTitle = ref("");
const confirmMessage = ref("");
let confirmCallback = null;

const showConfirm = (title, message, action) => {
  confirmTitle.value = title;
  confirmMessage.value = message;
  confirmCallback = action;
  isConfirmVisible.value = true;
};

const executeConfirm = async () => {
  if (confirmCallback) await confirmCallback();
  isConfirmVisible.value = false;
};

const handleKeydown = (e) => {
  if (e.key === "Escape") {
    if (isConfirmVisible.value) isConfirmVisible.value = false;
    else if (isSupplierModalVisible.value) isSupplierModalVisible.value = false;
    else if (isCreateModalVisible.value) isCreateModalVisible.value = false;
    else if (isOrderDrawerVisible.value) isOrderDrawerVisible.value = false;
    else if (isSuggestionDrawerVisible.value)
      isSuggestionDrawerVisible.value = false;
  }
};

const openOrderDrawer = (order) => {
  currentOrderDetail.value = order;
  isOrderDrawerVisible.value = true;
};

const openSuggestionDrawer = (item) => {
  currentSuggestion.value = item;
  isSuggestionDrawerVisible.value = true;
};

const addSuggestionToCart = () => {
  if (!currentSuggestion.value) return;
  if (!selectedSuggestionIds.value.includes(currentSuggestion.value.oem)) {
    selectedSuggestionIds.value.push(currentSuggestion.value.oem);
  }
  isSuggestionDrawerVisible.value = false;
  showToast("" + tExt.value.addToPo);
};

const parsedDetailItems = computed(() => {
  if (!currentOrderDetail.value?.items_json) return [];
  try {
    return JSON.parse(currentOrderDetail.value.items_json);
  } catch (e) {
    return [];
  }
});

const cancelOrder = (id) => {
  showConfirm(
    tExt.value.confirmVoidTitle,
    tExt.value.confirmVoidMsg,
    async () => {
      try {
        const res = await apiFetch(`/api/purchase-orders/${id}/cancel`, {
          method: "PUT",
        });
        if (res.ok) {
          showToast("" + tExt.value.toastOrderVoided);
          fetchOrders();
          if (currentOrderDetail.value?.id === id)
            isOrderDrawerVisible.value = false;
        }
      } catch (e) {
        showToast(t.common_extra.updateError);
      }
    },
  );
};

const getSupplierDebt = (id) => {
  const sup = suppliersList.value.find((s) => s.id === id);
  return sup ? sup.debt_usd || 0 : 0;
};

const fetchSuppliers = async () => {
  try {
    const res = await apiFetch("/api/suppliers");
    if (res.ok) suppliersList.value = await res.json();
  } catch (e) {
    console.error(e);
  }
};

const handleSupplierFocus = () => {
  showSupplierDropdown.value = true;
  fetchSuppliers(); // 每次聚焦输入框，强制向后端要最新数据
};

watch(activeTab, (newVal) => {
  if (newVal === "suggestions") fetchSuggestions();
  else if (newVal === "orders") fetchOrders();
});

const formatDate = (dateStr) => {
  if (!dateStr) return "-";
  return dateStr.replace("T", " ").substring(0, 16);
};

const getSupplierName = (id) => {
  const sup = suppliersList.value.find((s) => s.id === id);
  return sup ? sup.name : `Supplier #${id}`;
};

const getItemsCount = (jsonStr) => {
  try {
    return JSON.parse(jsonStr).length;
  } catch (e) {
    return 0;
  }
};

const fetchOrders = async () => {
  try {
    const res = await apiFetch("/api/purchase-orders");
    if (res.ok) {
      ordersList.value = await res.json();
      clearOrderSelection();
      if (ordersCurrentPage.value > ordersTotalPages.value)
        ordersCurrentPage.value = ordersTotalPages.value;
    }
  } catch (e) {
    console.error(e);
  }
};

const fetchSuggestions = async () => {
  try {
    const res = await apiFetch("/api/procurement/suggestions");
    if (res.ok) {
      const data = await res.json();
      suggestionsList.value = Array.isArray(data) ? data.filter(Boolean) : [];
      selectedSuggestionIds.value = [];
      resetSuggestionPagination();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (error) {
    console.error("Failed to load procurement suggestions", error);
    showToast(t.common_extra.networkError, "error");
  }
};

const generatePOFromSuggestions = () => {
  if (selectedSuggestionIds.value.length === 0) return;
  poForm.value = { supplier_name: "", po_no: "", items: [] };
  selectedSuggestionIds.value.forEach((oem) => {
    const item = suggestionsList.value.find((s) => s.oem === oem);
    if (item) {
      poForm.value.items.push({
        oem: item.oem,
        name: item.name,
        brand: item.brand || "GENERAL",
        quantity: item.suggested_qty,
        unit_price: item.unit_price || 0,
        searchQuery: "",
        showDropdown: false,
      });
    }
  });
  showSupplierDropdown.value = false;
  isCreateModalVisible.value = true;
};

const receiveOrder = (id) => {
  showConfirm(
    tExt.value.confirmReceiveTitle,
    tExt.value.confirmReceiveMsg,
    async () => {
      try {
        const res = await apiFetch(`/api/purchase-orders/${id}/receive`, {
          method: "POST",
        });
        if (res.ok) {
          showToast("" + tExt.value.toastReceiveSuccess);
          fetchOrders();
          await fetchParts();
          await fetchSuppliers();
          if (currentOrderDetail.value?.id === id)
            isOrderDrawerVisible.value = false;
        }
      } catch (e) {
        showToast(t.common_extra.updateError);
      }
    },
  );
};

const openCreateModal = () => {
  poForm.value = { supplier_name: "", po_no: "", items: [] };
  addPOLine();
  showSupplierDropdown.value = false;
  isCreateModalVisible.value = true;
};

const addPOLine = () => {
  poForm.value.items.push({
    oem: "",
    name: "",
    brand: "",
    quantity: 1,
    unit_price: 0,
    searchQuery: "",
    showDropdown: false,
  });
};

const removePOLine = (index) => {
  poForm.value.items.splice(index, 1);
};

const filteredSuppliers = computed(() => {
  let result = suppliersList.value || [];
  const q = orderSearchQuery.value?.toLowerCase() || "";
  if (q) {
    result = result.filter(
      (s) =>
        s.name?.toLowerCase().includes(q) ||
        s.contact_person?.toLowerCase().includes(q) ||
        s.phone?.includes(q),
    );
  }
  return result;
});

const selectSupplier = (sup) => {
  poForm.value.supplier_name = sup.name;
  showSupplierDropdown.value = false;
};

let blurTimeout = null;
const hideSupplierDropdownDelayed = () => {
  blurTimeout = setTimeout(() => {
    showSupplierDropdown.value = false;
  }, 200);
};

const openPartDropdown = (item) => {
  poForm.value.items.forEach((i) => {
    if (i !== item) i.showDropdown = false;
  });
  item.showDropdown = !item.showDropdown;
  item.searchQuery = "";
};

const getFilteredParts = (query) => {
  if (!query || !query.trim()) return partsList.value.slice(0, 10);
  const q = query.toLowerCase().trim();
  return partsList.value
    .filter(
      (p) =>
        p.oem.toLowerCase().includes(q) || p.name.toLowerCase().includes(q),
    )
    .slice(0, 20);
};

const selectPartForItem = (item, part) => {
  item.oem = part.oem;
  item.name = part.name;
  item.brand = part.brand;
  item.unit_price = part.cost_price || part.price || 0;
  item.showDropdown = false;
};

const totalPOAmount = computed(() => {
  return poForm.value.items.reduce(
    (sum, item) =>
      sum + (Number(item.quantity) || 0) * (Number(item.unit_price) || 0),
    0,
  );
});

const openSupplierModal = () => {
  newSupplierForm.value = {
    name: "",
    contact_person: "",
    phone: "",
    address: "",
  };
  isSupplierModalVisible.value = true;
};

const saveNewSupplier = async () => {
  if (!newSupplierForm.value.name.trim())
    return showToast("" + tExt.value.toastNoName);
  isSavingSupplier.value = true;
  try {
    const res = await apiFetch("/api/suppliers", {
      method: "POST",
      body: JSON.stringify(newSupplierForm.value),
    });
    if (res.ok) {
      const data = await res.json();
      showToast("" + tExt.value.toastSupCreated);
      await fetchSuppliers();
      poForm.value.supplier_name = data.name;
      isSupplierModalVisible.value = false;
    }
  } catch (e) {
    showToast(t.common_extra.updateError);
  } finally {
    isSavingSupplier.value = false;
  }
};

const submitPO = async () => {
  const finalSupplierName = poForm.value.supplier_name.trim() || "Default";
  const validItems = poForm.value.items.filter((i) => i.oem && i.quantity > 0);
  if (validItems.length === 0) return showToast(t.common_extra.updateError);

  isSubmittingPO.value = true;
  try {
    const payload = {
      supplier_name: finalSupplierName,
      po_no: poForm.value.po_no.trim() || null,
      items: validItems.map((i) => ({
        oem: i.oem,
        name: i.name,
        brand: i.brand,
        quantity: Number(i.quantity),
        unit_price: Number(i.unit_price),
      })),
    };
    const res = await apiFetch("/api/purchase-orders", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      showToast("" + tExt.value.toastPoCreated);
      isCreateModalVisible.value = false;
      fetchOrders();
      fetchSuppliers();
      fetchSuggestions();
    }
  } catch (e) {
    showToast(t.common_extra.updateError);
  } finally {
    isSubmittingPO.value = false;
  }
};

// 新增：A4 打印控制
const a4PrintData = ref(null);

const parsedA4DetailItems = computed(() => {
  if (!a4PrintData.value?.items_json) return [];
  try {
    return JSON.parse(a4PrintData.value.items_json);
  } catch (e) {
    return [];
  }
});

const printA4PurchaseOrder = (order) => {
  if (!order) return;
  a4PrintData.value = order;
  // 延迟 100ms 让 Vue 渲染完 A4 DOM，再唤起打印
  setTimeout(() => {
    window.print();
    // 打印完毕/取消后清理，避免占用内存
    setTimeout(() => {
      a4PrintData.value = null;
    }, 1000);
  }, 100);
};

onMounted(() => {
  fetchOrders();
  fetchSuppliers();
  window.addEventListener("keydown", handleKeydown);
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
});
</script>

<style>
/* 屏幕端永远隐藏打印区域 */
@media screen {
  .a4-print-only {
    display: none !important;
  }
}

/* 打印端隐藏所有网页元素，只保留打印区域 */
@media print {
  /* 隐藏所有东西 */
  body > * {
    display: none !important;
  }

  /* 单独显示打印区域 */
  #a4-print-section {
    display: block !important;
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    padding: 20mm;
    background: white;
    font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
    color: #000;
  }

  /* 隐藏浏览器自带的页边距 */
  @page {
    margin: 0;
  }

  /* 以下为 A4 表格排版 */
  .a4-header {
    display: flex;
    justify-content: space-between;
    border-bottom: 2px solid #333;
    padding-bottom: 10px;
    margin-bottom: 20px;
  }
  .company-info h1 {
    font-size: 24px;
    margin: 0 0 5px 0;
  }
  .company-info p {
    font-size: 12px;
    margin: 2px 0;
    color: #555;
  }

  .document-info {
    text-align: right;
  }
  .document-info h2 {
    font-size: 20px;
    margin: 0 0 10px 0;
    text-transform: uppercase;
  }
  .document-info p {
    font-size: 13px;
    margin: 4px 0;
  }

  .a4-parties {
    margin-bottom: 20px;
  }
  .supplier-box {
    border: 1px solid #ccc;
    padding: 10px;
    border-radius: 4px;
  }
  .supplier-box h3 {
    font-size: 14px;
    margin: 0 0 8px 0;
    border-bottom: 1px solid #eee;
    padding-bottom: 4px;
  }
  .supplier-box p {
    font-size: 13px;
    margin: 4px 0;
  }

  .a4-table {
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 20px;
  }
  .a4-table th,
  .a4-table td {
    border: 1px solid #333;
    padding: 8px;
    font-size: 12px;
  }
  .a4-table th {
    background-color: #f0f0f0;
    font-weight: bold;
    text-align: left;
  }

  .a4-totals {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 40px;
  }
  .total-box {
    width: 300px;
    border-top: 2px solid #333;
    padding-top: 10px;
  }
  .total-box p {
    display: flex;
    justify-content: space-between;
    font-size: 14px;
    margin: 5px 0;
  }

  .a4-signatures {
    display: flex;
    justify-content: space-between;
    margin-top: 60px;
  }
  .sign-box {
    width: 200px;
    text-align: center;
  }
  .sign-box p {
    font-size: 13px;
    font-weight: bold;
    margin-bottom: 40px;
  }
  .sign-line {
    border-bottom: 1px solid #333;
  }
}
</style>
