<template>
  <BaseModal
    :visible="visible"
    :title="localize('Flujo diario')"
    size="standard"
    body-class="p-0 flex flex-col overflow-hidden"
    panel-class="!w-[96vw] !max-w-[1440px] !h-[90vh] !max-h-[90vh]"
    @close="emit('update:visible', false)"
  >
    <div class="flex h-full min-h-0 flex-col gap-2.5 overflow-y-auto p-3 lg:gap-3 lg:overflow-hidden lg:p-4">
      <!-- 顶部筛选栏 -->
      <div class="shrink-0 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-raised p-2.5">
        <div class="flex flex-wrap items-center gap-2">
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
              class="bg-transparent px-2 py-1 text-xs font-medium text-primary outline-none [color-scheme:light] dark:[color-scheme:dark]"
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

          <!-- 范围切换 -->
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

        <div class="flex flex-wrap items-center gap-2">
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
            <Search class="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted" />
            <input
              v-model="searchQuery"
              type="text"
              :placeholder="localize('N°, cliente, ref...')"
              class="w-44 rounded-lg border border-line-strong bg-surface py-1.5 pl-8 pr-2.5 text-xs text-primary placeholder:text-muted outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
              @keyup.enter="fetchFlow"
            />
          </div>

          <button
            type="button"
            class="inline-flex min-w-[104px] items-center justify-center gap-1.5 rounded-lg border border-line-strong bg-surface px-2.5 py-1.5 text-xs font-medium text-secondary hover:bg-surface-muted hover:text-primary disabled:opacity-60"
            :disabled="loading"
            @click="fetchFlow"
          >
            <span class="inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center"><RefreshCw class="h-3.5 w-3.5 will-change-transform" :class="{ 'animate-spin': loading }" /></span>
            <span>{{ localize("Actualizar") }}</span>
          </button>

          <!-- 暂时保留：次级盘点/交班入口 -->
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

      <!-- 单向共享提示 -->
      <div class="shrink-0 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-muted">
        <span>
          {{ localize("Facturación se muestra en solo lectura aquí; los presupuestos no se envían a la impresora fiscal.") }}
        </span>
        <span v-if="flow?.bcv_rate" class="font-mono tabular-nums text-secondary">
          BCV: {{ Number(flow.bcv_rate).toFixed(4) }} Bs/$
        </span>
      </div>

      <!-- 错误提示 -->
      <div
        v-if="error"
        class="shrink-0 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger"
      >
        {{ error }}
      </div>

      <!-- 分维度小计条（Facturación / Detal / Mayor / Total） -->
      <div v-if="flow?.scope_subtotals?.length" class="shrink-0 grid grid-cols-2 gap-2 md:grid-cols-4">
        <div
          v-for="sub in flow.scope_subtotals"
          :key="sub.key"
          class="rounded-xl border px-3 py-2 transition-colors cursor-pointer"
          :class="
            sub.key === 'total'
              ? 'border-success/30 bg-success/10'
              : scope === sub.key
                ? 'border-accent/40 bg-accent/10'
                : 'border-line bg-surface-raised hover:border-line-strong'
          "
          @click="setScope(sub.key === 'total' ? 'all' : sub.key)"
        >
          <div class="flex items-center justify-between text-[11px]">
            <span class="font-semibold" :class="scopeBadgeText(sub.key)">
              {{ scopeLabel(sub.key) }}
            </span>
            <span class="text-muted">{{ sub.tickets }} {{ localize("tickets") }}</span>
          </div>
          <div class="mt-1 font-mono tabular-nums text-sm font-bold text-primary">
            {{ fmtUsd(sub.sales_usd) }}
          </div>
          <div class="flex items-center justify-between text-[11px] text-muted">
            <span>{{ localize("Neto") }}: {{ fmtUsd(sub.sales_base_usd) }}</span>
            <span>{{ localize("Cobrado") }}: {{ fmtUsd(sub.collected_usd) }}</span>
          </div>
        </div>
      </div>

      <!-- 5 张核心 KPI 卡（含税总额 + 不含税净额双显） -->
      <div v-if="flow?.summary" class="shrink-0 grid grid-cols-2 gap-2.5 md:grid-cols-5">
        <div class="rounded-xl border border-line bg-surface-raised p-3">
          <div class="text-[11px] text-muted">{{ localize("Ventas brutas") }}</div>
          <div class="mt-1 font-mono tabular-nums text-lg font-bold text-primary">
            {{ fmtUsd(flow.summary.gross_total_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-muted">
            {{ localize("Neto") }}: {{ fmtUsd(flow.summary.gross_base_usd) }} · {{ flow.summary.tickets }} {{ localize("tks") }}
          </div>
        </div>

        <div class="rounded-xl border border-line bg-surface-raised p-3">
          <div class="text-[11px] text-muted">{{ localize("Devoluciones") }}</div>
          <div class="mt-1 font-mono tabular-nums text-lg font-bold text-danger">
            {{ fmtUsd(flow.summary.refunds_total_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-muted">
            {{ localize("Neto") }}: {{ fmtUsd(flow.summary.refunds_base_usd) }}
          </div>
        </div>

        <div class="rounded-xl border border-success/30 bg-success/10 p-3">
          <div class="text-[11px] text-success">{{ localize("Venta neta") }}</div>
          <div class="mt-1 font-mono tabular-nums text-lg font-bold text-success">
            {{ fmtUsd(flow.summary.net_total_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-muted">
            {{ localize("Sin IVA/IGTF") }}: {{ fmtUsd(flow.summary.net_base_usd) }}
          </div>
        </div>

        <div class="rounded-xl border border-info/30 bg-info/10 p-3">
          <div class="text-[11px] text-info">{{ localize("Cobro real") }}</div>
          <div class="mt-1 font-mono tabular-nums text-lg font-bold text-info">
            {{ fmtUsd(flow.summary.collected_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-muted">
            {{ localize("Abonos") }}: {{ fmtUsd(flow.summary.repaid_usd) }}
          </div>
        </div>

        <div class="rounded-xl border border-line bg-surface-raised p-3">
          <div class="text-[11px] text-muted">{{ localize("Fiado mayor") }}</div>
          <div class="mt-1 font-mono tabular-nums text-lg font-bold text-warning">
            {{ fmtUsd(flow.summary.wholesale_credit_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-muted">
            {{ localize("Por cobrar") }}
          </div>
        </div>
      </div>

      <!-- 资金渠道分布（高亮有流水的渠道） -->
      <div v-if="flow?.channels?.length" class="shrink-0 rounded-xl border border-line bg-surface-raised p-3">
        <div class="mb-2 flex items-center justify-between">
          <span class="text-xs font-semibold text-secondary">{{ localize("Canales de cobro") }}</span>
          <button
            v-if="hasZeroChannels"
            type="button"
            class="text-[11px] text-muted hover:text-primary"
            @click="showZeroChannels = !showZeroChannels"
          >
            {{ showZeroChannels ? localize("Ocultar en cero") : localize("Mostrar todos") }}
          </button>
        </div>
        <div v-if="visibleChannels.length" class="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
          <div
            v-for="ch in visibleChannels"
            :key="ch.key"
            class="rounded-lg border px-2.5 py-2"
            :class="
              ch.has_movement
                ? 'border-line bg-surface'
                : 'border-line bg-surface opacity-50'
            "
          >
            <div class="truncate text-[10px] font-medium text-muted">
              {{ channelLabel(ch.key) }}
            </div>
            <div class="mt-0.5 font-mono tabular-nums text-xs font-semibold text-primary">
              {{ ch.currency === "Bs" ? formatBsAmount(ch.amount) : fmtUsd(ch.amount) }}
            </div>
            <div v-if="ch.currency === 'Bs'" class="font-mono tabular-nums text-[10px] text-muted">
              ≈ {{ fmtUsd(ch.amount_usd) }}
            </div>
          </div>
        </div>
        <div v-else class="text-xs text-muted">{{ localize("Sin movimientos de cobro en este filtro.") }}</div>
      </div>

      <!-- 流水明细标签页 -->
      <div class="relative flex min-h-[320px] flex-col overflow-hidden rounded-xl border border-line bg-surface lg:min-h-0 lg:flex-1">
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
            @click="activeTab = tab.value"
          >
            {{ tab.label }}
            <span class="ml-1 rounded bg-surface-muted px-1.5 py-0.5 text-[10px] tabular-nums text-secondary">
              {{ tab.count }}
            </span>
          </button>
        </div>

        <div class="min-h-0 flex-1 overflow-auto transition-opacity duration-150" :class="{ 'opacity-60': loading && flow }">
          <!-- 1. 全部流水时间线 -->
          <table v-if="activeTab === 'timeline'" class="w-full min-w-[840px] text-left text-xs">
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
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="row in flow?.timeline || []" :key="row.id" class="hover:bg-surface-raised">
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
              </tr>
              <tr v-if="!flow?.timeline?.length">
                <td colspan="8" class="px-3 py-8 text-center text-muted">{{ localize("Sin movimientos") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 2. 销售单（可展开商品明细） -->
          <table v-else-if="activeTab === 'orders'" class="w-full min-w-[840px] text-left text-xs">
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
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <template v-for="o in flow?.orders || []" :key="o.id">
                <tr class="cursor-pointer hover:bg-surface-raised" @click="toggleOrder(o.id)">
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
                </tr>
                <tr v-if="expandedOrderId === o.id" class="bg-surface-raised">
                  <td colspan="9" class="px-6 py-2">
                    <div v-if="o.items?.length" class="space-y-1">
                      <div
                        v-for="it in o.items"
                        :key="it.id"
                        class="flex items-center justify-between text-[11px] text-secondary"
                      >
                        <div class="truncate pr-3">
                          <span class="font-mono tabular-nums text-muted">{{ it.oem }}</span>
                          <span class="ml-2 text-primary">{{ it.name }}</span>
                        </div>
                        <div class="whitespace-nowrap font-mono">
                          {{ it.quantity }} {{ it.unit_code || "u" }} × {{ fmtUsd(it.price_usd) }} =
                          <span class="text-primary">{{ fmtUsd(it.subtotal_usd) }}</span>
                        </div>
                      </div>
                    </div>
                    <div v-else class="text-[11px] text-muted">{{ localize("Sin líneas") }}</div>
                  </td>
                </tr>
              </template>
              <tr v-if="!flow?.orders?.length">
                <td colspan="9" class="px-3 py-8 text-center text-muted">{{ localize("Sin ventas") }}</td>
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
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <template v-for="qt in flow?.quotes || []" :key="qt.id">
                <tr class="cursor-pointer hover:bg-surface-raised" @click="toggleQuote(qt.id)">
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
                </tr>
                <tr v-if="expandedQuoteId === qt.id" class="bg-surface-raised">
                  <td colspan="6" class="px-6 py-2">
                    <div v-if="qt.items?.length" class="space-y-1">
                      <div
                        v-for="(it, idx) in qt.items"
                        :key="idx"
                        class="flex items-center justify-between text-[11px] text-secondary"
                      >
                        <div class="truncate pr-3">
                          <span class="font-mono tabular-nums text-muted">{{ it.oem }}</span>
                          <span class="ml-2 text-primary">{{ it.name }}</span>
                        </div>
                        <div class="whitespace-nowrap font-mono">
                          {{ it.quantity }} {{ it.unit_code || "u" }} × {{ fmtUsd(it.price_usd) }} =
                          <span class="text-primary">{{ fmtUsd(it.subtotal_usd) }}</span>
                        </div>
                      </div>
                    </div>
                    <div v-else class="text-[11px] text-muted">{{ localize("Sin líneas") }}</div>
                  </td>
                </tr>
              </template>
              <tr v-if="!flow?.quotes?.length">
                <td colspan="6" class="px-3 py-8 text-center text-muted">{{ localize("Sin cotizaciones") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 4. 退货单 -->
          <table v-else-if="activeTab === 'refunds'" class="w-full min-w-[840px] text-left text-xs">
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
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="r in flow?.refunds || []" :key="r.id" class="hover:bg-surface-raised">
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
              </tr>
              <tr v-if="!flow?.refunds?.length">
                <td colspan="8" class="px-3 py-8 text-center text-muted">{{ localize("Sin devoluciones") }}</td>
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
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="p in flow?.repayments || []" :key="p.id" class="hover:bg-surface-raised">
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">{{ shortTime(p.created_at) }}</td>
                <td class="px-3 py-2 text-primary">{{ p.client_name }}</td>
                <td class="px-3 py-2 text-secondary">{{ p.payment_method }}</td>
                <td class="px-3 py-2 font-mono tabular-nums text-secondary">{{ p.reference_no || "-" }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono tabular-nums text-secondary">
                  {{ p.original_currency }} {{ fmtNum(p.original_amount) }}
                </td>
                <td class="px-3 py-2 text-muted">{{ (p.orders || []).join(", ") || "-" }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold tabular-nums text-info">{{ fmtUsd(p.amount_usd) }}</td>
              </tr>
              <tr v-if="!flow?.repayments?.length">
                <td colspan="7" class="px-3 py-8 text-center text-muted">{{ localize("Sin abonos") }}</td>
              </tr>
            </tbody>
          </table>

        </div>
      </div>
    </div>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, Lock, RefreshCw, Search } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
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
const showZeroChannels = ref(false);
const expandedOrderId = ref(null);
const expandedQuoteId = ref(null);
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

const hasZeroChannels = computed(() =>
  (flow.value?.channels || []).some((ch) => !ch.has_movement)
);
const visibleChannels = computed(() => {
  const list = flow.value?.channels || [];
  if (showZeroChannels.value) return list;
  return list.filter((ch) => ch.has_movement);
});

const CHANNEL_LABELS = {
  cashUsd: "Efectivo USD",
  cashBs: "Efectivo Bs",
  cardPos: "Punto de Venta",
  biopago: "Biopago",
  pagoMovil: "Pago Móvil",
  transfer: "Transferencia",
  zelle: "Zelle",
  usdt: "USDT",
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
function scopeBadgeText(key) {
  if (key === "fiscal") return "text-accent";
  if (key === "mayor") return "text-wholesale";
  if (key === "detal") return "text-info";
  return "text-success";
}
function typeLabel(type) {
  if (type === "SALE") return localize("Venta");
  if (type === "REFUND") return localize("Devol.");
  if (type === "REPAYMENT") return localize("Abono");
  return localize("Gasto");
}
function typeBadgeClass(type) {
  if (type === "SALE") return "bg-success/10 text-success";
  if (type === "REFUND") return "bg-danger/10 text-danger";
  if (type === "REPAYMENT") return "bg-info/10 text-info";
  return "bg-warning/10 text-warning";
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
  return String(ts).slice(11, 16) || ts;
}
function toggleOrder(id) {
  expandedOrderId.value = expandedOrderId.value === id ? null : id;
}
function toggleQuote(id) {
  expandedQuoteId.value = expandedQuoteId.value === id ? null : id;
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
function setScope(next) {
  scope.value = next;
  fetchFlow();
}

async function fetchFlow() {
  loading.value = true;
  try {
    const params = new URLSearchParams({
      date: selectedDate.value,
      scope: scope.value,
    });
    if (selectedOperator.value) params.set("operator", selectedOperator.value);
    if (searchQuery.value.trim()) params.set("q", searchQuery.value.trim());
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
    const nextFlow = await res.json();
    error.value = "";
    flow.value = nextFlow;
    if (
      expandedOrderId.value != null &&
      !(nextFlow?.orders || []).some((o) => o.id === expandedOrderId.value)
    ) {
      expandedOrderId.value = null;
    }
  } catch (err) {
    error.value = err?.message || localize("Error al cargar el flujo diario");
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.visible,
  (open) => {
    if (open) {
      selectedDate.value = todayVE();
      fetchFlow();
    }
  },
  { immediate: true }
);
</script>
