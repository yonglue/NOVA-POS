<!-- src/components/FiscalInvoiceView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <div v-if="!reportsOnly" class="flex flex-wrap items-center justify-between gap-3">
      <AppSegmented
        v-model="activeTab"
        :items="tabs"
        size="md"
      />
    </div>

    <div class="rounded-xl border border-line/80 bg-surface shadow-xs">
      <div v-if="!reportsOnly" class="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <div class="relative min-w-[220px] flex-1">
          <Search class="pointer-events-none absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="searchPlaceholder"
            class="w-full rounded-xl border border-line bg-surface py-2.5 pl-10 pr-4 text-xs font-bold text-primary outline-none transition-colors focus:border-accent"
          />
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <BaseDateRange v-model:start-date="startDate" v-model:end-date="endDate" />
          <button type="button" class="h-9 rounded-lg border border-line bg-surface px-3 text-xs font-bold text-secondary transition-colors hover:border-accent hover:text-accent" @click="setDateToday">{{ $tv("Hoy") }}</button>
          <button type="button" class="h-9 rounded-lg border border-line bg-surface px-3 text-xs font-bold text-secondary transition-colors hover:border-accent hover:text-accent" @click="setDateAll">{{ $tv("Todo") }}</button>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-end gap-3 border-b border-line px-4 py-3">
        <div class="flex items-center gap-2 text-xs font-bold text-muted">
          <span
            v-if="terminalStatus === 'loading'"
            class="inline-flex items-center gap-1 rounded-full bg-surface-raised px-2 py-1 text-muted"
          >
            <Receipt :size="14" />
            {{ $tv("VERIFICANDO TERMINAL") }}
          </span>
          <span
            v-else-if="terminalStatus === 'unknown'"
            class="inline-flex items-center gap-1 rounded-full bg-danger/10 px-2 py-1 text-danger"
          >
            <Receipt :size="14" />
            {{ $tv("SIN TERMINAL FISCAL") }}
          </span>
          <span
            v-else-if="terminalStatus === 'mock'"
            class="inline-flex items-center gap-1 rounded-full bg-warning/10 px-2 py-1 text-warning"
          >
            <Receipt :size="14" />
            {{ $tv("MODO PRUEBA") }}
          </span>
          <span
            v-else
            class="inline-flex items-center gap-1 rounded-full bg-success/10 px-2 py-1 text-success"
          >
            <Receipt :size="14" />
            {{ $tv("TERMINAL LISTO") }}
          </span>
        </div>
      </div>

      <div v-if="activeTab === 'issued'" class="space-y-3 px-4 py-4">
        <div
          v-for="row in filteredIssued"
          :key="row.id"
          :data-testid="'fiscal-invoice-card-' + row.id"
          class="flex flex-col gap-3 rounded-xl border border-line/80 bg-surface/90 p-4 shadow-2xs transition-colors hover:bg-surface md:flex-row md:items-center"
        >
          <div class="min-w-0 flex-1 space-y-1.5">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-mono text-sm font-black text-accent">{{ row.fiscal_invoice_no || "-" }}</span>
              <span
                v-if="row.mock || row.status === 'TEST_ISSUED'"
                class="rounded bg-warning/10 px-1.5 py-0.5 text-[10px] font-black text-warning"
              >
                {{ $tv("PRUEBA") }}
              </span>
              <span
                v-if="row.status === 'MANUAL_ENTERED'"
                class="rounded bg-accent/10 px-2 py-0.5 text-[10px] font-black text-accent"
              >
                {{ $tv("Registrada") }}
              </span>
            </div>
            <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-mono text-muted">
              <span>{{ $tv("Control") }}: <span class="font-bold text-secondary">{{ row.fiscal_control_no || "-" }}</span></span>
              <span>{{ $tv("Pedido") }}: <span class="font-bold text-secondary">{{ row.order_no || "-" }}</span></span>
            </div>
            <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
              <span class="font-bold text-primary">{{ row.client_name || "-" }}</span>
              <span class="text-[11px] text-muted">{{ formatIssuedAt(row.fiscal_issued_at) }}</span>
            </div>
          </div>

          <div class="flex shrink-0 flex-col items-start gap-2 md:items-end">
            <div class="font-mono text-base font-black text-primary">{{ formatBsAmount(row.total_bs) }}</div>
            <div class="flex flex-wrap items-center justify-end gap-2">
              <AppButton
                v-if="canVoidIssued"
                variant="danger"
                size="xs"
                :icon="Ban"
                :disabled="['SENDING', 'UNKNOWN'].includes(row.credit_note_status)"
                :title="['SENDING', 'UNKNOWN'].includes(row.credit_note_status) ? $tv('Confirme la Nota de crédito en la máquina antes de anular.') : ''"
                :data-testid="'fiscal-void-issued-' + row.id"
                @click.stop="openVoid(row, 'issued')"
              >
                {{ $tv("Anular") }}
              </AppButton>
              <AppButton
                v-if="canReprintFiscal"
                variant="secondary"
                size="xs"
                :icon="Printer"
                :loading="reprintingId === row.id"
                :data-testid="'fiscal-reprint-' + row.id"
                @click.stop="reprintFiscal(row)"
              >
                {{ $tv("Reimprimir") }}
              </AppButton>
              <span
                v-if="['ISSUED', 'MANUAL_ENTERED', 'TEST_ISSUED'].includes(row.credit_note_status)"
                class="rounded-md bg-danger/10 px-2 py-0.5 text-[10px] font-black text-danger"
              >
                {{ $tv("NC emitida") }}
              </span>
              <span
                v-else-if="row.credit_note_status === 'UNKNOWN'"
                class="rounded-md bg-warning/10 px-2 py-0.5 text-[10px] font-black text-warning"
              >
                {{ $tv("NC por confirmar") }}
              </span>
              <span
                v-else-if="row.credit_note_status === 'SENDING'"
                class="rounded-md bg-surface-raised px-2 py-0.5 text-[10px] font-black text-secondary"
              >
                {{ $tv("NC emitiendo") }}
              </span>
              <AppButton
                v-else-if="canIssueCreditNote && row.status !== 'TEST_ISSUED'"
                variant="secondary"
                size="xs"
                :data-testid="'fiscal-credit-note-' + row.id"
                @click.stop="openCreditNote(row)"
              >
                {{ $tv("Nota de crédito") }}
              </AppButton>
            </div>
          </div>
        </div>

        <AppEmptyState
          v-if="filteredIssued.length === 0"
          :icon="History"
          :title="startDate ? $tv('Aún no hay facturas emitidas en este período') : $tv('Aún no hay facturas emitidas')"
          :description="$tv('Las facturas del período aparecerán aquí.')"
        />
        <p class="text-[11px] leading-relaxed text-muted">
          {{ $tv("La nota de crédito revierte el total de la factura en la máquina fiscal. No devuelve inventario ni dinero: para eso use Devolver en Presupuestos.") }}
        </p>
      </div>

      <div v-else-if="activeTab === 'credit_notes'" class="space-y-4 px-4 py-4">
        <div class="rounded-xl border border-danger/20 bg-danger/5 p-4">
          <p class="text-sm font-black text-danger">{{ $tv("Notas de crédito") }}</p>
          <p class="mt-1 text-xs leading-relaxed text-secondary">
            {{ $tv("Cada nota revierte una factura completa. El inventario y el dinero se devuelven por separado desde Presupuestos.") }}
          </p>
        </div>
        <BaseTable
          :columns="creditNoteColumns"
          :data="filteredCreditNotes"
          row-key="id"
          :empty-text="$tv('Todavía no hay notas de crédito')"
          min-width="min-w-[980px]"
        >
          <template #cell-fiscal_invoice_no="{ row }">
            <span class="font-mono font-black text-danger">{{ row.fiscal_invoice_no || "-" }}</span>
          </template>
          <template #cell-parent_invoice_no="{ row }">
            <span class="font-mono text-xs text-secondary">{{ row.parent_invoice_no || "-" }}</span>
          </template>
          <template #cell-client_name="{ row }">
            <span class="font-semibold text-primary">{{ row.client_name || "-" }}</span>
          </template>
          <template #cell-total_bs="{ row }">
            <span class="font-mono font-bold text-danger">{{ formatBsAmount(row.total_bs) }}</span>
          </template>
          <template #cell-status="{ row }">
            <span
              class="rounded-md px-2 py-0.5 text-[11px] font-black"
              :class="row.status === 'ISSUED' || row.status === 'MANUAL_ENTERED'
                ? 'bg-danger/10 text-danger'
                : 'bg-warning/10 text-warning'"
            >
              {{ row.status }}
            </span>
          </template>
        </BaseTable>
      </div>

      <div v-else-if="activeTab === 'pending'" class="space-y-3 px-4 py-4">
        <div class="rounded-xl border border-warning/30 bg-warning/5 p-4">
          <p class="text-sm font-black text-warning">{{ $tv("Pedidos pendientes de factura") }}</p>
          <p class="mt-1 text-xs leading-relaxed text-secondary">
            {{ $tv("Estos pedidos ya se cobraron pero no tienen factura fiscal. Revise el error y avise al proveedor; no repita la venta.") }}
          </p>
        </div>

        <div v-if="pendingLoading" class="flex h-32 items-center justify-center text-xs font-bold text-muted">
          {{ $tv("Cargando...") }}
        </div>
        <div v-else-if="pendingError" class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-xs font-semibold text-danger">
          {{ pendingError }}
        </div>
        <template v-else>
          <div
            v-for="row in filteredPending"
            :key="row.order_id"
            :data-testid="'fiscal-pending-row-' + row.order_id"
            class="rounded-xl border border-line/80 bg-surface/90 p-4 shadow-2xs"
          >
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-mono text-sm font-black text-accent">{{ row.order_no || "-" }}</span>
              <span
                class="rounded px-2 py-0.5 text-[10px] font-black"
                :class="pendingStatusMeta(row.fiscal_status).class"
              >
                {{ pendingStatusMeta(row.fiscal_status).label }}
              </span>
            </div>
            <div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
              <span class="font-bold text-primary">{{ row.client_name || "-" }}</span>
              <span class="text-[11px] text-muted">{{ formatIssuedAt(row.created_at) }}</span>
              <span class="font-mono text-[11px] font-bold text-secondary">{{ formatBsAmount(row.total_bs) }}</span>
            </div>
            <p v-if="row.fiscal_error_message" class="mt-2 rounded-lg bg-danger/5 px-3 py-2 text-[11px] leading-relaxed text-danger">
              {{ sanitizeBrand(row.fiscal_error_message) }}
            </p>
            <div v-if="row.fiscal_attempts || row.fiscal_last_attempt_at" class="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-muted">
              <span v-if="row.fiscal_attempts">{{ $tv("Intentos") }}: {{ row.fiscal_attempts }}</span>
              <span v-if="row.fiscal_last_attempt_at">{{ $tv("Último intento") }}: {{ formatIssuedAt(row.fiscal_last_attempt_at) }}</span>
            </div>
          </div>

          <AppEmptyState
            v-if="filteredPending.length === 0"
            :icon="History"
            :title="searchQuery || startDate || endDate ? $tv('No hay pedidos pendientes con esos filtros') : $tv('No hay pedidos pendientes de factura')"
            :description="$tv('Los pedidos cobrados sin factura aparecerán aquí.')"
          />
        </template>
      </div>


      <!-- Reportes fiscales: X (lectura, no cierra) y Z (cierre del día) -->
      <div v-else class="space-y-4 px-4 py-4">
        <div v-if="pendingLoaded && pendingOrders.length > 0" data-testid="fiscal-z-pending-warning" class="rounded-xl border border-warning/40 bg-warning/10 p-4">
          <p class="text-sm font-black text-warning">{{ $tv("Pedidos pendientes de factura") }}</p>
          <p class="mt-1 text-xs leading-relaxed text-secondary">{{ pendingWarningText }}</p>
        </div>
        <div v-else-if="pendingError" class="rounded-xl border border-warning/40 bg-warning/10 p-4 text-xs font-semibold text-warning">
          {{ $tv("No se pudieron verificar los pedidos pendientes. Revise la conexión; el Reporte Z sigue disponible.") }}
        </div>

        <div class="grid gap-3 md:grid-cols-2">
          <div class="rounded-xl border border-line bg-surface-raised p-4">
            <p class="text-sm font-black text-primary">{{ $tv("Reporte X · Lectura") }}</p>
            <p class="mt-1 text-xs leading-relaxed text-muted">
              {{ $tv("Imprime el acumulado del día sin cerrar nada. Se puede repetir las veces que haga falta.") }}
            </p>
            <AppButton
              class="mt-3 w-full"
              variant="secondary"
              size="md"
              :loading="reportBusy === 'X'"
              :disabled="!canPrintReports"
              @click="openReport('X')"
            >
              {{ $tv("Imprimir Reporte X") }}
            </AppButton>
          </div>
          <div class="rounded-xl border border-danger/30 bg-danger/5 p-4">
            <p class="text-sm font-black text-danger">{{ $tv("Reporte Z · Cierre del día") }}</p>
            <p class="mt-1 text-xs leading-relaxed text-muted">
              {{ $tv("Cierra el día fiscal y reinicia los acumulados en la máquina. Requiere PIN y no se puede deshacer: solo una vez al día, al final.") }}
            </p>
            <AppButton
              class="mt-3 w-full"
              variant="danger"
              size="md"
              :loading="reportBusy === 'Z'"
              :disabled="!canPrintReports"
              @click="openReport('Z')"
            >
              {{ $tv("Imprimir y cerrar el día") }}
            </AppButton>
          </div>
        </div>

        <!-- P1: 这台收银机（工位）用哪台税控机 -->
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p class="text-sm font-black text-primary">{{ $tv("Caja y terminal fiscal") }}</p>
              <p class="mt-1 text-xs leading-relaxed text-muted">
                {{ $tv("Cada caja puede usar su propio terminal. Sin vínculo se usa el terminal por defecto de la tienda.") }}
              </p>
            </div>
            <span
              class="rounded-md px-2 py-0.5 text-[11px] font-black"
              :class="myTerminal ? 'bg-success/10 text-success' : 'bg-surface text-secondary'"
              :data-testid="'my-terminal-' + (myTerminal ? 'bound' : 'default')"
            >
              {{ myTerminal ? myTerminal.code : $tv("Terminal por defecto") }}
            </span>
          </div>

          <div class="mt-3 grid gap-2 md:grid-cols-[1.1fr_0.9fr_1fr_1.1fr_auto]">
            <BaseInput
              v-model="bindingForm.terminal_id"
              :label="$tv('Caja (equipo)')"
              size="sm"
              :placeholder="$tv('Se llena solo con esta caja')"
            />
            <BaseInput v-model="bindingForm.label" :label="$tv('Nombre')" size="sm" />
            <BaseSelect
              v-model="bindingForm.priority"
              :label="$tv('Rol')"
              :options="priorityOptions"
              size="sm"
            />
            <BaseSelect
              v-model="bindingForm.fiscal_terminal_id"
              :label="$tv('Terminal fiscal')"
              :options="terminalOptions"
              size="sm"
              :placeholder="$tv('Elija el terminal')"
            />
            <div class="flex items-end">
              <AppButton
                variant="primary"
                size="sm"
                :loading="bindingSaving"
                data-testid="fiscal-bind-save"
                @click="saveBinding"
              >
                {{ $tv("Vincular") }}
              </AppButton>
            </div>
          </div>

          <div class="mt-3">
            <BaseTable
              :columns="bindingColumns"
              :data="bindings"
              row-key="terminal_id"
              :empty-text="$tv('Todavía ninguna caja tiene terminal propio')"
              min-width="min-w-[560px]"
            >
              <template #cell-terminal_id="{ row }">
                <span class="font-mono text-xs text-secondary">{{ row.terminal_id }}</span>
              </template>
              <template #cell-priority="{ row }">
                <span
                  class="rounded-md px-2 py-0.5 text-[11px] font-black"
                  :class="row.priority === 2 ? 'bg-surface text-secondary' : 'bg-primary/10 text-primary'"
                >
                  {{ row.priority === 2 ? $tv("Respaldo") : $tv("Principal") }}
                </span>
              </template>
              <template #cell-label="{ row }">
                <span class="text-xs font-semibold text-primary">{{ row.label || "-" }}</span>
              </template>
              <template #cell-fiscal_terminal_code="{ row }">
                <span class="font-mono text-xs text-primary">{{ row.fiscal_terminal_code || "-" }}</span>
              </template>
              <template #cell-fiscal_terminal_status="{ row }">
                <span
                  class="rounded-md px-2 py-0.5 text-[11px] font-black"
                  :class="row.fiscal_terminal_enabled
                    ? (row.fiscal_terminal_status === 'READY' ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning')
                    : 'bg-danger/10 text-danger'"
                >
                  {{ row.fiscal_terminal_enabled ? row.fiscal_terminal_status : $tv("Deshabilitado") }}
                </span>
              </template>
              <template #cell-actions="{ row }">
                <AppButton
                  variant="ghost"
                  size="xs"
                  :data-testid="'fiscal-unbind-' + row.terminal_id + '-' + row.priority"
                  @click="removeBinding(row)"
                >
                  {{ $tv("Desvincular") }}
                </AppButton>
              </template>
            </BaseTable>
          </div>
        </div>

        <!-- P3: 各台收银机的 Agent 与税控机状态 -->
        <div class="rounded-xl border border-line bg-surface-raised p-4">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p class="text-sm font-black text-primary">{{ $tv("Monitoreo de cajas") }}</p>
              <p class="mt-1 text-xs leading-relaxed text-muted">
                {{ $tv("Cada caja reporta su agente cada 20 segundos. Si deja de latir, el semáforo lo muestra.") }}
              </p>
            </div>
          </div>

          <div class="mt-3">
            <BaseTable
              :columns="agentColumns"
              :data="agents"
              row-key="terminal_id"
              :empty-text="$tv('Ninguna caja tiene agente instalado todavía')"
              min-width="min-w-[720px]"
            >
              <template #cell-terminal_id="{ row }">
                <div class="leading-tight">
                  <span class="block font-mono text-xs text-secondary">{{ row.terminal_id }}</span>
                  <span class="block text-[11px] text-muted">{{ row.name || "-" }}</span>
                </div>
              </template>
              <template #cell-fiscal_terminal_code="{ row }">
                <div class="leading-tight">
                  <span class="block font-mono text-xs text-primary">
                    {{ row.fiscal_terminal?.code || "-" }}
                  </span>
                  <span class="block text-[11px] text-muted">
                    {{ row.fiscal_terminal?.driver_key || "-" }}
                    <template v-if="row.fiscal_terminal?.enabled === false">· {{ $tv("Deshabilitado") }}</template>
                  </span>
                </div>
              </template>
              <template #cell-agent_status="{ row }">
                <span class="inline-flex items-center gap-1.5">
                  <span class="h-2 w-2 rounded-full" :class="agentStatusMeta(row).dot"></span>
                  <span class="text-[11px] font-black" :class="agentStatusMeta(row).text">{{ row.status }}</span>
                </span>
              </template>
              <template #cell-last_seen="{ row }">
                <div class="leading-tight">
                  <span class="block font-mono text-xs text-secondary">{{ formatAgo(row.last_seen) }}</span>
                  <span class="block truncate text-[11px] text-muted" :title="row.base_url">{{ row.base_url || "-" }}</span>
                </div>
              </template>
              <template #cell-actions="{ row }">
                <AppButton
                  variant="ghost"
                  size="xs"
                  :loading="probingAgent === row.terminal_id"
                  :data-testid="'fiscal-agent-probe-' + row.terminal_id"
                  @click="probeAgent(row)"
                >
                  {{ $tv("Probar") }}
                </AppButton>
              </template>
            </BaseTable>
          </div>
          <p
            v-for="agent in agents.filter((a) => a.last_error)"
            :key="'err-' + agent.terminal_id"
            class="mt-2 rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[11px] leading-relaxed text-danger"
          >
            <span class="font-mono font-black">{{ agent.terminal_id }}</span> · {{ agent.last_error }}
          </p>
        </div>

        <div class="flex items-center justify-between">
          <p class="text-xs font-black uppercase tracking-wide text-muted">{{ $tv("Últimos reportes") }}</p>
        </div>
        <BaseTable
          :columns="reportColumns"
          :data="reportEvents"
          row-key="id"
          :empty-text="$tv('Todavía no se ha impreso ningún reporte')"
          min-width="min-w-[720px]"
        >
          <template #cell-report_type="{ row }">
            <span
              class="rounded-md px-2 py-0.5 text-[11px] font-black"
              :class="row.report_type === 'Z' ? 'bg-danger/10 text-danger' : 'bg-surface text-secondary'"
            >
              {{ row.report_type }}
            </span>
          </template>
          <template #cell-printed_at="{ row }">
            <span class="font-mono text-xs text-secondary">{{ formatReportTime(row.printed_at) }}</span>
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

    <BaseModal
      v-model:visible="reportVisible"
      :title="reportType === 'Z' ? $tv('Cerrar el día fiscal') : $tv('Imprimir Reporte X')"
      size="sm"
    >
      <div class="space-y-3">
        <p
          class="rounded-xl border p-3 text-xs leading-relaxed"
          :class="reportType === 'Z'
            ? 'border-danger/30 bg-danger/5 text-danger'
            : 'border-line bg-surface-raised text-secondary'"
        >
          {{
            reportType === 'Z'
              ? $tv("El Reporte Z cierra los acumulados del día en la máquina. Después de imprimirlo no se puede deshacer. Si hay pedidos pendientes, el Z no los convierte en facturados.")
              : $tv("El Reporte X no cierra nada: solo imprime el acumulado actual.")
          }}
        </p>
        <p class="text-xs text-muted">
          {{ reportType === 'Z'
            ? $tv("Escriba la contraseña de administrador para autorizar.")
            : $tv("Administrador: puede dejarlo vacío. Otros usuarios deben escribir la contraseña de administrador.") }}
        </p>
        <input
          v-model="reportPassword"
          type="password"
          autocomplete="off"
          class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent"
          :placeholder="$tv('Contraseña de administrador')"
        />
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="reportVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton
            :variant="reportType === 'Z' ? 'danger' : 'success'"
            size="md"
            :icon="Receipt"
            :loading="Boolean(reportBusy)"
            :disabled="reportType === 'Z' && !reportPassword.trim()"
            write-action
            @click="printReport"
          >
            {{ reportType === 'Z' ? $tv("Imprimir y cerrar el día") : $tv("Imprimir Reporte X") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal
      v-model:visible="voidVisible"
      :title="voidTarget?.mode === 'issued' ? $tv('Anular factura') : $tv('Anular pedido')"
      size="sm"
    >
      <div v-if="voidTarget" class="space-y-3">
        <div class="rounded-xl border border-danger/25 bg-danger/5 p-3 text-xs leading-relaxed text-secondary">
          <p class="font-black text-danger">
            {{ voidTarget.mode === "issued"
              ? $tv("Se emitirá una Nota de crédito y después se devolverá el stock y el dinero.")
              : $tv("Se devolverá el stock y el dinero de todo el pedido.") }}
          </p>
          <p class="mt-1">{{ $tv("Esta acción no se puede deshacer.") }}</p>
          <p v-if="voidTarget.mode === 'issued' && voidNeedsCreditNote" class="mt-1 font-semibold text-danger">
            {{ $tv("Si la Nota de crédito falla, no se toca inventario ni dinero.") }}
          </p>
          <p v-else-if="voidTarget.mode === 'issued'" class="mt-1">
            {{ $tv("La Nota de crédito ya existe; solo se devolverá stock y dinero.") }}
          </p>
        </div>

        <p class="text-xs text-secondary">
          {{ $tv("Pedido") }}: <span class="font-mono font-black">{{ voidTarget.order_no || "-" }}</span>
          · {{ $tv("Cliente") }}: <span class="font-semibold">{{ voidTarget.client_name || "-" }}</span>
          · {{ $tv("Total") }}:
          <span class="font-mono font-black">{{ formatBsAmount(voidTarget.total_bs) }}</span>
        </p>

        <p v-if="voidBlockedReason" class="rounded-lg border border-warning/30 bg-warning/5 p-3 text-xs font-semibold text-warning">
          {{ voidBlockedReason }}
        </p>

        <label class="block space-y-1.5">
          <span class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Forma de reembolso") }}</span>
          <BaseSelect v-model="voidForm.refund_method" :options="voidRefundOptions" />
        </label>

        <label class="block space-y-1.5">
          <span class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Motivo de anulación") }} *</span>
          <textarea
            v-model="voidForm.reason"
            rows="3"
            class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent"
            :placeholder="$tv('Ej. Cliente devolvió la mercancía / pedido duplicado')"
          ></textarea>
        </label>

        <label class="block space-y-1.5">
          <span class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Contraseña de administrador") }}</span>
          <input
            v-model="voidForm.approval_pin"
            type="password"
            autocomplete="off"
            class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent"
            :placeholder="$tv('Administrador: puede dejarlo vacío')"
          />
        </label>
        <p class="text-[11px] leading-snug text-muted">
          {{ $tv("Las devoluciones en efectivo requieren una caja abierta del día de hoy.") }}
        </p>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="voidVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton
            variant="danger"
            size="md"
            :icon="Ban"
            :loading="voidBusy"
            :disabled="Boolean(voidBlockedReason) || voidForm.reason.trim().length < 3"
            write-action
            data-testid="fiscal-void-confirm"
            @click="submitVoid"
          >
            {{ $tv("Confirmar anulación") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal
      v-model:visible="creditNoteVisible"
      :title="$tv('Emitir nota de crédito')"
      size="sm"
    >
      <div v-if="creditNoteTarget" class="space-y-3">
        <div class="rounded-xl border border-danger/20 bg-danger/5 p-3 text-xs leading-relaxed text-secondary">
          <p class="font-black text-danger">{{ $tv("Esta acción imprime una Nota de crédito en la máquina fiscal.") }}</p>
          <p class="mt-1">
            {{ $tv("Revierte el total de la factura") }}
            <span class="font-mono font-black">{{ creditNoteTarget.fiscal_invoice_no }}</span>.
            {{ $tv("No se puede deshacer y no devuelve inventario ni dinero.") }}
          </p>
        </div>
        <p class="text-xs text-secondary">
          {{ $tv("Cliente") }}: <span class="font-semibold">{{ creditNoteTarget.client_name || "-" }}</span>
          · {{ $tv("Total") }}:
          <span class="font-mono font-black">{{ formatBsAmount(creditNoteTarget.total_bs) }}</span>
        </p>
        <label class="block space-y-1.5">
          <span class="text-[11px] font-bold uppercase tracking-wide text-muted">{{ $tv("Motivo") }}</span>
          <textarea
            v-model="creditNoteReason"
            rows="3"
            class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent"
            :placeholder="$tv('Ej. Cliente devolvió la mercancía / factura emitida por error')"
          ></textarea>
        </label>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="creditNoteVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton
            variant="danger"
            size="md"
            :icon="Receipt"
            :loading="creditNoteSaving"
            :disabled="creditNoteReason.trim().length < 3"
            write-action
            data-testid="fiscal-credit-note-confirm"
            @click="submitCreditNote"
          >
            {{ $tv("Emitir Nota de crédito") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { Ban, History, Printer, Receipt, Search } from "lucide-vue-next";
import AppSegmented from "./ui/AppSegmented.vue";
import AppEmptyState from "./ui/AppEmptyState.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { apiFetch, readApiError } from "../utils/api";
import { formatBsAmount } from "../utils/money";
import { localeDateTime } from "../utils/date";
import { localize, localizeTemplate } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const props = defineProps({
  reportsOnly: { type: Boolean, default: false },
});
const emit = defineEmits(["toast"]);
const { hasPermission } = usePermissions();

const activeTab = ref(props.reportsOnly ? "reports" : "issued");
const pendingOrders = ref([]);
const pendingLoading = ref(true);
const pendingLoaded = ref(false);
const pendingError = ref("");
const searchPlaceholder = computed(() =>
  activeTab.value === "pending"
    ? localize("Buscar pedido, cliente o RIF...")
    : localize("Buscar factura, control, pedido o cliente..."),
);
const tabs = computed(() => [
  { value: "issued", label: localize("Facturas emitidas") },
  { value: "credit_notes", label: localize("Notas de crédito") },
  {
    value: "pending",
    label:
      pendingOrders.value.length > 0
        ? `${localize("Por facturar")} (${pendingOrders.value.length})`
        : localize("Por facturar"),
  },
]);
const _VE_DATE = { timeZone: "America/Caracas" };
const _todayVE = () => new Date().toLocaleDateString("en-CA", _VE_DATE);
const searchQuery = ref("");
const startDate = ref("");
const endDate = ref("");
const setDateToday = () => {
  const today = _todayVE();
  startDate.value = today;
  endDate.value = today;
};
const setDateAll = () => {
  startDate.value = "";
  endDate.value = "";
};
const documents = ref([]);
const terminals = ref([]);
const terminalsLoaded = ref(false);
// 当前这台收银机绑的税控机（P1）。没绑就是 null，实际打票走默认终端。
const myTerminal = ref(null);
const bindings = ref([]);
const agents = ref([]);
const probingAgent = ref("");
const bindingSaving = ref(false);
const bindingForm = ref({ terminal_id: "", label: "", fiscal_terminal_id: "", priority: 1 });
const priorityOptions = computed(() => [
  { value: 1, label: localize("Principal") },
  { value: 2, label: localize("Respaldo") },
]);

const defaultTerminal = computed(
  () => terminals.value.find((terminal) => terminal.is_default) || null,
);
// 工位优先：绑了就用绑的，没绑才用全店默认。
const effectiveTerminal = computed(() => myTerminal.value || defaultTerminal.value);
const terminalStatus = computed(() => {
  if (!terminalsLoaded.value) return "loading";
  if (myTerminal.value?.error) return "error";
  if (!effectiveTerminal.value) return "unknown";
  return effectiveTerminal.value.driver_key === "mock" ? "mock" : "real";
});
const terminalOptions = computed(() =>
  terminals.value.map((t) => ({
    value: t.id,
    label: `${t.code} · ${t.name}${t.enabled ? "" : " (deshabilitado)"}`,
    disabled: !t.enabled,
  })),
);
const agentColumns = computed(() => [
  { key: "terminal_id", label: localize("Caja") },
  { key: "fiscal_terminal_code", label: localize("Terminal") },
  { key: "agent_status", label: localize("Agente"), align: "center" },
  { key: "last_seen", label: localize("Último latido") },
  { key: "actions", label: "", align: "right" },
]);

const agentStatusMeta = (agent) => {
  if (agent.status === "ONLINE") return { dot: "bg-success", text: "text-success" };
  if (agent.status === "STALE") return { dot: "bg-warning", text: "text-warning" };
  if (agent.status === "NEVER_SEEN") return { dot: "bg-muted", text: "text-muted" };
  return { dot: "bg-danger", text: "text-danger" };
};

const formatAgo = (iso) => {
  if (!iso) return "-";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "-";
  const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h`;
  return `${Math.round(hours / 24)} d`;
};

const formatIssuedAt = (value) => {
  if (!value) return "-";
  const normalized = String(value).replace(" ", "T");
  const parsed = new Date(normalized);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return localeDateTime(parsed);
};

const bindingColumns = computed(() => [
  { key: "terminal_id", label: localize("Caja (equipo)") },
  { key: "priority", label: localize("Rol"), align: "center" },
  { key: "label", label: localize("Nombre") },
  { key: "fiscal_terminal_code", label: localize("Terminal fiscal") },
  { key: "fiscal_terminal_status", label: localize("Estado"), align: "center" },
  { key: "actions", label: "", align: "right" },
]);
const isMockTerminal = computed(() => terminalStatus.value === "mock");
const canIssueCreditNote = computed(() => hasPermission("fiscal:manage"));
const canReprintFiscal = computed(() => hasPermission("pos:checkout"));
const canVoidOrders = computed(() => hasPermission("pos:refund"));
const canVoidIssued = computed(() => canVoidOrders.value && canIssueCreditNote.value);
const reprintingId = ref(null);

const voidVisible = ref(false);
const voidTarget = ref(null);
const voidBusy = ref(false);
const voidForm = ref({ refund_method: "", approval_pin: "", reason: "" });
const voidRefundOptions = computed(() => [
  { value: "", label: localize("Según forma de pago original") },
  { value: "Cash_USD", label: localize("Efectivo USD") },
  { value: "Cash_BS", label: localize("Efectivo Bs") },
  { value: "Card_POS", label: localize("Tarjeta / Punto") },
  { value: "Pago_Movil", label: localize("Pago Móvil") },
]);
const voidBlockedReason = computed(() => {
  const target = voidTarget.value;
  if (!target || target.mode !== "issued") return "";
  if (target.credit_note_status === "SENDING") {
    return localize("La Nota de crédito se está emitiendo; espere el resultado.");
  }
  if (target.credit_note_status === "UNKNOWN") {
    return localize("La Nota de crédito quedó en UNKNOWN; confirme en la máquina.");
  }
  return "";
});
const voidNeedsCreditNote = computed(() => {
  const target = voidTarget.value;
  if (!target || target.mode !== "issued") return false;
  if (target.status === "TEST_ISSUED") return false;
  return !["ISSUED", "MANUAL_ENTERED", "TEST_ISSUED"].includes(target.credit_note_status);
});
const newRequestId = () =>
  globalThis.crypto?.randomUUID?.() ||
  `void-${Date.now()}-${Math.random().toString(16).slice(2)}`;

const openVoid = (row, mode) => {
  voidTarget.value = { ...row, mode };
  voidForm.value = { refund_method: "", approval_pin: "", reason: "" };
  voidVisible.value = true;
};

const submitVoid = async () => {
  const target = voidTarget.value;
  if (!target) return;
  const reason = voidForm.value.reason.trim();
  if (reason.length < 3) {
    toast(localize("Indique el motivo de anulación"), "error");
    return;
  }
  if (voidBlockedReason.value) {
    toast(voidBlockedReason.value, "error");
    return;
  }

  voidBusy.value = true;
  let creditNoteIssued = !voidNeedsCreditNote.value;
  try {
    if (voidNeedsCreditNote.value) {
      const res = await apiFetch(
        `/api/fiscal/documents/${target.id}/credit-note`,
        {
          method: "POST",
          body: JSON.stringify({ reason }),
        },
      );
      if (!res.ok) throw new Error(await readApiError(res));
      const data = await res.json().catch(() => ({}));
      if (data.status !== "success") {
        throw new Error(data.message || localize("No se pudo emitir la nota de crédito"));
      }
      creditNoteIssued = true;
    }

    const body = {
      request_id: newRequestId(),
      approval_pin: voidForm.value.approval_pin.trim() || null,
      refund_reference: reason,
      reason,
    };
    if (voidForm.value.refund_method) {
      body.refund_method = voidForm.value.refund_method;
    }
    const res = await apiFetch(`/api/pos/orders/${target.order_id}/refund`, {
      method: "POST",
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(await readApiError(res));

    voidVisible.value = false;
    toast(
      target.mode === "issued"
        ? localize("Factura anulada y pedido devuelto")
        : localize("Pedido anulado y stock devuelto"),
      "success",
    );
    await loadAll();
  } catch (e) {
    if (creditNoteIssued) {
      await loadDocuments();
    }
    toast(
      creditNoteIssued && voidNeedsCreditNote.value
        ? localize("Nota de crédito emitida, pero no se pudo devolver. Reintente la devolución.")
        : e.message || localize("No se pudo anular"),
      "error",
    );
  } finally {
    voidBusy.value = false;
  }
};

const reprintFiscal = async (row) => {
  if (!row?.id || reprintingId.value) return;
  reprintingId.value = row.id;
  try {
    const res = await apiFetch(`/api/fiscal/documents/${row.id}/reprint`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    toast(localize("Reimpresión enviada a la máquina"), "success");
  } catch (e) {
    toast(e.message || localize("No se pudo reimprimir la factura"), "error");
  } finally {
    reprintingId.value = null;
  }
};
const canPrintReports = computed(() => Boolean(effectiveTerminal.value) && !isMockTerminal.value);
const pendingStatusMeta = (status) => {
  if (status === "FAILED") {
    return { label: localize("Falló"), class: "bg-danger/10 text-danger" };
  }
  if (status === "UNKNOWN") {
    return { label: localize("Por confirmar"), class: "bg-warning/10 text-warning" };
  }
  return { label: localize("Pendiente"), class: "bg-warning/10 text-warning" };
};
const pendingWarningText = computed(() => {
  const count = pendingOrders.value.length;
  const template =
    count === 1
      ? "Hay {count} pedido pendiente de factura. Puede emitir el Reporte Z, pero la venta seguirá sin factura hasta que se resuelva. Revise Facturación → Facturas → Por facturar."
      : "Hay {count} pedidos pendientes de factura. Puede emitir el Reporte Z, pero las ventas seguirán sin factura hasta que se resuelvan. Revise Facturación → Facturas → Por facturar.";
  return localizeTemplate(template, { count });
});

const creditNoteVisible = ref(false);
const creditNoteTarget = ref(null);
const creditNoteReason = ref("");
const creditNoteSaving = ref(false);

const reportEvents = ref([]);
const reportColumns = computed(() => [
  { key: "report_type", label: localize("Tipo"), align: "center" },
  { key: "printed_at", label: localize("Fecha") },
  { key: "z_no", label: localize("Z N°") },
  { key: "last_invoice_no", label: localize("Última factura") },
  { key: "printed_by", label: localize("Usuario") },
]);
const reportVisible = ref(false);
const reportType = ref("X");
const reportPassword = ref("");
const reportBusy = ref("");
const loadingReports = ref(false);

const formatReportTime = (value) => {
  if (!value) return "-";
  const raw = String(value).replace("T", " ");
  const [date, time] = raw.split(" ");
  return time ? `${date} · ${time.slice(0, 5)}` : date;
};

const loadReportEvents = async () => {
  loadingReports.value = true;
  try {
    const res = await apiFetch("/api/fiscal/report-events?limit=50");
    if (res.ok) {
      const data = await res.json();
      reportEvents.value = data.events || [];
    }
  } catch (e) {
    toast(e.message || "Error de red", "error");
  } finally {
    loadingReports.value = false;
  }
};

const openReport = (type) => {
  reportType.value = type;
  reportPassword.value = "";
  reportVisible.value = true;
};

const printReport = async () => {
  reportType.value = reportType.value === "Z" ? "Z" : "X";
  if (reportType.value === "Z" && !reportPassword.value.trim()) return;
  reportBusy.value = reportType.value;
  try {
    const res = await apiFetch("/api/fiscal/reports/print", {
      method: "POST",
      body: JSON.stringify({
        report_type: reportType.value,
        approval_pin: reportPassword.value.trim() || null,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      throw new Error(
        (typeof detail === "object" && detail?.message) || data?.message || `${res.status}`,
      );
    }
    reportVisible.value = false;
    toast(
      reportType.value === "Z"
        ? `Reporte Z impreso${data.z_no ? ` · Z ${data.z_no}` : ""}`
        : "Reporte X impreso",
      "success",
    );
    await loadReportEvents();
  } catch (e) {
    toast(e.message || "No se pudo imprimir el reporte", "error");
  } finally {
    reportBusy.value = "";
  }
};

const issuedDocuments = computed(() =>
  documents.value.filter(
    (doc) =>
      doc.document_type === "INVOICE" &&
      (doc.status === "ISSUED" ||
        doc.status === "MANUAL_ENTERED" ||
        doc.status === "TEST_ISSUED"),
  ),
);
const creditNotes = computed(() =>
  documents.value.filter(
    (doc) =>
      doc.document_type === "CREDIT_NOTE" &&
      (doc.status === "ISSUED" ||
        doc.status === "MANUAL_ENTERED" ||
        doc.status === "TEST_ISSUED"),
  ),
);
const historyMatches = (row) => {
  const q = searchQuery.value.trim().toUpperCase();
  if (q) {
    const haystack = [
      row.fiscal_invoice_no,
      row.fiscal_control_no,
      row.order_no,
      row.client_name,
    ]
      .filter(Boolean)
      .join(" ")
      .toUpperCase();
    if (!haystack.includes(q)) return false;
  }
  const date = String(row.fiscal_issued_at || "").slice(0, 10);
  if (startDate.value && (!date || date < startDate.value)) return false;
  if (endDate.value && (!date || date > endDate.value)) return false;
  return true;
};
const filteredIssued = computed(() => issuedDocuments.value.filter(historyMatches));
const filteredCreditNotes = computed(() => creditNotes.value.filter(historyMatches));
const pendingMatches = (row) => {
  const q = searchQuery.value.trim().toUpperCase();
  if (q) {
    const haystack = [row.order_no, row.client_name, row.client_rif]
      .filter(Boolean)
      .join(" ")
      .toUpperCase();
    if (!haystack.includes(q)) return false;
  }
  const date = String(row.created_at || "").slice(0, 10);
  if (startDate.value && (!date || date < startDate.value)) return false;
  if (endDate.value && (!date || date > endDate.value)) return false;
  return true;
};
const filteredPending = computed(() => pendingOrders.value.filter(pendingMatches));
const creditNoteColumns = computed(() => [
  { key: "fiscal_invoice_no", label: localize("Nota") },
  { key: "parent_invoice_no", label: localize("Factura afectada") },
  { key: "client_name", label: localize("Cliente") },
  { key: "fiscal_issued_at", label: localize("Emitida") },
  { key: "total_bs", label: localize("Total Bs"), align: "right" },
  { key: "status", label: localize("Estado"), align: "center" },
]);

// 税控界面不暴露设备型号/驱动名：后端驱动报错里带的型号统一换成中性说法。
const BRAND_PATTERN = /\b(?:ACLAS|PP9(?:\s*(?:Plus|Lite))?|HKA80(?:-\d+)?|FISCAT(?:\s*HKA80)?)\b/gi;
const sanitizeBrand = (text) => String(text ?? "").replace(BRAND_PATTERN, "terminal fiscal");

const toast = (message, type = "success") =>
  emit("toast", { message: sanitizeBrand(message), type });

const loadDocuments = async () => {
  try {
    const res = await apiFetch("/api/fiscal/documents?limit=200");
    if (res.ok) {
      const data = await res.json();
      documents.value = data.items || [];
    }
  } catch (e) {
    toast(e.message || "Error de red", "error");
  }
};

const loadPending = async () => {
  pendingLoading.value = true;
  pendingError.value = "";
  try {
    const res = await apiFetch("/api/fiscal/pending-invoices?limit=200");
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    pendingOrders.value = data.items || [];
    pendingLoaded.value = true;
  } catch (e) {
    pendingOrders.value = [];
    pendingLoaded.value = false;
    pendingError.value = e.message || "No se pudieron cargar los pedidos pendientes";
  } finally {
    pendingLoading.value = false;
  }
};

const loadTerminals = async () => {
  try {
    const res = await apiFetch("/api/fiscal/terminals");
    if (res.ok) {
      const data = await res.json();
      terminals.value = data.items || [];
    } else {
      terminals.value = [];
    }
  } catch (e) {
    terminals.value = [];
  } finally {
    terminalsLoaded.value = true;
  }
};

const loadMyTerminal = async () => {
  try {
    const res = await apiFetch("/api/fiscal/my-terminal");
    if (res.ok) {
      const data = await res.json();
      myTerminal.value = data.error ? null : data;
      // 解绑/没绑时把表单预填成这台机器，省得手打机器码
      if (!bindingForm.value.terminal_id && data.terminal_id) {
        bindingForm.value.terminal_id = data.terminal_id;
        bindingForm.value.label = data.label || "";
      }
    }
  } catch (e) {
    myTerminal.value = null;
  }
};

const loadAgents = async () => {
  try {
    const res = await apiFetch("/api/fiscal/agents");
    if (res.ok) {
      const data = await res.json();
      agents.value = data.items || [];
    }
  } catch (e) {
    agents.value = [];
  }
};

const probeAgent = async (row) => {
  probingAgent.value = row.terminal_id;
  try {
    const res = await apiFetch(
      `/api/fiscal/agents/${encodeURIComponent(row.terminal_id)}/probe`,
      { method: "POST", body: JSON.stringify({}) },
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail?.message || data.detail || "No se pudo probar");
    }
    if (data.status === "ok") {
      toast(data.ready ? "Máquina lista" : "Máquina no lista", data.ready ? "success" : "error");
    } else {
      toast(data.message || data.code || "Fallo de prueba", "error");
    }
    await loadAgents();
  } catch (e) {
    toast(e.message || "Error de red", "error");
  } finally {
    probingAgent.value = "";
  }
};

const loadBindings = async () => {
  try {
    const res = await apiFetch("/api/fiscal/bindings");
    if (res.ok) {
      const data = await res.json();
      bindings.value = data.items || [];
    }
  } catch (e) {
    bindings.value = [];
  }
};

const saveBinding = async () => {
  const workstation = (bindingForm.value.terminal_id || "").trim();
  const fiscalId = Number(bindingForm.value.fiscal_terminal_id);
  if (!workstation || !fiscalId) {
    toast("Elija la caja y el terminal fiscal", "error");
    return;
  }
  bindingSaving.value = true;
  try {
    const res = await apiFetch("/api/fiscal/bindings", {
      method: "POST",
      body: JSON.stringify({
        terminal_id: workstation,
        fiscal_terminal_id: fiscalId,
        label: bindingForm.value.label || "",
        priority: Number(bindingForm.value.priority) || 1,
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail?.message || err.detail || "No se pudo vincular");
    }
    toast("Caja vinculada", "success");
    await Promise.all([loadBindings(), loadMyTerminal()]);
  } catch (e) {
    toast(e.message || "Error de red", "error");
  } finally {
    bindingSaving.value = false;
  }
};

const removeBinding = async (row) => {
  try {
    const query = row.priority ? `?priority=${row.priority}` : "";
    const res = await apiFetch(
      `/api/fiscal/bindings/${encodeURIComponent(row.terminal_id)}${query}`,
      { method: "DELETE" },
    );
    if (!res.ok) throw new Error("No se pudo desvincular");
    toast("Caja desvinculada", "success");
    await Promise.all([loadBindings(), loadMyTerminal()]);
  } catch (e) {
    toast(e.message || "Error de red", "error");
  }
};

const loadAll = async () => {
  await Promise.all([
    loadDocuments(),
    loadPending(),
    loadTerminals(),
    loadMyTerminal(),
    loadBindings(),
    loadAgents(),
  ]);
  if (activeTab.value === "reports") await loadReportEvents();
};

const openCreditNote = (row) => {
  creditNoteTarget.value = row;
  creditNoteReason.value = "";
  creditNoteVisible.value = true;
};

const submitCreditNote = async () => {
  if (!creditNoteTarget.value) return;
  const reason = creditNoteReason.value.trim();
  if (reason.length < 3) {
    toast("Indique el motivo de la nota de crédito", "error");
    return;
  }
  creditNoteSaving.value = true;
  try {
    const res = await apiFetch(
      `/api/fiscal/documents/${creditNoteTarget.value.id}/credit-note`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      },
    );
    if (!res.ok) {
      throw new Error(await readApiError(res));
    }
    const data = await res.json().catch(() => ({}));
    creditNoteVisible.value = false;
    toast(
      `Nota de crédito emitida${data.credit_note_no ? `: ${data.credit_note_no}` : ""}`,
      "success",
    );
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo emitir la nota de crédito", "error");
  } finally {
    creditNoteSaving.value = false;
  }
};

let agentsTimer = null;

onMounted(() => {
  loadAll();
  agentsTimer = window.setInterval(loadAgents, 20000);
});

onBeforeUnmount(() => {
  if (agentsTimer) window.clearInterval(agentsTimer);
});

watch(activeTab, (tab) => {
  if (tab === "reports") loadReportEvents();
});
</script>
