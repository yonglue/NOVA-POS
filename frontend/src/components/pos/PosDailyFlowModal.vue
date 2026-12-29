<template>
  <BaseModal
    :visible="visible"
    :title="localize('Flujo diario')"
    size="standard"
    close-variant="danger"
    body-class="p-0 flex flex-col overflow-hidden"
    panel-class="!w-[96vw] !max-w-[1440px] !h-[94vh] !max-h-[94vh]"
    @close="emit('update:visible', false)"
  >
    <template #header-actions>
      <div
        v-if="flow?.bcv_rate"
        class="flex h-8 shrink-0 items-center gap-1.5 rounded-lg border border-line bg-surface-raised px-2.5 shadow-2xs"
      >
        <span class="text-[10px] font-bold uppercase tracking-[0.06em] text-muted">BCV:</span>
        <span class="font-mono text-xs font-bold tabular-nums text-primary">
          {{ formatNumber(flow.bcv_rate, 4) }}
        </span>
        <span class="text-[10px] font-semibold text-muted">Bs/$</span>
      </div>
    </template>
    <div class="flex h-full min-h-0 flex-col gap-2.5 overflow-y-auto p-2.5 lg:overflow-hidden lg:p-3.5">
      <!-- 顶部筛选栏 -->
      <div class="relative z-20 shrink-0 flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-1.5">
          <!-- 日期切换（保留前/后一天快捷箭头 + 对齐全局 BaseDateRange） -->
          <div class="flex items-center gap-1">
            <button
              type="button"
              class="inline-flex h-9 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-surface text-secondary transition-colors hover:border-line-strong hover:bg-surface-muted hover:text-primary"
              :title="localize('Día anterior')"
              :aria-label="localize('Día anterior')"
              @click="shiftDate(-1)"
            >
              <ChevronLeft class="h-4 w-4" />
            </button>
            <BaseDateRange
              mode="single"
              size="sm"
              align="left"
              :clearable="false"
              :start-date="selectedDate"
              test-id="daily-flow-date"
              @change="onDateChange"
            />
            <button
              type="button"
              class="inline-flex h-9 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-surface text-secondary transition-colors hover:border-line-strong hover:bg-surface-muted hover:text-primary"
              :title="localize('Día siguiente')"
              :aria-label="localize('Día siguiente')"
              @click="shiftDate(1)"
            >
              <ChevronRight class="h-4 w-4" />
            </button>
          </div>

          <!-- 范围切换（唯一的维度选择入口） -->
          <div class="flex h-9 max-w-full items-center gap-0.5 overflow-x-auto rounded-lg border border-line bg-surface-muted p-0.5">
            <button
              v-for="item in scopeOptions"
              :key="item.value"
              type="button"
              class="h-full shrink-0 rounded-md px-2.5 text-xs font-medium transition-colors"
              :class="
                scope === item.value
                  ? 'bg-accent text-white shadow-sm'
                  : 'text-secondary hover:bg-surface hover:text-primary'
              "
              @click="setScope(item.value)"
            >
              {{ item.label }}
            </button>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-1.5">
          <!-- 操作员筛选（仅管理员/财务可见全店） -->
          <div
            v-if="flow?.can_view_all"
            class="relative flex min-w-[185px] max-w-[240px] items-center"
          >
            <Users class="pointer-events-none absolute left-2.5 z-10 h-3.5 w-3.5 text-muted" />
            <BaseSelect
              v-model="selectedOperator"
              :options="operatorOptions"
              size="sm"
              class="[&_button]:h-9 [&_button]:rounded-lg [&_button]:border-line [&_button]:pl-8 [&_button]:text-xs [&_button]:font-medium hover:[&_button]:border-line-strong"
              @change="fetchFlow"
            />
          </div>

          <div class="relative">
            <Search class="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <input
              v-model="searchQuery"
              type="text"
              :placeholder="localize('N°, cliente, ref...')"
              class="h-9 w-44 rounded-lg border border-line bg-surface pl-8 pr-7 text-xs text-primary placeholder:text-muted outline-none transition-colors hover:border-line-strong focus:border-accent focus:ring-2 focus:ring-accent/10 sm:w-52"
              @keyup.enter="fetchFlow"
            />
            <button
              v-if="searchQuery"
              type="button"
              class="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:bg-surface-muted hover:text-primary"
              :aria-label="localize('Cerrar')"
              @click="clearSearch"
            >
              <X class="h-3 w-3" />
            </button>
          </div>

          <button
            type="button"
            class="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-surface text-secondary transition-colors hover:border-line-strong hover:bg-surface-muted hover:text-primary disabled:opacity-60"
            :title="localize('Actualizar')"
            :aria-label="localize('Actualizar')"
            :disabled="loading"
            @click="fetchFlow"
          >
            <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" />
          </button>

          <!-- 次级盘点/交班入口 -->
          <button
            type="button"
            class="inline-flex h-9 items-center gap-1.5 rounded-lg border border-accent/30 bg-accent/10 px-3 text-xs font-medium text-accent transition-colors hover:bg-accent/15"
            @click="emit('open-shift-close')"
          >
            <Lock class="h-3.5 w-3.5" />
            {{ localize("Arqueo / Cierre") }}
          </button>
        </div>
      </div>

      <!-- 错误提示 -->
      <div
        v-if="error"
        class="shrink-0 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger"
      >
        {{ error }}
      </div>

      <!-- 核心 KPI（公式组 3 卡 + 资金/应收组 2 卡）+ 全宽收款渠道条 -->
      <div v-if="flow" class="shrink-0 flex flex-col gap-2">
        <div v-if="flow.summary" class="flex flex-col gap-2 xl:flex-row xl:items-stretch">
          <!-- 公式组：销售毛额 − 退款 = 净销售额 -->
          <div class="grid flex-[3] grid-cols-1 gap-2 sm:grid-cols-3 xl:flex xl:items-stretch xl:gap-1.5">
            <div class="min-w-0 flex-1 rounded-xl border border-line border-l-[3px] border-l-accent/70 bg-surface-raised px-3 py-2.5">
              <div class="text-[11px] font-medium text-secondary">{{ localize("Ventas brutas") }}</div>
              <div class="mt-1 font-mono text-[18px] font-bold leading-6 tabular-nums text-primary">
                {{ fmtUsd(flow.summary.gross_total_usd) }}
              </div>
              <div class="mt-0.5 truncate text-[11px] tabular-nums text-muted">
                {{ localize("Sin IVA") }}: {{ fmtUsd(flow.summary.gross_base_usd) }} · {{ flow.summary.tickets }} {{ localize("tks") }}
              </div>
            </div>

            <span class="hidden shrink-0 items-center justify-center font-mono text-base font-bold text-muted/70 xl:flex">−</span>

            <div class="min-w-0 flex-1 rounded-xl border border-line border-l-[3px] border-l-danger/70 bg-surface-raised px-3 py-2.5">
              <div class="text-[11px] font-medium text-secondary">{{ localize("Devoluciones") }}</div>
              <div class="mt-1 font-mono text-[18px] font-bold leading-6 tabular-nums text-danger">
                {{ fmtUsd(flow.summary.refunds_total_usd) }}
              </div>
              <div class="mt-0.5 truncate text-[11px] tabular-nums text-muted">
                {{ localize("Sin IVA") }}: {{ fmtUsd(flow.summary.refunds_base_usd) }}
              </div>
            </div>

            <span class="hidden shrink-0 items-center justify-center font-mono text-base font-bold text-muted/70 xl:flex">=</span>

            <div class="min-w-0 flex-1 rounded-xl border border-line border-l-[3px] border-l-success/70 bg-surface-raised px-3 py-2.5">
              <div class="text-[11px] font-medium text-secondary">{{ localize("Venta neta") }}</div>
              <div class="mt-1 font-mono text-[18px] font-bold leading-6 tabular-nums text-success">
                {{ fmtUsd(flow.summary.net_total_usd) }}
              </div>
              <div class="mt-0.5 truncate text-[11px] tabular-nums text-muted">
                {{ localize("Sin IVA/IGTF") }}: {{ fmtUsd(flow.summary.net_base_usd) }}
              </div>
            </div>
          </div>

          <!-- 桌面端分组分隔线 -->
          <div class="hidden w-px shrink-0 bg-line xl:mx-0.5 xl:block" />

          <!-- 资金与应收组：实际收款 + 批发赊账 -->
          <div class="grid flex-[2] grid-cols-2 gap-2">
            <div class="min-w-0 rounded-xl border border-line border-l-[3px] border-l-info/70 bg-surface-raised px-3 py-2.5">
              <div class="text-[11px] font-medium text-secondary">{{ localize("Cobro real") }}</div>
              <div class="mt-1 font-mono text-[18px] font-bold leading-6 tabular-nums text-info">
                {{ fmtUsd(flow.summary.collected_usd) }}
              </div>
              <div class="mt-0.5 truncate text-[11px] tabular-nums text-muted">
                {{ localize("Abonos") }}: {{ fmtUsd(flow.summary.repaid_usd) }}
              </div>
            </div>

            <div class="min-w-0 rounded-xl border border-line border-l-[3px] border-l-warning/70 bg-surface-raised px-3 py-2.5">
              <div class="text-[11px] font-medium text-secondary">{{ localize("Fiado mayor") }}</div>
              <div class="mt-1 font-mono text-[18px] font-bold leading-6 tabular-nums text-warning">
                {{ fmtUsd(flow.summary.wholesale_credit_usd) }}
              </div>
              <div class="mt-0.5 truncate text-[11px] text-muted">{{ localize("Por cobrar") }}</div>
            </div>
          </div>
        </div>

        <!-- 收款方式全宽横向条（所有通道始终显示，零流水弱化） -->
        <div v-if="flow?.channels?.length" class="rounded-xl border border-line bg-surface-raised px-3 py-2">
          <div class="mb-1.5 flex flex-wrap items-center justify-between gap-2">
            <span class="text-[11px] font-semibold text-secondary">{{ localize("Canales de cobro") }}</span>
            <div class="flex items-baseline gap-2">
              <span class="text-[11px] font-medium text-muted">{{ localize("Total") }}:</span>
              <span class="font-mono text-xs font-bold tabular-nums text-info">
                {{ fmtUsd(flow.summary?.collected_usd) }}
              </span>
              <span v-if="flow.bcv_rate" class="font-mono text-[10px] tabular-nums text-muted">
                ≈ {{ formatBsAmount(Number(flow.summary?.collected_usd || 0) * Number(flow.bcv_rate || 0)) }}
              </span>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-1.5 sm:grid-cols-4 xl:grid-cols-8">
            <div
              v-for="ch in flow.channels"
              :key="ch.key"
              class="rounded-lg border px-2 py-1.5"
              :class="ch.has_movement ? 'border-line bg-surface' : 'border-line/60 bg-surface-muted/40'"
            >
              <div class="truncate text-[10px]" :class="ch.has_movement ? 'text-secondary' : 'text-muted'">
                {{ channelLabel(ch.key) }}
              </div>
              <div
                class="mt-0.5 font-mono text-[11px] font-semibold tabular-nums"
                :class="ch.has_movement ? 'text-primary' : 'text-muted'"
              >
                {{ ch.currency === "Bs" ? formatBsAmount(ch.amount) : fmtUsd(ch.amount) }}
              </div>
              <div v-if="ch.currency === 'Bs'" class="font-mono text-[10px] tabular-nums text-muted">
                ≈ {{ fmtUsd(ch.amount_usd) }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 流水明细标签页 -->
      <div class="relative flex min-h-[260px] flex-col overflow-hidden rounded-xl border border-line bg-surface lg:min-h-0 lg:flex-1">
        <div
          v-if="loading"
          class="pointer-events-none absolute inset-x-0 top-0 z-10 h-0.5 animate-pulse bg-accent/80"
        />
        <div class="shrink-0 flex flex-wrap items-center gap-1 border-b border-line bg-surface-raised px-2.5 py-2">
          <button
            v-for="tab in detailTabs"
            :key="tab.value"
            type="button"
            class="rounded-lg px-3 py-1.5 text-xs font-medium transition-colors"
            :class="
              activeTab === tab.value
                ? 'bg-surface text-primary shadow-sm'
                : 'text-secondary hover:bg-surface-muted hover:text-primary'
            "
            @click="selectTab(tab.value)"
          >
            {{ tab.label }}
            <span class="ml-1 rounded bg-surface-muted px-1.5 py-0.5 text-[10px] tabular-nums text-secondary">
              {{ tab.count }}
            </span>
          </button>
        </div>

        <div class="flex min-h-0 flex-1 flex-col transition-opacity duration-150" :class="{ 'opacity-60': loading && flow }">
          <!-- 1. 全部流水时间线 -->
          <BaseTable
            v-if="activeTab === 'timeline'"
            fill
            embedded
            class="text-xs"
            :columns="timelineColumns"
            :data="flow?.timeline || []"
            row-key="id"
            min-width="min-w-[880px]"
            :sticky-first-column="false"
            :empty-text="localize('Sin movimientos')"
            @row-click="openTimelineDetail"
          >
            <template #cell-created_at="{ row }">
              <span class="whitespace-nowrap font-mono tabular-nums text-secondary">{{ shortTime(row.created_at) }}</span>
            </template>
            <template #cell-type="{ row }">
              <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="typeBadgeClass(row.type)">
                {{ typeLabel(row.type) }}
              </span>
            </template>
            <template #cell-source_scope="{ row }">
              <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(row.source_scope)">
                {{ scopeLabel(row.source_scope) }}
              </span>
            </template>
            <template #cell-ref="{ row }">
              <span class="whitespace-nowrap font-mono tabular-nums text-primary">{{ row.ref }}</span>
            </template>
            <template #cell-party="{ row }">
              <span class="text-primary">{{ row.party }}</span>
              <span v-if="row.note" class="ml-1 text-[10px] text-muted">({{ row.note }})</span>
            </template>
            <template #cell-method="{ row }">
              <span class="text-secondary">{{ row.method || "-" }}</span>
            </template>
            <template #cell-amount_usd="{ row }">
              <span
                class="font-mono font-semibold tabular-nums"
                :class="row.amount_usd < 0 ? 'text-danger' : 'text-success'"
              >
                {{ fmtUsd(row.amount_usd) }}
              </span>
            </template>
            <template #cell-base_usd="{ row }">
              <span class="font-mono tabular-nums text-muted">{{ fmtUsd(row.base_usd) }}</span>
            </template>
            <template #cell-arrow>
              <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
            </template>
          </BaseTable>

          <!-- 2. 销售单 -->
          <BaseTable
            v-else-if="activeTab === 'orders'"
            fill
            embedded
            class="text-xs"
            :columns="orderColumns"
            :data="flow?.orders || []"
            row-key="id"
            min-width="min-w-[880px]"
            :sticky-first-column="false"
            :empty-text="localize('Sin ventas')"
            @row-click="openOrderDetail"
          >
            <template #cell-created_at="{ row: o }">
              <span class="whitespace-nowrap font-mono tabular-nums text-secondary">{{ shortTime(o.created_at) }}</span>
            </template>
            <template #cell-order_no="{ row: o }">
              <span class="whitespace-nowrap font-mono tabular-nums text-primary">
                {{ o.order_no }}
                <span class="ml-1 text-[10px] text-muted">({{ o.items_count }})</span>
              </span>
            </template>
            <template #cell-source_scope="{ row: o }">
              <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(o.source_scope)">
                {{ scopeLabel(o.source_scope) }}
              </span>
            </template>
            <template #cell-client_name="{ row: o }">
              <span class="text-primary">{{ o.client_name }}</span>
            </template>
            <template #cell-payment_method="{ row: o }">
              <span class="text-secondary">{{ o.payment_method }}</span>
            </template>
            <template #cell-total_usd="{ row: o }">
              <span class="font-mono font-semibold tabular-nums text-primary">{{ fmtUsd(o.total_usd) }}</span>
            </template>
            <template #cell-base_amount_usd="{ row: o }">
              <span class="font-mono tabular-nums text-muted">{{ fmtUsd(o.base_amount_usd) }}</span>
            </template>
            <template #cell-paid_at_sale_usd="{ row: o }">
              <span class="font-mono tabular-nums text-info">{{ fmtUsd(o.paid_at_sale_usd) }}</span>
            </template>
            <template #cell-status="{ row: o }">
              <span class="text-[11px]" :class="o.status === 'REFUNDED' ? 'text-danger' : 'text-success'">
                {{ o.status }}
              </span>
            </template>
            <template #cell-arrow>
              <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
            </template>
          </BaseTable>

          <!-- 3. Mayor 报价单（Cotizaciones，只读展示，不计入收款/销售合计） -->
          <BaseTable
            v-else-if="activeTab === 'quotes'"
            fill
            embedded
            class="text-xs"
            :columns="quoteColumns"
            :data="flow?.quotes || []"
            row-key="id"
            min-width="min-w-[840px]"
            :sticky-first-column="false"
            :empty-text="localize('Sin cotizaciones')"
            @row-click="openQuoteDetail"
          >
            <template #cell-created_at="{ row: qt }">
              <span class="whitespace-nowrap font-mono tabular-nums text-secondary">{{ shortTime(qt.created_at) }}</span>
            </template>
            <template #cell-quotation_no="{ row: qt }">
              <span class="whitespace-nowrap font-mono tabular-nums text-primary">
                {{ qt.quotation_no }}
                <span class="ml-1 text-[10px] text-muted">({{ qt.items_count }})</span>
              </span>
            </template>
            <template #cell-client_name="{ row: qt }">
              <span class="text-primary">{{ qt.client_name }}</span>
            </template>
            <template #cell-operator="{ row: qt }">
              <span class="text-secondary">{{ qt.operator }}</span>
            </template>
            <template #cell-total_usd="{ row: qt }">
              <span class="font-mono font-semibold tabular-nums text-primary">{{ fmtUsd(qt.total_usd) }}</span>
            </template>
            <template #cell-status="{ row: qt }">
              <span
                class="rounded px-1.5 py-0.5 text-[10px] font-medium"
                :class="qt.status === 'CONVERTED' ? 'bg-success/10 text-success' : 'bg-info/10 text-info'"
              >
                {{ qt.status === 'CONVERTED' ? localize("Convertida") : localize("Cotización") }}
              </span>
            </template>
            <template #cell-arrow>
              <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
            </template>
          </BaseTable>

          <!-- 4. 退货单 -->
          <BaseTable
            v-else-if="activeTab === 'refunds'"
            fill
            embedded
            class="text-xs"
            :columns="refundColumns"
            :data="flow?.refunds || []"
            row-key="id"
            min-width="min-w-[880px]"
            :sticky-first-column="false"
            :empty-text="localize('Sin devoluciones')"
            @row-click="openRefundDetail"
          >
            <template #cell-created_at="{ row: r }">
              <span class="whitespace-nowrap font-mono tabular-nums text-secondary">{{ shortTime(r.created_at) }}</span>
            </template>
            <template #cell-order_no="{ row: r }">
              <span class="whitespace-nowrap font-mono tabular-nums text-primary">{{ r.order_no }}</span>
            </template>
            <template #cell-source_scope="{ row: r }">
              <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(r.source_scope)">
                {{ scopeLabel(r.source_scope) }}
              </span>
            </template>
            <template #cell-client_name="{ row: r }">
              <span class="text-primary">{{ r.client_name }}</span>
            </template>
            <template #cell-refund_method="{ row: r }">
              <span class="text-secondary">{{ r.refund_method || "-" }}</span>
            </template>
            <template #cell-created_by="{ row: r }">
              <span class="text-secondary">{{ r.created_by }}</span>
            </template>
            <template #cell-refund_amount_usd="{ row: r }">
              <span class="font-mono font-semibold tabular-nums text-danger">{{ fmtUsd(r.refund_amount_usd) }}</span>
            </template>
            <template #cell-returned_paid_usd="{ row: r }">
              <span class="font-mono tabular-nums text-secondary">{{ fmtUsd(r.returned_paid_usd) }}</span>
            </template>
            <template #cell-arrow>
              <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
            </template>
          </BaseTable>

          <!-- 5. 客户回款（Abonos） -->
          <BaseTable
            v-else-if="activeTab === 'repayments'"
            fill
            embedded
            class="text-xs"
            :columns="repaymentColumns"
            :data="flow?.repayments || []"
            row-key="id"
            min-width="min-w-[840px]"
            :sticky-first-column="false"
            :empty-text="localize('Sin abonos')"
            @row-click="openRepaymentDetail"
          >
            <template #cell-created_at="{ row: p }">
              <span class="whitespace-nowrap font-mono tabular-nums text-secondary">{{ shortTime(p.created_at) }}</span>
            </template>
            <template #cell-client_name="{ row: p }">
              <span class="text-primary">{{ p.client_name }}</span>
            </template>
            <template #cell-payment_method="{ row: p }">
              <span class="text-secondary">{{ p.payment_method }}</span>
            </template>
            <template #cell-reference_no="{ row: p }">
              <span class="font-mono tabular-nums text-secondary">{{ p.reference_no || "-" }}</span>
            </template>
            <template #cell-original_currency="{ row: p }">
              <span class="whitespace-nowrap font-mono tabular-nums text-secondary">
                {{ p.original_currency }} {{ fmtNum(p.original_amount) }}
              </span>
            </template>
            <template #cell-orders="{ row: p }">
              <span class="text-muted">{{ (p.orders || []).join(", ") || "-" }}</span>
            </template>
            <template #cell-amount_usd="{ row: p }">
              <span class="font-mono font-semibold tabular-nums text-info">{{ fmtUsd(p.amount_usd) }}</span>
            </template>
            <template #cell-arrow>
              <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
            </template>
          </BaseTable>
        </div>
      </div>
    </div>
  </BaseModal>

  <PosDailyFlowDetailModal
    :visible="detail !== null"
    :detail="detail"
    @update:visible="(visible) => { if (!visible) detail = null; }"
  />
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { keepPreviousData, useQuery } from "@tanstack/vue-query";
import { ChevronLeft, ChevronRight, Lock, RefreshCw, Search, Users, X } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseTable from "../ui/BaseTable.vue";
import BaseDateRange from "../ui/BaseDateRange.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import PosDailyFlowDetailModal from "./PosDailyFlowDetailModal.vue";
import { apiFetch } from "../../utils/api";
import { formatBsAmount, formatMoney, formatNumber } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
});
const emit = defineEmits(["update:visible", "open-shift-close", "toast"]);

