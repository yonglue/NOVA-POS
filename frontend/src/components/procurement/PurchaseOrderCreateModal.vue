<template>
<!-- 新建采购单弹窗 -->
<BaseModal
  :visible="visible"
  :title="editingOrderId ? $tv('Editar orden de compra') : tExt.createPoTitle"
  size="2xl"
  :auto-focus="false"
  panel-class="max-h-[96vh] overflow-visible"
  body-class="p-3 sm:p-4 flex flex-col min-h-0"
  @update:visible="visible = $event"
>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4 shrink-0 mb-6">
        <!-- 供应商选择：与 Inventarios 行内选择器一致的点击展开模式 -->
        <div class="relative">
          <div class="flex gap-2 items-end">
            <div
              :ref="setSupplierPickerRef"
              class="relative flex-1"
              @keydown.esc.stop.prevent="showSupplierDropdown = false"
            >
              <label class="mb-1.5 block text-xs font-semibold text-secondary">{{ tExt.colSupplier }}</label>
              <button
                :ref="setSupplierPickerBtnRef"
                type="button"
                class="flex h-10 w-full items-center justify-between rounded-lg border border-line bg-surface px-3 text-left text-sm outline-none transition-colors hover:border-accent focus:border-accent"
                :aria-expanded="showSupplierDropdown"
                aria-haspopup="listbox"
                @click="toggleSupplierPicker"
              >
                <span
                  :class="poForm.supplier_name ? 'text-primary' : 'text-muted'"
                  class="truncate"
                >{{ poForm.supplier_name || tExt.phSupplier }}</span>
                <ChevronDown :size="16" class="shrink-0 text-muted" />
              </button>

              <div
                v-if="showSupplierDropdown"
                class="absolute left-0 top-full z-[120] mt-1 w-full min-w-[420px] space-y-2 rounded-xl border border-line bg-surface p-2 shadow-2xl"
              >
                <div data-supplier-search>
                  <BaseSearchInput
                    v-model="supplierSearchQuery"
                    :placeholder="tExt.phSupplier"
                    autocomplete="off"
                  />
                </div>
                <div class="max-h-[320px] overflow-y-auto">
                  <button
                    v-for="sup in filteredSuppliers"
                    :key="sup.id"
                    type="button"
                    class="flex w-full flex-col items-start gap-0.5 rounded-lg border-b border-line px-3 py-2 text-left transition-colors last:border-0 hover:bg-surface-raised"
                    @mousedown.prevent
                    @click="selectSupplier(sup)"
                  >
                    <span class="w-full truncate text-sm font-bold text-primary">{{ sup.name }}</span>
                    <span
                      v-if="canViewSupplierDebt"
                      class="font-mono text-[11px] text-muted"
                    >
                      {{ tExt.colSupplierDebt }}: ${{ sup.debt_usd || 0 }}
                    </span>
                  </button>
                  <div v-if="filteredSuppliers.length === 0" class="px-3 py-4 text-center text-xs text-muted">
                    {{ tExt.noSupplierFound }}
                  </div>
                </div>
              </div>
            </div>
            <AppButton
              variant="secondary"
              size="md"
              class="shrink-0"
              write-action
              @click="openSupplierModal"
            >{{ tExt.newSupBtn }}</AppButton>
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

      <div class="grid grid-cols-1 md:grid-cols-5 gap-4 shrink-0 mb-4">
        <BaseInput
          v-model="poForm.expected_date"
          type="date"
          :label="tExt.expectedDateLabel"
        />
        <BaseInput
          v-model.number="poForm.payment_terms_days"
          type="number"
          min="0"
          max="365"
          :label="tExt.termsLabel"
        />
        <BaseInput
          v-model="poForm.supplier_invoice_no"
          :label="tExt.invoiceNoLabel"
          :placeholder="tExt.optional"
        />
        <BaseInput
          v-model.number="poForm.iva_amount_usd"
          type="number"
          min="0"
          step="0.01"
          :label="tExt.ivaLabel"
          :placeholder="'0.00'"
        />
        <BaseInput
          v-model.number="poForm.igtf_amount_usd"
          type="number"
          min="0"
          step="0.01"
          :label="tExt.igtfLabel"
          :placeholder="'0.00'"
        />
      </div>

      <div class="shrink-0 mb-4">
        <label class="mb-1.5 block text-xs font-bold text-muted uppercase">{{ tExt.notesLabel }}</label>
        <textarea
          v-model="poForm.notes"
          rows="2"
          :placeholder="tExt.poMetaHint"
          class="w-full resize-none rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary outline-none transition-colors placeholder:text-muted/60 focus:border-accent"
        ></textarea>
      </div>

      <div class="flex-1 flex flex-col min-h-0">
        <div
          class="flex items-center justify-between border-b border-line pb-2 shrink-0 mb-3"
        >
          <label class="block text-xs font-bold text-muted uppercase">{{
            tExt.poItemsLabel
          }}</label>
          <div class="flex items-center gap-3">
            <AppButton variant="link" size="xs" @click="$emit('navigate', 'parts')">{{ tExt.findPartLink }}</AppButton>
            <AppButton variant="secondary" size="xs" :icon="Plus" @click="addPOLine">{{ tExt.addLineBtn }}</AppButton>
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
                class="w-full bg-surface border border-line rounded-lg px-3 py-2 text-sm font-medium outline-none cursor-pointer flex items-center justify-between hover:border-accent transition-colors"
              >
                <span v-if="item.code" class="truncate text-primary"
                  >{{ item.code }} - {{ item.name }}</span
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
                class="absolute top-full left-0 mt-1 w-[560px] max-w-[78vw] bg-surface border border-line rounded-xl shadow-2xl z-[100] p-2 space-y-2"
              >
                <div data-part-search>
                  <BaseSearchInput
                    v-model="item.searchQuery"
                    :placeholder="tExt.searchPartDropdown"
                  />
                </div>
                <div class="max-h-[320px] overflow-y-auto space-y-1">
                  <div
                    v-for="p in getFilteredParts(item.searchQuery)"
                    :key="p.id"
                    @click="selectPartForItem(item, p)"
                    class="p-2 rounded-lg hover:bg-accent/10 hover:bg-surface-raised cursor-pointer transition-colors border hover:border-transparent"
                  >
                    <div class="text-sm font-bold text-primary">
                      {{ p.code }} - {{ p.name }}
                    </div>
                    <div class="text-[10px] text-muted font-mono">
                      {{ tExt.stockLabel }}: {{ formatQty(p.stock) }} |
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
                <div class="border-t border-line/60 pt-1">
                  <button
                    type="button"
                    data-testid="po-open-bulk-create"
                    class="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs font-bold text-accent transition-colors hover:bg-accent/10"
                    @click.stop="openBulkFromLine(item, index)"
                  >
                    <PackagePlus :size="14" class="shrink-0" />
                    <span class="min-w-0 flex-1 truncate">
                      {{ $tv("Crear producto en lote") }}
                      <span v-if="item.searchQuery" class="font-mono text-[10px] font-semibold text-muted">“{{ item.searchQuery }}”</span>
                    </span>
                  </button>
                </div>
              </div>
            </div>

            <div class="col-span-2">
              <BaseInput
                v-model.number="item.quantity"
                type="number"
                :min="lineAllowsDecimal(item) ? '0.001' : '1'"
                :step="qtyStep(lineAllowsDecimal(item))"
                :inputmode="lineAllowsDecimal(item) ? 'decimal' : 'numeric'"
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
              class="col-span-2 text-right font-mono tabular-nums font-bold text-primary mt-2"
            >
              {{ formatMoney((item.quantity || 0) * (item.unit_price || 0))
              }}
            </div>
            <div class="col-span-1 text-center mt-2">
              <AppButton
                variant="danger-soft"
                size="xs"
                icon-only
                write-action
                :icon="Trash2"
                :tooltip="$tv('Quitar línea')"
                @click="removePOLine(index)"
              />
            </div>
          </div>
        </div>
      </div>
  <template #footer>
    <div class="flex w-full items-center justify-between gap-4">
      <div class="text-sm text-secondary">
        {{ tExt.poTotalLabel }}:
        <span class="font-mono tabular-nums text-secondary">{{ formatMoney(poSubtotalAmount) }}</span>
        <span class="text-muted mx-1">+ IVA + IGTF</span>
        <span class="font-black text-accent text-xl font-mono tabular-nums ml-1">{{ formatMoney(totalPOAmount) }}</span>
      </div>
      <div class="flex items-center gap-3">
        <AppButton variant="secondary" size="md" @click="visible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton variant="primary" size="md" write-action data-kb-submit :loading="isSubmittingPO" @click="$emit('submit')">
          {{ isSubmittingPO ? tExt.creating : tExt.createPoBtn }}
        </AppButton>
      </div>
    </div>
  </template>
