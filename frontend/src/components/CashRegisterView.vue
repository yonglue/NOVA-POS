<template>
  <div class="w-full min-w-0 space-y-5">
    <AppSegmented
      :model-value="activeTab"
      :items="cashTabs"
      size="md"
      :aria-label="$tv('Cierre de caja tabs')"
      @update:model-value="(value) => (activeTab = value)"
    />

    <div v-if="activeTab === 'close'" class="space-y-6">
      <div v-if="loading" class="rounded-xl border border-line bg-surface p-10 text-center text-sm text-muted">
        {{ $tv("Cargando caja del día...") }}
      </div>

      <div v-else-if="!current" class="rounded-xl border border-dashed border-line bg-surface p-10 text-center text-sm text-muted">
        {{ $tv("No se pudo cargar la caja del día.") }}
      </div>

      <div v-else-if="!current.shift" class="space-y-4">
        <!-- 没开班也能看当日流水：查账不该被迫先把抽屉开出来 -->
        <div
          class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning/10 px-4 py-3 md:px-5"
        >
          <div class="min-w-0">
            <p class="text-[14px] font-black text-primary">{{ $tv("Caja cerrada") }}</p>
            <p class="mt-0.5 text-xs font-semibold text-secondary">
              {{ $tv("Puede consultar el movimiento del día. Para vender o cobrar en efectivo hay que contar el fondo y abrir la caja.") }}
            </p>
          </div>
          <button
            type="button"
            data-testid="daily-open-toggle"
            class="h-10 shrink-0 rounded-lg border border-accent/40 bg-surface px-4 text-[13px] font-black text-accent transition hover:bg-accent/10"
            @click="openFormVisible = !openFormVisible"
          >
            {{ openFormVisible ? $tv("Ocultar") : $tv("Abrir caja") }}
          </button>
        </div>

        <div
          v-if="openFormVisible"
          class="mx-auto w-full max-w-[460px] space-y-4 rounded-xl border border-line bg-surface p-6 shadow-sm"
        >
          <div>
            <h3 class="text-xl font-black text-primary">{{ $tv("Abrir caja") }}</h3>
            <p class="mt-1.5 text-sm font-semibold text-secondary">
              {{ $tv("Cuente el fondo inicial (efectivo real en el cajón) y ábrala.") }}
            </p>
          </div>

        <label class="block">
          <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Fondo inicial USD") }}</span>
          <input
            v-model="openingFloatUsd"
            type="text"
            inputmode="decimal"
            autocomplete="off"
            data-testid="daily-open-usd"
            class="h-12 w-full rounded-lg border border-line-strong bg-surface-raised px-3 text-right font-mono text-base font-bold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
            :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
          />
        </label>

        <label class="block">
          <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Fondo inicial Bs") }}</span>
          <input
            v-model="openingFloatBs"
            type="text"
            inputmode="decimal"
            autocomplete="off"
            data-testid="daily-open-bs"
            class="h-12 w-full rounded-lg border border-line-strong bg-surface-raised px-3 text-right font-mono text-base font-bold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
            :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
          />
        </label>

        <p v-if="openError" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{{ openError }}</p>

        <button
          type="button"
          data-testid="daily-open-submit"
          class="h-12 w-full rounded-lg bg-accent text-base font-black text-white transition hover:opacity-90 disabled:opacity-50"
          :disabled="opening"
          @click="submitOpen"
        >
            {{ opening ? $tv("Abriendo...") : $tv("Abrir caja") }}
          </button>
        </div>

        <!-- 当日流水预览：day_preview=true，只是统计，不是某个抽屉的对账数 -->
        <div class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
          <section class="min-w-0 rounded-xl border border-line bg-surface shadow-sm">
            <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3 md:px-5">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Movimiento del día") }}</p>
                <p class="mt-1 text-sm font-black text-primary">{{ $tv("Sin caja abierta · solo lectura") }}</p>
              </div>
              <span class="text-[11px] font-bold text-muted">{{ $tv("Tasa BCV") }} {{ formatNumber(rate, 4) }}</span>
            </div>

            <div class="grid grid-cols-2 gap-x-5 gap-y-3 border-b border-line px-4 py-3 md:grid-cols-4 md:px-5">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Ventas netas") }}</p>
                <p class="mt-0.5 font-mono text-[15px] font-black text-primary">{{ formatMoney(day.total_sales_usd) }}</p>
              </div>
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Cobrado") }}</p>
                <p class="mt-0.5 font-mono text-[15px] font-black text-primary">{{ formatMoney(day.collections_usd) }}</p>
              </div>
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Gastos") }}</p>
                <p class="mt-0.5 font-mono text-[15px] font-black text-primary">{{ formatMoney(day.expenses_usd) }}</p>
              </div>
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Por cobrar") }}</p>
                <p class="mt-0.5 font-mono text-[15px] font-black text-primary">{{ formatMoney(day.receivables_usd) }}</p>
              </div>
            </div>

            <div class="px-4 py-3 md:px-5">
              <h2 class="mb-3 text-[15px] font-black text-primary">{{ $tv("Cobrado por canal") }}</h2>
              <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
                <div
                  v-for="channel in previewChannels"
                  :key="channel.key"
                  class="rounded-xl border border-line bg-surface-muted px-3 py-2.5"
                >
                  <p class="truncate text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv(channel.label) }}</p>
                  <p class="mt-1 font-mono text-[15px] font-black text-primary">
                    {{ formatNumber(channel.actual) }}
                    <span class="ml-1 text-[10px] font-bold text-muted">{{ channel.currency }}</span>
                  </p>
                </div>
              </div>
            </div>
          </section>

          <aside class="space-y-4">
            <div class="rounded-xl border border-line bg-surface p-4 shadow-sm">
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Historial") }}</p>
              <p class="mt-1 text-xs font-semibold text-secondary">
                {{ $tv("Las cajas cerradas se consultan en la pestaña Historial.") }}
              </p>
              <button
                type="button"
                class="mt-3 h-10 w-full rounded-lg border border-line bg-surface-raised text-[13px] font-black text-primary transition hover:border-accent/40"
                @click="activeTab = 'history'"
              >
                {{ $tv("Ver historial") }}
              </button>
            </div>
          </aside>
        </div>
      </div>

      <div
        v-else
        class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]"
      >
        <section class="min-w-0 rounded-xl border border-line bg-surface shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-4 border-b border-line px-4 py-3 md:px-5">
            <div class="min-w-0">
              <p class="text-[11px] font-bold uppercase tracking-wide" :class="isClosed ? 'text-success' : 'text-accent'">
                {{ isClosed ? $tv("Cierre") : $tv("Caja") }}
                <span class="text-muted">#{{ shift.id }}</span>
              </p>
              <p class="mt-1 text-xs text-muted">
                {{ $tv("Apertura") }}: {{ formatDateTime(shift.opened_at) }}
                <span v-if="isClosed"> · {{ $tv("Cierre") }}: {{ formatDateTime(shift.closed_at) }}</span>
              </p>
            </div>

            <span
              class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-wide"
              :class="statusPill.class"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
              {{ statusPill.text }}
            </span>
          </div>

          <div class="grid grid-cols-2 gap-x-5 gap-y-3 border-b border-line px-4 py-3 md:grid-cols-3 md:px-5">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Cajero") }}</p>
              <p class="mt-0.5 truncate text-[13px] font-bold text-primary">{{ cashierName }}</p>
            </div>
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Tasa BCV") }}</p>
              <p class="mt-0.5 font-mono text-[13px] font-bold text-primary">{{ formatNumber(rate, 4) }}</p>
            </div>
            <div>
              <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Diferencia total USD") }}</p>
              <p class="mt-0.5 font-mono text-[13px] font-extrabold" :class="diffTone(diff)">
                {{ diff === null ? "—" : signedMoney(diff) }}
              </p>
            </div>
          </div>

          <div
            v-if="current.stale && !isClosed"
            class="border-b border-warning/30 bg-warning/10 px-4 py-3 text-[13px] text-warning md:px-5"
          >
            {{ $tv("Esta caja viene de un día anterior sin cerrar. Ciérrela antes de continuar con el nuevo día.") }}
          </div>

          <div class="border-b border-line px-4 py-3 md:px-5">
            <div class="mb-3 flex items-center justify-between gap-3">
              <h2 class="text-[15px] font-black text-primary">{{ $tv("Resumen por módulo") }}</h2>
              <span class="text-[11px] font-bold text-muted">{{ $tv("Solo lectura") }}</span>
            </div>
            <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
              <div
                v-for="scope in scopeSummary"
                :key="scope.key"
                class="rounded-xl border px-3 py-2.5"
                :class="scope.key === 'total' ? 'border-accent/30 bg-accent/5' : 'border-line bg-surface-muted'"
              >
                <div class="flex items-baseline justify-between gap-2">
                  <span class="truncate text-[13px] font-extrabold" :class="scope.key === 'total' ? 'text-accent' : 'text-primary'">
                    {{ $tv(scope.label) }}
                  </span>
                  <span class="shrink-0 text-[11px] font-bold text-muted">{{ scope.tickets }} {{ $tv("fact.") }}</span>
                </div>
                <p class="mt-1 font-mono text-[18px] font-black text-primary">{{ formatMoney(scope.net_sales_usd) }}</p>
                <div class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-bold text-muted">
                  <span>{{ $tv("Cobrado") }} <span class="font-mono text-secondary">{{ formatMoney(scope.collected_usd) }}</span></span>
                  <span v-if="scope.refunds_usd > 0">{{ $tv("Devuelto") }} <span class="font-mono text-danger">{{ formatMoney(scope.refunds_usd) }}</span></span>
                </div>
              </div>
            </div>
            <p class="mt-2.5 text-xs leading-5 text-muted">
              {{
                fiscalModeEnabled
                  ? $tv("Facturación muestra solo las facturas fiscales de esta caja; el conteo y el cierre se hacen una sola vez en Total.")
                  : $tv("Los módulos son subtotales de la misma caja. El conteo y el cierre se hacen una sola vez en Total.")
              }}
            </p>
          </div>

          <div class="px-4 pb-3 pt-3 md:px-5 md:pb-4">
            <h2 class="mb-3 text-[15px] font-black text-primary">{{ $tv("Formas de pago · arqueo") }}</h2>

            <div class="overflow-hidden rounded-xl border border-line">
              <div
                class="hidden grid-cols-[minmax(0,1.35fr)_minmax(0,0.9fr)_minmax(0,1fr)_minmax(0,0.85fr)] gap-3 border-b border-line bg-surface-muted px-4 py-2 text-[11px] font-extrabold uppercase tracking-wide text-muted md:grid"
              >
                <span>{{ $tv("Canal") }}</span>
                <span class="text-right">{{ $tv("Esperado") }}</span>
                <span class="text-right">{{ $tv("Contado") }}</span>
                <span class="text-right">{{ $tv("Diferencia") }}</span>
              </div>

              <div
                v-for="row in channelRows"
                :key="row.key"
                class="grid grid-cols-1 gap-2.5 border-b border-line px-3 py-2.5 last:border-b-0 md:grid-cols-[minmax(0,1.35fr)_minmax(0,0.9fr)_minmax(0,1fr)_minmax(0,0.85fr)] md:items-center md:gap-3 md:px-4"
              >
                <div class="flex min-w-0 items-center gap-2.5">
                  <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg" :class="row.iconTone">
                    <component :is="row.icon" :size="15" :stroke-width="1.8" />
                  </span>
                  <span class="truncate text-sm font-bold text-primary">{{ row.label }}</span>
                </div>

                <div class="flex items-center justify-between gap-3 md:justify-end md:text-right">
                  <span class="text-[11px] font-bold uppercase text-muted md:hidden">{{ $tv("Esperado") }}</span>
                  <span class="whitespace-nowrap font-mono text-[13px] font-semibold text-secondary">{{ row.expectedText }}</span>
                </div>

                <div class="flex items-center justify-between gap-3 md:justify-end">
                  <span class="text-[11px] font-bold uppercase text-muted md:hidden">{{ $tv("Contado") }}</span>
                  <div
                    v-if="!isClosed"
                    class="flex h-9 w-[220px] max-w-[64%] items-center rounded-lg border border-line-strong bg-surface pl-2.5 transition focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/10 md:w-full md:max-w-none"
                  >
                    <span class="shrink-0 text-[11px] font-bold text-muted">
                      {{ row.currency === "USD" ? "$" : "Bs" }}
                    </span>
                    <input
                      v-model="actuals[row.key]"
                      class="cash-input h-full w-full min-w-0 border-0 rounded-none bg-transparent px-2 text-right font-mono text-sm font-bold text-primary shadow-none outline-none focus:border-0 focus:shadow-none focus:outline-none"
                      type="text"
                      inputmode="decimal"
                      autocomplete="off"
                      :placeholder="getLanguage() === 'es' ? '0,00' : '0.00'"
                      :aria-label="channelInputLabel(row)"
                      :data-testid="channelTestId(row.key)"
                    />
                  </div>
                  <div v-else class="whitespace-nowrap font-mono text-[13px] font-bold text-primary md:text-right">
                    {{ row.actualText }}
                  </div>
                </div>

                <div class="flex items-center justify-between gap-3 md:justify-end">
                  <span class="text-[11px] font-bold uppercase text-muted md:hidden">{{ $tv("Diferencia") }}</span>
                  <span class="whitespace-nowrap font-mono text-sm font-extrabold" :class="diffTone(row.diff)">
                    {{ row.diffText }}
                  </span>
                </div>
              </div>
            </div>

            <div v-if="!isClosed" class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <BaseLabel>
                  {{ $tv("Motivo de diferencia") }}
                  <span v-if="needsReason" class="text-warning">*</span>
                </BaseLabel>
                <textarea
                  v-model="differenceReason"
                  class="min-h-[64px] w-full resize-y rounded-lg border bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
                  :class="needsReason ? 'border-warning/60' : 'border-line-strong'"
                  :placeholder="$tv('Describe la diferencia')"
                  data-testid="daily-cash-difference-reason"
                ></textarea>
              </div>
              <div>
                <BaseLabel>{{ $tv("Observaciones") }}</BaseLabel>
                <textarea
                  v-model="note"
                  class="min-h-[64px] w-full resize-y rounded-lg border border-line-strong bg-surface px-3 py-2 text-[13px] leading-relaxed text-primary outline-none transition placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/10"
                  :placeholder="$tv('Observaciones adicionales')"
                  data-testid="daily-cash-notes"
                ></textarea>
              </div>
            </div>

            <div v-else class="mt-4 grid grid-cols-1 gap-4 rounded-lg border border-line bg-surface-raised px-4 py-3 md:grid-cols-2">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Motivo de diferencia") }}</p>
                <p class="mt-1 text-sm text-primary">{{ shift.difference_reason || $tv("Sin diferencia") }}</p>
              </div>
              <div>
                <p class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Observaciones") }}</p>
                <p class="mt-1 text-sm text-primary">{{ shift.notes || "—" }}</p>
              </div>
            </div>
          </div>

          <div
            class="z-20 flex flex-col gap-3 rounded-b-xl border-t border-line bg-surface/95 px-4 py-3 backdrop-blur md:flex-row md:items-center md:justify-between md:px-5 xl:sticky xl:bottom-0"
          >
            <p class="text-sm font-bold" :class="actionState.tone">{{ actionState.text }}</p>
            <div class="flex items-center justify-end gap-2">
              <template v-if="!isClosed">
                <AppButton variant="secondary" :disabled="closing || !props.canCloseCash" @click="resetCount">
                  {{ $tv("Restablecer") }}
                </AppButton>
                <AppButton
                  variant="primary"
                  write-action
                  :loading="closing"
                  :disabled="!canClose"
                  data-testid="daily-cash-close-btn"
                  @click="closeCash"
                >
                  {{ closing ? $tv("Guardando...") : (canCloseCash ? $tv("Cerrar caja y guardar") : $tv("Cerrar con autorización")) }}
                </AppButton>
              </template>
              <AppButton v-else variant="secondary" :icon="FileText" @click="openPdf(shift.id)">
                {{ $tv("Ver PDF del cierre") }}
              </AppButton>
            </div>
          </div>
        </section>

        <aside class="min-w-0 space-y-4">
          <section class="rounded-xl border border-line bg-surface shadow-sm xl:sticky xl:top-4">
            <div class="border-b border-line px-4 py-3">
              <h2 class="text-[15px] font-black text-primary">{{ $tv("Resumen del cierre") }}</h2>
            </div>

            <div class="space-y-2.5 px-4 py-3">
              <div class="flex items-baseline justify-between gap-3 text-xs">
                <span class="text-muted">{{ $tv("Esperado en Bs") }}</span>
                <span class="font-mono font-bold text-secondary">{{ formatBsAmount(closeSummary.expectedBs, { withSymbol: false }) }}</span>
              </div>
              <div class="flex items-baseline justify-between gap-3 text-xs">
                <span class="text-muted">{{ $tv("Contado en Bs") }}</span>
                <span class="font-mono font-bold text-secondary">{{ bareOrDash(closeSummary.countedBs, "Bs") }}</span>
              </div>
              <div class="flex items-baseline justify-between gap-3 text-xs">
                <span class="text-muted">{{ $tv("Diferencia en Bs") }}</span>
                <span class="font-mono font-bold" :class="diffTone(closeSummary.diffBs)">
                  {{ bareSigned(closeSummary.diffBs, "Bs") }}
                </span>
              </div>
              <div class="flex items-baseline justify-between gap-3 text-xs">
                <span class="text-muted">{{ $tv("Esperado en USD") }}</span>
                <span class="font-mono font-bold text-secondary">{{ formatMoney(closeSummary.expectedUsd, { withSymbol: false }) }}</span>
              </div>
              <div class="flex items-baseline justify-between gap-3 text-xs">
                <span class="text-muted">{{ $tv("Contado en USD") }}</span>
                <span class="font-mono font-bold text-secondary">{{ bareOrDash(closeSummary.countedUsd, "USD") }}</span>
              </div>
              <div class="flex items-baseline justify-between gap-3 text-xs">
                <span class="text-muted">{{ $tv("Diferencia en USD") }}</span>
                <span class="font-mono font-bold" :class="diffTone(closeSummary.diffUsd)">
                  {{ bareSigned(closeSummary.diffUsd, "USD") }}
                </span>
              </div>
            </div>

            <div class="border-t border-line px-4 py-4">
              <p class="text-[11px] font-extrabold uppercase tracking-wide text-muted">{{ $tv("Diferencia total USD") }}</p>
              <p class="mt-1 font-mono text-[26px] font-black tracking-tight" :class="totalTone">
                {{ diff === null ? "—" : signedMoney(diff) }}
              </p>
            </div>
          </section>

          <details class="group rounded-xl border border-line bg-surface shadow-sm">
            <summary class="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3">
              <span class="text-sm font-bold text-primary">{{ $tv("Resumen del día") }}</span>
              <span class="flex items-center gap-2">
                <span class="font-mono text-sm font-black text-primary">{{ formatMoney(day.total_sales_usd) }}</span>
                <ChevronDown :size="14" class="text-muted transition-transform group-open:rotate-180" />
              </span>
            </summary>

            <div class="space-y-2 border-t border-line px-4 py-3">
              <div v-if="!fiscalModeEnabled" class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Ventas retail") }}</span>
                <span class="font-mono font-bold text-primary">{{ formatMoney(day.retail_sales_usd) }}</span>
              </div>
              <div v-if="!fiscalModeEnabled" class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Ventas mayor") }}</span>
                <span class="font-mono font-bold text-primary">{{ formatMoney(day.wholesale_sales_usd) }}</span>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Ventas a crédito del día") }}</span>
                <span class="font-mono font-bold text-warning">{{ formatMoney(day.wholesale_credit_usd) }}</span>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Cobros de crédito") }}</span>
                <span class="font-mono font-bold text-success">{{ formatMoney(day.collections_usd) }}</span>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Cuentas por cobrar") }}</span>
                <span class="font-mono font-bold text-primary">{{ formatMoney(day.receivables_usd) }}</span>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Gastos") }}</span>
                <span class="font-mono font-bold text-danger">-{{ formatMoney(day.expenses_usd) }}</span>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Devoluciones") }}</span>
                <span class="font-mono font-bold text-danger">-{{ formatMoney(day.refunds_usd) }}</span>
              </div>
              <div class="flex items-center justify-between gap-3 text-xs">
                <span class="text-secondary">{{ $tv("Fondo inicial") }}</span>
                <span class="font-mono font-bold text-primary">
                  {{ formatMoney(shift.opening_float_usd) }} + {{ formatBsAmount(shift.opening_float_bs) }}
                </span>
              </div>
              <div class="flex items-center justify-between gap-3 border-t border-line pt-2.5 text-sm">
                <span class="font-bold text-primary">{{ $tv("Ventas totales") }}</span>
                <span class="font-mono font-black text-primary">{{ formatMoney(day.total_sales_usd) }}</span>
              </div>
            </div>
          </details>

          <details class="group rounded-xl border border-line bg-surface shadow-sm">
            <summary class="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-3">
              <span class="text-sm font-bold text-primary">{{ $tv("Guía de cierre") }}</span>
              <ChevronDown :size="14" class="text-muted transition-transform group-open:rotate-180" />
            </summary>
            <div class="space-y-3 border-t border-line px-4 py-3 text-xs leading-relaxed text-muted">
              <div class="flex gap-2.5">
                <span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent/10 text-[10px] font-black text-accent">1</span>
                <span>{{ $tv("Cuente cada forma de pago y escriba el monto real; el esperado ya está calculado.") }}</span>
              </div>
              <div class="flex gap-2.5">
                <span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent/10 text-[10px] font-black text-accent">2</span>
                <span>{{ $tv("Si hay diferencia, indique el motivo antes de cerrar.") }}</span>
              </div>
              <div class="flex gap-2.5">
                <span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent/10 text-[10px] font-black text-accent">3</span>
                <span>{{ $tv("El cierre se hace una sola vez; los módulos son subtotales de la misma caja.") }}</span>
              </div>
              <p class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-[11px]">
                {{ $tv("La tasa BCV queda bloqueada al abrir el día; el cierre usa ese mismo valor.") }}
              </p>
            </div>
          </details>
        </aside>
      </div>

    </div>

    <div v-if="activeTab === 'history'" class="rounded-xl border border-line bg-surface p-6 shadow-sm">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 class="erp-card-title">{{ $tv("Historial de cierres") }}</h3>
          <p class="mt-1 text-xs text-muted">{{ $tv("Cada fila es un cierre; puede filtrar por cajero, nota o estado.") }}</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <div class="w-[220px] shrink-0">
            <BaseSearchInput
              v-model="historyQuery"
              :placeholder="$tv('Buscar cajero o nota')"
            />
          </div>
          <select
            v-model="historyStatus"
            class="h-10 rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent"
          >
            <option value="">{{ $tv("Todos") }}</option>
            <option value="CLOSED">{{ $tv("Cerrados") }}</option>
            <option value="OPEN">{{ $tv("En curso") }}</option>
          </select>
          <BaseDateRange v-model:start-date="historyStartDate" v-model:end-date="historyEndDate" />
          <AppButton variant="secondary" size="md" :icon="Search" @click="fetchHistory">
            {{ $tv("Filtrar") }}
          </AppButton>
          <AppButton variant="secondary" size="md" :icon="Download" @click="exportHistory">
            CSV
          </AppButton>
        </div>
      </div>

      <div v-if="historySummary" class="mt-4 grid grid-cols-2 gap-2 md:grid-cols-4">
        <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
          <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Cierres") }}</p>
          <p class="font-mono text-lg font-black text-primary">{{ historySummary.closed_count }}</p>
        </div>
        <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
          <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Esperado USD") }}</p>
          <p class="font-mono text-lg font-black text-primary">{{ formatMoney(historySummary.expected_usd) }}</p>
        </div>
        <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
          <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Real USD") }}</p>
          <p class="font-mono text-lg font-black text-primary">{{ formatMoney(historySummary.actual_usd) }}</p>
        </div>
        <div class="rounded-lg border border-line bg-surface-raised px-3 py-2">
          <p class="text-[10px] font-black uppercase tracking-wide text-muted">{{ $tv("Diferencia") }}</p>
          <p
            class="font-mono text-lg font-black"
            :class="Number(historySummary.difference_usd) < -0.01 ? 'text-danger' : 'text-success'"
          >
            {{ Number(historySummary.difference_usd) > 0 ? "+" : "" }}{{ formatMoney(historySummary.difference_usd) }}
          </p>
        </div>
      </div>

      <div class="mt-5 overflow-x-auto">
        <BaseTable
          :columns="historyColumns"
          :data="historyRecords"
          embedded
          min-width="min-w-[960px]"
          :empty-text="$tv('No hay cierres registrados')"
          :empty-icon="ClipboardList"
        >
          <template #cell-closed_at="{ row }">
            <span class="font-mono text-xs text-secondary">{{ (row.status === "OPEN" ? row.opened_at : row.closed_at) || "-" }}</span>
          </template>
          <template #cell-status="{ row }">
            <span
              class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-black uppercase tracking-wide"
              :class="row.status === 'OPEN' ? 'border-accent/40 bg-accent/10 text-accent' : row.status === 'CLOSING' ? 'border-warning/40 bg-warning/10 text-warning' : 'border-success/40 bg-success/10 text-success'"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
              {{ row.status === "OPEN" ? $tv("En curso") : row.status === "CLOSING" ? $tv("Cerrando…") : $tv("Cerrado") }}
            </span>
          </template>
          <template #cell-operator="{ row }">
            <span class="font-bold text-primary">{{ row.operator || row.closed_by || "-" }}</span>
          </template>
          <template #cell-expected="{ row }">
            <span class="font-mono text-secondary">{{ formatMoney(row.system_cash_usd) }}</span>
          </template>
          <template #cell-actual="{ row }">
            <span class="font-mono font-bold text-primary">{{ row.status === "CLOSED" ? formatMoney(row.actual_cash_usd) : "—" }}</span>
          </template>
          <template #cell-diff="{ row }">
            <span
              v-if="row.status === 'CLOSED'"
              class="font-mono font-bold"
              :class="historyDiff(row) < -0.01 ? 'text-danger' : 'text-success'"
            >
              {{ historyDiff(row) > 0 ? "+" : "" }}{{ formatMoney(historyDiff(row)) }}
            </span>
            <span v-else class="text-muted">—</span>
          </template>
          <template #cell-notes="{ row }">
            <span class="block max-w-[20rem] truncate text-xs text-muted" :title="row.notes">
              {{ row.difference_reason || row.notes || "-" }}
            </span>
          </template>
          <template #cell-actions="{ row }">
            <div v-if="row.status !== 'OPEN'" class="flex items-center gap-1">
              <AppButton
                variant="secondary"
                size="xs"
                icon-only
                data-testid="shift-audit-btn"
                :icon="ShieldCheck"
                :tooltip="$tv('Auditoría del turno')"
                @click="openAudit(row.id)"
              />
              <AppButton
                v-if="row.status === 'CLOSED'"
                variant="secondary"
                size="xs"
                icon-only
                :icon="FileText"
                :tooltip="$tv('Ver PDF del cierre')"
                @click="openPdf(row.id)"
              />
            </div>
            <span v-else class="text-[11px] font-bold text-muted">{{ $tv("Pendiente") }}</span>
          </template>
        </BaseTable>
      </div>

      <div class="mt-4 flex flex-wrap items-center justify-between gap-3">
        <p class="text-xs font-bold text-muted">
          {{ $tv("Mostrando") }} {{ historyRecords.length }} / {{ historyTotal }}
        </p>
        <div class="flex items-center gap-2">
          <AppButton
            variant="secondary"
            size="sm"
            :icon="ChevronLeft"
            :disabled="historyPage <= 1"
            @click="changeHistoryPage(historyPage - 1)"
          >
            {{ $tv("Anterior") }}
          </AppButton>
          <span class="font-mono text-xs font-bold text-secondary">{{ historyPage }}</span>
          <AppButton
            variant="secondary"
            size="sm"
            :icon="ChevronRight"
            :disabled="historyPage * HISTORY_PAGE_SIZE >= historyTotal"
            @click="changeHistoryPage(historyPage + 1)"
          >
            {{ $tv("Siguiente") }}
          </AppButton>
        </div>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="authOpen"
        class="fixed inset-0 z-[400] flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px]"
        @click.self="cancelAuth"
      >
        <div class="w-full max-w-[520px] overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl">
          <div class="border-b border-line px-6 py-4">
            <h3 class="text-lg font-black text-primary">{{ $tv("Autorización de cierre") }}</h3>
            <p class="mt-1 text-sm font-semibold text-secondary">
              {{ $tv("Ingrese la contraseña de administrador o escanee el código del empleado.") }}
            </p>
          </div>
          <div class="space-y-4 px-6 py-5">
            <label class="block">
              <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Contraseña de administrador") }}</span>
              <input ref="authPasswordRef" v-model="authPassword" type="password" autocomplete="off" class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 text-base font-semibold outline-none focus:border-accent" @keydown.enter.prevent="submitAuth" />
            </label>
            <div class="flex items-center gap-3 text-[11px] font-black uppercase tracking-wide text-muted">
              <span class="h-px flex-1 bg-line"></span>{{ $tv("o") }}<span class="h-px flex-1 bg-line"></span>
            </div>
            <label class="block">
              <span class="mb-1.5 block text-[12px] font-black uppercase tracking-wide text-muted">{{ $tv("Código / barra del empleado") }}</span>
              <input v-model="authBarcode" autocomplete="off" class="h-12 w-full rounded-lg border border-line bg-surface-raised px-3 font-mono text-base font-bold outline-none focus:border-accent" @keydown.enter.prevent="submitAuth" />
            </label>
            <p v-if="authError" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-sm font-semibold text-danger">{{ authError }}</p>
          </div>
          <div class="flex justify-end gap-3 border-t border-line px-6 py-4">
            <AppButton variant="secondary" size="lg" :disabled="closing" @click="cancelAuth">{{ $tv("Cancelar") }}</AppButton>
            <AppButton variant="primary" size="lg" :loading="closing" @click="submitAuth">{{ $tv("Autorizar y cerrar") }}</AppButton>
          </div>
        </div>
      </div>
    </Teleport>

    <ShiftAuditModal v-model:visible="auditVisible" :shift-id="auditShiftId" />

    <PdfPreviewModal
      v-model:visible="pdfVisible"
      :src="pdfUrl"
      :title="pdfTitle"
      :filename="pdfName"
    />
  </div>

    <div class="rounded-xl border border-line bg-surface p-6 shadow-sm">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 class="erp-card-title">{{ $tv("Reportes fiscales") }}</h3>
          <p class="mt-1 text-xs text-muted">
            {{ $tv("Cuándo se imprimió cada Reporte X y el histórico completo de Reportes Z.") }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <AppSegmented
            :model-value="fiscalFilter"
            :items="[
              { value: 'all', label: $tv('Todos') },
              { value: 'X', label: 'X' },
              { value: 'Z', label: 'Z' },
            ]"
            size="sm"
            @update:model-value="(value) => setFiscalFilter(value)"
          />
          <AppButton variant="secondary" size="sm" :loading="fiscalLoading" @click="fetchFiscalReports">
            {{ $tv("Actualizar") }}
          </AppButton>
        </div>
      </div>

      <div class="mt-4">
        <BaseTable
          :columns="fiscalReportColumns"
          :data="fiscalReports"
          embedded
          row-key="id"
          min-width="min-w-[720px]"
          :empty-text="$tv('Todavía no se ha impreso ningún reporte fiscal')"
        >
          <template #cell-report_type="{ row }">
            <span
              class="rounded-md px-2 py-0.5 text-[11px] font-black"
              :class="row.report_type === 'Z' ? 'bg-danger/10 text-danger' : 'bg-surface-raised text-secondary'"
            >
              {{ row.report_type }}
            </span>
          </template>
          <template #cell-printed_at="{ row }">
            <span class="font-mono text-xs text-secondary">{{ formatFiscalTime(row.printed_at) }}</span>
          </template>
          <template #cell-z_no="{ row }">
            <span class="font-mono text-xs text-secondary">{{ row.z_no || "-" }}</span>
          </template>
          <template #cell-last_invoice_no="{ row }">
            <span class="font-mono text-xs text-secondary">{{ row.last_invoice_no || "-" }}</span>
          </template>
          <template #cell-printed_by="{ row }">
            <span class="text-xs text-secondary">{{ row.printed_by || "-" }}</span>
          </template>
        </BaseTable>
      </div>
    </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseLabel from "./ui/BaseLabel.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import ShiftAuditModal from "./pos/ShiftAuditModal.vue";