const todayVE = () =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "America/Caracas" }).format(new Date());

const selectedDate = ref(todayVE());
const scope = ref("all");
const selectedOperator = ref("");
const searchQuery = ref("");
const debouncedSearchQuery = ref("");
const activeTab = ref("timeline");
const autoQuoteTab = ref(false);
const detail = ref(null);

const operatorOptions = computed(() => [
  { value: "", label: localize("Todos los operadores") },
  ...(flow.value?.operators || []).map((op) => ({ value: op, label: op })),
]);

const scopeOptions = computed(() => [
  { value: "all", label: localize("Todo") },
  { value: "presupuesto", label: localize("Presupuestos") },
  { value: "detal", label: localize("Detal") },
  { value: "mayor", label: localize("Mayor") },
  { value: "fiscal", label: localize("Facturación") },
]);

const detailTabs = computed(() => [
  { value: "timeline", label: localize("Todo"), count: flow.value?.timeline?.length || 0 },
  { value: "orders", label: localize("Ventas"), count: flow.value?.orders?.length || 0 },
  { value: "quotes", label: localize("Cotizaciones"), count: flow.value?.quotes?.length || 0 },
  { value: "refunds", label: localize("Devoluciones"), count: flow.value?.refunds?.length || 0 },
  { value: "repayments", label: localize("Abonos"), count: flow.value?.repayments?.length || 0 },
]);

