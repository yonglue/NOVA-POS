<!-- src/components/FiscalInvoiceView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <AppSegmented
        v-model="activeTab"
        :items="[
          { value: 'pending', label: $tv('Pendientes de facturar') },
          { value: 'issued', label: $tv('Facturas emitidas') },
          { value: 'credit_notes', label: $tv('Notas de crédito') },
          { value: 'reports', label: $tv('Reporte') },
        ]"
        size="md"
      />
    </div>

    <div class="rounded-xl border border-line/80 bg-surface shadow-xs">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div class="w-64">
          <BaseSearchInput v-model="query" :placeholder="$tv('Buscar pedido o cliente...')" @search="loadPending" />
        </div>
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
          <span>{{ pending.length }} {{ $tv("pendientes") }}</span>
        </div>
      </div>

      <BaseTable
        v-if="activeTab === 'pending'"
        :columns="pendingColumns"
        :data="pending"
        row-key="order_id"
        :empty-text="$tv('No hay pedidos pendientes de factura')"
        min-width="min-w-[980px]"
      >
        <template #cell-order_no="{ row }">
          <span class="font-mono font-bold text-primary">{{ row.order_no }}</span>
        </template>
        <template #cell-client_name="{ row }">
          <span class="font-semibold text-primary">{{ row.client_name }}</span>
        </template>
        <template #cell-sale_mode="{ row }">
          <span class="rounded-md bg-surface-raised px-2 py-0.5 text-[11px] font-bold uppercase text-secondary">
            {{ row.sale_mode }}
          </span>
        </template>
        <template #cell-total_bs="{ row }">
          <span class="font-mono font-bold text-primary">{{ formatBsAmount(row.total_bs) }}</span>
        </template>
        <template #cell-balance_usd="{ row }">
          <span
            v-if="row.balance_usd > 0"
            class="font-mono font-bold text-danger"
            :title="$tv('Venta a crédito: cobre el saldo antes de facturar')"
          >
            {{ formatMoney(row.balance_usd) }}
          </span>
          <span v-else class="font-mono text-muted">$ 0.00</span>
        </template>
        <template #cell-fiscal_status="{ row }">
          <div class="space-y-0.5">
            <span
              class="inline-block rounded-md px-2 py-0.5 text-[11px] font-black"
              :class="statusClass(row.fiscal_status)"
            >
              {{ statusLabel(row.fiscal_status) }}
            </span>
            <p v-if="row.fiscal_status !== 'READY'" class="max-w-[240px] text-[10px] leading-snug text-danger">
              {{ row.fiscal_error_message || row.fiscal_error_code || "-" }}
            </p>
            <p v-if="row.fiscal_last_attempt_at" class="text-[10px] text-muted">
              {{ formatReportTime(row.fiscal_last_attempt_at) }}
            </p>
          </div>
        </template>
        <template #cell-actions="{ row }">
          <div class="flex items-center justify-end gap-2">
            <AppButton
              v-if="canVoidOrders"
              variant="danger"
              size="xs"
              :icon="Ban"
              :data-testid="'fiscal-void-pending-' + row.order_id"
              @click.stop="openVoid(row, 'pending')"
            >
              {{ $tv("Anular") }}
            </AppButton>
            <AppButton
              v-if="row.fiscal_status === 'READY'"
              variant="success"
              size="xs"
              :icon="Receipt"
              write-action
              :disabled="row.balance_usd > 0"
              :loading="issuingId === row.order_id"
              :title="row.balance_usd > 0 ? $tv('Venta a crédito: cobre el saldo antes de facturar') : ''"
              @click.stop="openConfirm(row)"
            >
              {{ $tv("Facturar") }}
            </AppButton>
            <AppButton
              v-if="row.fiscal_status === 'FAILED'"
              variant="success"
              size="xs"
              :loading="retryingId === row.fiscal_document_id"
              @click.stop="retryPending(row)"
            >
              {{ $tv("Reintentar") }}
            </AppButton>
            <AppButton
              v-if="row.fiscal_status !== 'READY' && canManualFiscal"
              variant="secondary"
              size="xs"
              :loading="manualSaving"
              @click.stop="openManual({ id: row.fiscal_document_id })"
            >
              {{ $tv("Registrar número") }}
            </AppButton>
          </div>
        </template>
      </BaseTable>

      <div v-else-if="activeTab === 'issued'" class="space-y-4 px-4 py-4">
        <BaseTable
          :columns="issuedColumns"
          :data="issuedDocuments"
          row-key="id"
          :empty-text="$tv('Aún no hay facturas emitidas')"
          min-width="min-w-[1180px]"
        >
          <template #cell-fiscal_invoice_no="{ row }">
            <div class="flex items-center gap-2">
              <span class="font-mono font-black text-primary">{{ row.fiscal_invoice_no || "-" }}</span>
              <span v-if="row.mock" class="rounded bg-accent/10 px-1.5 py-0.5 text-[10px] font-black text-accent">{{ $tv("PRUEBA") }}</span>
              <span v-if="row.status === 'TEST_ISSUED'" class="rounded bg-warning/10 px-1.5 py-0.5 text-[10px] font-black text-warning">TEST</span>
            </div>
          </template>
          <template #cell-fiscal_control_no="{ row }">
            <span class="font-mono text-xs text-secondary">{{ row.fiscal_control_no || "-" }}</span>
          </template>
          <template #cell-order_no="{ row }">
            <span class="font-mono text-xs text-secondary">{{ row.order_no || "-" }}</span>
          </template>
          <template #cell-client_name="{ row }">
            <span class="font-semibold text-primary">{{ row.client_name || "-" }}</span>
          </template>
          <template #cell-total_bs="{ row }">
            <span class="font-mono font-bold text-primary">{{ formatBsAmount(row.total_bs) }}</span>
          </template>
          <template #cell-status="{ row }">
            <span
              class="rounded-md px-2 py-0.5 text-[11px] font-black"
              :class="row.status === 'TEST_ISSUED' ? 'bg-warning/10 text-warning' : 'bg-success/10 text-success'"
            >
              {{ row.status === "TEST_ISSUED" ? "TEST" : row.status }}
            </span>
          </template>
          <template #cell-actions="{ row }">
            <div class="flex justify-end gap-2">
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
                class="rounded-md px-2 py-0.5 text-[10px] font-black bg-danger/10 text-danger"
              >
                {{ $tv("NC emitida") }}
              </span>
              <span
                v-else-if="row.credit_note_status === 'UNKNOWN'"
                class="rounded-md px-2 py-0.5 text-[10px] font-black bg-warning/10 text-warning"
              >
                {{ $tv("NC por confirmar") }}
              </span>
              <span
                v-else-if="row.credit_note_status === 'SENDING'"
                class="rounded-md px-2 py-0.5 text-[10px] font-black bg-surface-raised text-secondary"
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
                {{ row.credit_note_status === "FAILED" ? $tv("Reintentar NC") : $tv("Nota de crédito") }}
              </AppButton>
            </div>
          </template>
        </BaseTable>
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
          :data="creditNotes"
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


      <!-- Reportes fiscales: X (lectura, no cierra) y Z (cierre del día) -->
      <div v-else class="space-y-4 px-4 py-4">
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
              ? $tv("El Reporte Z cierra los acumulados del día en la máquina. Después de imprimirlo no se puede deshacer; verifique que ya no quedan facturas por emitir hoy.")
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

    <BaseModal
      v-model:visible="manualVisible"
      :title="$tv('Registrar número de factura')"
      size="sm"
    >
      <div v-if="manualTarget" class="space-y-3">
        <p class="text-xs text-secondary">
          {{ $tv("Solo registre números que existan en la máquina fiscal.") }}
        </p>
        <input v-model="manualForm.invoice_no" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" :placeholder="$tv('N° de factura')" />
        <input v-model="manualForm.control_no" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" :placeholder="$tv('N° de control')" />
        <input v-model="manualForm.issued_at" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" :placeholder="$tv('Fecha ISO (opcional)')" />
        <textarea v-model="manualForm.reason" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" rows="2" :placeholder="$tv('Motivo / observación')" />
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="manualVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton variant="success" size="md" :loading="manualSaving" @click="submitManual">
            {{ $tv("Guardar número") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal
      v-model:visible="confirmVisible"
      :title="isMockTerminal ? $tv('Emitir factura de prueba') : $tv('Emitir factura fiscal')"
      size="sm"
    >
      <div v-if="selected" class="space-y-3">
        <p class="text-sm text-secondary">
          {{
            isMockTerminal
              ? $tv("Se generará una factura simulada para el pedido")
              : $tv("Se emitirá la factura fiscal del pedido")
          }}
          <strong class="font-mono text-primary">{{ selected.order_no }}</strong>.
        </p>
        <div class="rounded-xl border border-line bg-surface-raised p-3 text-sm">
          <div class="flex justify-between">
            <span class="text-muted">{{ $tv("Cliente") }}</span>
            <span class="font-semibold text-primary">{{ selected.client_name }}</span>
          </div>
          <div class="mt-1 flex justify-between">
            <span class="text-muted">{{ $tv("Total") }}</span>
            <span class="font-mono font-bold text-primary">{{ formatBsAmount(selected.total_bs) }}</span>
          </div>
        </div>
        <p v-if="isMockTerminal" class="text-xs text-warning">
          {{ $tv("Modo de prueba: no consume numeración SENIAT.") }}
        </p>
        <p v-else-if="terminalStatus === 'real'" class="text-xs text-danger">
          {{ $tv("Esta operación consume numeración SENIAT. Verifique el RIF del cliente.") }}
        </p>
        <p v-else class="text-xs text-danger">
          {{ $tv("No hay terminal fiscal configurado.") }}
        </p>
        <p
          v-if="needsClient"
          class="rounded-lg border border-danger/30 bg-danger/5 p-3 text-xs text-danger"
        >
          {{ $tv("Este pedido no tiene cliente registrado. La factura fiscal exige un cliente: asígnelo antes de facturar.") }}
        </p>
        <label
          v-if="terminalStatus === 'real'"
          class="flex items-start gap-2 rounded-lg border border-danger/30 bg-danger/5 p-3 text-xs text-danger"
        >
          <input v-model="realConfirmed" type="checkbox" class="mt-0.5 h-4 w-4" />
          <span>{{ $tv("Confirmo que se consumirá numeración fiscal.") }}</span>
        </label>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="confirmVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton
            v-if="terminalStatus !== 'unknown'"
            :variant="isMockTerminal ? 'success' : 'danger'"
            size="xl"
            class="min-w-[240px]"
            :icon="Receipt"
            :loading="Boolean(issuingId)"
            :disabled="(!isMockTerminal && !realConfirmed) || needsClient"
            write-action
            @click="confirmIssue"
          >
            {{ isMockTerminal ? $tv("Confirmar factura de prueba") : $tv("Confirmar factura fiscal") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { Ban, Printer, Receipt } from "lucide-vue-next";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { apiFetch, readApiError } from "../utils/api";
import { formatBsAmount, formatMoney } from "../utils/money";
import { localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";

const props = defineProps({
  defaultTab: { type: String, default: "pending" },
});
const emit = defineEmits(["toast"]);
const { hasPermission } = usePermissions();

const activeTab = ref(props.defaultTab === "issued" ? "issued" : "pending");
const loading = ref(false);
const query = ref("");
const pending = ref([]);
const documents = ref([]);
const confirmVisible = ref(false);
const selected = ref(null);
const issuingId = ref(null);
const retryingId = ref(null);
const manualVisible = ref(false);
const manualTarget = ref(null);
const manualSaving = ref(false);
const manualForm = ref({ invoice_no: "", control_no: "", issued_at: "", reason: "" });
const terminals = ref([]);
const terminalsLoaded = ref(false);
const realConfirmed = ref(false);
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

const bindingColumns = computed(() => [
  { key: "terminal_id", label: localize("Caja (equipo)") },
  { key: "priority", label: localize("Rol"), align: "center" },
  { key: "label", label: localize("Nombre") },
  { key: "fiscal_terminal_code", label: localize("Terminal fiscal") },
  { key: "fiscal_terminal_status", label: localize("Estado"), align: "center" },
  { key: "actions", label: "", align: "right" },
]);
const isMockTerminal = computed(() => terminalStatus.value === "mock");
const canManualFiscal = computed(() => hasPermission("fiscal:manual"));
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
    return localize("La Nota de crédito quedó en UNKNOWN; confirme en la máquina antes de reintentar.");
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
    notifyPendingChanged();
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
const pendingColumns = computed(() => [
  { key: "order_no", label: localize("Pedido") },
  { key: "created_at", label: localize("Fecha") },
  { key: "client_name", label: localize("Cliente") },
  { key: "sale_mode", label: localize("Modo"), align: "center" },
  { key: "total_bs", label: localize("Total Bs"), align: "right" },
  { key: "balance_usd", label: localize("Saldo"), align: "right" },
  { key: "fiscal_status", label: localize("Estado") },
  { key: "actions", label: "", align: "right", cellClass: "px-4 w-56" },
]);

// 一个列表看完所有未出票的单：待开票 / 打印失败 / 离线待补。
const statusLabel = (status) => {
  if (status === "FAILED") return localize("Error al imprimir");
  if (status === "UNKNOWN") return localize("Pendiente sin confirmar");
  return localize("Pendiente de facturar");
};

const statusClass = (status) => {
  if (status === "FAILED") return "bg-danger/10 text-danger";
  if (status === "UNKNOWN") return "bg-warning/10 text-warning";
  return "bg-surface-raised text-secondary";
};

const issuedColumns = computed(() => [
  { key: "fiscal_invoice_no", label: localize("Factura") },
  { key: "fiscal_control_no", label: localize("Control") },
  { key: "order_no", label: localize("Pedido") },
  { key: "client_name", label: localize("Cliente") },
  { key: "fiscal_issued_at", label: localize("Emitida") },
  { key: "total_bs", label: localize("Total Bs"), align: "right" },
  { key: "status", label: localize("Estado"), align: "center" },
  { key: "actions", label: "", align: "right" },
]);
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

let autoTabDone = false;
const notifyPendingChanged = () => {
  window.dispatchEvent(new CustomEvent("erp:fiscal-pending-changed"));
};

const loadPending = async () => {
  try {
    const res = await apiFetch(
      `/api/fiscal/pending-invoices?limit=200&q=${encodeURIComponent(query.value || "")}`,
    );
    if (res.ok) {
      const data = await res.json();
      pending.value = data.items || [];
      // 打开时若一张都不欠，直接落到「已开票」，别让店员对着空列表。
      if (!query.value && !pending.value.length && activeTab.value === "pending" && !autoTabDone) {
        activeTab.value = "issued";
      }
      autoTabDone = true;
    }
  } catch (e) {
    toast(e.message || "Error de red", "error");
  }
};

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
  loading.value = true;
  try {
    await Promise.all([
      loadPending(),
      loadDocuments(),
      loadTerminals(),
      loadMyTerminal(),
      loadBindings(),
      loadAgents(),
    ]);
    if (activeTab.value === "reports") await loadReportEvents();
  } finally {
    loading.value = false;
  }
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
    notifyPendingChanged();
  } catch (e) {
    toast(e.message || "No se pudo emitir la nota de crédito", "error");
  } finally {
    creditNoteSaving.value = false;
  }
};

const openManual = (row) => {
  manualTarget.value = row;
  manualForm.value = { invoice_no: "", control_no: "", issued_at: "", reason: "" };
  manualVisible.value = true;
};

const retryPending = async (row) => {
  if (!row.fiscal_document_id) return;
  await retryDocument({ id: row.fiscal_document_id });
};

const retryDocument = async (row) => {
  retryingId.value = row.id;
  try {
    const res = await apiFetch(`/api/fiscal/documents/${row.id}/retry`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      throw new Error(
        (typeof detail === "object" && detail?.message) || data?.message || `${res.status}`,
      );
    }
    toast(`Factura emitida: ${data.document?.fiscal_invoice_no || ""}`, "success");
    notifyPendingChanged();
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo reintentar", "error");
  } finally {
    retryingId.value = null;
  }
};

const submitManual = async () => {
  if (!manualTarget.value) return;
  manualSaving.value = true;
  try {
    const res = await apiFetch(`/api/fiscal/documents/${manualTarget.value.id}/manual`, {
      method: "POST",
      body: JSON.stringify(manualForm.value),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      throw new Error(
        (typeof detail === "object" && detail?.message) || data?.message || `${res.status}`,
      );
    }
    manualVisible.value = false;
    toast(`Factura registrada: ${data.document?.fiscal_invoice_no || ""}`, "success");
    notifyPendingChanged();
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo registrar", "error");
  } finally {
    manualSaving.value = false;
  }
};

// 税控正单必须落到建档客户：没有买家档案的单不能开票。
const GENERIC_CLIENT_NAMES = new Set(["", "cliente general", "consumidor final"]);
const needsClient = computed(() =>
  GENERIC_CLIENT_NAMES.has(String(selected.value?.client_name || "").trim().toLowerCase()),
);

const openConfirm = (row) => {
  // 赊销未收清不能开税控正单：这里兜一层，避免队列/快捷键绕过按钮的禁用。
  if ((row?.balance_usd ?? 0) > 0) {
    toast(
      localize("Venta a crédito: cobre el saldo pendiente antes de facturar."),
      "error",
    );
    return;
  }
  selected.value = row;
  realConfirmed.value = false;
  confirmVisible.value = true;
};

const confirmIssue = async () => {
  if (!selected.value) return;
  if (terminalStatus.value === "loading" || terminalStatus.value === "unknown") return;
  if (needsClient.value) return;
  if (terminalStatus.value === "real" && !realConfirmed.value) return;
  issuingId.value = selected.value.order_id;
  try {
    const res = await apiFetch(`/api/fiscal/orders/${selected.value.order_id}/invoice`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      const message =
        (typeof detail === "object" && detail?.message) ||
        data?.message ||
        `${res.status}`;
      throw new Error(message);
    }
    confirmVisible.value = false;
    toast(`Factura emitida: ${data.document?.fiscal_invoice_no || ""}`, "success");
    selected.value = null;
    notifyPendingChanged();
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo emitir la factura", "error");
    confirmVisible.value = false;
    selected.value = null;
    notifyPendingChanged();
    await loadAll();
  } finally {
    issuingId.value = null;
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