import {
  Banknote,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  CreditCard,
  DollarSign,
  Download,
  FileText,
  Search,
  ShieldCheck,
  Smartphone,
  Fingerprint,
} from "lucide-vue-next";
import { formatBsAmount, formatMoney, formatNumber, parseMoneyInput } from "../utils/money";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { localize, localizeTemplate, getLanguage } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const { showToast } = useNotifications();

const props = defineProps({
  canCloseCash: { type: Boolean, default: true },
  // 税控模式下这个关账页只反映 Facturación 的流水，其它渠道不并列展示。
  fiscalModeEnabled: { type: Boolean, default: false },
});

const { hasAnyPermission } = usePermissions();
// 能看班次报表的人（管理员/店长）只是查账，不该被开班表单挡住；
// 纯收银员仍然默认展开点钞表单，因为下一步就要收款。
const canViewShiftReports = hasAnyPermission(["shift:report", "shift:manage"]);
const openFormVisible = ref(!canViewShiftReports);

const activeTab = ref("close");
const current = ref(null);
const loading = ref(false);
const openingFloatUsd = ref("");
const openingFloatBs = ref("");
const opening = ref(false);
const openError = ref("");
const closing = ref(false);
const differenceReason = ref("");
const note = ref("");
const authOpen = ref(false);
const authPassword = ref("");
const authBarcode = ref("");
const authError = ref("");
const authPasswordRef = ref(null);