const CHANNEL_LABELS = {
  cashUsd: "Efectivo USD",
  cashBs: "Efectivo Bs",
  cardPos: "Punto de Venta",
  biopago: "Biopago",
  pagoMovil: "Pago Móvil",
  transfer: "Transferencia",
  zelle: "Zelle",
  usdt: "USDT",
  other: "Otros (histórico)",
};

const tableCol = (key, label, extra = {}) => ({
  key,
  label,
  headerClass: "px-3",
  cellClass: "px-3",
  ...extra,
});
const arrowCol = () => ({
  key: "arrow",
  label: "",
  headerClass: "px-2 w-8",
  cellClass: "px-2",
  align: "right",
});

const timelineColumns = computed(() => [
  tableCol("created_at", localize("Hora")),
  tableCol("type", localize("Tipo")),
  tableCol("source_scope", localize("Origen")),
  tableCol("ref", localize("Ref.")),
  tableCol("party", localize("Cliente / Concepto")),
  tableCol("method", localize("Método")),
  tableCol("amount_usd", localize("Total"), { align: "right" }),
  tableCol("base_usd", localize("Neto"), { align: "right" }),
  arrowCol(),
]);

const orderColumns = computed(() => [
  tableCol("created_at", localize("Hora")),
  tableCol("order_no", localize("N°")),
  tableCol("source_scope", localize("Origen")),
  tableCol("client_name", localize("Cliente")),
  tableCol("payment_method", localize("Método")),
  tableCol("total_usd", localize("Total"), { align: "right" }),
  tableCol("base_amount_usd", localize("Neto"), { align: "right" }),
  tableCol("paid_at_sale_usd", localize("Cobrado"), { align: "right" }),
  tableCol("status", localize("Estado")),
  arrowCol(),
]);

