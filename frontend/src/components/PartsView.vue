<!-- src/components/PartsView.vue -->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <!-- ==================== 第一层：页面大标题 ==================== -->
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 class="text-xl font-bold text-primary flex items-center gap-2">
          <Package :size="20" class="text-accent dark:text-accent" />
          {{ t.inventory.title }}
        </h2>
        <p class="text-xs text-muted mt-1">
          {{ "Gestión de entradas, salidas y precios." }}
        </p>
      </div>
    </div>

    <!-- ==================== 一级导航 Tabs ==================== -->
    <div class="flex items-center gap-6 border-b border-line pb-px mt-2 mb-4">
      <button
        data-testid="tab-inventory"
        @click="mainTab = 'inventory'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          mainTab === 'inventory'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Inventario
      </button>
      <button
        data-testid="tab-audit"
        @click="mainTab = 'audit'"
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          mainTab === 'audit'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Auditoría
      </button>
      <button
        data-testid="tab-restock"
        @click="
          mainTab = 'restock';
          fetchRestockSuggestions();
        "
        :class="[
          'pb-3 px-2 text-sm font-bold transition-all border-b-2 cursor-pointer',
          mainTab === 'restock'
            ? 'border-accent text-accent dark:text-accent'
            : 'border-transparent text-muted hover:text-primary dark:hover:text-slate-200',
        ]"
      >
        Reabastecimiento
      </button>
    </div>

    <!-- ==================== 主列表区 ==================== -->
    <div v-show="mainTab === 'inventory'">
      <!-- ==================== 第二层：操作工具栏 ==================== -->
      <div
        class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
      >
        <!-- 左侧：搜索与筛选 -->
        <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
          <!-- 搜索框 -->
          <div class="w-full md:w-48 shrink-0">
            <BaseSearchInput
              :model-value="searchQuery"
              @update:model-value="$emit('update:searchQuery', $event)"
              :placeholder="tExt.searchOemName"
            />
          </div>

          <!-- 分类下拉 -->
          <div class="w-32 shrink-0">
            <BaseSelect
              v-model="selectedCategory"
              :options="[
                { label: tExt.allCategories, value: 'ALL' },
                ...categoriesList
                  .filter((c) => c !== 'ALL')
                  .map((c) => ({ label: c, value: c })),
              ]"
            />
          </div>

          <!-- 品牌下拉 -->
          <div class="w-32 shrink-0">
            <BaseSelect
              :model-value="selectedBrand"
              @update:model-value="$emit('update:selectedBrand', $event)"
              :options="[
                { label: tExt.allBrands, value: 'ALL' },
                ...brandsList
                  .filter((b) => b !== 'ALL')
                  .map((b) => ({ label: b, value: b })),
              ]"
            />
          </div>

          <!-- 日期筛选 -->
          <BaseDateRange
            v-model:start-date="startDate"
            v-model:end-date="endDate"
          />
        </div>

        <!-- 右侧：操作按钮 -->
        <div class="flex items-center gap-3 shrink-0">
          <button
            v-if="selectedIds.length > 0"
            @click="openBatchDeleteModal"
            class="flex items-center justify-center gap-2 h-10 bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 border px-4 rounded-xl text-xs font-bold shadow-xs transition-all cursor-pointer"
          >
            <span>{{ tExt.batchDelete }} ({{ selectedIds.length }})</span>
          </button>

          <button
            v-if="hasPermission('parts:manage')" @click.stop="openCreateDrawer"
            class="flex items-center justify-center gap-2 h-10 bg-accent hover:bg-accent-hover text-white px-5 rounded-xl font-bold text-sm shadow-sm transition-all cursor-pointer"
          >
            <Plus :size="16" />
            <span>{{ t.inventory.addBtn }}</span>
          </button>
        </div>
      </div>

      <!-- ==================== 第三层：数据表格 ==================== -->
      <div
        class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
      >
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse min-w-[900px]">
            <thead>
              <tr
                class="bg-surface-raised/80 border-b border-line text-xs font-bold text-muted uppercase tracking-wider"
              >
                <th class="py-2.5 px-3 w-12 text-center">
                  <input
                    type="checkbox"
                    :checked="isAllSelected"
                    @change="toggleSelectAll"
                    class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                  />
                </th>
                <th class="py-2.5 px-3">{{ t.inventory.colImage }}</th>
                <th class="py-2.5 px-3">{{ t.inventory.colOem }}</th>
                <th class="py-2.5 px-3">{{ t.inventory.colName }}</th>
                <th class="py-2.5 px-3">{{ t.inventory.colBin }}</th>
                <th class="py-2.5 px-3">{{ t.inventory.colStock }}</th>
                <th class="py-2.5 px-3">{{ t.inventory.colPriceUsd }}</th>
                <th class="py-2.5 px-3 text-amber-600 dark:text-amber-500 dark:text-amber-500">
                  {{ t.inventory.costPrice }}
                </th>
                <th class="py-2.5 px-3 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400">
                  {{ t.inventory.profit }}
                </th>
                <th class="py-2.5 px-3 text-center">{{ t.common.actions }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line text-sm">
              <tr
                v-for="item in paginatedParts"
                :key="item.id || item.oem"
                :class="[
                ' cursor-pointer group border-l-4 align-middle border-b border-line',
                detailDrawerVisible && editingPart?.id === item.id
                  ? 'bg-accent/5 dark:bg-accent/10 border-l-accent'
                  : 'hover:bg-surface-raised/50 border-l-transparent',
              ]"
                @click="openDetailDrawer(item)"
              >
                <td class="py-2.5 px-3 text-center" @click.stop>
                  <input
                    type="checkbox"
                    :checked="selectedIds.includes(item.id)"
                    @change="toggleSelect(item.id)"
                    class="rounded border-line-strong text-accent dark:text-accent focus:ring-0 w-4 h-4 cursor-pointer"
                  />
                </td>
                <td class="py-2.5 px-3" @click.stop>
                  <div class="flex items-center gap-1.5">
                    <template v-if="parseImages(item.image_url).length > 0">
                      <div
                        @click="
                          $emit('open-gallery', parseImages(item.image_url), 0)
                        "
                        class="w-10 h-10 rounded-xl overflow-hidden border border-line cursor-pointer hover:scale-105 transition-transform shadow-2xs relative group/img"
                      >
                        <img
                          :src="
                            parseImages(item.image_url)[0].startsWith('http')
                              ? parseImages(item.image_url)[0]
                              : apiUrl(parseImages(item.image_url)[0])
                          "
                          class="w-full h-full object-cover"
                        />
                        <div
                          v-if="parseImages(item.image_url).length > 1"
                          class="absolute bottom-0 right-0 bg-slate-900/70 text-white text-[8px] px-1 rounded-tl font-mono"
                        >
                          +{{ parseImages(item.image_url).length - 1 }}
                        </div>
                      </div>
                    </template>
                    <div
                      v-else
                      class="w-10 h-10 rounded-xl bg-surface-muted border border-line flex items-center justify-center text-muted text-[10px] font-bold"
                    >
                      {{ t.inventory.noImage }}
                    </div>
                  </div>
                </td>
                <td class="py-2.5 px-3 font-mono font-bold text-primary">
                  {{ item.oem }}
                </td>
                <td class="py-2.5 px-3 font-medium text-primary">
                  {{ item.name }}
                </td>
                <td class="py-2.5 px-3">
                  <span
                    class="inline-flex items-center gap-1 bg-emerald-500/10 dark:bg-emerald-950/30 text-emerald-700 dark:text-emerald-400 px-2.5 py-1 rounded-lg text-xs font-semibold font-mono border"
                    >{{ item.bin_location || "—" }}</span
                  >
                </td>
                <td
                  class="py-2.5 px-3 font-bold"
                  :class="item.stock <= 5 ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400' : 'text-primary'"
                >
                  {{ item.stock }}
                </td>
                <td class="py-2.5 px-3 font-bold text-accent dark:text-accent">
                  $ {{ Number(item.price || 0).toFixed(2) }}
                </td>
                <td class="py-2.5 px-3 font-bold text-amber-600 dark:text-amber-500 dark:text-amber-500">
                  $ {{ Number(item.cost_price || 0).toFixed(2) }}
                </td>
                <td class="py-2.5 px-3 font-black">
                  <span
                    :class="
                      item.price - (item.cost_price || 0) > 0
                        ? 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
                        : 'text-rose-500 dark:text-rose-400 dark:text-rose-400'
                    "
                    >$
                    {{
                      Number(
                        (item.price || 0) - (item.cost_price || 0),
                      ).toFixed(2)
                    }}<span
                      v-if="
                        formatMarginPct(item.price, item.cost_price) !== null
                      "
                      class="text-[10px] text-muted font-normal ml-1"
                      >({{
                        formatMarginPct(item.price, item.cost_price).toFixed(1)
                      }}%)</span
                    ></span
                  >
                </td>
                <td class="py-2.5 px-3 text-center" @click.stop>
                  <button
                    @click="$emit('delete-part', item)"
                    class="text-xs bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-3 py-1 rounded-lg font-semibold  cursor-pointer"
                  >
                    {{ t.common.delete }}
                  </button>
                </td>
              </tr>
              <tr v-if="filteredParts.length === 0">
                <td colspan="10" class="py-16 text-center text-muted text-sm">
                  <PackageX :size="40" class="mx-auto mb-3 text-slate-300" />{{
                    tExt.emptyParts
                  }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 分页 -->
        <div
          v-if="totalPages > 1"
          class="px-6 py-4 bg-surface-raised border-t border-line flex flex-wrap items-center justify-between gap-4 text-xs"
        >
          <span class="text-muted font-medium">
            {{ tExt.showing }}
            <strong class="text-primary">{{
              (currentPage - 1) * pageSize + 1
            }}</strong>
            {{ tExt.to }}
            <strong class="text-primary">{{
              Math.min(currentPage * pageSize, filteredParts.length)
            }}</strong>
            {{ tExt.of }}
            <strong class="text-primary">{{ filteredParts.length }}</strong>
            {{ tExt.products }}
          </span>
          <div class="flex items-center gap-3">
            <div
              class="flex items-center gap-1.5 bg-surface border border-line rounded-xl px-2 py-1 shadow-2xs"
            >
              <span class="text-muted text-[11px]">{{ tExt.jumpTo }}</span>
              <input
                type="number"
                min="1"
                :max="totalPages"
                v-model.number="jumpPageInput"
                @keyup.enter="handleJumpPage"
                class="w-12 text-center font-mono font-bold text-accent dark:text-accent bg-surface-raised rounded-lg py-1 outline-none border border-line focus:border-accent text-xs"
              />
              <span class="text-muted text-[11px]"
                >/ {{ totalPages }} {{ tExt.page }}</span
              >
              <button
                @click="handleJumpPage"
                class="bg-accent/10 dark:bg-accent/20 hover:bg-blue-100 text-accent dark:text-accent px-2.5 py-1 rounded-lg font-bold  cursor-pointer text-[11px]"
              >
                {{ tExt.jumpBtn }}
              </button>
            </div>
            <div class="flex items-center gap-1.5">
              <button
                @click="currentPage--"
                :disabled="currentPage === 1"
                class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted  cursor-pointer"
              >
                {{ "Anterior" }}
              </button>
              <span class="px-3 py-1 font-mono font-bold text-primary"
                >{{ currentPage }} / {{ totalPages }}</span
              >
              <button
                @click="currentPage++"
                :disabled="currentPage === totalPages"
                class="px-3 py-1.5 rounded-lg border border-line bg-surface font-semibold text-secondary disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-muted  cursor-pointer"
              >
                {{ "Siguiente" }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
    <!-- 闭合主列表区 -->

    <!-- ==================== 通用右侧 Drawer 详情/编辑 ==================== -->
    <SideDrawer
      :overlay="false"
      :visible="detailDrawerVisible"
      :title="
        drawerMode === 'read'
          ? t.inventory.detailTitle
          : drawerMode === 'create'
            ? 'Nuevo Producto'
            : tExt.editTitle
      "
      :icon="
        drawerMode === 'read' ? '📋' : drawerMode === 'create' ? '✨' : '✏️'
      "
      @close="closeDrawer"
    >
      <template #header-actions>
        <div class="flex items-center gap-2 mr-2">
          <template v-if="drawerMode === 'read'">
          <button
            v-if="hasPermission('parts:manage')" @click.stop="onDeleteFromDrawer()"
            class="text-xs bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-4 py-1.5 rounded-lg font-bold  cursor-pointer mr-1"
          >
            Eliminar
          </button>
          <button
          <button
            @click.stop="openLabelPrinter(editingPart)"
            class="text-xs bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 text-primary px-4 py-1.5 rounded-lg font-bold cursor-pointer flex items-center gap-1.5 mr-1"
          >
            <Printer :size="14" /> Etiqueta
          </button>
          <button
            v-if="hasPermission('parts:manage')" @click.stop="switchToEdit"
            class="text-xs bg-accent/10 dark:bg-accent/20 hover:bg-accent/20 text-accent dark:text-accent px-4 py-1.5 rounded-lg font-bold  cursor-pointer"
          >
            Editar
          </button>
            
            
          </template>
          <template
            v-else-if="drawerMode === 'edit' || drawerMode === 'create'"
          >
            <button
              @click.stop="cancelEditOrCreate"
              class="px-4 py-1.5 bg-surface-muted hover:bg-slate-200 text-secondary rounded-lg text-xs font-bold  cursor-pointer"
            >
              {{ t.common.cancel }}
            </button>
            <button
              @click.stop="savePart"
              class="px-4 py-1.5 bg-accent hover:bg-accent-hover text-white rounded-lg text-xs font-bold shadow-sm transition-all cursor-pointer"
            >
              {{ drawerMode === "create" ? "Crear" : tExt.saveChanges }}
            </button>
          </template>
        </div>
      </template>

      <div class="p-6 pb-24 relative">
        <Transition name="fade-slide" mode="out-in">
          <div
            :key="drawerMode + '-' + (editingPart.id || 'new')"
            class="w-full"
          >
            <div v-if="drawerMode === 'read'" class="space-y-5">
              <div
                v-if="parseImages(editingPart.image_url).length > 0"
                class="flex flex-wrap gap-2"
              >
                <div
                  v-for="(img, idx) in parseImages(editingPart.image_url)"
                  :key="idx"
                  @click="
                    $emit(
                      'open-gallery',
                      parseImages(editingPart.image_url),
                      idx,
                    )
                  "
                  class="w-20 h-20 rounded-xl overflow-hidden border border-line cursor-pointer hover:scale-105 transition-transform"
                >
                  <img
                    :src="img.startsWith('http') ? img : apiUrl(img)"
                    class="w-full h-full object-cover"
                  />
                </div>
              </div>
              <div
                v-else
                class="w-full h-24 rounded-xl bg-surface-raised/50 border border-dashed border-line flex items-center justify-center text-muted text-xs"
              >
                {{ t.inventory.noImage }}
              </div>

              <div class="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colOem }}
                  </p>
                  <p class="font-mono font-bold text-primary">
                    {{ editingPart.oem }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colName }}
                  </p>
                  <p class="font-medium text-primary">{{ editingPart.name }}</p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colStock }}
                  </p>
                  <p
                    class="font-bold font-mono"
                    :class="
                      editingPart.stock <= 5 ? 'text-rose-600 dark:text-rose-400 dark:text-rose-400' : 'text-primary '
                    "
                  >
                    {{ editingPart.stock }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colBin }}
                  </p>
                  <p class="font-mono text-primary">
                    {{ editingPart.bin_location || "—" }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colPriceUsd }}
                  </p>
                  <p class="font-bold text-accent dark:text-accent">
                    $ {{ Number(editingPart.price || 0).toFixed(2) }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.costPrice }}
                  </p>
                  <p class="font-bold text-amber-600 dark:text-amber-500 dark:text-amber-500">
                    $ {{ Number(editingPart.cost_price || 0).toFixed(2) }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ tExt.labelTierTaller }}
                  </p>
                  <p class="font-bold text-purple-600 dark:text-purple-400 dark:text-purple-400">
                    $ {{ Number(editingPart.taller_price || 0).toFixed(2) }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ tExt.labelTierMayorista }}
                  </p>
                  <p class="font-bold text-orange-600">
                    $ {{ Number(editingPart.mayorista_price || 0).toFixed(2) }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.profit }}
                  </p>
                  <p
                    class="font-black"
                    :class="
                      editingPart.price - (editingPart.cost_price || 0) > 0
                        ? 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400'
                        : 'text-rose-500 dark:text-rose-400 dark:text-rose-400'
                    "
                  >
                    $
                    {{
                      Number(
                        (editingPart.price || 0) -
                          (editingPart.cost_price || 0),
                      ).toFixed(2)
                    }}<span
                      v-if="
                        formatMarginPct(
                          editingPart.price,
                          editingPart.cost_price,
                        ) !== null
                      "
                      class="text-[11px] text-muted font-normal ml-2"
                      >({{
                        formatMarginPct(
                          editingPart.price,
                          editingPart.cost_price,
                        ).toFixed(1)
                      }}%)</span
                    >
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.taxRate }}
                  </p>
                  <p class="font-bold text-primary">
                    {{
                      editingPart.tax_rate === 0.16
                        ? t.inventory.tax16
                        : editingPart.tax_rate === 0.08
                          ? t.inventory.tax8
                          : t.inventory.tax0
                    }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colCategory }}
                  </p>
                  <p class="text-primary">
                    {{ editingPart.category || tExt.uncategorized }}
                  </p>
                </div>
                <div>
                  <p
                    class="text-[11px] font-semibold text-muted uppercase mb-1"
                  >
                    {{ t.inventory.colBrand }}
                  </p>
                  <p class="text-primary">{{ editingPart.brand || "—" }}</p>
                </div>
              </div>

              <div>
                <p class="text-[11px] font-semibold text-muted uppercase mb-1">
                  {{ "Código de barras" }}
                </p>
                <div
                  v-if="
                    editingPart.barcode && isValidEan13(editingPart.barcode)
                  "
                  class="barcode-paper rounded-xl p-3 flex justify-center"
                >
                  <BarcodeSvg :value="editingPart.barcode" />
                </div>
                <p
                  v-else-if="editingPart.barcode"
                  class="text-xs font-mono text-primary bg-surface-raised/50 rounded-xl p-3"
                >
                  {{ editingPart.barcode }}
                  <span class="text-rose-500 dark:text-rose-400 dark:text-rose-400">(inválido)</span>
                </p>
                <p
                  v-else
                  class="text-xs font-mono text-muted bg-surface-raised/50 rounded-xl p-3"
                >
                  —
                </p>
              </div>

              <div>
                <p class="text-[11px] font-semibold text-muted uppercase mb-1">
                  {{ tExt.crossRef }}
                </p>
                <p
                  class="text-xs font-mono text-secondary bg-surface-raised/50 rounded-xl p-3 whitespace-pre-wrap min-h-[48px]"
                >
                  {{ editingPart.cross_references || "—" }}
                </p>
              </div>
            </div>

            <div
              v-else-if="drawerMode === 'edit' || drawerMode === 'create'"
              class="space-y-4"
            >
              <BaseInput
                v-model="editingPart.oem"
                :label="t.inventory.colOem + ' *'"
                :placeholder="'Ingrese OEM...'"
                :error="fieldErrors.oem"
              />
              <BaseInput
                v-model="editingPart.name"
                :label="t.inventory.colName + ' *'"
                :placeholder="'Ingrese nombre...'"
                :error="fieldErrors.name"
              />
              <div>
                <BaseInput
                  v-model="editingPart.barcode"
                  :label="'Código de barras'"
                  :placeholder="'Ej. 7591234567890 (opcional)'"
                />
                <div class="flex items-center gap-2 mt-1.5">
                  <button
                    type="button"
                    @click="
                      editingPart.barcode = autoGenerateBarcode(
                        editingPart.oem || editingPart.name,
                      )
                    "
                    class="text-xs bg-accent/10 dark:bg-accent/20 hover:bg-accent/20 text-accent dark:text-accent px-3 py-1 rounded-lg font-bold  cursor-pointer"
                  >
                    {{ "Generar" }}
                  </button>
                  <span
                    v-if="
                      editingPart.barcode && !isValidEan13(editingPart.barcode)
                    "
                    class="text-xs text-rose-600 dark:text-rose-400 dark:text-rose-400 font-bold"
                    >EAN-13 inválido</span
                  >
                  <span
                    v-else-if="editingPart.barcode"
                    class="text-xs text-emerald-600 dark:text-emerald-400 dark:text-emerald-400 font-bold"
                    >EAN-13 válido</span
                  >
                </div>
              </div>
              <BaseInput
                v-model="editingPart.category"
                :label="t.inventory.colCategory"
              />
              <BaseInput
                v-model="editingPart.brand"
                :label="t.inventory.colBrand"
              />
              <BaseInput
                v-model.number="editingPart.cost_price"
                type="number"
                :allow-calc="true"
                :label="t.inventory.costPrice"
              />
              <BaseInput
                :model-value="marginPct ?? ''"
                @update:model-value="onMarginInput"
                type="number"
                :label="t.inventory.profitMargin"
                :hint="'Ej: 30 → calcula precio'"
              />
              <BaseInput
                v-model.number="editingPart.price"
                type="number"
                :allow-calc="true"
                :label="t.inventory.colPriceUsd"
              />
              <BaseInput
                v-model.number="editingPart.taller_price"
                type="number"
                :allow-calc="true"
                :label="tExt.labelTierTaller"
              />
              <BaseInput
                v-model.number="editingPart.mayorista_price"
                type="number"
                :allow-calc="true"
                :label="tExt.labelTierMayorista"
              />
              <BaseInput
                v-model.number="editingPart.stock"
                type="number"
                :allow-calc="true"
                :label="t.inventory.colStock"
              />
              <BaseSelect
                v-model.number="editingPart.tax_rate"
                :label="tExt.labelTaxRate"
                :options="[
                  { label: tExt.taxRateStd, value: 0.16 },
                  { label: tExt.taxRateReduced, value: 0.08 },
                  { label: tExt.taxRateExempt, value: 0 },
                ]"
              />
              <BaseInput
                v-model="editingPart.bin_location"
                :label="t.inventory.colBin"
                :placeholder="'Ej. A-01'"
              />
            </div>
          </div>
        </Transition>
      </div>
    
      <!-- 底部固定操作栏 -->
      <div class="absolute bottom-0 left-0 right-0 p-4 bg-surface border-t border-line flex items-center justify-end gap-3 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)] z-10">
        <template v-if="drawerMode === 'read' && editingPart.id">
          
          
        </template>
      </div>

    </SideDrawer>

    <!-- 批量删除确认 -->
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

    <!-- Auditoría 视图 -->
    <InventoryAuditView v-show="mainTab === 'audit'" />

    <!-- Reabastecimiento 视图 -->
    <div v-if="mainTab === 'restock'" class="space-y-4 mt-2">
      <div
        class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-4"
      >
        <p class="text-xs text-amber-700 dark:text-amber-400 font-bold">
          Los productos con stock bajo aparecerán aquí. Selecciónelos para
          generar una orden.
        </p>
        <button
          @click="fetchRestockSuggestions"
          class="text-xs bg-surface border border-line hover:bg-surface-raised h-[38px] px-4 rounded-md font-bold text-secondary  shadow-sm hover:bg-surface-raised cursor-pointer"
        >
          Actualizar
        </button>
      </div>
      <div
        class="bg-surface rounded-xl border border-line/80 shadow-xs flex flex-col overflow-hidden"
      >
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead class="bg-surface-raised/50 shadow-sm z-10">
              <tr
                class="border-b border-line text-xs font-black text-muted uppercase tracking-wider"
              >
                <th class="py-3 px-4 w-12 text-center">
                  <input
                    type="checkbox"
                    :checked="isAllSuggestionsSelected"
                    @change="toggleSelectAllSuggestions"
                    class="rounded border-line-strong text-amber-500 dark:text-amber-400 w-4 h-4 cursor-pointer"
                  />
                </th>
                <th class="py-3 px-4">Producto</th>
                <th class="py-3 px-4">Stock Actual</th>
                <th class="py-3 px-4 text-emerald-600 dark:text-emerald-400 dark:text-emerald-400">Reponer</th>
                <th class="py-3 px-4">Costo</th>
                <th class="py-3 px-4">Total Estimado</th>
              </tr>
            </thead>
            <tbody
              class="divide-y divide-slate-100 dark:divide-slate-700 text-sm"
            >
              <tr v-if="restockSuggestions.length === 0">
                <td
                  colspan="6"
                  class="py-16 text-center text-muted text-xs font-bold"
                >
                  Inventario saludable, sin sugerencias.
                </td>
              </tr>
              <tr
                v-for="item in restockSuggestions"
                :key="item.oem"
                :class="[
                  'transition-colors cursor-pointer',
                  selectedSuggestionIds.includes(item.oem)
                    ? 'bg-amber-500/10 dark:bg-amber-950/30'
                    : 'hover:bg-surface-raised/50',
                ]"
              >
                <td class="py-3 px-4 text-center" @click.stop>
                  <input
                    type="checkbox"
                    :checked="selectedSuggestionIds.includes(item.oem)"
                    @change="toggleSuggestionSelect(item.oem)"
                    class="rounded border-line-strong text-amber-500 dark:text-amber-400 w-4 h-4 cursor-pointer"
                  />
                </td>
                <td class="py-3 px-4">
                  <div class="font-bold text-primary">{{ item.name }}</div>
                  <div class="text-xs text-accent dark:text-accent font-mono">
                    {{ item.oem }}
                  </div>
                </td>
                <td class="py-3 px-4">
                  <span
                    class="bg-rose-500/10 dark:bg-rose-950/30 text-rose-600 dark:text-rose-400 dark:text-rose-400 px-2 py-1 rounded-md text-xs font-bold"
                    >{{ item.current_stock }}</span
                  >
                </td>
                <td class="py-3 px-4 font-mono font-bold text-emerald-600 dark:text-emerald-400 dark:text-emerald-400">
                  + {{ item.suggested_qty }}
                </td>
                <td class="py-3 px-4 font-mono text-secondary">
                  $ {{ Number(item.unit_price).toFixed(2) }}
                </td>
                <td class="py-3 px-4 font-mono font-bold text-primary">
                  $ {{ Number(item.estimated_cost).toFixed(2) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div
          class="p-4 border-t border-line/60 bg-surface-raised/50 flex items-center justify-between shrink-0"
        >
          <span class="text-xs font-bold text-muted"
            >Seleccionados
            <strong class="text-amber-600 dark:text-amber-500 dark:text-amber-500">{{
              selectedSuggestionIds.length
            }}</strong>
            productos</span
          >
          <button
            @click="generatePOFromSuggestions"
            :disabled="selectedSuggestionIds.length === 0"
            class="px-5 h-[38px] bg-amber-500 hover:bg-amber-600 disabled:bg-slate-200 dark:disabled:bg-slate-700 disabled:text-muted text-white rounded-md text-xs font-bold shadow-sm  cursor-pointer"
          >
            Generar Orden
          </button>
        </div>
      </div>
    </div>

    <!-- 防丢失温馨提示弹窗 -->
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

    <!-- 打印标签弹窗 -->
    <Teleport to="body">
      <div v-if="labelModalVisible" class="fixed inset-0 z-[9999] bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-surface print:bg-white rounded-2xl shadow-xl w-full max-w-sm overflow-hidden flex flex-col print:shadow-none print:w-auto print:max-w-none">
          <div class="px-4 py-3 border-b border-line flex justify-between items-center bg-surface">
            <h3 class="font-bold text-primary">Vista Previa de Etiqueta</h3>
            <button @click="labelModalVisible = false" class="text-muted hover:text-primary text-xl font-bold">&times;</button>
          </div>
          <div class="p-6 flex justify-center bg-surface-raised">
            <div id="print-label-area" class="bg-surface border border-line-strong shadow-sm flex flex-col items-center justify-between p-2" style="width: 50mm; height: 30mm; box-sizing: border-box;">
              <div class="text-[10px] font-bold text-center leading-tight line-clamp-2 w-full mb-0.5">
                {{ labelPart?.name }}
              </div>
              <div class="w-full flex justify-center my-0.5">
                <BarcodeSvg v-if="labelPart?.barcode" :value="labelPart.barcode" :height="24" :width="1.2" :font-size="8" />
                <div v-else class="text-[10px] text-muted my-2">Sin código</div>
              </div>
              <div class="w-full flex justify-between items-end">
                <span class="text-[8px] text-muted font-mono leading-none">{{ labelPart?.oem }}</span>
                <span class="text-[13px] font-black leading-none">${{ Number(labelPart?.price || 0).toFixed(2) }}</span>
              </div>
            </div>
          </div>
          <div class="px-4 py-3 border-t border-line bg-surface flex justify-end gap-2 print:hidden">
            <button @click="labelModalVisible = false" class="px-4 py-2 text-xs font-bold text-muted hover:text-primary">Cancelar</button>
            <button @click="printLabel" class="px-4 py-2 bg-accent text-white rounded-lg text-xs font-bold flex items-center gap-2 cursor-pointer hover:bg-accent-hover transition-colors">
               <Printer :size="14" /> Imprimir
            </button>
          </div>
        </div>
      </div>
    </Teleport>
</template>

<script setup>
import { usePermissions } from "../composables/usePermissions";
const { hasPermission } = usePermissions();

import InventoryAuditView from "./InventoryAuditView.vue";
const mainTab = ref("inventory");

import { ref, computed, watch, onMounted, onUnmounted, nextTick } from "vue";
import { Package, XCircle, Trash2, Plus, PackageX, Printer } from "lucide-vue-next";
import { useI18n } from "../composables/useI18n";
import { apiUrl, apiFetch, readApiError } from "../utils/api";
import { autoGenerateBarcode, isValidEan13 } from "../utils/barcode";
import BarcodeSvg from "./ui/BarcodeSvg.vue";
import { useNotifications } from "../composables/useNotifications";
import ConfirmDialog from "./ConfirmDialog.vue";
import SideDrawer from "./SideDrawer.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import { matchSmartSearch } from "../utils/searchUtils";

const props = defineProps({
  partsList: Array,
  searchQuery: String,

  selectedBrand: String,
  brandsList: Array,
  bcvRate: Number,
});

const emit = defineEmits([
  "update:dirty",
  "open-add-modal",
  "open-gallery",
  "delete-part",
  "refresh-data",
  "create-po-from-suggestions",
  "open-audit",
]);
const { t } = useI18n();
const { showToast } = useNotifications();

const tExt = computed(() => {
  return {
    allBrands: "Todas las Marcas",
    allCategories: "Todas las Categorías",
    labelTierTaller: "Precio Taller ($)",
    labelTierMayorista: "Precio Mayorista ($)",
    uncategorized: "Sin categoría",
    batchDelete: "Eliminar Lote",
    batchSelected: "seleccionados",
    emptyParts: "No se encontraron repuestos",
    showing: "Mostrando",
    to: "a",
    of: "de",
    products: "productos",
    jumpTo: "Ir a",
    page: "Página",
    jumpBtn: "Ir",
    prevPage: "Anterior",
    nextPage: "Siguiente",
    editTitle: "Editar Producto",
    crossRef: "Referencias Cruzadas / Notas",
    updateImages: "Actualizar fotos (Opcional)",
    saveChanges: "Guardar Cambios",
    batchDeleteTitle: "Confirmar Eliminación en Lote",
    batchDeleteMsg: `¿Eliminar ${selectedIds.value.length} repuestos seleccionados? No se puede deshacer.`,
    searchOemName: "Buscar OEM / nombre...",
    labelTaxRate: "Tasa de IVA",
    taxRateStd: "16% (Estándar)",
    taxRateReduced: "8% (Reducido)",
    taxRateExempt: "0% (Exento)",
  };
});

const pageSize = 20;
const startDate = ref("");
const endDate = ref("");
const currentPage = ref(1);
const jumpPageInput = ref(1);
const selectedIds = ref([]);
const batchDeleteModalVisible = ref(false);

const selectedCategory = ref("ALL");

const categoriesList = computed(() => {
  return [
    "ALL",
    ...Array.from(
      new Set(
        props.partsList.map((p) => p.category || tExt.value.uncategorized),
      ),
    ),
  ];
});

const detailDrawerVisible = ref(false);
const labelModalVisible = ref(false);
const labelPart = ref(null);

const openLabelPrinter = (part) => {
  labelPart.value = part;
  labelModalVisible.value = true;
};

const printLabel = () => {
  window.print();
};

const drawerMode = ref("read");

const editingPart = ref({
  id: null,
  oem: "",
  name: "",
  brand: "",
  category: "",
  stock: 0,
  price: 0,
  cost_price: 0,
  taller_price: 0,
  mayorista_price: 0,
  barcode: "",
  tax_rate: 0.16,
  bin_location: "",
  cross_references: "",
  image_url: "",
});

const isDirty = ref(false);
watch(isDirty, (val) => emit("update:dirty", val));
const pendingAction = ref(null);
const unsavedModalVisible = ref(false);
let initFlag = false;

watch(
  editingPart,
  () => {
    if (initFlag) return;
    if (drawerMode.value === "edit" || drawerMode.value === "create") {
      isDirty.value = true;
    }
  },
  { deep: true },
);

// 利润率 (%) 双向联动（Margin 口径：售价 = 成本 / (1 − 利润率/100)）
const marginPct = ref(null);
let _marginLock = false;

const formatMarginPct = (price, cost) => {
  const p = Number(price) || 0;
  const c = Number(cost) || 0;
  if (p <= 0 || c <= 0) return null;
  return +(((p - c) / p) * 100).toFixed(2);
};

// 进入编辑 / price / cost 变化时反向同步利润率
watch(
  [
    drawerMode,
    () => editingPart.value.price,
    () => editingPart.value.cost_price,
  ],
  () => {
    if (_marginLock) return;
    if (drawerMode.value !== "edit") return;
    marginPct.value = formatMarginPct(
      editingPart.value.price,
      editingPart.value.cost_price,
    );
  },
  { immediate: true },
);

// 用户输入利润率 → 自动算售价
function onMarginInput(raw) {
  const m = parseFloat(raw);
  if (isNaN(m)) {
    marginPct.value = null;
    return;
  }
  marginPct.value = m;
  const c = Number(editingPart.value.cost_price) || 0;
  if (m < 0 || m >= 100 || c <= 0) return;
  _marginLock = true;
  editingPart.value.price = +(c / (1 - m / 100)).toFixed(2);
  setTimeout(() => {
    _marginLock = false;
  }, 0);
}
const editFiles = ref([]);

const parseImages = (imageUrlStr) => {
  if (!imageUrlStr) return [];
  try {
    const parsed = JSON.parse(imageUrlStr);
    if (Array.isArray(parsed)) return parsed.slice(0, 5);
  } catch (e) {
    if (imageUrlStr.startsWith("http") || imageUrlStr.startsWith("/uploads/"))
      return [imageUrlStr];
  }
  return [];
};

const filteredParts = computed(() => {
  let result = props.partsList || [];

  // 1. 日期过滤
  if (startDate.value) {
    result = result.filter(
      (p) => p.timestamp && p.timestamp.slice(0, 10) >= startDate.value,
    );
  }
  if (endDate.value) {
    result = result.filter(
      (p) => p.timestamp && p.timestamp.slice(0, 10) <= endDate.value,
    );
  }

  // 2. 智能模糊搜索（支持多词、乱序、忽略特殊符号）
  return result.filter((i) => {
    const matchBrand =
      props.selectedBrand === "ALL" || i.brand === props.selectedBrand;
    const itemCat = i.category || tExt.value.uncategorized;
    const matchCategory =
      selectedCategory.value === "ALL" || itemCat === selectedCategory.value;

    if (!matchBrand || !matchCategory) return false;

    return matchSmartSearch(i, props.searchQuery, [
      "oem",
      "name",
      "brand",
      "category",
      "cross_references",
      "bin_location",
      "barcode",
    ]);
  });
});

const totalPages = computed(() => {
  return Math.ceil(filteredParts.value.length / pageSize) || 1;
});

const paginatedParts = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredParts.value.slice(start, start + pageSize);
});