const CHANNEL_DEFS = [
  { key: "cardPos", label: "Punto de venta", currency: "Bs", icon: CreditCard, iconTone: "bg-accent/10 text-accent" },
  { key: "biopago", label: "Biopago", currency: "Bs", icon: Fingerprint, iconTone: "bg-accent/10 text-accent" },
  { key: "pagoMovil", label: "Pago Móvil", currency: "Bs", icon: Smartphone, iconTone: "bg-success/10 text-success" },
  { key: "cashBs", label: "Efectivo Bs", currency: "Bs", icon: Banknote, iconTone: "bg-warning/10 text-warning" },
  { key: "cashUsd", label: "Efectivo USD", currency: "USD", icon: DollarSign, iconTone: "bg-surface-muted text-secondary" },
];

const actuals = ref(Object.fromEntries(CHANNEL_DEFS.map((channel) => [channel.key, null])));

const shift = computed(() => current.value?.shift || {});
const day = computed(() => current.value?.day || {});
const cash = computed(() => current.value?.cash || {});
const channels = computed(() => current.value?.channels || {});
const isClosed = computed(() => Boolean(current.value?.closed));
const rate = computed(() => Number(cash.value.bcv_rate || 0) || 1);
const cashierName = computed(
  () => shift.value.operator || shift.value.opened_by || shift.value.closed_by || "—",
);