const quoteColumns = computed(() => [
  tableCol("created_at", localize("Hora")),
  tableCol("quotation_no", localize("N°")),
  tableCol("client_name", localize("Cliente")),
  tableCol("operator", localize("Operador")),
  tableCol("total_usd", localize("Total"), { align: "right" }),
  tableCol("status", localize("Estado")),
  arrowCol(),
]);

const refundColumns = computed(() => [
  tableCol("created_at", localize("Hora")),
  tableCol("order_no", localize("Orden")),
  tableCol("source_scope", localize("Origen")),
  tableCol("client_name", localize("Cliente")),
  tableCol("refund_method", localize("Canal")),
  tableCol("created_by", localize("Operador")),
  tableCol("refund_amount_usd", localize("Total"), { align: "right" }),
  tableCol("returned_paid_usd", localize("Efectivo dev."), { align: "right" }),
  arrowCol(),
]);

const repaymentColumns = computed(() => [
  tableCol("created_at", localize("Hora")),
  tableCol("client_name", localize("Cliente")),
  tableCol("payment_method", localize("Método")),
  tableCol("reference_no", localize("Ref.")),
  tableCol("original_currency", localize("Moneda orig.")),
  tableCol("orders", localize("Facturas")),
  tableCol("amount_usd", localize("Equiv. USD"), { align: "right" }),
  arrowCol(),
]);

