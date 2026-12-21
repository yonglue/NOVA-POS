<template>
  <BaseModal
    :visible="visible"
    :title="localize('Flujo diario')"
    size="standard"
    body-class="p-4 flex flex-col overflow-hidden"
    panel-class="!w-[96vw] !max-w-[1440px] !h-[90vh] !max-h-[90vh]"
    @close="emit('update:visible', false)"
  >
    <div class="flex h-full min-h-0 flex-col gap-3 text-slate-100">
      <!-- 顶部筛选栏 -->
      <div class="shrink-0 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-700/80 bg-slate-900/70 p-2.5">
        <div class="flex flex-wrap items-center gap-2">
          <!-- 日期切换 -->
          <div class="flex items-center rounded-lg border border-slate-700 bg-slate-950/60">
            <button
              type="button"
              class="px-2 py-1.5 text-slate-300 hover:bg-slate-800 hover:text-white rounded-l-lg"
              @click="shiftDate(-1)"
            >
              <ChevronLeft class="h-4 w-4" />
            </button>
            <input
              v-model="selectedDate"
              type="date"
              class="bg-transparent px-2 py-1 text-xs font-medium text-slate-100 outline-none"
              @change="fetchFlow"
            />
            <button
              type="button"
              class="px-2 py-1.5 text-slate-300 hover:bg-slate-800 hover:text-white rounded-r-lg"
              @click="shiftDate(1)"
            >
              <ChevronRight class="h-4 w-4" />
            </button>
          </div>
          <button
            type="button"
            class="rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            @click="goToday"
          >
            {{ localize("Hoy") }}
          </button>

          <!-- 范围切换 -->
          <div class="flex flex-wrap items-center gap-1 rounded-lg border border-slate-700/80 bg-slate-950/50 p-0.5">
            <button
              v-for="item in scopeOptions"
              :key="item.value"
              type="button"
              class="rounded-md px-2.5 py-1 text-xs font-medium transition-colors"
              :class="
                scope === item.value
                  ? 'bg-emerald-600 text-white'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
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
            class="rounded-lg border border-slate-700 bg-slate-950/70 px-2.5 py-1.5 text-xs text-slate-100 outline-none"
            @change="fetchFlow"
          >
            <option value="">{{ localize("Todos los operadores") }}</option>
            <option v-for="op in flow.operators || []" :key="op" :value="op">
              {{ op }}
            </option>
          </select>

          <div class="relative">
            <Search class="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              v-model="searchQuery"
              type="text"
              :placeholder="localize('N°, cliente, ref...')"
              class="w-44 rounded-lg border border-slate-700 bg-slate-950/70 py-1.5 pl-8 pr-2.5 text-xs text-slate-100 placeholder-slate-500 outline-none focus:border-emerald-500"
              @keyup.enter="fetchFlow"
            />
          </div>

          <button
            type="button"
            class="inline-flex min-w-[104px] items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-60"
            :disabled="loading"
            @click="fetchFlow"
          >
            <span class="inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center"><RefreshCw class="h-3.5 w-3.5 will-change-transform" :class="{ 'animate-spin': loading }" /></span>
            <span>{{ localize("Actualizar") }}</span>
          </button>

          <!-- 暂时保留：次级盘点/交班入口 -->
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1.5 text-xs font-medium text-amber-300 hover:bg-amber-500/20"
            @click="emit('open-shift-close')"
          >
            <Lock class="h-3.5 w-3.5" />
            {{ localize("Arqueo / Cierre") }}
          </button>
        </div>
      </div>

      <!-- 单向共享提示 -->
      <div class="shrink-0 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-slate-400">
        <span>
          {{ localize("Facturación se muestra en solo lectura aquí; los presupuestos no se envían a la impresora fiscal.") }}
        </span>
        <span v-if="flow?.bcv_rate" class="font-mono text-slate-300">
          BCV: {{ Number(flow.bcv_rate).toFixed(4) }} Bs/$
        </span>
      </div>

      <!-- 错误提示 -->
      <div
        v-if="error"
        class="shrink-0 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200"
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
              ? 'border-emerald-500/40 bg-emerald-950/20'
              : scope === sub.key
                ? 'border-sky-500/60 bg-sky-950/30'
                : 'border-slate-700/70 bg-slate-900/60 hover:border-slate-600'
          "
          @click="setScope(sub.key === 'total' ? 'all' : sub.key)"
        >
          <div class="flex items-center justify-between text-[11px]">
            <span class="font-semibold" :class="scopeBadgeText(sub.key)">
              {{ scopeLabel(sub.key) }}
            </span>
            <span class="text-slate-400">{{ sub.tickets }} {{ localize("tickets") }}</span>
          </div>
          <div class="mt-1 font-mono text-sm font-bold text-white">
            {{ fmtUsd(sub.sales_usd) }}
          </div>
          <div class="flex items-center justify-between text-[11px] text-slate-400">
            <span>{{ localize("Neto") }}: {{ fmtUsd(sub.sales_base_usd) }}</span>
            <span>{{ localize("Cobrado") }}: {{ fmtUsd(sub.collected_usd) }}</span>
          </div>
        </div>
      </div>

      <!-- 5 张核心 KPI 卡（含税总额 + 不含税净额双显） -->
      <div v-if="flow?.summary" class="shrink-0 grid grid-cols-2 gap-2.5 md:grid-cols-5">
        <div class="rounded-xl border border-slate-700/80 bg-slate-900/80 p-3">
          <div class="text-[11px] text-slate-400">{{ localize("Ventas brutas") }}</div>
          <div class="mt-1 font-mono text-lg font-bold text-white">
            {{ fmtUsd(flow.summary.gross_total_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-slate-400">
            {{ localize("Neto") }}: {{ fmtUsd(flow.summary.gross_base_usd) }} · {{ flow.summary.tickets }} {{ localize("tks") }}
          </div>
        </div>

        <div class="rounded-xl border border-slate-700/80 bg-slate-900/80 p-3">
          <div class="text-[11px] text-slate-400">{{ localize("Devoluciones") }}</div>
          <div class="mt-1 font-mono text-lg font-bold text-rose-300">
            {{ fmtUsd(flow.summary.refunds_total_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-slate-400">
            {{ localize("Neto") }}: {{ fmtUsd(flow.summary.refunds_base_usd) }}
          </div>
        </div>

        <div class="rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-3">
          <div class="text-[11px] text-emerald-300/80">{{ localize("Venta neta") }}</div>
          <div class="mt-1 font-mono text-lg font-bold text-emerald-300">
            {{ fmtUsd(flow.summary.net_total_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-slate-400">
            {{ localize("Sin IVA/IGTF") }}: {{ fmtUsd(flow.summary.net_base_usd) }}
          </div>
        </div>

        <div class="rounded-xl border border-sky-500/30 bg-sky-950/20 p-3">
          <div class="text-[11px] text-sky-300/80">{{ localize("Cobro real") }}</div>
          <div class="mt-1 font-mono text-lg font-bold text-sky-300">
            {{ fmtUsd(flow.summary.collected_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-slate-400">
            {{ localize("Abonos") }}: {{ fmtUsd(flow.summary.repaid_usd) }}
          </div>
        </div>

        <div class="rounded-xl border border-slate-700/80 bg-slate-900/80 p-3">
          <div class="text-[11px] text-slate-400">{{ localize("Gastos / Crédito") }}</div>
          <div class="mt-1 font-mono text-lg font-bold text-amber-300">
            {{ fmtUsd(flow.summary.expenses_usd) }}
          </div>
          <div class="mt-0.5 text-[11px] text-slate-400">
            {{ localize("Fiado mayor") }}: {{ fmtUsd(flow.summary.wholesale_credit_usd) }}
          </div>
        </div>
      </div>

      <!-- 资金渠道分布（高亮有流水的渠道） -->
      <div v-if="flow?.channels?.length" class="shrink-0 rounded-xl border border-slate-700/80 bg-slate-900/60 p-3">
        <div class="mb-2 flex items-center justify-between">
          <span class="text-xs font-semibold text-slate-300">{{ localize("Canales de cobro") }}</span>
          <button
            v-if="hasZeroChannels"
            type="button"
            class="text-[11px] text-slate-400 hover:text-slate-200"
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
                ? 'border-emerald-500/35 bg-slate-950/70'
                : 'border-slate-800 bg-slate-950/30 opacity-50'
            "
          >
            <div class="truncate text-[10px] font-medium text-slate-400">
              {{ channelLabel(ch.key) }}
            </div>
            <div class="mt-0.5 font-mono text-xs font-semibold text-white">
              {{ ch.currency === "Bs" ? formatBsAmount(ch.amount) : fmtUsd(ch.amount) }}
            </div>
            <div v-if="ch.currency === 'Bs'" class="font-mono text-[10px] text-slate-400">
              ≈ {{ fmtUsd(ch.amount_usd) }}
            </div>
          </div>
        </div>
        <div v-else class="text-xs text-slate-500">{{ localize("Sin movimientos de cobro en este filtro.") }}</div>
      </div>

      <!-- 流水明细标签页 -->
      <div class="relative flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-slate-700/80 bg-slate-900/60">
        <div
          v-if="loading"
          class="pointer-events-none absolute inset-x-0 top-0 z-10 h-0.5 animate-pulse bg-emerald-400/80"
        />
        <div class="shrink-0 flex flex-wrap items-center gap-1 border-b border-slate-700/80 px-2.5 py-2">
          <button
            v-for="tab in detailTabs"
            :key="tab.value"
            type="button"
            class="rounded-lg px-3 py-1.5 text-xs font-medium transition-colors"
            :class="
              activeTab === tab.value
                ? 'bg-slate-700 text-white'
                : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
            "
            @click="activeTab = tab.value"
          >
            {{ tab.label }}
            <span class="ml-1 rounded bg-slate-900/70 px-1.5 py-0.5 text-[10px] text-slate-300">
              {{ tab.count }}
            </span>
          </button>
        </div>

        <div class="min-h-0 flex-1 overflow-auto transition-opacity duration-150" :class="{ 'opacity-60': loading && flow }">
          <!-- 1. 全部流水时间线 -->
          <table v-if="activeTab === 'timeline'" class="w-full text-left text-xs">
            <thead class="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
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
            <tbody class="divide-y divide-slate-800/80">
              <tr v-for="row in flow?.timeline || []" :key="row.id" class="hover:bg-slate-800/40">
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-300">{{ shortTime(row.created_at) }}</td>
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
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-200">{{ row.ref }}</td>
                <td class="px-3 py-2 text-slate-200">
                  {{ row.party }}
                  <span v-if="row.note" class="ml-1 text-[10px] text-slate-400">({{ row.note }})</span>
                </td>
                <td class="px-3 py-2 text-slate-300">{{ row.method || "-" }}</td>
                <td
                  class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold"
                  :class="row.amount_usd < 0 ? 'text-rose-300' : 'text-emerald-300'"
                >
                  {{ fmtUsd(row.amount_usd) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-slate-400">
                  {{ fmtUsd(row.base_usd) }}
                </td>
              </tr>
              <tr v-if="!flow?.timeline?.length">
                <td colspan="8" class="px-3 py-8 text-center text-slate-500">{{ localize("Sin movimientos") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 2. 销售单（可展开商品明细） -->
          <table v-else-if="activeTab === 'orders'" class="w-full text-left text-xs">
            <thead class="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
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
            <tbody class="divide-y divide-slate-800/80">
              <template v-for="o in flow?.orders || []" :key="o.id">
                <tr class="cursor-pointer hover:bg-slate-800/50" @click="toggleOrder(o.id)">
                  <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-300">{{ shortTime(o.created_at) }}</td>
                  <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-100">
                    {{ o.order_no }}
                    <span class="ml-1 text-[10px] text-slate-400">({{ o.items_count }})</span>
                  </td>
                  <td class="px-3 py-2">
                    <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(o.source_scope)">
                      {{ scopeLabel(o.source_scope) }}
                    </span>
                  </td>
                  <td class="px-3 py-2 text-slate-200">{{ o.client_name }}</td>
                  <td class="px-3 py-2 text-slate-300">{{ o.payment_method }}</td>
                  <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold text-white">{{ fmtUsd(o.total_usd) }}</td>
                  <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-slate-400">{{ fmtUsd(o.base_amount_usd) }}</td>
                  <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-sky-300">{{ fmtUsd(o.paid_at_sale_usd) }}</td>
                  <td class="px-3 py-2 text-[11px]" :class="o.status === 'REFUNDED' ? 'text-rose-300' : 'text-emerald-300'">
                    {{ o.status }}
                  </td>
                </tr>
                <tr v-if="expandedOrderId === o.id" class="bg-slate-950/70">
                  <td colspan="9" class="px-6 py-2">
                    <div v-if="o.items?.length" class="space-y-1">
                      <div
                        v-for="it in o.items"
                        :key="it.id"
                        class="flex items-center justify-between text-[11px] text-slate-300"
                      >
                        <div class="truncate pr-3">
                          <span class="font-mono text-slate-400">{{ it.oem }}</span>
                          <span class="ml-2 text-slate-200">{{ it.name }}</span>
                        </div>
                        <div class="whitespace-nowrap font-mono">
                          {{ it.quantity }} {{ it.unit_code || "u" }} × {{ fmtUsd(it.price_usd) }} =
                          <span class="text-white">{{ fmtUsd(it.subtotal_usd) }}</span>
                        </div>
                      </div>
                    </div>
                    <div v-else class="text-[11px] text-slate-500">{{ localize("Sin líneas") }}</div>
                  </td>
                </tr>
              </template>
              <tr v-if="!flow?.orders?.length">
                <td colspan="9" class="px-3 py-8 text-center text-slate-500">{{ localize("Sin ventas") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 3. 退货单 -->
          <table v-else-if="activeTab === 'refunds'" class="w-full text-left text-xs">
            <thead class="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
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
            <tbody class="divide-y divide-slate-800/80">
              <tr v-for="r in flow?.refunds || []" :key="r.id" class="hover:bg-slate-800/40">
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-300">{{ shortTime(r.created_at) }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-200">{{ r.order_no }}</td>
                <td class="px-3 py-2">
                  <span class="rounded px-1.5 py-0.5 text-[10px] font-medium" :class="scopeBadgeClass(r.source_scope)">
                    {{ scopeLabel(r.source_scope) }}
                  </span>
                </td>
                <td class="px-3 py-2 text-slate-200">{{ r.client_name }}</td>
                <td class="px-3 py-2 text-slate-300">{{ r.refund_method || "-" }}</td>
                <td class="px-3 py-2 text-slate-300">{{ r.created_by }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold text-rose-300">{{ fmtUsd(r.refund_amount_usd) }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-slate-300">{{ fmtUsd(r.returned_paid_usd) }}</td>
              </tr>
              <tr v-if="!flow?.refunds?.length">
                <td colspan="8" class="px-3 py-8 text-center text-slate-500">{{ localize("Sin devoluciones") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 4. 客户回款（Abonos） -->
          <table v-else-if="activeTab === 'repayments'" class="w-full text-left text-xs">
            <thead class="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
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
            <tbody class="divide-y divide-slate-800/80">
              <tr v-for="p in flow?.repayments || []" :key="p.id" class="hover:bg-slate-800/40">
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-300">{{ shortTime(p.created_at) }}</td>
                <td class="px-3 py-2 text-slate-200">{{ p.client_name }}</td>
                <td class="px-3 py-2 text-slate-300">{{ p.payment_method }}</td>
                <td class="px-3 py-2 font-mono text-slate-300">{{ p.reference_no || "-" }}</td>
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-300">
                  {{ p.original_currency }} {{ fmtNum(p.original_amount) }}
                </td>
                <td class="px-3 py-2 text-slate-400">{{ (p.orders || []).join(", ") || "-" }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold text-sky-300">{{ fmtUsd(p.amount_usd) }}</td>
              </tr>
              <tr v-if="!flow?.repayments?.length">
                <td colspan="7" class="px-3 py-8 text-center text-slate-500">{{ localize("Sin abonos") }}</td>
              </tr>
            </tbody>
          </table>

          <!-- 5. 现金支出 -->
          <table v-else class="w-full text-left text-xs">
            <thead class="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
              <tr>
                <th class="px-3 py-2">{{ localize("Hora") }}</th>
                <th class="px-3 py-2">{{ localize("Categoría") }}</th>
                <th class="px-3 py-2">{{ localize("Descripción") }}</th>
                <th class="px-3 py-2">{{ localize("Método") }}</th>
                <th class="px-3 py-2">{{ localize("Operador") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Original") }}</th>
                <th class="px-3 py-2 text-right">{{ localize("Equiv. USD") }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800/80">
              <tr v-for="e in flow?.expenses || []" :key="e.id" class="hover:bg-slate-800/40">
                <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-300">{{ shortTime(e.created_at) }}</td>
                <td class="px-3 py-2 text-slate-200">{{ e.category }}</td>
                <td class="px-3 py-2 text-slate-300">{{ e.description }}</td>
                <td class="px-3 py-2 text-slate-300">{{ e.payment_method }}</td>
                <td class="px-3 py-2 text-slate-300">{{ e.operator }}</td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono text-slate-300">
                  {{ e.currency }} {{ fmtNum(e.amount) }}
                </td>
                <td class="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold text-amber-300">{{ fmtUsd(e.amount_usd) }}</td>
              </tr>
              <tr v-if="!flow?.expenses?.length">
                <td colspan="7" class="px-3 py-8 text-center text-slate-500">{{ localize("Sin gastos") }}</td>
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
  { value: "refunds", label: localize("Devoluciones"), count: flow.value?.refunds?.length || 0 },
  { value: "repayments", label: localize("Abonos"), count: flow.value?.repayments?.length || 0 },
  { value: "expenses", label: localize("Gastos"), count: flow.value?.expenses?.length || 0 },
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
  if (key === "fiscal") return "bg-violet-500/20 text-violet-300";
  if (key === "mayor") return "bg-amber-500/20 text-amber-300";
  if (key === "detal") return "bg-sky-500/20 text-sky-300";
  return "bg-slate-700 text-slate-300";
}
function scopeBadgeText(key) {
  if (key === "fiscal") return "text-violet-300";
  if (key === "mayor") return "text-amber-300";
  if (key === "detal") return "text-sky-300";
  return "text-emerald-300";
}
function typeLabel(type) {
  if (type === "SALE") return localize("Venta");
  if (type === "REFUND") return localize("Devol.");
  if (type === "REPAYMENT") return localize("Abono");
  return localize("Gasto");
}
function typeBadgeClass(type) {
  if (type === "SALE") return "bg-emerald-500/15 text-emerald-300";
  if (type === "REFUND") return "bg-rose-500/20 text-rose-300";
  if (type === "REPAYMENT") return "bg-sky-500/20 text-sky-300";
  return "bg-amber-500/20 text-amber-300";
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