const round2 = (value) => Math.round((Number(value) || 0) * 100) / 100;
const isBlank = (value) => value === null || value === undefined || value === "";
const toActual = (value) => {
  if (isBlank(value)) return null;
  const raw = String(value).trim();
  if (!raw) return null;
  const number = parseMoneyInput(raw);
  if (!Number.isFinite(number) || number < 0) return null;
  return round2(number);
};
const formatChannel = (value, currency) =>
  currency === "USD" ? formatMoney(value) : formatBsAmount(value);
const bareChannel = (value, currency) =>
  currency === "USD" ? formatMoney(value, { withSymbol: false }) : formatBsAmount(value, { withSymbol: false });
const bareOrDash = (value, currency) =>
  value === null || value === undefined ? "—" : bareChannel(value, currency);
const bareSigned = (value, currency) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "—";
  return `${value > 0 ? "+" : "−"} ${bareChannel(Math.abs(value), currency)}`;
};
const moneyOrDash = (value, currency) =>
  value === null || value === undefined ? "—" : formatChannel(value, currency);
const signedChannel = (value, currency) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "—";
  return `${value > 0 ? "+" : "−"} ${formatChannel(Math.abs(value), currency)}`;
};
const signedMoney = (value) => {
  if (value === null || value === undefined) return "—";
  if (Math.abs(value) < 0.005) return formatMoney(0);
  return `${value > 0 ? "+" : "−"} ${formatMoney(Math.abs(value))}`;
};