function channelLabel(key) {
  return localize(CHANNEL_LABELS[key] || key);
}
function scopeLabel(key) {
  if (key === "fiscal") return localize("Facturación");
  if (key === "mayor") return localize("Mayor");
  if (key === "detal") return localize("Detal");
  if (key === "total") return localize("Total");
  return localize("Tienda");
}
function scopeBadgeClass(key) {
  if (key === "fiscal") return "bg-accent/10 text-accent";
  if (key === "mayor") return "bg-wholesale/10 text-wholesale";
  if (key === "detal") return "bg-info/10 text-info";
  return "bg-surface-muted text-secondary";
}
function typeLabel(type) {
  if (type === "SALE") return localize("Venta");
  if (type === "REFUND") return localize("Devol.");
  if (type === "REPAYMENT") return localize("Abono");
  return type || "-";
}
function typeBadgeClass(type) {
  if (type === "SALE") return "bg-success/10 text-success";
  if (type === "REFUND") return "bg-danger/10 text-danger";
  if (type === "REPAYMENT") return "bg-info/10 text-info";
  return "bg-surface-muted text-secondary";
}
function fmtNum(val) {
  return formatNumber(Number(val || 0), 2);
}
function fmtUsd(val) {
  const n = Number(val || 0);
  return n < 0 ? `-${formatMoney(Math.abs(n))}` : formatMoney(n);
}
function shortTime(ts) {
  if (!ts) return "-";
  const raw = String(ts);
  const datePart = raw.slice(0, 10);
  const timePart = raw.slice(11, 16);
  // 跨日期搜索命中往日单据时显示 MM-DD HH:MM，避免误以为发生在所选日期。
  if (datePart && datePart !== selectedDate.value) return `${datePart.slice(5)} ${timePart}`;
  return timePart || raw;
}
function openOrderDetail(order) {
  detail.value = { type: "order", data: order };
}
function openQuoteDetail(quote) {
  detail.value = { type: "quote", data: quote };
}
function openRefundDetail(refund) {
  detail.value = { type: "refund", data: refund };
}
function openRepaymentDetail(repayment) {
  detail.value = { type: "repayment", data: repayment };
}
function openTimelineDetail(row) {
  if (!row) return;
  if (row.type === "SALE") {
    const order = (flow.value?.orders || []).find((o) => o.id === row.order_id);
    if (order) return openOrderDetail(order);
  } else if (row.type === "REFUND") {
    const refund = (flow.value?.refunds || []).find((r) => r.id === row.refund_id);
    if (refund) return openRefundDetail(refund);
  } else if (row.type === "REPAYMENT") {
    const repayment = (flow.value?.repayments || []).find((p) => p.id === row.payment_id);
    if (repayment) return openRepaymentDetail(repayment);
  }
}
function shiftDate(days) {
  const d = new Date(`${selectedDate.value}T12:00:00`);
  d.setDate(d.getDate() + days);
  const pad = (n) => String(n).padStart(2, "0");
  selectedDate.value = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
function onDateChange({ start }) {
  if (!start || start === selectedDate.value) return;
  selectedDate.value = start;
}
function clearSearch() {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
  searchQuery.value = "";
  debouncedSearchQuery.value = "";
}
function setScope(next) {
  scope.value = next;
}
function selectTab(value) {
  autoQuoteTab.value = false;
  activeTab.value = value;
}

let searchTimer = null;

const flowQuery = useQuery({
  queryKey: computed(() => [
    "desktop",
    "pos-daily-flow",
    selectedDate.value,
    scope.value,
    selectedOperator.value,
    debouncedSearchQuery.value.trim(),
  ]),
  enabled: computed(() => props.visible),
  staleTime: 0,
  placeholderData: keepPreviousData,
  queryFn: async () => {
    const params = new URLSearchParams({
      date: selectedDate.value,
      scope: scope.value,
    });
    if (selectedOperator.value) params.set("operator", selectedOperator.value);
    const q = debouncedSearchQuery.value.trim();
    if (q) params.set("q", q);
    const res = await apiFetch(`/api/pos/daily-flow?${params.toString()}`);
    if (!res.ok) {
      if (res.status === 404) {
        throw new Error(
          localize("HTTP 404: reinicia el backend para cargar /api/pos/daily-flow")
        );
      }
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || `HTTP ${res.status}`);
    }
    return res.json();
  },
});

