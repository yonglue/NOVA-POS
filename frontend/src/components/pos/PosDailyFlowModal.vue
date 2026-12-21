<template>
  <BaseModal
    :visible="visible"
    :title="localize('Flujo diario')"
    size="standard"
    body-class="p-0 flex flex-col overflow-hidden"
    panel-class="!w-[96vw] !max-w-[1440px] !h-[94vh] !max-h-[94vh]"
    @close="emit('update:visible', false)"
  >
    <div class="flex h-full min-h-0 flex-col gap-2 overflow-y-auto p-2.5 lg:gap-2.5 lg:overflow-hidden lg:p-3.5">
      <!-- 顶部筛选栏 -->
      <div class="shrink-0 flex flex-wrap items-center justify-between gap-2">
        <div class="flex flex-wrap items-center gap-1.5">
          <!-- 日期切换 -->
          <div class="flex items-center rounded-lg border border-line-strong bg-surface">
            <button
              type="button"
              class="rounded-l-lg px-2 py-1.5 text-secondary hover:bg-surface-muted hover:text-primary"
              @click="shiftDate(-1)"
            >
              <ChevronLeft class="h-4 w-4" />
            </button>
            <input
              v-model="selectedDate"
              type="date"
              class="bg-transparent px-1.5 py-1 text-xs font-medium text-primary outline-none [color-scheme:light] dark:[color-scheme:dark]"
              @change="fetchFlow"
            />
            <button
              type="button"
              class="rounded-r-lg px-2 py-1.5 text-secondary hover:bg-surface-muted hover:text-primary"
              @click="shiftDate(1)"
            >
              <ChevronRight class="h-4 w-4" />
            </button>
          </div>
          <button
            type="button"
            class="rounded-lg border border-line-strong bg-surface px-2.5 py-1.5 text-xs font-medium text-secondary hover:bg-surface-muted hover:text-primary"
            @click="goToday"
          >
            {{ localize("Hoy") }}
          </button>

          <!-- 范围切换（唯一的维度选择入口） -->
          <div class="flex max-w-full items-center gap-0.5 overflow-x-auto rounded-lg border border-line bg-surface-muted p-0.5">
            <button
              v-for="item in scopeOptions"
              :key="item.value"
              type="button"
              class="shrink-0 rounded-md px-2.5 py-1 text-xs font-medium transition-colors"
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
          <select
            v-if="flow?.can_view_all"
            v-model="selectedOperator"
            class="rounded-lg border border-line-strong bg-surface px-2.5 py-1.5 text-xs text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
            @change="fetchFlow"
          >
            <option value="">{{ localize("Todos los operadores") }}</option>
            <option v-for="op in flow.operators || []" :key="op" :value="op">
              {{ op }}
            </option>
          </select>

          <div class="relative">
            <Search class="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <input
              v-model="searchQuery"
              type="text"
              :placeholder="localize('N°, cliente, ref...')"
              class="w-44 rounded-lg border border-line-strong bg-surface py-1.5 pl-8 pr-7 text-xs text-primary placeholder:text-muted outline-none focus:border-accent focus:ring-2 focus:ring-accent/10 sm:w-52"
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
            class="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line-strong bg-surface text-secondary hover:bg-surface-muted hover:text-primary disabled:opacity-60"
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
            class="inline-flex items-center gap-1 rounded-lg border border-accent/30 bg-accent/10 px-2.5 py-1.5 text-xs font-medium text-accent hover:bg-accent/15"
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

      <!-- 紧凑汇总条 + 固定收款方式（一次展示完，把空间留给下方流水） -->
      <div v-if="flow" class="shrink-0 grid items-start gap-2 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <!-- 核心 KPI 条 -->
        <div v-if="flow.summary" class="rounded-xl border border-line bg-surface-raised px-3 py-2">
          <div class="grid grid-cols-2 gap-x-3 gap-y-2 sm:grid-cols-3 xl:grid-cols-5">
            <div class="min-w-0">
              <div class="text-[10px] text-muted">{{ localize("Ventas brutas") }}</div>
              <div class="mt-0.5 font-mono text-[15px] font-bold leading-5 tabular-nums text-primary">
                {{ fmtUsd(flow.summary.gross_total_usd) }}
              </div>
              <div class="truncate text-[10px] text-muted">
                {{ localize("Neto") }}: {{ fmtUsd(flow.summary.gross_base_usd) }} · {{ flow.summary.tickets }} {{ localize("tks") }}
              </div>
            </div>
            <div class="min-w-0">
              <div class="text-[10px] text-muted">{{ localize("Devoluciones") }}</div>
              <div class="mt-0.5 font-mono text-[15px] font-bold leading-5 tabular-nums text-danger">
                {{ fmtUsd(flow.summary.refunds_total_usd) }}
              </div>
              <div class="truncate text-[10px] text-muted">
                {{ localize("Neto") }}: {{ fmtUsd(flow.summary.refunds_base_usd) }}
              </div>
            </div>
            <div class="min-w-0">
              <div class="text-[10px] text-muted">{{ localize("Venta neta") }}</div>
              <div class="mt-0.5 font-mono text-[15px] font-bold leading-5 tabular-nums text-success">
                {{ fmtUsd(flow.summary.net_total_usd) }}
              </div>
              <div class="truncate text-[10px] text-muted">
                {{ localize("Sin IVA/IGTF") }}: {{ fmtUsd(flow.summary.net_base_usd) }}
              </div>
            </div>
            <div class="min-w-0">
              <div class="text-[10px] text-muted">{{ localize("Cobro real") }}</div>
              <div class="mt-0.5 font-mono text-[15px] font-bold leading-5 tabular-nums text-info">
                {{ fmtUsd(flow.summary.collected_usd) }}
              </div>
              <div class="truncate text-[10px] text-muted">
                {{ localize("Abonos") }}: {{ fmtUsd(flow.summary.repaid_usd) }}
              </div>
            </div>
            <div class="min-w-0">
              <div class="text-[10px] text-muted">{{ localize("Fiado mayor") }}</div>
              <div class="mt-0.5 font-mono text-[15px] font-bold leading-5 tabular-nums text-warning">
                {{ fmtUsd(flow.summary.wholesale_credit_usd) }}
              </div>
              <div class="truncate text-[10px] text-muted">{{ localize("Por cobrar") }}</div>
            </div>
          </div>
        </div>

        <!-- 收款方式固定展示（所有通道始终显示，零流水弱化） -->
        <div v-if="flow?.channels?.length" class="rounded-xl border border-line bg-surface-raised px-3 py-2">
          <div class="mb-1.5 flex items-center justify-between gap-2">
            <span class="text-[11px] font-semibold text-secondary">{{ localize("Canales de cobro") }}</span>
            <span v-if="flow.bcv_rate" class="font-mono text-[10px] tabular-nums text-muted">
              BCV: {{ Number(flow.bcv_rate).toFixed(4) }} Bs/$
            </span>
          </div>
          <div class="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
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
          <!-- 收款方式合计：USD 总额 + 按当前 BCV 折算的 Bs 参考值 -->
          <div class="mt-2 flex items-center justify-between gap-2 border-t border-line pt-2">
            <span class="text-[11px] font-semibold text-secondary">{{ localize("Total") }}</span>
            <div class="text-right">
              <div class="font-mono text-sm font-bold tabular-nums text-info">
                {{ fmtUsd(flow.summary?.collected_usd) }}
              </div>
              <div v-if="flow.bcv_rate" class="font-mono text-[10px] tabular-nums text-muted">
                ≈ {{ formatBsAmount(Number(flow.summary?.collected_usd || 0) * Number(flow.bcv_rate || 0)) }}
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

        <div class="min-h-0 flex-1 overflow-auto transition-opacity duration-150" :class="{ 'opacity-60': loading && flow }">
          <!-- 1. 全部流水时间线 -->
          <table v-if="activeTab === 'timeline'" class="w-full min-w-[880px] text-left text-xs">
            <thead class="sticky top-0 z-[1] bg-surface-muted text-[11px] text-muted">
              <tr>
                <th class="px-3 py-2">{{ localize("Hora") }}</th>
                <th class="px-3 py-2">{{ localize("Tipo") }}</th>
                <th class="px-3 py-2">{{ localize("Origen") }}</th>
                <th class="px-3 py-2">{{ localize("Ref.") }}</th>
                <th class="px-3 py-2">{{ localize("Cliente / Concepto") }}</th>
                <th class="px-3 py-2">{{ localize("Método") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Total") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Neto") }}</th>
                <th class="w-8 px-2 py-2"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="row in flow?.timeline || []"
                :key="row.id"
                class="cursor-pointer hover:bg-surface-raised"
                @click="openTimelineDetail(row)"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">{{ shortTime(row.created_at) }}</td>
                <td class="px-3 py-2">
                  <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="typeBadgeClass(row.type)">
                    {{ typeLabel(row.type) }}
                  </span>
                </td>
                <td class="px-3 py-2">
                  <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(row.source_scope)">
                    {{ scopeLabel(row.source_scope) }}
                  </span>
                </td>
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-primary">{{ row.ref }}</td>
                <td class="px-3 py-2 text-primary">
                  {{ row.party }}
                  <span v-if="row.note" class="ml-1 text-[10px] text-muted">({{ row.note }})</span>
                </td>
                <td class="px-3 py-2 text-secondary">{{ row.method || "-" }}</td>
                <td
                  class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums"
                  :class="row.amount_usd < 0 ? 'text-danger' : 'text-success'"
                >
                  {{ fmtUsd(row.amount_usd) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-muted">
                  {{ fmtUsd(row.base_usd) }}
                </td>
                <td class="px-2 py-2 text-right">
                  <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
                </td>
              </tr>
              <tr v-if="!flow?.timeline?.length">
                <td colspan="9" class="px-3 py-8 text-center text-muted">{{ localize("Sin movimientos") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 2. 销售单 -->
          <table v-else-if="activeTab === 'orders'" class="w-full min-w-[880px] text-left text-xs">
            <thead class="sticky top-0 z-[1] bg-surface-muted text-[11px] text-muted">
              <tr>
                <th class="px-3 py-2">{{ localize("Hora") }}</th>
                <th class="px-3 py-2">{{ localize("N°") }}</th>
                <th class="px-3 py-2">{{ localize("Origen") }}</th>
                <th class="px-3 py-2">{{ localize("Cliente") }}</th>
                <th class="px-3 py-2">{{ localize("Método") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Total") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Neto") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Cobrado") }}</th>
                <th class="px-3 py-2">{{ localize("Estado") }}</th>
                <th class="w-8 px-2 py-2"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="o in flow?.orders || []"
                :key="o.id"
                class="cursor-pointer hover:bg-surface-raised"
                @click="openOrderDetail(o)"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">{{ shortTime(o.created_at) }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-primary">
                  {{ o.order_no }}
                  <span class="ml-1 text-[10px] text-muted">({{ o.items_count }})</span>
                </td>
                <td class="px-3 py-2">
                  <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(o.source_scope)">
                    {{ scopeLabel(o.source_scope) }}
                  </span>
                </td>
                <td class="px-3 py-2 text-primary">{{ o.client_name }}</td>
                <td class="px-3 py-2 text-secondary">{{ o.payment_method }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums text-primary">{{ fmtUsd(o.total_usd) }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-muted">{{ fmtUsd(o.base_amount_usd) }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-info">{{ fmtUsd(o.paid_at_sale_usd) }}</td>
                <td class="px-3 py-2 text-[11px]" :class="o.status === 'REFUNDED' ? 'text-danger' : 'text-success'">
                  {{ o.status }}
                </td>
                <td class="px-2 py-2 text-right">
                  <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
                </td>
              </tr>
              <tr v-if="!flow?.orders?.length">
                <td colspan="10" class="px-3 py-8 text-center text-muted">{{ localize("Sin ventas") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 3. Mayor 报价单（Cotizaciones，只读展示，不计入收款/销售合计） -->
          <table v-else-if="activeTab === 'quotes'" class="w-full min-w-[840px] text-left text-xs">
            <thead class="sticky top-0 z-[1] bg-surface-muted text-[11px] text-muted">
              <tr>
                <th class="px-3 py-2">{{ localize("Hora") }}</th>
                <th class="px-3 py-2">{{ localize("N°") }}</th>
                <th class="px-3 py-2">{{ localize("Cliente") }}</th>
                <th class="px-3 py-2">{{ localize("Operador") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Total") }}</th>
                <th class="px-3 py-2">{{ localize("Estado") }}</th>
                <th class="w-8 px-2 py-2"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="qt in flow?.quotes || []"
                :key="qt.id"
                class="cursor-pointer hover:bg-surface-raised"
                @click="openQuoteDetail(qt)"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">{{ shortTime(qt.created_at) }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-primary">
                  {{ qt.quotation_no }}
                  <span class="ml-1 text-[10px] text-muted">({{ qt.items_count }})</span>
                </td>
                <td class="px-3 py-2 text-primary">{{ qt.client_name }}</td>
                <td class="px-3 py-2 text-secondary">{{ qt.operator }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums text-primary">{{ fmtUsd(qt.total_usd) }}</td>
                <td class="px-3 py-2">
                  <span
                    class="rounded px-1.5 py-0.5 text-[10px] font-medium"
                    :class="qt.status === 'CONVERTED' ? 'bg-success/10 text-success' : 'bg-info/10 text-info'"
                  >
                    {{ qt.status === 'CONVERTED' ? localize("Convertida") : localize("Cotización") }}
                  </span>
                </td>
                <td class="px-2 py-2 text-right">
                  <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
                </td>
              </tr>
              <tr v-if="!flow?.quotes?.length">
                <td colspan="7" class="px-3 py-8 text-center text-muted">{{ localize("Sin cotizaciones") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 4. 退货单 -->
          <table v-else-if="activeTab === 'refunds'" class="w-full min-w-[880px] text-left text-xs">
            <thead class="sticky top-0 z-[1] bg-surface-muted text-[11px] text-muted">
              <tr>
                <th class="px-3 py-2">{{ localize("Hora") }}</th>
                <th class="px-3 py-2">{{ localize("Orden") }}</th>
                <th class="px-3 py-2">{{ localize("Origen") }}</th>
                <th class="px-3 py-2">{{ localize("Cliente") }}</th>
                <th class="px-3 py-2">{{ localize("Canal") }}</th>
                <th class="px-3 py-2">{{ localize("Operador") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Total") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Efectivo dev.") }}</th>
                <th class="w-8 px-2 py-2"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="r in flow?.refunds || []"
                :key="r.id"
                class="cursor-pointer hover:bg-surface-raised"
                @click="openRefundDetail(r)"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">{{ shortTime(r.created_at) }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-primary">{{ r.order_no }}</td>
                <td class="px-3 py-2">
                  <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(r.source_scope)">
                    {{ scopeLabel(r.source_scope) }}
                  </span>
                </td>
                <td class="px-3 py-2 text-primary">{{ r.client_name }}</td>
                <td class="px-3 py-2 text-secondary">{{ r.refund_method || "-" }}</td>
                <td class="px-3 py-2 text-secondary">{{ r.created_by }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums text-danger">{{ fmtUsd(r.refund_amount_usd) }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-secondary">{{ fmtUsd(r.returned_paid_usd) }}</td>
                <td class="px-2 py-2 text-right">
                  <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
                </td>
              </tr>
              <tr v-if="!flow?.refunds?.length">
                <td colspan="9" class="px-3 py-8 text-center text-muted">{{ localize("Sin devoluciones") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 5. 客户回款（Abonos） -->
          <table v-else-if="activeTab === 'repayments'" class="w-full min-w-[840px] text-left text-xs">
            <thead class="sticky top-0 z-[1] bg-surface-muted text-[11px] text-muted">
              <tr>
                <th class="px-3 py-2">{{ localize("Hora") }}</th>
                <th class="px-3 py-2">{{ localize("Cliente") }}</th>
                <th class="px-3 py-2">{{ localize("Método") }}</th>
                <th class="px-3 py-2">{{ localize("Ref.") }}</th>
                <th class="px-3 py-2">{{ localize("Moneda orig.") }}</th>
                <th class="px-3 py-2">{{ localize("Facturas") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Equiv. USD") }}</th>
                <th class="w-8 px-2 py-2"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="p in flow?.repayments || []"
                :key="p.id"
                class="cursor-pointer hover:bg-surface-raised"
                @click="openRepaymentDetail(p)"
              >
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">{{ shortTime(p.created_at) }}</td>
                <td class="px-3 py-2 text-primary">{{ p.client_name }}</td>
                <td class="px-3 py-2 text-secondary">{{ p.payment_method }}</td>
                <td class="px-3 py-2 font-mono tabular-nums text-secondary">{{ p.reference_no || "-" }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">
                  {{ p.original_currency }} {{ fmtNum(p.original_amount) }}
                </td>
                <td class="px-3 py-2 text-muted">{{ (p.orders || []).join(", ") || "-" }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums text-info">{{ fmtUsd(p.amount_usd) }}</td>
                <td class="px-2 py-2 text-right">
                  <ChevronRight class="ml-auto h-3.5 w-3.5 text-muted" />
                </td>
              </tr>
              <tr v-if="!flow?.repayments?.length">
                <td colspan="8" class="px-3 py-8 text-center text-muted">{{ localize("Sin abonos") }}</td>
              </tr>
            </tbody>
          </table>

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
import { computed, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, Lock, RefreshCw, Search, X } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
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
const activeTab = ref("timeline");
const autoQuoteTab = ref(false);
const detail = ref(null);
const loading = ref(false);
const error = ref("");
const flow = ref(null);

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
  selectedDate.value = d.toISOString().slice(0, 10);
  fetchFlow();
}
function goToday() {
  selectedDate.value = todayVE();
  fetchFlow();
}
function clearSearch() {
  searchQuery.value = "";
  fetchFlow();
}
function setScope(next) {
  scope.value = next;
  fetchFlow();
}
function selectTab(value) {
  autoQuoteTab.value = false;
  activeTab.value = value;
}

let searchTimer = null;
let fetchSeq = 0;

async function fetchFlow() {
  if (searchTimer) {
    clearTimeout(searchTimer);
    searchTimer = null;
  }
  const seq = ++fetchSeq;
  loading.value = true;
  try {
    const params = new URLSearchParams({
      date: selectedDate.value,
      scope: scope.value,
    });
    if (selectedOperator.value) params.set("operator", selectedOperator.value);
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
    const res = await apiFetch(`/api/pos/daily-flow?${params.toString()}`);
    if (seq !== fetchSeq) return;
    if (!res.ok) {
      if (res.status === 404) {
        throw new Error(
          localize("HTTP 404: reinicia el backend para cargar /api/pos/daily-flow")
        );
      }
      const data = await res.json().catch(() => ({}));
      if (seq !== fetchSeq) return;
      throw new Error(data.detail || `HTTP ${res.status}`);
    }
    const nextFlow = await res.json();
    if (seq !== fetchSeq) return;
    error.value = "";
    flow.value = nextFlow;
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
  } catch (err) {
    if (seq !== fetchSeq) return;
    error.value = err?.message || localize("Error al cargar el flujo diario");
  } finally {
    if (seq === fetchSeq) loading.value = false;
  }
}

watch(searchQuery, () => {
  if (!props.visible || !searchQuery.value.trim()) return;
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchTimer = null;
    fetchFlow();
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
      activeTab.value = "timeline";
      autoQuoteTab.value = false;
      detail.value = null;
      fetchFlow();
    } else {
      // 关闭时作废未返回的请求与待触发的搜索防抖，避免后台回写状态。
      if (searchTimer) {
        clearTimeout(searchTimer);
        searchTimer = null;
      }
      fetchSeq += 1;
      loading.value = false;
      autoQuoteTab.value = false;
      detail.value = null;
    }
  },
  { immediate: true }
);
</script>