const scopeSummary = computed(() =>
  (current.value?.scope_summary || [])
    .filter(
      (scope) =>
        !props.fiscalModeEnabled ||
        scope.key === "fiscal" ||
        scope.key === "total",
    )
    .map((scope) => ({
      ...scope,
      net_sales_usd: Number(scope.net_sales_usd || 0),
      collected_usd: Number(scope.collected_usd || 0),
      refunds_usd: Number(scope.refunds_usd || 0),
    })),
);
// 盲点关班：未关账时后端不下发应收，收银员先数钱，差额提交后由服务端给出。
const blind = computed(() => Boolean(current.value?.blind) && !isClosed.value);

// 未开班时的当日渠道汇总：expected 恒为 null，这里只看 actual
const previewChannels = computed(() =>
  CHANNEL_DEFS.map((def) => ({
    key: def.key,
    label: def.label,
    currency: def.currency,
    actual: Number(channels.value?.[def.key]?.actual || 0),
  })).filter((channel) => channel.actual > 0),
);
const channelRows = computed(() =>
  CHANNEL_DEFS.map((def) => {
    const payload = channels.value?.[def.key] || {};
    const expected = round2(payload.expected ?? 0);
    const rawActual = isClosed.value ? payload.actual : actuals.value[def.key];
    const actual = toActual(rawActual);
    const diff = actual === null || blind.value ? null : round2(actual - expected);
    return {
      ...def,
      label: localize(def.label),
      expected,
      actual,
      diff,
      expectedText: blind.value ? "—" : formatChannel(expected, def.currency),
      actualText: formatChannel(actual ?? 0, def.currency),
      diffText: signedChannel(diff, def.currency),
    };
  }),
);