const flow = computed(() => flowQuery.data.value ?? null);
const loading = computed(() => flowQuery.isFetching.value);
const error = computed(() =>
  flowQuery.isError.value
    ? flowQuery.error.value?.message || localize("Error al cargar el flujo diario")
    : "",
);

function fetchFlow() {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
  const trimmed = searchQuery.value.trim();
  if (debouncedSearchQuery.value.trim() !== trimmed) {
    debouncedSearchQuery.value = searchQuery.value;
    return;
  }
  return flowQuery.refetch();
}

watch(
  () => flow.value,
  (nextFlow) => {
    if (!nextFlow) return;
    // 当日只有报价单（或搜索只命中报价单）时自动切到报价单标签；
    // 结果不再只有报价单时，把此前自动切过去的标签还原回 Todo。
    const hasQuotes = (nextFlow?.quotes || []).length > 0;
    const hasOtherActivity =
      (nextFlow?.timeline || []).length > 0 ||
      (nextFlow?.orders || []).length > 0 ||
      (nextFlow?.refunds || []).length > 0 ||
      (nextFlow?.repayments || []).length > 0;
    if (
      hasQuotes &&
      !hasOtherActivity &&
      (activeTab.value === "timeline" || activeTab.value === "orders")
    ) {
      activeTab.value = "quotes";
      autoQuoteTab.value = true;
    } else if (autoQuoteTab.value && !hasQuotes) {
      activeTab.value = "timeline";
      autoQuoteTab.value = false;
    }
  },
);

watch(searchQuery, (val) => {
  if (!props.visible || !val.trim()) return;
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchTimer = null;
    debouncedSearchQuery.value = val;
  }, 350);
});

watch(
  () => props.visible,
  (open) => {
    if (open) {
      selectedDate.value = todayVE();
      selectedOperator.value = "";
      scope.value = "all";
      searchQuery.value = "";
      debouncedSearchQuery.value = "";
      activeTab.value = "timeline";
      autoQuoteTab.value = false;
      detail.value = null;
    } else {
      if (searchTimer) {
        clearTimeout(searchTimer);
        searchTimer = null;
      }
      autoQuoteTab.value = false;
      detail.value = null;
    }
  },
  { immediate: true }
);

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer);
});
</script>
