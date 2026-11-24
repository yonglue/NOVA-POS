<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <!-- 页面标题 -->

    <!-- 3 个核心 Tab -->
    <div class="border-b border-line mb-6">
      <nav class="flex flex-wrap gap-2" :aria-label="$tv('Cierre de caja tabs')">
        <button @click="activeTab = 'operation'" :class="tabClass('operation')">{{ $tv('Caja / Turno') }}</button>
        <button @click="activeTab = 'fiado'" :class="tabClass('fiado')">{{ $tv('Cuentas por Cobrar') }}</button>
        <button v-if="canManageShifts" @click="openDailyTab" :class="tabClass('daily')">{{ $tv('Cierre Diario') }}</button>
        <button @click="activeTab = 'history'" :class="tabClass('history')">
          {{ $tv("Historial") }}
        </button>
      </nav>
    </div>

    <!-- Tab 1: 钱箱 / 班次 -->
    <div v-if="activeTab === 'operation'" class="space-y-6">
      <div v-if="canManageShifts" class="bg-surface p-4 rounded-xl border border-line shadow-sm flex flex-wrap items-end justify-between gap-3">
        <div class="max-w-md">
          <p class="text-xs font-bold uppercase text-muted">{{ $tv("Abrir caja para un cajero") }}</p>
          <p class="text-xs text-muted mt-1">{{ $tv("El turno queda a nombre del cajero; usted registra el fondo inicial y la apertura queda auditada a su usuario.") }}</p>
        </div>
        <div class="flex flex-wrap items-end gap-2">
          <div class="min-w-[16rem]">
            <BaseLabel>{{ $tv("Cajero") }}</BaseLabel>
            <select
              v-model="proxyOpenOperator"
              data-testid="admin-proxy-cashier-select"
              class="h-9 w-full rounded border border-line bg-surface px-2 text-sm text-primary"
            >
              <option value="" disabled>{{ proxyCashiers.length ? $tv("Seleccione un cajero") : $tv("No hay cajeros sin caja abierta") }}</option>
              <option v-for="c in proxyCashiers" :key="c.username" :value="c.username">
                {{ c.username }}{{ c.full_name ? ' · ' + c.full_name : '' }}
              </option>
            </select>
          </div>
          <div class="w-24">
            <BaseLabel>{{ $tv("Fondo USD") }}</BaseLabel>
            <BaseInput v-model.number="proxyOpeningUsd" type="number" step="0.01" min="0" data-testid="admin-proxy-opening-usd" />
          </div>
          <div class="w-28">
            <BaseLabel>{{ $tv("Fondo Bs") }}</BaseLabel>
            <BaseInput v-model.number="proxyOpeningBs" type="number" step="0.01" min="0" data-testid="admin-proxy-opening-bs" />
          </div>
          <AppButton
            variant="primary"
            size="md"
            :loading="proxyOpening"
            :disabled="!proxyOpenOperator || proxyOpening"
            data-testid="admin-proxy-open-btn"
            @click="proxyOpenShift"
          >
            {{ $tv("Abrir caja para cajero") }}
          </AppButton>
        </div>
      </div>

      <div v-if="canManageShifts" class="bg-surface p-4 rounded-xl border border-line shadow-sm flex flex-wrap items-end justify-between gap-3">
        <div>
          <p class="text-xs font-bold uppercase text-muted">{{ $tv("Gestionar turno de otro cajero") }}</p>
          <p class="text-xs text-muted mt-1">{{ $tv("El operador responsable no cambia; cada acción queda auditada con el usuario que la ejecuta.") }}</p>
        </div>
        <div class="min-w-[20rem]">
          <BaseLabel>{{ $tv("Turno abierto") }}</BaseLabel>
          <select
            v-model.number="selectedShiftId"
            data-testid="admin-open-shift-select"
            class="h-9 w-full rounded border border-line bg-surface px-2 text-sm text-primary"
            @change="loadSelectedShift(true)"
          >
            <option :value="null" disabled>{{ $tv("No hay turnos abiertos") }}</option>
            <option v-for="s in openShifts" :key="s.id" :value="s.id">
              #{{ s.id }} · {{ s.operator }} · {{ s.opened_at }}{{ s.opening_float_pending ? ' · ' + $tv("Fondo pendiente") : '' }}
            </option>
          </select>
        </div>
      </div>

      <!-- 开班状态 -->
      <div class="bg-surface p-5 rounded-xl border border-line shadow-sm flex flex-wrap items-end justify-between gap-4">
        <div>
          <p class="text-xs font-bold uppercase" :class="shiftData ? (shiftData.shift.opening_float_pending ? 'text-warning' : 'text-success') : 'text-muted'">
            {{ shiftData ? (shiftData.shift.opening_float_pending ? $tv('Caja abierta · fondo pendiente') : $tv('Caja abierta')) : canManageShifts ? $tv('Sin turnos abiertos') : $tv('Caja cerrada') }}<span v-if="shiftData"> #{{ shiftData.shift.id }}</span>
          </p>
          <h3 class="text-lg font-black text-primary mt-0.5">
            {{ shiftData ? $tv('Turno de') + ' ' + (shiftData.shift.operator || shiftData.shift.opened_by) : canManageShifts ? $tv('No hay cajas abiertas') : $tv('Abrir un nuevo turno') }}
          </h3>
          <p class="text-xs text-muted mt-1">
            <template v-if="shiftData">{{ shiftData.shift.opened_at }} · {{ formatMoney(shiftData.shift.opening_float_usd) }} + Bs {{ formatNumber(shiftData.shift.opening_float_bs, 2) }}</template>
            <template v-else-if="canManageShifts">{{ $tv('Abra la caja para un cajero arriba, o desde el POS del cajero.') }}</template>
            <template v-else>{{ $tv('Ingrese el fondo inicial.') }}</template>
          </p>
        </div>
        <div v-if="shiftData || !canManageShifts" class="flex flex-wrap items-end gap-2">
          <div class="w-28">
            <BaseLabel>{{ $tv('Fondo USD') }}</BaseLabel>
            <BaseInput v-model.number="openingFloatUsd" type="number" step="0.01" min="0" data-testid="admin-shift-opening-usd" />
          </div>
          <div class="w-32">
            <BaseLabel>{{ $tv('Fondo Bs') }}</BaseLabel>
            <BaseInput v-model.number="openingFloatBs" type="number" step="0.01" min="0" data-testid="admin-shift-opening-bs" />
          </div>
          <AppButton v-if="shiftData" variant="secondary" size="sm" :loading="isOpening" @click="saveOpeningFloat">{{ $tv('Actualizar fondo') }}</AppButton>
          <AppButton v-else variant="primary" size="md" :loading="isOpening" @click="openShift">{{ $tv('Abrir caja') }}</AppButton>
        </div>
      </div>

      <div v-if="shiftData?.shift?.opening_float_pending" data-testid="admin-shift-float-pending" class="rounded-xl border border-warning/40 bg-warning/10 px-4 py-3 text-sm text-warning">
        {{ $tv("Turno abierto automáticamente. Registre el fondo de caja antes de cerrar.") }}
      </div>

      <div v-if="!shiftData" class="bg-surface p-10 rounded-xl border border-dashed border-line text-center text-muted">
        {{ canManageShifts ? $tv('No hay turnos OPEN para gestionar.') : $tv('Abra un turno para comenzar.') }}
      </div>

      <div v-else class="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start">
      <!-- 左列：系统理论账 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="border-b border-line pb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="font-bold text-lg text-primary">{{ $tv('Sistema (Teórico)') }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv('Datos del turno actual.') }}</p>
          </div>
        </div>

        <div v-if="theoretical" class="space-y-4">
          <div class="grid grid-cols-2 gap-3">
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">{{ $tv('Ventas Totales') }}</p>
              <p class="font-mono font-black text-primary text-lg mt-1">{{ formatMoney(theoretical.summary?.total_sales_usd) }}</p>
            </div>
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">{{ $tv('Ticket Promedio') }}</p>
              <p class="font-mono font-black text-primary text-lg mt-1">
                {{ formatMoney(theoretical.summary?.ticket_count ? theoretical.summary.total_sales_usd / theoretical.summary.ticket_count : 0) }}
              </p>
            </div>
          </div>

          <div class="bg-surface-raised p-4 rounded-lg space-y-1.5 border border-line">
            <p class="text-[10px] font-bold text-muted uppercase mb-1">{{ $tv('Resumen del día') }}</p>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv('Ventas Totales') }}</span>
              <span class="font-mono font-bold text-primary">{{ formatMoney(theoretical.summary?.total_sales_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv("Reembolsos (-)") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(theoretical.summary?.total_refund_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv("Cobros Fiado (+)") }}</span>
              <span class="font-mono font-bold text-accent">+{{ formatMoney(theoretical.summary?.total_repaid_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv("Gastos (-)") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(theoretical.summary?.total_expenses_usd) }}</span>
            </div>
            <div
              v-if="Number(theoretical.summary?.total_payroll_usd || 0) > 0"
              class="flex justify-between text-sm py-0.5"
            >
              <span class="text-secondary">{{ $tv("Nómina pagada (-)") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(theoretical.summary?.total_payroll_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5 border-t border-line pt-2 mt-1">
              <span class="font-bold text-primary">{{ $tv('Flujo neto del día') }}</span>
              <span class="font-mono font-black text-primary">{{ formatMoney(theoretical.summary?.net_cash_flow_usd) }}</span>
            </div>
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">{{ $tv('Base imponible') }}</p>
              <p class="font-mono font-bold text-primary mt-1">{{ formatMoney((theoretical.summary?.total_sales_usd || 0) - (theoretical.summary?.total_iva_usd || 0)) }}</p>
            </div>
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">IVA</p>
              <p class="font-mono font-bold text-primary mt-1">{{ formatMoney(theoretical.summary?.total_iva_usd) }}</p>
            </div>
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">IGTF</p>
              <p class="font-mono font-bold text-primary mt-1">{{ formatMoney(theoretical.summary?.total_igtf_usd) }}</p>
            </div>
          </div>

          <div class="flex items-center justify-between text-xs text-muted">
            <span>{{ $tv('Tasa BCV') }}: <span class="font-mono font-bold text-primary">{{ formatNumber(theoretical.bcv_rate || 0, 2) }}</span></span>
            <span>{{ theoretical.summary?.ticket_count || 0 }} {{ $tv('tickets') }}</span>
          </div>

        </div>
      </div>

      <!-- 右列：实际盘点账 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="border-b border-line pb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="font-bold text-lg text-primary">{{ $tv('Conteo Físico (Real)') }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv('Cuente cada canal; la diferencia se calcula al escribir.') }}</p>
          </div>
          <div class="flex items-center gap-2">
            <AppButton variant="secondary" size="sm" @click="fillFromSystem">{{ $tv('Usar sistema') }}</AppButton>
          </div>
        </div>

        <div class="overflow-hidden rounded-lg border border-line">
          <div class="grid grid-cols-[1fr_88px_104px_92px] bg-surface-muted text-[10px] font-bold text-muted uppercase px-3 py-2 gap-2">
            <span>{{ $tv('Canal') }}</span>
            <span class="text-right">{{ $tv('Sistema') }}</span>
            <span class="text-right">{{ $tv('Real') }}</span>
            <span class="text-right">{{ $tv('Diferencia') }}</span>
          </div>
          <div
            v-for="ch in channels"
            :key="ch.key"
            class="grid grid-cols-[1fr_88px_104px_92px] items-center gap-2 px-3 py-1.5 border-t border-line/60"
          >
            <span class="text-sm text-secondary">{{ ch.label }}</span>
            <span :data-testid="'admin-shift-expected-' + ch.key" class="text-right font-mono text-xs text-muted">{{ ch.unit }}{{ formatNumber(ch.expected, 2) }}</span>
            <input
              v-model.number="actualValues[ch.key]"
              :data-testid="'admin-shift-actual-' + ch.key"
              type="number"
              step="0.01"
              min="0"
              :placeholder="'0.00'"
              class="w-full h-8 rounded border border-line bg-surface px-2 text-right font-mono text-xs text-primary outline-none focus:border-accent"
            />
            <span
              class="text-right font-mono text-xs font-bold"
              :class="rowDiffClass(ch)"
            >
              {{ rowDiffText(ch) }}
            </span>
          </div>
        </div>

        <div
          class="p-4 rounded-lg border"
          :class="totalDiffStatus === 'ok' ? 'bg-success/10 border-success/40' : totalDiffStatus === 'error' ? 'bg-danger/10 border-danger/40' : 'bg-surface-raised border-line'"
        >
          <div class="flex justify-between items-center">
            <span class="text-sm font-bold">{{ $tv('Diferencia Total (USD equiv)') }}</span>
            <span
              class="font-mono font-black text-lg"
              :class="totalDiffStatus === 'ok' ? 'text-success' : totalDiffStatus === 'error' ? 'text-danger' : 'text-muted'"
            >
              {{ totalDiff > 0 ? '+' : '' }}{{ formatMoney(totalDiff) }}
            </span>
          </div>
          <p class="text-[11px] mt-1" :class="totalDiffStatus === 'ok' ? 'text-success' : totalDiffStatus === 'error' ? 'text-danger' : 'text-muted'">
            {{ $tv(totalDiffLabel) }}
            <span class="text-muted font-normal"> · {{ countedChannels }}/{{ channels.length }} {{ $tv('canales contados') }}</span>
          </p>
        </div>

        <div class="pt-1 space-y-3">
          <div>
            <BaseLabel>{{ $tv('Autorizado / Referencia') }}</BaseLabel>
            <BaseInput
              v-model="authorizedBy"
              :placeholder="$tv('Requerido si hay diferencia: gerente, cheque, motivo…')"
              :class="needsAuthorization ? 'border-danger' : ''"
            />
          </div>
          <AppButton
            variant="primary"
            size="lg"
            block
            write-action
            :loading="isSubmitting"
            :disabled="!canSubmit"
            @click="submitArqueo"
          >
            {{ isSubmitting ? $tv('Procesando...') : $tv('Confirmar y Cerrar Caja') }}
          </AppButton>
          <p class="text-[11px] text-muted text-center">
            {{ $tv('Al cerrar se archiva el arqueo (Cierre Z) y se genera el acta en PDF.') }}
          </p>
        </div>
      </div>
      </div>

      <!-- 班次现金流动 -->
      <div v-if="shiftData" class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
          <div>
            <h3 class="font-bold text-lg text-primary">{{ $tv('Movimientos de efectivo') }} ({{ shiftData?.movements?.length || 0 }})</h3>
          </div>
          <div class="flex flex-wrap items-end gap-2">
            <div class="w-28">
              <BaseLabel>{{ $tv('Tipo') }}</BaseLabel>
              <select v-model="movementForm.movement_type" class="h-9 w-full rounded border border-line bg-surface px-2 text-sm text-primary">
                <option value="CASH_IN">{{ $tv('Entrada') }}</option>
                <option value="CASH_OUT">{{ $tv('Salida') }}</option>
              </select>
            </div>
            <div class="w-24">
              <BaseLabel>{{ $tv('Monto') }}</BaseLabel>
              <BaseInput v-model.number="movementForm.amount" type="number" step="0.01" min="0.01" />
            </div>
            <div class="w-20">
              <BaseLabel>{{ $tv('Moneda') }}</BaseLabel>
              <select v-model="movementForm.currency" class="h-9 w-full rounded border border-line bg-surface px-2 text-sm text-primary">
                <option value="USD">USD</option>
                <option value="BS">Bs</option>
              </select>
            </div>
            <AppButton variant="secondary" size="sm" :loading="isAddingMovement" @click="addMovement">
              {{ $tv('Registrar') }}
            </AppButton>
          </div>
        </div>
      </div>
    </div>

    <!-- Tab 2: 今日赊账明细 -->
    <!-- Tab: 日汇总 ACTA -->
    <div v-if="activeTab === 'daily'" class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-xs">
        <div class="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h3 class="font-bold text-lg text-primary">{{ $tv('Cierre diario consolidado') }}</h3>
            <p class="text-xs text-muted mt-1">{{ $tv('Una sola acta por día; cada turno conserva su propia Z, cajero y autorización.') }}</p>
          </div>
          <div class="flex flex-wrap items-end gap-2">
            <div class="w-44">
              <BaseLabel>{{ $tv('Fecha de operación') }}</BaseLabel>
              <BaseInput v-model="dailyDate" type="date" data-testid="daily-close-date" />
            </div>
            <AppButton variant="secondary" size="md" :icon="Search" :loading="dailyLoading" data-testid="daily-close-refresh" @click="fetchDailySummary">
              {{ $tv('Consultar') }}
            </AppButton>
          </div>
        </div>

        <div v-if="dailySummary" class="mt-5 space-y-5">
          <div class="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv('Turnos cerrados') }}</p>
              <p class="font-mono font-black text-2xl text-primary mt-1">{{ dailySummary.closed_shift_count }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv('Ventas del día') }}</p>
              <p class="font-mono font-black text-2xl text-primary mt-1">{{ formatMoney(dailySummary.total_revenue_usd) }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv('Caja sistema / real') }}</p>
              <p class="font-mono font-black text-lg text-primary mt-1">{{ formatMoney(dailySummary.system_total_usd) }} / {{ formatMoney(dailySummary.actual_total_usd) }}</p>
            </div>
            <div class="rounded-lg border border-line bg-surface-raised p-4">
              <p class="text-[10px] font-bold uppercase text-muted">{{ $tv('Diferencia Total') }}</p>
              <p class="font-mono font-black text-2xl mt-1" :class="dailySummary.difference_usd < -0.01 ? 'text-danger' : 'text-success'">
                {{ dailySummary.difference_usd > 0 ? '+' : '' }}{{ formatMoney(dailySummary.difference_usd) }}
              </p>
            </div>
          </div>

          <div v-if="dailySummary.open_shift_count" data-testid="daily-open-warning" class="rounded-lg border border-warning/40 bg-warning/10 px-4 py-3 text-sm text-warning">
            {{ $tv('Cierre los turnos abiertos antes de generar el ACTA diaria:') }} {{ dailySummary.open_shift_count }}
          </div>

          <div class="overflow-x-auto">
            <BaseTable
              :columns="dailyColumns"
              :data="dailySummary.shifts"
              embedded
              min-width="min-w-[820px]"
              :empty-text="$tv('No hay turnos en esta fecha')"
              :empty-icon="ClipboardList"
            >
              <template #cell-operator="{ row }">
                <span class="font-bold text-primary">{{ row.operator }}</span>
              </template>
              <template #cell-status="{ row }">
                <span class="rounded px-2 py-0.5 text-[10px] font-bold" :class="row.status === 'CLOSED' ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'">{{ row.status }}</span>
              </template>
              <template #cell-system_total_usd="{ row }">
                <span class="font-mono text-secondary">{{ row.system_total_usd === null ? '—' : formatMoney(row.system_total_usd) }}</span>
              </template>
              <template #cell-actual_total_usd="{ row }">
                <span class="font-mono font-bold text-primary">{{ row.actual_total_usd === null ? '—' : formatMoney(row.actual_total_usd) }}</span>
              </template>
              <template #cell-difference_usd="{ row }">
                <span v-if="row.difference_usd === null" class="text-muted">—</span>
                <span v-else class="font-mono font-bold" :class="row.difference_usd < -0.01 ? 'text-danger' : 'text-success'">
                  {{ row.difference_usd > 0 ? '+' : '' }}{{ formatMoney(row.difference_usd) }}
                </span>
              </template>
            </BaseTable>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <p class="text-xs text-muted">{{ dailySummary.reason || $tv('Todos los turnos están cerrados; listo para emitir el ACTA diaria.') }}</p>
            <AppButton
              variant="primary"
              size="lg"
              :loading="dailyClosing"
              :disabled="!dailyReady || dailyClosing"
              data-testid="daily-close-generate"
              @click="generateDailyClose"
            >
              {{ $tv('Generar ACTA diaria') }}
            </AppButton>
          </div>
        </div>

        <div v-else class="mt-6 rounded-lg border border-dashed border-line p-8 text-center text-muted">
          {{ $tv('Seleccione una fecha y consulte los turnos del día.') }}
        </div>
      </div>
    </div>

    <div v-if="activeTab === 'fiado'" class="bg-surface p-6 rounded-xl border border-line shadow-xs">
      <h3 class="font-bold text-lg text-primary mb-4">{{ $tv('Ventas a Crédito (Hoy)') }}</h3>
            <div class="overflow-x-auto">
        <BaseTable
          :columns="fiadoColumns"
          :data="fiadoOrders"
          embedded
          min-width="min-w-[800px]"
          :empty-text="$tv('No hay ventas a crédito registradas hoy')"
          :empty-icon="HandCoins"
        >
          <template #cell-order_no="{ row: order }">
            <span class="font-mono text-xs text-secondary">
              {{ order.orderId || order.order_no || order.dbId }}
            </span>
          </template>
          <template #cell-client_name="{ row: order }">
            <span class="font-bold text-primary">
              {{ order.clientName || order.client_name || 'Consumidor final' }}
            </span>
          </template>
          <template #cell-total_usd="{ row: order }">
            <span class="font-mono">{{ formatMoney(order.total_usd) }}</span>
          </template>
          <template #cell-paid="{ row: order }">
            <span class="font-mono text-success">{{ formatMoney(order.paid_amount_usd || 0) }}</span>
          </template>
          <template #cell-debt="{ row: order }">
            <span class="font-mono font-bold text-danger">
              {{ formatMoney(Number(order.total_usd) - Number(order.paid_amount_usd || 0)) }}
            </span>
          </template>
        </BaseTable>
      </div>
    </div>

    <!-- Tab 3: 历史记录 (平铺) -->
    <div v-if="activeTab === 'history'" class="bg-surface p-6 rounded-xl border border-line shadow-xs">
      <div class="flex flex-wrap items-center justify-between gap-4 mb-6">
        <h3 class="font-bold text-lg text-primary">{{ $tv('Historial de Cierres Z') }}</h3>
        <div class="flex items-center gap-3">
          <BaseDateRange v-model:start-date="historyStartDate" v-model:end-date="historyEndDate" />
          <AppButton variant="secondary" size="md" :icon="Search" @click="fetchHistory">{{ $tv('Filtrar') }}</AppButton>
        </div>
      </div>
      
            <div class="overflow-x-auto">
        <BaseTable
          :columns="historyColumns"
          :data="historyRecords"
          embedded
          min-width="min-w-[900px]"
          :empty-text="$tv('No hay arqueos registrados')"
          :empty-icon="ClipboardList"
          @row-click="openDetail"
        >
          <template #cell-closed_at="{ row: record }">
            <span class="font-mono text-xs text-secondary">{{ record.closed_at }}</span>
          </template>
          <template #cell-operator="{ row: record }">
            <span class="font-bold text-primary">{{ record.operator }}</span>
          </template>
          <template #cell-system_cash_usd="{ row: record }">
            <span class="font-mono text-secondary">{{ formatMoney(record.system_cash_usd) }}</span>
          </template>
          <template #cell-actual_cash_usd="{ row: record }">
            <span class="font-mono font-bold text-primary">{{ formatMoney(record.actual_cash_usd) }}</span>
          </template>
          <template #cell-diff="{ row: record }">
            <span
              class="font-mono font-bold"
              :class="cashDiff(record) < -0.01 ? 'text-danger' : 'text-success'"
            >{{ cashDiff(record) > 0 ? '+' : '' }}{{ formatMoney(cashDiff(record)) }}</span>
          </template>
          <template #cell-notes="{ row: record }">
            <span class="text-xs text-muted">{{ record.notes || '-' }}</span>
          </template>
          <template #cell-actions="{ row: record }">
            <div class="flex items-center justify-end gap-1">
              <AppButton
                variant="secondary"
                size="xs"
                icon-only
                :icon="FileText"
                :tooltip="$tv('Acta de cierre (A4)')"
                @click.stop="openShiftPdf(record.id)"
              />
              <AppButton
                variant="secondary"
                size="xs"
                icon-only
                :icon="ScrollText"
                :tooltip="$tv('Flujo del turno (A4)')"
                @click.stop="openShiftFlowPdf(record.id)"
              />
            </div>
          </template>
        </BaseTable>
      </div>
    </div>

    <!-- 🚨 点击历史记录弹出的详情 Modal -->
    <BaseModal
      :visible="detailModalVisible"
      :title="$tv('Detalle del Arqueo (Cierre Z)')"
      size="lg"
      @close="detailModalVisible = false"
    >
      <div v-if="selectedRecord" class="p-6 space-y-6">
        <div class="flex justify-between items-center border-b pb-4">
          <div>
            <p class="text-sm text-muted">{{ $tv("Operador:") }} <span class="font-bold text-primary">{{ selectedRecord.operator }}</span></p>
            <p class="text-sm text-muted">{{ $tv("Apertura:") }} <span class="font-mono text-primary">{{ selectedRecord.opened_at || '-' }}</span></p>
            <p class="text-sm text-muted">{{ $tv("Cierre:") }} <span class="font-mono text-primary">{{ selectedRecord.closed_at || '-' }}</span></p>
          </div>
          <div class="text-right">
            <p class="text-sm text-muted">{{ $tv("Diferencia Total") }}</p>
            <p class="text-xl font-black" :class="Number(selectedRecord.actual_cash_usd) - Number(selectedRecord.system_cash_usd) < -0.01 ? 'text-danger' : 'text-success'">
              {{ formatMoney(cashDiff(selectedRecord)) }}
            </p>
          </div>
        </div>

        <div class="space-y-3">
          <h4 class="font-bold text-primary mb-2">{{ $tv('Desglose de Monedas') }}</h4>
                    <BaseTable
            :columns="breakdownColumns"
            :data="breakdownRows"
            embedded
            min-width="min-w-[520px]"
            :empty-text="$tv('Sin datos de arqueo')"
            :empty-icon="Coins"
          >
            <template #cell-channel="{ row }">
              <span>{{ row.channel }}</span>
            </template>
            <template #cell-system="{ row }">
              <span class="font-mono">{{ row.unit }}{{ formatNumber(row.system) }}</span>
            </template>
            <template #cell-actual="{ row }">
              <span class="font-mono">{{ row.unit }}{{ formatNumber(row.actual) }}</span>
            </template>
            <template #cell-diff="{ row }">
              <span
                class="font-mono font-bold"
                :class="row.diff === 0 ? 'text-success' : 'text-danger'"
              >{{ row.unit }}{{ formatNumber(row.diff) }}</span>
            </template>
          </BaseTable>
        </div>

        <div class="bg-surface-raised p-4 rounded-xl border border-line space-y-1">
          <p class="text-xs font-bold text-muted uppercase">{{ $tv("Notas / Autorizado") }}</p>
          <p class="text-sm text-primary">{{ selectedRecord.authorized_by || '-' }} · {{ selectedRecord.difference_reason || '-' }} · {{ selectedRecord.notes }}</p>
        </div>
      </div>
    </BaseModal>

    <!-- 统一 PDF 预览：Cierre Z 单据 -->
    <PdfPreviewModal
      v-model:visible="pdfVisible"
      :src="pdfUrl"
      :title="pdfTitle"
      :filename="pdfName"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from "vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseLabel from "./ui/BaseLabel.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseModal from "./ui/BaseModal.vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import { HandCoins, ClipboardList, Coins, Search, FileText, ScrollText } from "lucide-vue-next";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import { formatMoney, formatNumber } from "../utils/money";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canManageShifts = computed(() => hasPermission("shift:manage"));

// 现金抽屉差额（实际 - 系统），历史表与明细共用
const cashDiff = (record) =>
  Number(record.actual_cash_usd || 0) - Number(record.system_cash_usd || 0);

const fiadoColumns = computed(() => [
  { key: "order_no", label: localize("Orden"), headerClass: "px-3", cellClass: "px-3" },
  { key: "client_name", label: localize("Cliente"), headerClass: "px-3", cellClass: "px-3" },
  { key: "total_usd", label: localize("Total Orden"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "paid", label: localize("Pagado"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "debt", label: localize("Deuda"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const historyColumns = computed(() => [
  { key: "closed_at", label: localize("Fecha / Hora"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Operador"), headerClass: "px-3", cellClass: "px-3" },
  { key: "system_cash_usd", label: localize("Esperado (USD)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual_cash_usd", label: localize("Real (USD)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "notes", label: localize("Notas / Autorizado"), headerClass: "px-3", cellClass: "px-3" },
  { stickyRight: true, key: "actions", label: "", align: "center", headerClass: "px-3 w-16", cellClass: "px-3" },
]);

const dailyColumns = computed(() => [
  { key: "id", label: localize("Turno"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Cajero"), headerClass: "px-3", cellClass: "px-3" },
  { key: "closed_at", label: localize("Cierre"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "system_total_usd", label: localize("Sistema (USD)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual_total_usd", label: localize("Real (USD)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "difference_usd", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const breakdownColumns = computed(() => [
  { key: "channel", label: localize("Canal"), headerClass: "px-3", cellClass: "px-3" },
  { key: "system", label: localize("Sistema"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: localize("Real"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

// 结算渠道明细：把 6 个支付渠道从记录里拉平成行，交给 BaseTable 渲染
const breakdownRows = computed(() => {
  const r = selectedRecord.value;
  if (!r) return [];
  const pairs = [
    { channel: "Efectivo USD", unit: "$", system: r.system_cash_usd, actual: r.actual_cash_usd },
    { channel: "Efectivo Bs", unit: "Bs ", system: r.system_cash_bs, actual: r.actual_cash_bs },
    { channel: "Pago Móvil", unit: "Bs ", system: r.system_pago_movil || 0, actual: r.actual_pago_movil || 0 },
    { channel: "Card POS", unit: "Bs ", system: r.system_card_pos || 0, actual: r.actual_card_pos || 0 },
    { channel: "Transferencia", unit: "Bs ", system: r.system_transfer_bs || 0, actual: r.actual_transfer_bs || 0 },
    { channel: "Zelle", unit: "$", system: r.system_zelle || 0, actual: r.actual_zelle || 0 },
    { channel: "USDT", unit: "$", system: r.system_usdt || 0, actual: r.actual_usdt || 0 },
  ];
  return pairs.map((x) => ({
    ...x,
    diff: Number(x.actual || 0) - Number(x.system || 0),
  }));
});

const activeTab = ref("operation");
const tabClass = (tab) => [
  "border-b-2 px-4 py-3 text-sm font-bold transition-colors cursor-pointer",
  activeTab.value === tab
    ? "border-accent text-accent dark:text-accent"
    : "border-transparent text-muted hover:text-primary",
];

const theoretical = ref(null);
const shiftData = ref(null);
const openShifts = ref([]);
const selectedShiftId = ref(null);
const isSubmitting = ref(false);
const isOpening = ref(false);
const isAddingMovement = ref(false);
const cashiers = ref([]);
const proxyOpenOperator = ref("");
const proxyOpeningUsd = ref(0);
const proxyOpeningBs = ref(0);
const proxyOpening = ref(false);
// 班次按委内瑞拉营业日归档，默认日期不能用设备时区，否则 UTC 晚间会查到“明天”。
const dailyDate = ref(new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }));
const dailySummary = ref(null);
const dailyLoading = ref(false);
const dailyClosing = ref(false);
const proxyCashiers = computed(() => cashiers.value.filter((c) => !c.open_shift_id));
const dailyReady = computed(
  () => Boolean(dailySummary.value?.can_close) && dailySummary.value?.date === dailyDate.value,
);
const authorizedBy = ref("");
const openingFloatUsd = ref(0);
const openingFloatBs = ref(0);
const movementForm = ref({ movement_type: "CASH_IN", amount: null, currency: "USD" });

// null = 还没数；不要预填系统值，否则“盘不盘都一样”
const actualValues = ref({
  cashUsd: null, cashBs: null, pagoMovil: null, cardPos: null, transfer: null, zelle: null, usdt: null
});

const isCounted = (key) => actualValues.value[key] !== null && actualValues.value[key] !== "";

const channels = computed(() => [
  { key: "cashUsd", label: localize("Efectivo USD"), unit: "$", expected: Number(expected.value.cashUsd || 0) },
  { key: "cashBs", label: localize("Efectivo Bs"), unit: "Bs ", expected: Number(expected.value.cashBs || 0) },
  { key: "pagoMovil", label: localize("Pago Móvil"), unit: "Bs ", expected: Number(expected.value.pagoMovil || 0) },
  { key: "cardPos", label: localize("Card POS"), unit: "Bs ", expected: Number(expected.value.cardPos || 0) },
  { key: "transfer", label: localize("Transferencia"), unit: "Bs ", expected: Number(expected.value.transferBs || 0) },
  { key: "zelle", label: localize("Zelle"), unit: "$", expected: Number(expected.value.zelle || 0) },
  { key: "usdt", label: localize("USDT"), unit: "$", expected: Number(expected.value.usdt || 0) },
]);

const countedChannels = computed(() => channels.value.filter((c) => isCounted(c.key)).length);

const fillFromSystem = () => {
  channels.value.forEach((c) => {
    actualValues.value[c.key] = Number(c.expected.toFixed(2));
  });
};

const rowDiff = (ch) => {
  if (!isCounted(ch.key)) return null;
  const actual = Number(actualValues.value[ch.key]) || 0;
  return Math.round((actual - ch.expected) * 100) / 100;
};

const rowDiffText = (ch) => {
  const d = rowDiff(ch);
  if (d === null) return "—";
  return `${ch.unit}${d > 0 ? "+" : ""}${formatNumber(d, 2)}`;
};

const rowDiffClass = (ch) => {
  const d = rowDiff(ch);
  if (d === null) return "text-muted";
  return Math.abs(d) < 0.005 ? "text-success" : "text-danger";
};

const fiadoOrders = ref([]);
const historyStartDate = ref("");
const historyEndDate = ref("");
const historyRecords = ref([]);

// 详情弹窗逻辑
const detailModalVisible = ref(false);
const selectedRecord = ref(null);

const openDetail = (record) => {
  selectedRecord.value = record;
  detailModalVisible.value = true;
};

const expected = computed(() => {
  const drawer = theoretical.value?.expected_cash_drawer || {};
  return {
    cashUsd: drawer.cashUsd || 0,
    cashBs: drawer.cashBs || 0,
    pagoMovil: drawer.pagoMovil || 0,
    cardPos: drawer.cardPos || 0,
    zelle: drawer.zelle || 0,
    usdt: drawer.usdt || 0,
    transferBs: drawer.transferBs || 0
  };
});

const diff = computed(() => {
  return {
    cashUsd: (actualValues.value.cashUsd || 0) - expected.value.cashUsd,
    cashBs: (actualValues.value.cashBs || 0) - expected.value.cashBs,
  };
});

const applyShiftData = (data) => {
  if (data?.shift) {
    shiftData.value = data;
    theoretical.value = data.summary || null;
    openingFloatUsd.value = Number(data.shift.opening_float_usd || 0);
    openingFloatBs.value = Number(data.shift.opening_float_bs || 0);
  } else {
    shiftData.value = null;
    theoretical.value = null;
  }
};

const resetCount = () => {
  channels.value.forEach((c) => (actualValues.value[c.key] = null));
  authorizedBy.value = "";
};

const fetchOpenShifts = async () => {
  const res = await apiFetch("/api/pos/shifts/open");
  if (!res.ok) throw new Error(await readApiError(res));
  const data = await res.json();
  openShifts.value = data.shifts || [];
  if (!openShifts.value.some((s) => s.id === selectedShiftId.value)) {
    selectedShiftId.value = openShifts.value[0]?.id ?? null;
  }
};

const loadSelectedShift = async (resetActual = false) => {
  if (!selectedShiftId.value) {
    applyShiftData(null);
    if (resetActual) resetCount();
    return;
  }
  try {
    const res = await apiFetch(`/api/pos/shifts/${selectedShiftId.value}/summary`);
    if (!res.ok) throw new Error(await readApiError(res));
    applyShiftData(await res.json());
    if (resetActual) resetCount();
  } catch (e) {
    showToast(e.message || "Error al cargar el turno", "error");
  }
};

const fetchShift = async (resetActual = false) => {
  try {
    if (canManageShifts.value) {
      await fetchOpenShifts();
      await loadSelectedShift(resetActual);
      return;
    }
    const res = await apiFetch("/api/pos/shifts/current");
    if (res.ok) applyShiftData(await res.json());
    else showToast(await readApiError(res), "error");
  } catch (e) {
    showToast(e.message || "Error al cargar el turno", "error");
  }
};

const openShift = async () => {
  isOpening.value = true;
  try {
    const res = await apiFetch("/api/pos/shifts/open", {
      method: "POST",
      body: JSON.stringify({
        opening_float_usd: Number(openingFloatUsd.value) || 0,
        opening_float_bs: Number(openingFloatBs.value) || 0,
      }),
    });
    if (!res.ok) return showToast(await readApiError(res), "error");
    applyShiftData(await res.json());
    showToast(localize("Caja abierta"), "success");
    await fetchShift();
    await fetchCashiers();
  } finally {
    isOpening.value = false;
  }
};

const saveOpeningFloat = async () => {
  if (canManageShifts.value && !selectedShiftId.value) {
    return showToast(localize("Seleccione un turno abierto"), "error");
  }
  isOpening.value = true;
  try {
    const url = canManageShifts.value
      ? `/api/pos/shifts/${selectedShiftId.value}/opening-float`
      : "/api/pos/shifts/current/opening-float";
    const res = await apiFetch(url, {
      method: "POST",
      body: JSON.stringify({
        opening_float_usd: Number(openingFloatUsd.value) || 0,
        opening_float_bs: Number(openingFloatBs.value) || 0,
      }),
    });
    if (!res.ok) return showToast(await readApiError(res), "error");
    applyShiftData(await res.json());
    showToast(localize("Fondo actualizado"), "success");
    await fetchShift(false);
  } finally {
    isOpening.value = false;
  }
};

const fetchCashiers = async () => {
  if (!canManageShifts.value) return;
  try {
    const res = await apiFetch("/api/pos/shifts/cashiers");
    if (!res.ok) throw new Error(await readApiError(res));
    cashiers.value = (await res.json()).cashiers || [];
  } catch (e) {
    showToast(e.message || "No se pudo cargar la lista de cajeros", "error");
  }
};

const proxyOpenShift = async () => {
  if (!proxyOpenOperator.value) return;
  proxyOpening.value = true;
  try {
    const res = await apiFetch("/api/pos/shifts/open-proxy", {
      method: "POST",
      body: JSON.stringify({
        operator: proxyOpenOperator.value,
        opening_float_usd: Number(proxyOpeningUsd.value) || 0,
        opening_float_bs: Number(proxyOpeningBs.value) || 0,
        notes: `Apertura por ${localize("supervisor")}`,
      }),
    });
    if (!res.ok) return showToast(await readApiError(res), "error");
    const data = await res.json();
    showToast(localize("Caja abierta para el cajero"), "success");
    proxyOpenOperator.value = "";
    proxyOpeningUsd.value = 0;
    proxyOpeningBs.value = 0;
    await fetchCashiers();
    await fetchOpenShifts();
    selectedShiftId.value = data.shift.id;
    await loadSelectedShift(true);
  } catch (e) {
    showToast(e.message || "Error al abrir la caja", "error");
  } finally {
    proxyOpening.value = false;
  }
};

const fetchDailySummary = async () => {
  dailyLoading.value = true;
  try {
    const res = await apiFetch(`/api/pos/day-close?date=${encodeURIComponent(dailyDate.value)}`);
    if (!res.ok) throw new Error(await readApiError(res));
    dailySummary.value = await res.json();
  } catch (e) {
    dailySummary.value = null;
    showToast(e.message || "No se pudo consultar el día", "error");
  } finally {
    dailyLoading.value = false;
  }
};

const openDailyTab = () => {
  activeTab.value = "daily";
  fetchDailySummary();
};

const openDailyPdf = async (day) => {
  try {
    const res = await apiFetch(`/api/pos/day-close/pdf?date=${encodeURIComponent(day)}`);
    if (!res.ok) throw new Error(await readApiError(res));
    if (!(res.headers.get("content-type") || "").includes("pdf"))
      throw new Error("El acta diaria no se generó (respuesta no PDF).");
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `cierre_diario_${day}.pdf`;
    pdfTitle.value = `${localize("ACTA de Cierre Diario")} D-${day}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el acta diario", "error");
  }
};

const generateDailyClose = async () => {
  if (!dailyReady.value) return;
  dailyClosing.value = true;
  try {
    const res = await apiFetch(`/api/pos/day-close?date=${encodeURIComponent(dailyDate.value)}`, {
      method: "POST",
    });
    if (!res.ok) return showToast(await readApiError(res), "error");
    dailySummary.value = await res.json();
    showToast(localize("Acta diaria generada"), "success");
    await openDailyPdf(dailyDate.value);
  } catch (e) {
    showToast(e.message || "Error al generar el ACTA diario", "error");
  } finally {
    dailyClosing.value = false;
  }
};

const addMovement = async () => {
  if (!movementForm.value.amount || Number(movementForm.value.amount) <= 0) {
    return showToast(localize("Indique un monto positivo"), "error");
  }
  if (canManageShifts.value && !selectedShiftId.value) {
    return showToast(localize("Seleccione un turno abierto"), "error");
  }
  isAddingMovement.value = true;
  try {
    const url = canManageShifts.value
      ? `/api/pos/shifts/${selectedShiftId.value}/movements`
      : "/api/pos/shifts/current/movements";
    const res = await apiFetch(url, {
      method: "POST",
      body: JSON.stringify({
        movement_type: movementForm.value.movement_type,
        amount: Number(movementForm.value.amount),
        currency: movementForm.value.currency,
        reference: "",
      }),
    });
    if (!res.ok) return showToast(await readApiError(res), "error");
    movementForm.value = { movement_type: "CASH_IN", amount: null, currency: "USD" };
    await fetchShift(false);
    showToast(localize("Movimiento registrado"), "success");
  } finally {
    isAddingMovement.value = false;
  }
};

const fetchFiadoOrders = async () => {
  try {
    const todayStr = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Caracas' });
    const res = await apiFetch(`/api/pos/orders?start_date=${todayStr}`);
    if (res.ok) {
      const data = await res.json();
      const orders = Array.isArray(data) ? data : data.items || [];
      fiadoOrders.value = orders.filter(o => o.payment_status === 'UNPAID' || o.payment_status === 'PARTIAL');
    }
  } catch (e) {
    console.error("Error fetching fiado orders", e);
  }
};

// 单据预览（复用统一 PDF 预览组件）
const pdfVisible = ref(false);
const pdfUrl = ref("");
const pdfTitle = ref("");
const pdfName = ref("");

const openShiftPdf = async (recordId) => {
  try {
    const res = await apiFetch(`/api/pos/shift-records/${recordId}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    if (!(res.headers.get("content-type") || "").includes("pdf"))
      throw new Error("El acta no se generó (respuesta no PDF).");
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `cierre_z_${recordId}.pdf`;
    pdfTitle.value = `${localize("Acta de Cierre de Caja")} Z-${recordId}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el acta", "error");
  }
};

const openShiftFlowPdf = async (recordId) => {
  try {
    const res = await apiFetch(`/api/pos/shifts/${recordId}/flow.pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    if (!(res.headers.get("content-type") || "").includes("pdf"))
      throw new Error("El flujo no se generó (respuesta no PDF).");
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `flujo_z_${recordId}.pdf`;
    pdfTitle.value = `${localize("Flujo de caja del turno")} Z-${recordId}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el flujo", "error");
  }
};

const fetchHistory = async () => {
  try {
    let url = "/api/pos/shift-records";
    const params = new URLSearchParams();
    params.append("status", "CLOSED");
    if (historyStartDate.value) params.append("start_date", historyStartDate.value);
    if (historyEndDate.value) params.append("end_date", historyEndDate.value);
    if (params.toString()) url += `?${params.toString()}`;

    const res = await apiFetch(url);
    if (res.ok) {
      historyRecords.value = await res.json();
    }
  } catch (e) {
    console.error("Error fetching history", e);
  }
};

// 只累计“已盘点”的渠道，未数的渠道不参与差额，避免开局就显示大额短缺
const totalDiff = computed(() => {
  if (!theoretical.value) return 0;
  const rate = Number(theoretical.value.bcv_rate) || 1;
  let sum = 0;
  channels.value.forEach((ch) => {
    const d = rowDiff(ch);
    if (d === null) return;
    sum += ch.unit === "Bs " ? d / rate : d;
  });
  return Math.round(sum * 100) / 100;
});

const totalDiffStatus = computed(() => {
  if (countedChannels.value === 0) return "pending";
  return Math.abs(totalDiff.value) < 0.01 ? "ok" : "error";
});
const totalDiffLabel = computed(() => {
  if (totalDiffStatus.value === "pending") return "Pendiente de conteo";
  if (totalDiffStatus.value === "ok") return "Cuadrado";
  return totalDiff.value > 0 ? "Sobrante" : "Faltante";
});
const needsAuthorization = computed(() => totalDiffStatus.value === "error" && !authorizedBy.value.trim());
const canSubmit = computed(() => {
  if (!shiftData.value || !theoretical.value || shiftData.value.shift?.opening_float_pending || isSubmitting.value || needsAuthorization.value) return false;
  return channels.value
    .filter((c) => c.key === "cashUsd" || c.key === "cashBs" || Math.abs(Number(c.expected || 0)) > 0.005)
    .every((c) => isCounted(c.key));
});

const submitArqueo = async () => {
  if (!canSubmit.value) return;
  isSubmitting.value = true;
  try {
    const authNote = `${localize("Autorizado/Ref:")} ${authorizedBy.value.trim() || "-"} | ${localize("Diferencia:")} ${formatMoney(totalDiff.value)} | ${localize("Contados:")} ${countedChannels.value}/${channels.value.length}`;

    const payload = {
      actual_cash_usd: Number(actualValues.value.cashUsd) || 0,
      actual_cash_bs: Number(actualValues.value.cashBs) || 0,
      actual_card_pos_bs: Number(actualValues.value.cardPos) || 0,
      actual_pago_movil_bs: Number(actualValues.value.pagoMovil) || 0,
      actual_zelle_usd: Number(actualValues.value.zelle) || 0,
      actual_transfer_bs: Number(actualValues.value.transfer) || 0,
      actual_usdt_usd: Number(actualValues.value.usdt) || 0,
      authorized_by: authorizedBy.value.trim(),
      difference_reason: totalDiffStatus.value === "error" ? totalDiffLabel.value : "",
      notes: authNote,
    };

    const closeUrl = canManageShifts.value
      ? `/api/pos/shifts/${selectedShiftId.value}/close`
      : "/api/pos/shifts/current/close";
    const res = await apiFetch(closeUrl, {
      method: "POST",
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      const data = await res.json().catch(() => ({}));
      showToast(localize("Cierre de caja exitoso"), "success");
      authorizedBy.value = "";
      channels.value.forEach((c) => (actualValues.value[c.key] = null));
      shiftData.value = null;
      theoretical.value = null;
      selectedShiftId.value = null;
      resetCount();
      await fetchShift(true);
      await fetchHistory();
      await fetchCashiers();
      if (data.shift?.id) openShiftPdf(data.shift.id);
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    console.error(e);
    showToast(localize("Error de red"), "error");
  } finally {
    isSubmitting.value = false;
  }
};

onMounted(() => {
  fetchShift(true);
  fetchCashiers();
  fetchFiadoOrders();
  fetchHistory();
});
</script>