const allCounted = computed(() => channelRows.value.every((channel) => channel.actual !== null));
const diff = computed(() => {
  if (isClosed.value) return Number(cash.value.difference_usd ?? 0);
  if (!allCounted.value) return null;
  return round2(
    channelRows.value.reduce(
      (total, channel) =>
        total + (channel.diff || 0) / (channel.currency === "Bs" ? rate.value : 1),
      0,
    ),
  );
});
const hasDiff = computed(() => diff.value !== null && Math.abs(diff.value) >= 0.01);

const diffTone = (value) => {
  if (value === null || value === undefined || Math.abs(value) < 0.005) return "text-muted";
  return value < 0 ? "text-danger" : "text-warning";
};
const totalTone = computed(() => {
  if (diff.value === null) return "text-muted";
  if (Math.abs(diff.value) < 0.01) return "text-success";
  return diff.value < 0 ? "text-danger" : "text-warning";
});

const closeSummary = computed(() => {
  const bsRows = channelRows.value.filter((channel) => channel.currency === "Bs");
  const usdRow = channelRows.value.find((channel) => channel.key === "cashUsd");
  const bsComplete = bsRows.every((channel) => channel.actual !== null);
  const expectedBs = blind.value
    ? null
    : round2(bsRows.reduce((total, channel) => total + channel.expected, 0));
  const countedBs = bsComplete
    ? round2(bsRows.reduce((total, channel) => total + (channel.actual || 0), 0))
    : null;
  const diffBs = bsComplete
    ? round2(bsRows.reduce((total, channel) => total + (channel.diff || 0), 0))
    : null;
  return {
    expectedBs,
    countedBs,
    diffBs,
    expectedUsd: blind.value ? null : round2(usdRow?.expected ?? 0),
    countedUsd: usdRow?.actual ?? null,
    diffUsd: usdRow?.diff ?? null,
  };
});