</BaseModal>
</template>

<script setup>
import { ChevronDown, Plus, PackagePlus, Trash2 } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseSearchInput from "../ui/BaseSearchInput.vue";
import AppButton from "../ui/AppButton.vue";

const visible = defineModel("visible", { type: Boolean, default: false });
const poForm = defineModel("poForm", { type: Object, required: true });
const showSupplierDropdown = defineModel("showSupplierDropdown", { type: Boolean, default: false });
const supplierSearchQuery = defineModel("supplierSearchQuery", { type: String, default: "" });

defineProps({
  editingOrderId: { type: [Number, String], default: null },
  tExt: { type: Object, required: true },
  canViewSupplierDebt: { type: Boolean, default: false },
  filteredSuppliers: { type: Array, default: () => [] },
  toggleSupplierPicker: { type: Function, required: true },
  selectSupplier: { type: Function, required: true },
  openSupplierModal: { type: Function, required: true },
  addPOLine: { type: Function, required: true },
  removePOLine: { type: Function, required: true },
  openPartDropdown: { type: Function, required: true },
  getFilteredParts: { type: Function, required: true },
  selectPartForItem: { type: Function, required: true },
  openBulkFromLine: { type: Function, required: true },
  lineAllowsDecimal: { type: Function, required: true },
  poSubtotalAmount: { type: [Number, String], default: 0 },
  totalPOAmount: { type: [Number, String], default: 0 },
  isSubmittingPO: { type: Boolean, default: false },
  formatQty: { type: Function, required: true },
  formatMoney: { type: Function, required: true },
  qtyStep: { type: Function, required: true },
  setSupplierPickerRef: { type: Function, required: true },
  setSupplierPickerBtnRef: { type: Function, required: true },
});

defineEmits(["navigate", "submit"]);
</script>