const handleJumpPage = () => {
  let target = parseInt(jumpPageInput.value);
  if (isNaN(target)) return;
  if (target < 1) target = 1;
  if (target > totalPages.value) target = totalPages.value;
  currentPage.value = target;
  jumpPageInput.value = target;
};

watch(
  [() => props.searchQuery, () => props.selectedBrand, selectedCategory],
  () => {
    currentPage.value = 1;
    jumpPageInput.value = 1;
    selectedIds.value = [];
  },
);

watch(currentPage, (val) => {
  jumpPageInput.value = val;
});

const isAllSelected = computed(() => {
  if (paginatedParts.value.length === 0) return false;
  return paginatedParts.value.every((item) =>
    selectedIds.value.includes(item.id),
  );
});

const toggleSelectAll = (e) => {
  if (e.target.checked) {
    const currentIds = paginatedParts.value.map((i) => i.id);
    selectedIds.value = Array.from(
      new Set([...selectedIds.value, ...currentIds]),
    );
  } else {
    const currentIds = paginatedParts.value.map((i) => i.id);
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

const openBatchDeleteModal = () => {
  if (selectedIds.value.length === 0) return;
  batchDeleteModalVisible.value = true;
};

const confirmBatchDelete = async () => {
  try {
    for (const id of selectedIds.value) {
      await apiFetch(`/api/parts/${id}`, { method: "DELETE" });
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

const openCreateDrawer = () => {
  initFlag = true;
  isDirty.value = false;
  editingPart.value = {
    id: null,
    oem: "",
    name: "",
    brand: "",
    category: "",
    stock: 0,
    price: 0,
    cost_price: 0,
    taller_price: 0,
    mayorista_price: 0,
    barcode: "",
    tax_rate: 0.16,
    bin_location: "",
    cross_references: "",
    image_url: "",
  };
  editFiles.value = [];
  fieldErrors.value = { oem: "", name: "" };
  drawerMode.value = "create";
  detailDrawerVisible.value = true;
  nextTick(() => {
    initFlag = false;
  });
};

const openDetailDrawer = (item, force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => {
      drawerMode.value = "read";
      openDetailDrawer(item, true);
    };
    unsavedModalVisible.value = true;
    return;
  }

  initFlag = true;
  isDirty.value = false;
  drawerMode.value = "read";
  editingPart.value = {
    ...item,
    cost_price: item.cost_price ?? 0,
    taller_price: item.taller_price ?? 0,
    mayorista_price: item.mayorista_price ?? 0,
    barcode: item.barcode || "",
    tax_rate: item.tax_rate ?? 0.16,
    bin_location: item.bin_location || "",
    cross_references: item.cross_references || "",
    image_url: item.image_url || "",
  };
  editFiles.value = [];
  detailDrawerVisible.value = true;
  nextTick(() => {
    initFlag = false;
  });
};

const switchToEdit = () => {
  initFlag = true;
  fieldErrors.value = { oem: "", name: "" };
  drawerMode.value = "edit";
  nextTick(() => {
    initFlag = false;
  });
};

const switchToRead = () => {
  const latest = props.partsList.find((p) => p.id === editingPart.value.id);
  if (latest) {
    editingPart.value = {
      ...latest,
      cost_price: latest.cost_price ?? 0,
      taller_price: latest.taller_price ?? 0,
      mayorista_price: latest.mayorista_price ?? 0,
      barcode: latest.barcode || "",
      tax_rate: latest.tax_rate ?? 0.16,
      bin_location: latest.bin_location || "",
      cross_references: latest.cross_references || "",
      image_url: latest.image_url || "",
    };
  }
  editFiles.value = [];
  drawerMode.value = "read";
  isDirty.value = false;
};

const cancelEditOrCreate = () => {
  if (drawerMode.value === "create") {
    closeDrawer();
  } else {
    switchToRead();
  }
};

const closeDrawer = (force = false) => {
  if (!force && detailDrawerVisible.value && isDirty.value) {
    pendingAction.value = () => closeDrawer(true);
    unsavedModalVisible.value = true;
    return;
  }
  detailDrawerVisible.value = false;
  editFiles.value = [];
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

const onDeleteFromDrawer = () => {
  emit("delete-part", editingPart.value);
  closeDrawer();
};

// 行内校验：oem/name 为空时不再等到 422 才发现（BaseInput 自带 error 展示位）
const fieldErrors = ref({ oem: "", name: "" });
watch(
  () => [editingPart.value.oem, editingPart.value.name],
  () => {
    fieldErrors.value = { oem: "", name: "" };
  },
);

const savePart = async () => {
  const missing = [];
  if (!String(editingPart.value.oem || "").trim()) missing.push("oem");
  if (!String(editingPart.value.name || "").trim()) missing.push("name");
  if (missing.length) {
    fieldErrors.value = {
      oem: missing.includes("oem") ? "Obligatorio" : "",
      name: missing.includes("name") ? "Obligatorio" : "",
    };
    showToast("Campos obligatorios: " + missing.join(", "), "error");
    return;
  }
  fieldErrors.value = { oem: "", name: "" };

  try {
    const isCreate = drawerMode.value === "create";
    const url = isCreate
      ? "/api/parts/json"
      : `/api/parts/${editingPart.value.id}/json`;
    const method = isCreate ? "POST" : "PUT";

    const payload = {
      oem: editingPart.value.oem,
      name: editingPart.value.name,
      brand: editingPart.value.brand || "GENERAL",
      category: editingPart.value.category || tExt.value.uncategorized,
      stock: Number(editingPart.value.stock ?? 0),
      price: String(editingPart.value.price ?? 0.0),
      cost_price: String(editingPart.value.cost_price ?? 0.0),
      taller_price: String(editingPart.value.taller_price ?? 0.0),
      mayorista_price: String(editingPart.value.mayorista_price ?? 0.0),
      barcode: editingPart.value.barcode || "",
      tax_rate: String(editingPart.value.tax_rate ?? 0.16),
      bin_location: editingPart.value.bin_location || "",
      cross_references: editingPart.value.cross_references || "",
    };

    // update 时，未填的金额字段不传 —— 让后端保持原值（PartUpdate 语义）
    if (!isCreate) {
      if (editingPart.value.cost_price == null) delete payload.cost_price;
      if (editingPart.value.taller_price == null) delete payload.taller_price;
      if (editingPart.value.mayorista_price == null)
        delete payload.mayorista_price;
    }

    const res = await apiFetch(url, {
      method,
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }

    const data = await res.json();

    // 第 2 步：图片单独上传（替换旧列表）。
    // 商品已建/已更新成功，图片失败不阻断主流程，只提示。
    if (editFiles.value.length > 0) {
      const partId = isCreate ? data.id : editingPart.value.id;
      if (partId) {
        const fd = new FormData();
        editFiles.value.forEach((f) => fd.append("files", f));
        const imgRes = await apiFetch(`/api/parts/${partId}/images`, {
          method: "POST",
          body: fd,
        });
        if (!imgRes.ok) {
          showToast(await readApiError(imgRes), "error");
        }
      }
    }

    editFiles.value = [];
    isDirty.value = false;
    if (isCreate) {
      closeDrawer(true);
      showToast(t.value.common.success || "Creado con éxito");
    } else {
      drawerMode.value = "read";
      showToast(t.value.common.success);
    }
    emit("refresh-data");
  } catch (e) {
    console.error(e);
    showToast("" + t.value.common.error, "error");
  }
};

onMounted(() => {});

onUnmounted(() => {});

// 智能补货逻辑
const restockModalVisible = ref(false);
const restockSuggestions = ref([]);
const selectedSuggestionIds = ref([]);
const isAllSuggestionsSelected = computed(
  () =>
    restockSuggestions.value.length > 0 &&
    selectedSuggestionIds.value.length === restockSuggestions.value.length,
);

const openRestockModal = () => {
  restockModalVisible.value = true;
  fetchRestockSuggestions();
};

onMounted(() => {});

onUnmounted(() => {});

const fetchRestockSuggestions = async () => {
  try {
    const res = await apiFetch("/api/procurement/suggestions");
    if (res.ok) {
      const data = await res.json();
      restockSuggestions.value = data;
      selectedSuggestionIds.value = [];
    }
  } catch (e) {
    console.error(e);
  }
};

const toggleSuggestionSelect = (oem) => {
  const idx = selectedSuggestionIds.value.indexOf(oem);
  if (idx > -1) selectedSuggestionIds.value.splice(idx, 1);
  else selectedSuggestionIds.value.push(oem);
};

const toggleSelectAllSuggestions = (e) => {
  if (e.target.checked)
    selectedSuggestionIds.value = restockSuggestions.value.map((i) => i.oem);
  else selectedSuggestionIds.value = [];
};

const generatePOFromSuggestions = () => {
  const selectedItems = restockSuggestions.value.filter((i) =>
    selectedSuggestionIds.value.includes(i.oem),
  );
  if (selectedItems.length === 0) return;

  // 跳转到采购页面并带上建议数据
  emit("create-po-from-suggestions", selectedItems);
  mainTab.value = "inventory";
};

// ================= 全局事件监听 =================
const handleDocumentClick = (e) => {
  if (!detailDrawerVisible.value) return;
  // 排除点击抽屉内部
  if (e.target.closest("#side-drawer-panel")) return;
  // 排除点击表格行、按钮、输入框等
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
    if (batchDeleteModalVisible.value) batchDeleteModalVisible.value = false;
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
</script>