const statusPill = computed(() => {
  if (isClosed.value) return { text: localize("Cerrada"), class: "border-success/20 bg-success/10 text-success" };
  if (diff.value === null) return { text: localize("Caja abierta"), class: "border-accent/20 bg-accent/10 text-accent" };
  if (hasDiff.value) return { text: localize("Con diferencia"), class: "border-warning/25 bg-warning/10 text-warning" };
  return { text: localize("Cuadrado"), class: "border-success/20 bg-success/10 text-success" };
});

const actionState = computed(() => {
  if (isClosed.value) return { text: localize("Cierre guardado"), tone: "text-success" };
  if (!props.canCloseCash) return { text: localize("Cierre requiere autorización de administrador"), tone: "text-warning" };
  if (diff.value === null) return {
    text: localizeTemplate("Complete el contado de los {count} canales", { count: CHANNEL_DEFS.length }),
    tone: "text-warning",
  };
  if (hasDiff.value && !differenceReason.value.trim()) {
    return { text: localize("Falta el motivo de la diferencia"), tone: "text-warning" };
  }
  if (hasDiff.value) return { text: localize("Listo para cerrar"), tone: "text-success" };
  return { text: localize("Caja cuadrada"), tone: "text-success" };
});

const needsReason = computed(() => hasDiff.value && !differenceReason.value.trim());
const canClose = computed(
  () =>
    Boolean(current.value) &&
    !isClosed.value &&
    // 盲点模式下算不出差额，渠道数完即可提交，差额由服务端判定
    (diff.value !== null || (blind.value && allCounted.value)) &&
    !needsReason.value &&
    !closing.value,
);

function formatDateTime(value) {
  if (!value) return "-";
  const [date, time] = String(value).split(" ");
  const d = new Date(`${date}T${(time || "00:00").slice(0, 8)}`);
  const shownDate = Number.isNaN(d.getTime())
    ? date
    : d.toLocaleDateString(getLanguage() === "zh" ? "zh-CN" : getLanguage() === "en" ? "en-US" : "es-VE", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
      });
  return time ? `${shownDate} · ${time.slice(0, 5)}` : shownDate;
}

function channelTestId(key) {
  if (key === "cashUsd") return "daily-cash-actual-usd";
  if (key === "cashBs") return "daily-cash-actual-bs";
  return `daily-cash-actual-${key}`;
}

function channelInputLabel(row) {
  return `${row.label} · ${localize("Contado")}`;
}

const cashTabs = computed(() => [
  { value: "close", label: localize("Caja del día") },
  { value: "history", label: localize("Historial") },
]);

const historyColumns = computed(() => [
  { key: "closed_at", label: localize("Fecha / Hora"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Operador"), headerClass: "px-3", cellClass: "px-3" },
  { key: "expected", label: localize("Esperado USD"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: localize("Real USD"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "notes", label: localize("Notas"), headerClass: "px-3", cellClass: "px-3" },
  { stickyRight: true, key: "actions", label: "", align: "center", headerClass: "px-3 w-16", cellClass: "px-3" },
]);

const HISTORY_PAGE_SIZE = 20;
const historyRecords = ref([]);
const historyStartDate = ref("");
const historyEndDate = ref("");
const historyQuery = ref("");
const historyStatus = ref("");
const historyPage = ref(1);
const historyTotal = ref(0);
const historySummary = ref(null);
const pdfVisible = ref(false);
const pdfUrl = ref("");
const pdfTitle = ref("");
const auditVisible = ref(false);
const auditShiftId = ref(null);
const pdfName = ref("");

function resetCount() {
  actuals.value = Object.fromEntries(CHANNEL_DEFS.map((channel) => [channel.key, null]));
  differenceReason.value = "";
  note.value = "";
}

function syncClosedCounts() {
  const saved = {};
  for (const def of CHANNEL_DEFS) {
    saved[def.key] = Number(channels.value?.[def.key]?.actual || 0);
  }
  actuals.value = saved;
  differenceReason.value = shift.value.difference_reason || "";
}

async function submitOpen() {
  openError.value = "";
  const usd = parseMoneyInput(openingFloatUsd.value) || 0;
  const bs = parseMoneyInput(openingFloatBs.value) || 0;
  if (usd < 0 || bs < 0) {
    openError.value = localize("El fondo inicial no puede ser negativo");
    return;
  }
  opening.value = true;
  try {
    const res = await apiFetch("/api/pos/shifts/open", {
      method: "POST",
      body: JSON.stringify({ opening_float_usd: usd, opening_float_bs: bs }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    openingFloatUsd.value = "";
    openingFloatBs.value = "";
    showToast(localize("Caja abierta"), "success");
    await fetchCurrent();
  } catch (e) {
    openError.value = e.message;
  } finally {
    opening.value = false;
  }
}

async function fetchCurrent() {
  loading.value = true;
  try {
    const res = await apiFetch("/api/pos/cash-close");
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    resetCount();
    if (current.value?.closed) syncClosedCounts();
  } catch (e) {
    current.value = null;
    showToast(e.message || "No se pudo cargar la caja del día", "error");
  } finally {
    loading.value = false;
  }
}

function cancelAuth() {
  if (closing.value) return;
  authOpen.value = false;
  authError.value = "";
  authPassword.value = "";
  authBarcode.value = "";
}

async function submitAuth() {
  const password = authPassword.value.trim();
  const barcode = authBarcode.value.trim();
  if (!password && !barcode) {
    authError.value = localize("Ingrese contraseña o código de empleado");
    return;
  }
  await performClose({ auth_mode: barcode ? "barcode" : "password", authorization: barcode || password });
}

async function closeCash() {
  if (!canClose.value) return;
  if (!props.canCloseCash) {
    authOpen.value = true;
    authError.value = "";
    authPassword.value = "";
    authBarcode.value = "";
    nextTick(() => authPasswordRef.value?.focus?.());
    return;
  }
  await performClose();
}

async function performClose(auth = null) {
  closing.value = true;
  try {
    const res = await apiFetch("/api/pos/cash-close/close", {
      method: "POST",
      body: JSON.stringify({
        actual_cash_usd: parseMoneyInput(actuals.value.cashUsd),
        actual_cash_bs: parseMoneyInput(actuals.value.cashBs),
        actual_card_pos: parseMoneyInput(actuals.value.cardPos),
        actual_biopago: parseMoneyInput(actuals.value.biopago),
        actual_pago_movil: parseMoneyInput(actuals.value.pagoMovil),
        difference_reason: differenceReason.value.trim(),
        notes: note.value.trim(),
        ...(auth ? auth : {}),
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    current.value = await res.json();
    authOpen.value = false;
    authError.value = "";
    showToast(localize("Cierre de caja guardado"), "success");
    await fetchHistory();
    if (current.value?.shift?.id) openPdf(current.value.shift.id);
  } catch (e) {
    if (auth) authError.value = e.message;
    else showToast(e.message || "No se pudo cerrar la caja", "error");
  } finally {
    closing.value = false;
  }
}

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const isValidDateValue = (value) => {
  if (!value) return true;
  if (!DATE_RE.test(value)) return false;
  return !Number.isNaN(new Date(`${value}T00:00:00`).getTime());
};

let historyFilterTimer = null;
watch([historyStartDate, historyEndDate, historyStatus, historyQuery], () => {
  historyPage.value = 1;
  if (historyFilterTimer) clearTimeout(historyFilterTimer);
  historyFilterTimer = setTimeout(() => fetchHistory(), 300);
});

function buildHistoryParams(includePage = true) {
  const params = new URLSearchParams();
  if (historyStartDate.value) params.set("start_date", historyStartDate.value);
  if (historyEndDate.value) params.set("end_date", historyEndDate.value);
  if (historyStatus.value) params.set("status", historyStatus.value);
  if (historyQuery.value.trim()) params.set("q", historyQuery.value.trim());
  if (includePage) {
    params.set("page", String(historyPage.value));
    params.set("page_size", String(HISTORY_PAGE_SIZE));
  }
  return params;
}

async function fetchHistory() {
  if (!isValidDateValue(historyStartDate.value) || !isValidDateValue(historyEndDate.value)) {
    showToast(localize("Formato de fecha inválido"), "error");
    return;
  }
  if (
    historyStartDate.value &&
    historyEndDate.value &&
    historyStartDate.value > historyEndDate.value
  ) {
    showToast(localize("La fecha inicial no puede ser mayor que la final"), "error");
    return;
  }
  try {
    const res = await apiFetch(`/api/pos/shift-records?${buildHistoryParams().toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    historyRecords.value = data.items || [];
    historyTotal.value = data.total || 0;
    historySummary.value = data.summary || null;
  } catch (e) {
    historyRecords.value = [];
    historyTotal.value = 0;
    historySummary.value = null;
    showToast(e.message || "No se pudo cargar el historial", "error");
  }
}

function changeHistoryPage(page) {
  const maxPage = Math.max(1, Math.ceil(historyTotal.value / HISTORY_PAGE_SIZE));
  historyPage.value = Math.min(Math.max(1, page), maxPage);
  fetchHistory();
}

async function exportHistory() {
  try {
    const res = await apiFetch(`/api/pos/shift-records/export?${buildHistoryParams(false).toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `cierres_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
  } catch (e) {
    showToast(e.message || "No se pudo exportar el historial", "error");
  }
}

function historyDiff(record) {
  const recordRate = Number(record.bcv_rate_snapshot || 0) || 1;
  return round2(
    Number(record.actual_cash_usd || 0) - Number(record.system_cash_usd || 0)
      + (Number(record.actual_cash_bs || 0) - Number(record.system_cash_bs || 0)) / recordRate,
  );
}

function openAudit(recordId) {
  auditShiftId.value = recordId;
  auditVisible.value = true;
}

async function openPdf(recordId) {
  try {
    const res = await apiFetch(`/api/pos/shift-records/${recordId}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    if (!(res.headers.get("content-type") || "").includes("pdf")) {
      throw new Error("El cierre no se generó (respuesta no PDF).");
    }
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `cierre_caja_${recordId}.pdf`;
    pdfTitle.value = `${localize("Cierre de caja")} Z-${recordId}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el PDF", "error");
  }
}

const fiscalReports = ref([]);
const fiscalLoading = ref(false);
const fiscalFilter = ref("all");
const fiscalReportColumns = [
  { key: "report_type", label: "Tipo", align: "center" },
  { key: "printed_at", label: "Fecha" },
  { key: "z_no", label: "Z N°" },
  { key: "last_invoice_no", label: "Última factura" },
  { key: "printed_by", label: "Usuario" },
];

const formatFiscalTime = (value) => {
  if (!value) return "-";
  const raw = String(value).replace("T", " ");
  const [date, time] = raw.split(" ");
  return time ? `${date} · ${time.slice(0, 5)}` : date;
};

const fetchFiscalReports = async () => {
  fiscalLoading.value = true;
  try {
    const query = fiscalFilter.value === "all" ? "" : `&report_type=${fiscalFilter.value}`;
    const res = await apiFetch(`/api/fiscal/report-events?limit=200${query}`);
    if (res.ok) {
      const data = await res.json();
      fiscalReports.value = data.events || [];
    }
  } catch (e) {
    // 没有税控终端时这里安静失败，不打扰关账流程。
    fiscalReports.value = [];
  } finally {
    fiscalLoading.value = false;
  }
};

const setFiscalFilter = (value) => {
  fiscalFilter.value = value;
  fetchFiscalReports();
};

onMounted(() => {
  fetchCurrent();
  fetchHistory();
  fetchFiscalReports();
});
</script>

<style scoped>
.cash-input::-webkit-outer-spin-button,
.cash-input::-webkit-inner-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
.cash-input {
  -moz-appearance: textfield;
}
</style>
