<!-- src/components/ContabilidadView.vue -->
<!--
  Contabilidad · Libros de IVA y retenciones。
  入口只做税务账本，不承诺完整会计：销售/采购账本 + IVA 汇总 + Z 对账。
-->
<template>
  <div class="w-full min-w-0 space-y-5" data-testid="accounting-view">
    <PageHeader
      :icon="BookOpenCheck"
      :title="$tv('Contabilidad')"
      subtitle="Libros de IVA y retenciones"
    >
      <template #actions>
        <AppButton
          variant="secondary"
          size="md"
          :icon="Settings2"
          :disabled="!canManage"
          data-testid="accounting-profile-btn"
          @click="openProfile"
        >
          {{ $tv("Identidad fiscal") }}
        </AppButton>
      </template>
    </PageHeader>

    <div v-if="loading" class="rounded-xl border border-line/80 bg-surface p-10 text-center text-sm text-muted">
      {{ $tv("Cargando...") }}
    </div>

    <div
      v-else-if="!profile"
      class="rounded-xl border border-line/80 bg-surface shadow-xs"
    >
      <AppEmptyState
        :icon="BookOpenCheck"
        :title="$tv('Sin identidad fiscal')"
        :description="$tv('Antes de generar libros, registre el RIF, la condición del contribuyente y la frecuencia de declaración.')"
      >
        <AppButton
          variant="primary"
          size="md"
          :icon="Settings2"
          :disabled="!canManage"
          @click="openProfile"
        >
          {{ $tv("Configure la identidad fiscal") }}
        </AppButton>
      </AppEmptyState>
    </div>

    <template v-else>
      <div
        v-if="needsFrequency"
        class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning/5 px-4 py-3 text-xs text-warning"
      >
        <span>{{ $tv("La frecuencia no se deduce del RIF. Si no conoce la condición SPE, déjela en No definido.") }}</span>
        <AppButton variant="secondary" size="sm" :icon="Settings2" @click="openProfile">
          {{ $tv("Configurar identidad fiscal") }}
        </AppButton>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line/80 bg-surface px-4 py-3 shadow-xs">
        <div class="min-w-0">
          <div class="truncate text-sm font-bold text-primary">{{ profile.legal_name }}</div>
          <div class="mt-0.5 text-[11px] text-muted">
            {{ profile.rif }} · {{ taxpayerLabel(profile.taxpayer_type) }}
            <span v-if="profile.period_frequency"> · {{ frequencyLabel(profile.period_frequency) }}</span>
            <span v-else> · {{ $tv("Sin frecuencia") }}</span>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span v-if="profile.tax_start_date" class="text-[11px] text-muted">
            {{ $tv("Inicio de actividad") }}: <span class="font-mono">{{ profile.tax_start_date }}</span>
          </span>
          <AppButton variant="ghost" size="sm" :icon="Settings2" @click="openProfile">
            {{ $tv("Editar") }}
          </AppButton>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2 rounded-xl border border-line/80 bg-surface p-3 shadow-xs">
        <div class="w-full sm:w-[280px]" data-testid="accounting-period-select">
          <BaseSelect
            :model-value="selectedPeriodKey"
            :options="periodOptions"
            :placeholder="$tv('Seleccione un período')"
            searchable
            :disabled="!periods.length"
            size="md"
            @update:model-value="selectPeriod"
          />
        </div>

        <AppSegmented
          :model-value="activeBook"
          :items="bookItems"
          size="md"
          :aria-label="$tv('Libros fiscales')"
          @update:model-value="selectBook"
        />

        <div class="flex flex-1 flex-wrap items-center justify-end gap-2">
          <AppButton
            v-if="activeBook !== 'VAT'"
            variant="primary"
            size="md"
            :icon="Plus"
            :loading="actionLoading === 'generate'"
            :disabled="!canManage || !selectedPeriod || !!run"
            data-testid="accounting-generate-btn"
            @click="generateBook"
          >
            {{ $tv("Generar libro") }}
          </AppButton>
          <AppButton
            v-if="run"
            variant="secondary"
            size="md"
            :icon="Lock"
            :loading="actionLoading === 'lock'"
            :disabled="!canManage || run.status !== 'DRAFT'"
            data-testid="accounting-lock-btn"
            @click="openLock"
          >
            {{ $tv("Bloquear") }}
          </AppButton>
          <AppButton
            v-if="run"
            variant="secondary"
            size="md"
            :icon="RotateCcw"
            :loading="actionLoading === 'reissue'"
            :disabled="!canReissue || run.status !== 'LOCKED'"
            data-testid="accounting-reissue-btn"
            @click="openReissue"
          >
            {{ $tv("Reemitir") }}
          </AppButton>
          <AppButton
            variant="secondary"
            size="md"
            :icon="Download"
            :disabled="!canExport || !run"
            data-testid="accounting-export-btn"
            @click="exportDialogVisible = true"
          >
            {{ $tv("Exportar") }}
          </AppButton>
        </div>
      </div>

      <div
        v-if="loadError"
        class="flex items-center justify-between gap-4 rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger"
      >
        <span>{{ loadError }}</span>
        <AppButton variant="secondary" size="sm" @click="loadPeriodData">{{ $tv("Reintentar") }}</AppButton>
      </div>

      <template v-if="activeBook === 'VAT'">
        <div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div v-for="card in vatCards" :key="card.key" class="rounded-xl border border-line/80 bg-surface p-3 shadow-xs">
            <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">{{ card.label }}</div>
            <div class="mt-1 font-mono text-lg font-black text-primary">{{ money(card.value) }}</div>
            <div class="mt-0.5 text-[10px] text-muted">{{ card.hint }}</div>
          </div>
        </div>
        <div class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div class="text-sm font-bold text-primary">{{ $tv("Resumen de IVA") }}</div>
              <div class="mt-1 text-[11px] text-muted">
                {{ $tv("Se calcula con la última versión de cada libro del período.") }}
              </div>
            </div>
            <StatusBadge :type="vatSummary?.both_locked ? 'success' : 'warning'">
              {{ vatSummary?.both_locked ? $tv("Libros bloqueados") : $tv("Libros en borrador") }}
            </StatusBadge>
          </div>
          <div class="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
            <div class="rounded-lg border border-line/70 bg-surface-raised/40 p-3">
              <div class="text-xs font-bold text-secondary">{{ $tv("Libro de Ventas") }}</div>
              <div class="mt-2 grid grid-cols-2 gap-2 text-[11px]">
                <div><span class="text-muted">{{ $tv("Base imponible") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.sales.base_bs) }}</div></div>
                <div><span class="text-muted">{{ $tv("IVA") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.sales.iva_bs) }}</div></div>
                <div><span class="text-muted">{{ $tv("Exento") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.sales.exempt_bs) }}</div></div>
                <div><span class="text-muted">{{ $tv("IGTF") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.sales.igtf_bs) }}</div></div>
              </div>
            </div>
            <div class="rounded-lg border border-line/70 bg-surface-raised/40 p-3">
              <div class="text-xs font-bold text-secondary">{{ $tv("Libro de Compras") }}</div>
              <div class="mt-2 grid grid-cols-2 gap-2 text-[11px]">
                <div><span class="text-muted">{{ $tv("Base imponible") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.purchases.base_bs) }}</div></div>
                <div><span class="text-muted">{{ $tv("IVA") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.purchases.iva_bs) }}</div></div>
                <div><span class="text-muted">{{ $tv("Exento") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.purchases.exempt_bs) }}</div></div>
                <div><span class="text-muted">{{ $tv("IGTF") }}</span><div class="font-mono font-bold text-primary">{{ money(vatSummary?.purchases.igtf_bs) }}</div></div>
              </div>
            </div>
          </div>
          <p v-if="!vatSummary?.has_sales || !vatSummary?.has_purchases" class="mt-3 text-[11px] text-warning">
            {{ $tv("Falta generar uno de los dos libros para completar el resumen.") }}
          </p>
        </div>

        <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs" data-testid="withholdings-panel">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line/70 px-4 py-3">
            <div class="min-w-0">
              <div class="text-sm font-bold text-primary">{{ $tv("Retenciones de IVA") }}</div>
              <div class="mt-0.5 text-[11px] text-muted">
                {{ $tv("Comprobantes manuales, importados o recibidos del sistema externo.") }}
              </div>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <AppSegmented
                :model-value="withholdingFilter"
                :items="withholdingFilterItems"
                size="sm"
                :aria-label="$tv('Filtrar retenciones')"
                @update:model-value="selectWithholdingFilter"
              />
              <AppButton
                variant="secondary"
                size="sm"
                :icon="Upload"
                :disabled="!canManage"
                data-testid="withholdings-import-btn"
                @click="openWithholdingImport"
              >
                {{ $tv("Importar") }}
              </AppButton>
              <AppButton
                variant="primary"
                size="sm"
                :icon="Plus"
                :disabled="!canManage"
                data-testid="withholdings-create-btn"
                @click="openWithholdingForm"
              >
                {{ $tv("Registrar retención") }}
              </AppButton>
            </div>
          </div>

          <div v-if="withholdingLoading" class="p-8 text-center text-sm text-muted">
            {{ $tv("Cargando...") }}
          </div>
          <BaseTable
            v-else
            :columns="withholdingColumns"
            :data="withholdings"
            row-key="id"
            min-width="min-w-[1080px]"
            :empty-text="$tv('Sin retenciones en este período')"
            :empty-description="$tv('Registre un comprobante o importe el archivo del período.')"
            :row-attrs="() => ({ 'data-testid': 'withholding-row' })"
          >
            <template #cell-certificate_no="{ row }">
              <span class="font-mono text-[11px] font-semibold">{{ row.certificate_no }}</span>
            </template>
            <template #cell-direction="{ row }">
              <StatusBadge :type="row.direction === 'SALES' ? 'info' : 'gray'">
                {{ row.direction === 'SALES' ? $tv("Venta") : $tv("Compra") }}
              </StatusBadge>
            </template>
            <template #cell-subject_name="{ row }">
              <div class="max-w-[180px] truncate" :title="row.subject_name">{{ row.subject_name || "—" }}</div>
              <div class="font-mono text-[10px] text-muted">{{ row.subject_rif }}</div>
            </template>
            <template #cell-base_bs="{ row }">{{ money(row.base_bs, false) }}</template>
            <template #cell-iva_bs="{ row }">{{ money(row.iva_bs, false) }}</template>
            <template #cell-retencion_pct="{ row }">{{ Number(row.retencion_pct || 0).toFixed(0) }}%</template>
            <template #cell-retencion_bs="{ row }">
              <span class="font-mono text-[11px] font-bold">{{ money(row.retencion_bs, false) }}</span>
            </template>
            <template #cell-period="{ row }">
              <span class="font-mono text-[10px]">{{ row.period_start }} → {{ row.period_end }}</span>
            </template>
            <template #cell-source_channel="{ row }">
              <span class="text-[10px] text-muted">{{ withholdingSourceLabel(row.source_channel) }}</span>
            </template>
            <template #cell-status="{ row }"><StatusBadge :status="row.status" /></template>
          </BaseTable>
          <div v-if="withholdings.length" class="flex flex-wrap items-center justify-end gap-4 border-t border-line/70 px-4 py-2 text-[11px] text-muted">
            <span>{{ $tv("Retenido compras") }}: <span class="font-mono font-bold text-primary">{{ money(withholdingTotals.purchases) }}</span></span>
            <span>{{ $tv("Retenido ventas") }}: <span class="font-mono font-bold text-primary">{{ money(withholdingTotals.sales) }}</span></span>
            <span>{{ $tv("Neto") }}: <span class="font-mono font-bold text-primary">{{ money(withholdingTotals.net) }}</span></span>
          </div>
        </div>
      </template>

      <template v-else>
        <div v-if="!run" class="rounded-xl border border-line/80 bg-surface shadow-xs">
          <AppEmptyState
            :icon="BookOpenCheck"
            :title="$tv('Sin libro generado')"
            :description="$tv('Genere el borrador del período para revisar las líneas antes de bloquear.')"
          >
            <AppButton
              v-if="canManage"
              variant="primary"
              size="md"
              :icon="Plus"
              :loading="actionLoading === 'generate'"
              @click="generateBook"
            >
              {{ $tv("Generar borrador") }}
            </AppButton>
          </AppEmptyState>
        </div>

        <template v-else>
          <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line/80 bg-surface px-4 py-3 shadow-xs">
            <div class="flex flex-wrap items-center gap-2.5">
              <StatusBadge
                :status="run.status"
                dot
                data-testid="accounting-status-badge"
              />
              <span class="font-mono text-[11px] text-muted">v{{ run.version }}</span>
              <span v-if="run.status_flag" class="text-[11px] text-muted">· {{ statusFlagLabel(run.status_flag) }}</span>
              <span v-if="run.is_empty" class="text-[11px] text-muted">· {{ $tv("Sin actividad") }}</span>
              <span v-if="run.locked_by" class="text-[11px] text-muted">
                · {{ $tv("Bloqueado por") }} {{ run.locked_by }}
                <span v-if="run.locked_at" class="font-mono">({{ run.locked_at }})</span>
              </span>
            </div>
            <div class="flex flex-wrap items-center gap-2 text-[10px] text-muted">
              <span v-if="run.generated_by">{{ $tv("Generado por") }} {{ run.generated_by }}</span>
              <span v-if="run.run_hash" class="max-w-[220px] truncate font-mono" :title="run.run_hash">
                {{ $tv("Huella del libro") }}: {{ run.run_hash }}
              </span>
            </div>
          </div>

          <div v-if="run.notes" class="rounded-xl border border-line/70 bg-surface-raised/40 px-4 py-2.5 text-[11px] leading-relaxed text-secondary">
            {{ run.notes }}
          </div>

          <div class="grid grid-cols-2 gap-3 lg:grid-cols-6">
            <div v-for="card in summaryCards" :key="card.key" class="rounded-xl border border-line/80 bg-surface p-3 shadow-xs">
              <div class="text-[11px] font-semibold uppercase tracking-wide text-muted">{{ card.label }}</div>
              <div class="mt-1 font-mono text-lg font-black text-primary">{{ money(card.value) }}</div>
            </div>
          </div>

          <div v-if="isSales && reconciliation" class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs" data-testid="accounting-z-card">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div class="flex items-center gap-2">
                  <span class="text-sm font-bold text-primary">{{ $tv("Conciliación Z") }}</span>
                  <StatusBadge :status="reconciliation.status" dot />
                </div>
                <p class="mt-1 text-[11px] text-muted">
                  {{ $tv("El Libro de Ventas debe cuadrar con los reportes Z del período antes de bloquear.") }}
                </p>
              </div>
              <div class="flex flex-wrap items-center gap-2">
                <AppButton
                  v-if="canManage && run.status === 'DRAFT'"
                  variant="secondary"
                  size="sm"
                  :icon="Plus"
                  @click="openZForm"
                >
                  {{ $tv("Registrar Z") }}
                </AppButton>
                <AppButton
                  v-if="canManage && run.status === 'DRAFT'"
                  variant="ghost"
                  size="sm"
                  :icon="Upload"
                  @click="openZImport"
                >
                  {{ $tv("Importar Z") }}
                </AppButton>
              </div>
            </div>

            <div class="mt-3 grid grid-cols-2 gap-2 md:grid-cols-4">
              <div class="rounded-lg bg-surface-raised/50 px-3 py-2">
                <div class="text-[10px] text-muted">{{ $tv("Total libro") }}</div>
                <div class="font-mono tabular-nums text-sm font-bold text-primary">{{ money(reconciliation.libro_total_bs) }}</div>
              </div>
              <div class="rounded-lg bg-surface-raised/50 px-3 py-2">
                <div class="text-[10px] text-muted">{{ $tv("Total Z") }}</div>
                <div class="font-mono tabular-nums text-sm font-bold text-primary">{{ money(reconciliation.z_total_bs) }}</div>
              </div>
              <div class="rounded-lg bg-surface-raised/50 px-3 py-2">
                <div class="text-[10px] text-muted">{{ $tv("Diferencia") }}</div>
                <div class="font-mono text-sm font-bold" :class="reconciliation.z_diff_bs === 0 ? 'text-success' : 'text-danger'">
                  {{ money(reconciliation.z_diff_bs) }}
                </div>
              </div>
              <div class="rounded-lg bg-surface-raised/50 px-3 py-2">
                <div class="text-[10px] text-muted">{{ $tv("Reportes Z") }}</div>
                <div class="font-mono text-sm font-bold text-primary">{{ reconciliation.z_report_count }}</div>
              </div>
            </div>

            <p
              v-if="!reconciliation.can_lock"
              class="mt-3 flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 px-3 py-2 text-[11px] leading-relaxed text-warning"
            >
              <AlertTriangle :size="14" class="mt-0.5 shrink-0" />
              <span>{{ $tv("El libro de ventas no cuadra con los Z. Revise la diferencia o solicite una excepción.") }}</span>
            </p>

            <div v-if="zReports.length" class="mt-3 overflow-hidden rounded-lg border border-line/70">
              <BaseTable
                :columns="zColumns"
                :data="zReports"
                row-key="id"
                min-width="min-w-[760px]"
                embedded
                :empty-text="$tv('Sin reportes Z')"
              >
                <template #cell-total_bs="{ row }">{{ money(row.total_bs, false) }}</template>
                <template #cell-erp_total_bs="{ row }">{{ money(row.erp_total_bs, false) }}</template>
                <template #cell-diff_bs="{ row }">
                  <span :class="Number(row.diff_bs) === 0 ? 'text-success' : 'text-danger'">{{ money(row.diff_bs, false) }}</span>
                </template>
                <template #cell-status="{ row }"><StatusBadge :status="row.status" /></template>
              </BaseTable>
            </div>
          </div>

          <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
            <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line/70 px-4 py-3">
              <div>
                <div class="text-sm font-bold text-primary">{{ bookTitle }}</div>
                <div class="mt-0.5 text-[11px] text-muted">
                  {{ selectedPeriod?.period_start }} → {{ selectedPeriod?.period_end }}
                  · {{ run.entry_count || 0 }} {{ $tv("documentos") }}
                </div>
              </div>
              <div class="text-[10px] text-muted">
                {{ $tv("Exportación provisional") }}: <span class="font-mono">{{ templateVersion }}</span>
              </div>
            </div>
            <BaseTable
              :columns="entryColumns"
              :data="entries"
              row-key="id"
              :min-width="tableMinWidth"
              :empty-text="$tv('No hay movimientos en este período')"
              :empty-description="$tv('El libro se generará como período sin actividad comercial.')"
              :row-attrs="() => ({ 'data-testid': 'accounting-entry-row' })"
            >
              <template #cell-source_date="{ row }">
                <span class="font-mono text-[11px]">{{ row.source_date || "—" }}</span>
              </template>
              <template #cell-doc_no="{ row }">
                <div class="flex items-center gap-1.5">
                  <span class="font-mono text-[11px] font-semibold">{{ row.doc_no || "—" }}</span>
                  <StatusBadge v-if="row.row_flags?.includes('CREDIT_NOTE')" type="info">
                    {{ $tv("N/C") }}
                  </StatusBadge>
                </div>
              </template>
              <template #cell-party_name="{ row }">
                <span class="block max-w-[220px] truncate" :title="row.party_name">{{ row.party_name }}</span>
              </template>
              <template #cell-base_bs="{ row }">{{ money(row.base_bs, false) }}</template>
              <template #cell-exempt_bs="{ row }">{{ money(row.exempt_bs, false) }}</template>
              <template #cell-iva_bs="{ row }">{{ money(row.iva_bs, false) }}</template>
              <template #cell-igtf_bs="{ row }">{{ money(row.igtf_bs, false) }}</template>
              <template #cell-total_bs="{ row }">{{ money(row.total_bs, false) }}</template>
              <template #cell-retencion_pct="{ row }">{{ Number(row.retencion_pct || 0).toFixed(0) }}%</template>
              <template #cell-retencion_bs="{ row }">{{ money(row.retencion_bs, false) }}</template>
              <template #cell-row_flags="{ row }">
                <div class="flex flex-wrap gap-1">
                  <StatusBadge v-for="flag in visibleFlags(row.row_flags)" :key="flag" type="gray">
                    {{ flagLabel(flag) }}
                  </StatusBadge>
                </div>
              </template>
              <template #footer="{ column }">
                <span v-if="footerValue(column)">{{ footerValue(column) }}</span>
              </template>
            </BaseTable>
          </div>

          <div v-if="isSales && voided.length" class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs">
            <div class="border-b border-line/70 px-4 py-3">
              <div class="text-sm font-bold text-primary">{{ $tv("Anuladas") }}</div>
              <p class="mt-0.5 text-[11px] text-muted">
                {{ $tv("Las anuladas no suman al libro; se conservan solo para control interno.") }}
              </p>
            </div>
            <BaseTable
              :columns="voidedColumns"
              :data="voided"
              row-key="source_id"
              min-width="min-w-[760px]"
              embedded
              :empty-text="$tv('Sin datos')"
            >
              <template #cell-total_bs="{ row }">{{ money(row.total_bs, false) }}</template>
              <template #cell-void_reason="{ row }">
                <span class="block max-w-[320px] truncate" :title="row.void_reason">{{ row.void_reason || "—" }}</span>
              </template>
            </BaseTable>
          </div>

          <div v-if="history.length > 1" class="rounded-xl border border-line/80 bg-surface p-4 shadow-xs">
            <div class="flex items-center gap-2">
              <History :size="15" class="text-accent" />
              <span class="text-sm font-bold text-primary">{{ $tv("Historial de versiones") }}</span>
            </div>
            <div class="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
              <button
                v-for="version in history"
                :key="version.id"
                type="button"
                class="flex items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left transition-colors"
                :class="version.id === run.id ? 'border-accent/40 bg-accent/5' : 'border-line/70 bg-surface-raised/30 hover:border-accent/30'"
                @click="loadVersion(version.id)"
              >
                <div class="min-w-0">
                  <div class="flex items-center gap-2">
                    <span class="font-mono text-xs font-bold text-primary">v{{ version.version }}</span>
                    <StatusBadge :status="version.status" />
                  </div>
                  <div class="mt-0.5 truncate text-[10px] text-muted">
                    {{ version.locked_by || version.generated_by || "—" }}
                    <span v-if="version.locked_at"> · {{ version.locked_at }}</span>
                  </div>
                </div>
                <span class="text-[10px] text-accent">{{ version.id === run.id ? $tv("Actual") : $tv("Ver") }}</span>
              </button>
            </div>
          </div>
        </template>
      </template>
    </template>

    <!-- Identidad fiscal -->
    <DialogShell
      v-model:visible="profileDialogVisible"
      :title="$tv('Identidad fiscal')"
      :description="$tv('Antes de generar libros, registre el RIF, la condición del contribuyente y la frecuencia de declaración.')"
      size="lg"
      :icon="Settings2"
    >
      <div class="grid grid-cols-1 gap-4 p-6 md:grid-cols-2">
        <BaseInput v-model="profileForm.legal_name" :label="$tv('Nombre legal')" />
        <BaseInput v-model="profileForm.rif" label="RIF" />
        <BaseSelect
          v-model="profileForm.taxpayer_type"
          :label="$tv('Tipo de contribuyente')"
          :options="taxpayerOptions"
          :disabled="!canManage"
        />
        <BaseSelect
          v-model="profileForm.period_frequency"
          :label="$tv('Frecuencia')"
          :options="frequencyOptions"
          :disabled="!canManage || profileForm.taxpayer_type === 'SPE'"
        />
        <BaseInput v-model="profileForm.tax_start_date" type="date" :label="$tv('Inicio de actividad')" />
        <BaseInput
          v-model="profileForm.spe_valid_until"
          type="date"
          :label="$tv('Vigencia SPE')"
          :disabled="profileForm.taxpayer_type !== 'SPE'"
        />
        <BaseInput
          v-model="profileForm.default_aliquot"
          type="number"
          :label="$tv('Alícuota IVA por defecto')"
        />
      </div>
      <p class="px-6 pb-4 text-[11px] leading-relaxed text-muted">
        {{ $tv("La frecuencia no se deduce del RIF. Si no conoce la condición SPE, déjela en No definido.") }}
      </p>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="profileDialogVisible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          :loading="actionLoading === 'profile'"
          :disabled="!canManage"
          @click="saveProfile"
        >
          {{ $tv("Guardar identidad") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Bloqueo -->
    <DialogShell
      v-model:visible="lockDialogVisible"
      :title="$tv('Confirmar bloqueo')"
      :description="$tv('Al bloquear, el libro queda inmutable. Para corregirlo después deberá reemitir.')"
      size="md"
      :icon="Lock"
    >
      <div class="space-y-4 p-6">
        <div class="rounded-lg bg-surface-raised/50 p-3 text-xs">
          <div class="flex items-center justify-between gap-3">
            <span class="text-muted">{{ $tv("Libro") }}</span>
            <span class="font-semibold text-primary">{{ bookTitle }} · v{{ run?.version }}</span>
          </div>
          <div class="mt-1 flex items-center justify-between gap-3">
            <span class="text-muted">{{ $tv("Total del libro") }}</span>
            <span class="font-mono tabular-nums font-bold text-primary">{{ money(run?.total_bs) }}</span>
          </div>
        </div>

        <div v-if="requiresZException" class="space-y-3 rounded-lg border border-warning/30 bg-warning/5 p-3">
          <p class="flex items-start gap-2 text-[11px] leading-relaxed text-warning">
            <AlertTriangle :size="14" class="mt-0.5 shrink-0" />
            <span>{{ $tv("El libro de ventas no cuadra con los Z. Revise la diferencia o solicite una excepción.") }}</span>
          </p>
          <label class="flex items-start gap-2 text-xs font-semibold text-primary">
            <input v-model="lockForm.allow_z_exception" type="checkbox" class="mt-0.5 rounded border-line-strong text-accent focus:ring-0" />
            <span>{{ $tv("Permitir bloqueo con diferencia Z") }}</span>
          </label>
          <BaseInput
            v-if="lockForm.allow_z_exception"
            v-model="lockForm.z_exception_reason"
            :label="$tv('Motivo de la excepción')"
            :placeholder="$tv('Indique el motivo')"
          />
          <p class="text-[10px] leading-relaxed text-muted">
            {{ $tv("La excepción queda en las notas del libro y en auditoría.") }}
          </p>
        </div>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="lockDialogVisible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          :loading="actionLoading === 'lock'"
          :disabled="!canConfirmLock"
          @click="confirmLock"
        >
          {{ $tv("Bloquear libro") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Reemisión -->
    <DialogShell
      v-model:visible="reissueDialogVisible"
      :title="$tv('Reemitir libro')"
      :description="$tv('La versión bloqueada queda como historial y se genera un nuevo borrador.')"
      size="md"
      :icon="RotateCcw"
    >
      <div class="space-y-4 p-6">
        <BaseInput
          v-model="reissueReason"
          :label="$tv('Motivo de la reemisión')"
          :placeholder="$tv('Explique por qué se reemplaza la versión bloqueada.')"
        />
      </div>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="reissueDialogVisible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          :loading="actionLoading === 'reissue'"
          :disabled="!reissueReason.trim()"
          @click="confirmReissue"
        >
          {{ $tv("Reemitir") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Exportación -->
    <DialogShell
      v-model:visible="exportDialogVisible"
      :title="$tv('Exportar')"
      :description="$tv('La plantilla oficial aún no está congelada. Todo sale marcado BORRADOR.')"
      size="sm"
      :icon="Download"
    >
      <div class="grid grid-cols-1 gap-2 p-6">
        <AppButton
          v-for="format in exportFormats"
          :key="format.value"
          variant="secondary"
          size="md"
          block
          :loading="actionLoading === 'export-' + format.value"
          :icon="FileText"
          :data-testid="'accounting-export-' + format.value"
          @click="downloadExport(format.value)"
        >
          {{ format.label }}
        </AppButton>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="exportDialogVisible = false">
          {{ $tv("Cerrar") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Z manual -->
    <DialogShell
      v-model:visible="zDialogVisible"
      :title="$tv('Registrar Z')"
      :description="$tv('Los Z se usan solo para conciliar el Libro de Ventas; no son una segunda fuente de ventas.')"
      size="lg"
      :icon="Plus"
    >
      <div class="grid grid-cols-1 gap-4 p-6 md:grid-cols-2">
        <BaseSelect v-model="zForm.terminal_id" :label="$tv('Terminal')" :options="terminalOptions" :placeholder="$tv('Seleccione el terminal')" searchable />
        <BaseInput v-model="zForm.z_no" :label="$tv('N° Z')" />
        <BaseInput v-model="zForm.date" type="date" :label="$tv('Fecha')" />
        <BaseInput v-model="zForm.time" type="time" :label="$tv('Hora')" />
        <BaseInput v-model="zForm.invoice_from" :label="$tv('Factura desde')" />
        <BaseInput v-model="zForm.invoice_to" :label="$tv('Factura hasta')" />
        <BaseInput v-model="zForm.invoice_count" type="number" :label="$tv('Cantidad facturas')" />
        <BaseSelect v-model="zForm.status" :label="$tv('Estado')" :options="zStatusOptions" />
        <BaseInput v-model="zForm.base_bs" type="number" :label="$tv('Base imponible')" />
        <BaseInput v-model="zForm.exempt_bs" type="number" :label="$tv('Exento')" />
        <BaseInput v-model="zForm.tax_bs" type="number" :label="$tv('IVA')" />
        <BaseInput v-model="zForm.igtf_bs" type="number" label="IGTF" />
        <BaseInput v-model="zForm.total_bs" type="number" :label="$tv('Total')" />
      </div>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="zDialogVisible = false">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="md" :loading="actionLoading === 'z-save'" @click="saveZ">
          {{ $tv("Guardar Z") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Z import -->
    <DialogShell
      v-model:visible="zImportDialogVisible"
      :title="$tv('Importar Z')"
      :description="$tv('Importar CSV / XLS / XLSX')"
      size="md"
      :icon="Upload"
    >
      <div class="space-y-4 p-6">
        <BaseSelect v-model="zImportTerminalId" :label="$tv('Terminal')" :options="terminalOptions" :placeholder="$tv('Todos los terminales')" clearable searchable />
        <label class="block">
          <span class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv("Archivo") }}</span>
          <input
            type="file"
            accept=".csv,.txt,.xlsx"
            class="block w-full cursor-pointer rounded-md border border-line bg-surface-raised px-3 py-2 text-xs text-secondary file:mr-3 file:rounded file:border-0 file:bg-accent/10 file:px-2 file:py-1 file:text-xs file:font-semibold file:text-accent"
            @change="onZFile"
          />
        </label>
        <div v-if="zImportErrors.length" class="max-h-40 overflow-y-auto rounded-lg border border-danger/30 bg-danger/5 p-3 text-[11px] text-danger">
          <div v-for="err in zImportErrors" :key="err.row + err.code" class="py-0.5">
            {{ $tv("Fila") }} {{ err.row }}: {{ err.message }}
          </div>
        </div>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="zImportDialogVisible = false">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="md" :loading="actionLoading === 'z-import'" :disabled="!zFile" @click="importZ">
          {{ $tv("Importar") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Retención manual -->
    <DialogShell
      v-model:visible="withholdingDialogVisible"
      :title="$tv('Registrar retención')"
      :description="$tv('El comprobante queda asociado al período seleccionado y se usa en el resumen de IVA.')"
      size="lg"
      :icon="Plus"
    >
      <div class="grid grid-cols-1 gap-4 p-6 md:grid-cols-2">
        <BaseSelect v-model="withholdingForm.direction" :label="$tv('Dirección')" :options="withholdingDirectionOptions" />
        <BaseSelect v-model="withholdingForm.status" :label="$tv('Estado')" :options="withholdingStatusOptions" />
        <BaseInput v-model="withholdingForm.agent_rif" label="RIF agente" />
        <BaseInput v-model="withholdingForm.agent_name" :label="$tv('Nombre del agente')" />
        <BaseInput v-model="withholdingForm.subject_rif" label="RIF sujeto" />
        <BaseInput v-model="withholdingForm.subject_name" :label="$tv('Nombre del sujeto')" />
        <BaseInput v-model="withholdingForm.certificate_no" :label="$tv('N° comprobante')" />
        <BaseInput v-model="withholdingForm.certificate_date" type="date" :label="$tv('Fecha del comprobante')" />
        <BaseInput v-model="withholdingForm.base_bs" type="number" :label="$tv('Base imponible')" />
        <BaseInput v-model="withholdingForm.iva_bs" type="number" :label="$tv('IVA')" />
        <BaseInput v-model="withholdingForm.retencion_pct" type="number" :label="$tv('Retención %')" />
        <BaseInput v-model="withholdingForm.retencion_bs" type="number" :label="$tv('Retención Bs')" :placeholder="withholdingAutoAmount" />
        <BaseInput v-model="withholdingForm.period_start" type="date" :label="$tv('Período desde')" />
        <BaseInput v-model="withholdingForm.period_end" type="date" :label="$tv('Período hasta')" />
      </div>
      <p class="px-6 pb-4 text-[11px] leading-relaxed text-muted">
        {{ $tv("Si deja la retención en Bs vacía, se calcula con IVA × porcentaje.") }}
      </p>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="withholdingDialogVisible = false">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="md" :loading="actionLoading === 'withholding-save'" @click="saveWithholding">
          {{ $tv("Guardar") }}
        </AppButton>
      </template>
    </DialogShell>

    <!-- Retención import -->
    <DialogShell
      v-model:visible="withholdingImportVisible"
      :title="$tv('Importar retenciones')"
      :description="$tv('CSV, XLS o XLSX con comprobantes de retención del período.')"
      size="md"
      :icon="Upload"
    >
      <div class="space-y-4 p-6">
        <BaseSelect
          v-model="withholdingImportDirection"
          :label="$tv('Dirección por defecto')"
          :options="withholdingImportDirectionOptions"
        />
        <label class="block">
          <span class="mb-1.5 block text-xs font-semibold text-secondary">{{ $tv("Archivo") }}</span>
          <input
            :key="withholdingImportKey"
            type="file"
            accept=".csv,.xls,.xlsx,.xlsm"
            class="block w-full cursor-pointer rounded-md border border-line bg-surface-raised px-3 py-2 text-xs text-secondary file:mr-3 file:rounded file:border-0 file:bg-accent/10 file:px-2 file:py-1 file:text-xs file:font-semibold file:text-accent"
            @change="onWithholdingFile"
          />
        </label>
        <div v-if="withholdingImportErrors.length" class="max-h-48 overflow-y-auto rounded-lg border border-danger/30 bg-danger/5 p-3 text-[11px] text-danger">
          <div v-for="err in withholdingImportErrors" :key="err.row + err.code" class="py-0.5">
            {{ $tv("Fila") }} {{ err.row }}: {{ err.message }}
          </div>
        </div>
        <p class="text-[10px] leading-relaxed text-muted">
          {{ $tv("La importación valida todo el archivo antes de escribir. Si una fila falla, no se guarda ninguna.") }}
        </p>
      </div>
      <template #footer>
        <AppButton variant="secondary" size="md" @click="withholdingImportVisible = false">{{ $tv("Cancelar") }}</AppButton>
        <AppButton
          variant="primary"
          size="md"
          :loading="actionLoading === 'withholding-import'"
          :disabled="!withholdingFile"
          @click="importWithholdingsFile"
        >
          {{ $tv("Importar") }}
        </AppButton>
      </template>
    </DialogShell>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import {
  AlertTriangle,
  BookOpenCheck,
  Download,
  FileText,
  History,
  Lock,
  Plus,
  RotateCcw,
  Settings2,
  Upload,
} from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { apiDownload } from "../utils/download";
import { formatBsAmount } from "../utils/money";
import { useI18n, localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import PageHeader from "./ui/PageHeader.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import AppEmptyState from "./ui/AppEmptyState.vue";
import StatusBadge from "./ui/StatusBadge.vue";
import DialogShell from "./ui/DialogShell.vue";

const { hasPermission } = usePermissions();
const { showToast } = useNotifications();

const canManage = computed(() => hasPermission("accounting:manage"));
const canReissue = computed(() => hasPermission("accounting:reissue"));
const canExport = computed(() => hasPermission("accounting:export"));

const loading = ref(true);
const loadError = ref("");
const actionLoading = ref("");
const profile = ref(null);
const periods = ref([]);
const selectedPeriodKey = ref("");
const activeBook = ref("SALES");
const runs = ref([]);
const runDetail = ref(null);
const vatSummary = ref(null);
const terminals = ref([]);

const profileDialogVisible = ref(false);
const lockDialogVisible = ref(false);
const reissueDialogVisible = ref(false);
const exportDialogVisible = ref(false);
const zDialogVisible = ref(false);
const zImportDialogVisible = ref(false);
const zImportErrors = ref([]);
const zFile = ref(null);
const zImportTerminalId = ref(null);
const reissueReason = ref("");

const withholdings = ref([]);
const withholdingTotalsData = ref(null);
const withholdingLoading = ref(false);
const withholdingFilter = ref("ALL");
const withholdingDialogVisible = ref(false);
const withholdingImportVisible = ref(false);
const withholdingImportKey = ref(0);
const withholdingFile = ref(null);
const withholdingImportDirection = ref("ALL");
const withholdingImportErrors = ref([]);

const profileForm = reactive({
  legal_name: "",
  rif: "",
  taxpayer_type: "UNKNOWN",
  period_frequency: "",
  tax_start_date: "",
  spe_valid_until: "",
  default_aliquot: 16,
  status: "ACTIVE",
});

const lockForm = reactive({
  allow_z_exception: false,
  z_exception_reason: "",
});

const withholdingForm = reactive({
  direction: "PURCHASES",
  status: "RECEIVED",
  agent_rif: "",
  agent_name: "",
  subject_rif: "",
  subject_name: "",
  certificate_no: "",
  certificate_date: "",
  base_bs: 0,
  iva_bs: 0,
  retencion_pct: 75,
  retencion_bs: "",
  period_start: "",
  period_end: "",
});

const zForm = reactive({
  terminal_id: null,
  z_no: "",
  date: "",
  time: "23:59",
  invoice_from: "",
  invoice_to: "",
  invoice_count: 0,
  base_bs: 0,
  exempt_bs: 0,
  tax_bs: 0,
  igtf_bs: 0,
  total_bs: 0,
  status: "CLOSED",
});

const templateVersion = "PROVISIONAL-2026-12-08";

const bookItems = computed(() => [
  { value: "SALES", label: localize("Libro de Ventas"), testId: "accounting-book-tab-sales" },
  { value: "PURCHASES", label: localize("Libro de Compras"), testId: "accounting-book-tab-purchases" },
  { value: "VAT", label: localize("Resumen de IVA"), testId: "accounting-book-tab-vat" },
]);

const taxpayerOptions = computed(() => [
  { value: "UNKNOWN", label: localize("No definido") },
  { value: "ORDINARY", label: localize("Ordinario") },
  { value: "SPE", label: localize("Especial (SPE)") },
  { value: "STATE", label: localize("Ente público") },
  { value: "PRECIOUS_METALS", label: localize("Metales preciosos") },
]);

const frequencyOptions = computed(() => [
  { value: "MONTHLY", label: localize("Mensual") },
  { value: "BIWEEKLY", label: localize("Quincenal") },
]);

const zStatusOptions = computed(() => [
  { value: "CLOSED", label: "CERRADO" },
  { value: "ISSUED", label: "EMITIDO" },
  { value: "RECONCILED", label: "CONCILIADO" },
]);

const withholdingFilterItems = computed(() => [
  { value: "ALL", label: localize("Todas"), testId: "withholdings-filter-all" },
  { value: "PURCHASES", label: localize("Compras"), testId: "withholdings-filter-purchases" },
  { value: "SALES", label: localize("Ventas"), testId: "withholdings-filter-sales" },
]);

const withholdingDirectionOptions = computed(() => [
  { value: "PURCHASES", label: localize("Compra") },
  { value: "SALES", label: localize("Venta") },
]);

const withholdingStatusOptions = computed(() => [
  { value: "PENDING", label: localize("Pendiente") },
  { value: "RECEIVED", label: localize("Recibido") },
  { value: "ISSUED", label: localize("Emitido") },
  { value: "VOID", label: localize("Anulado") },
]);

const withholdingImportDirectionOptions = computed(() => [
  { value: "ALL", label: localize("Según el archivo") },
  ...withholdingDirectionOptions.value,
]);

const periodOptions = computed(() =>
  periods.value.map((period) => ({
    value: `${period.period_start}|${period.period_end}`,
    label: `${period.label} · ${period.period_start} → ${period.period_end}`,
  })),
);

const selectedPeriod = computed(
  () => periods.value.find((p) => `${p.period_start}|${p.period_end}` === selectedPeriodKey.value) || null,
);

const needsFrequency = computed(() => !periods.value.length && !profile.value?.period_frequency);

const run = computed(() => runDetail.value?.run || null);
const entries = computed(() => runDetail.value?.entries || []);
const reconciliation = computed(() => runDetail.value?.reconciliation || null);
const zReports = computed(() => runDetail.value?.z_reports || []);
const voided = computed(() => runDetail.value?.voided || []);
const history = computed(() => runDetail.value?.history || []);
const isSales = computed(() => run.value?.book === "SALES");
const bookTitle = computed(() => {
  if (activeBook.value === "VAT") return localize("Resumen de IVA");
  return activeBook.value === "PURCHASES" ? localize("Libro de Compras") : localize("Libro de Ventas");
});

const summaryCards = computed(() => [
  { key: "base", label: localize("Base imponible"), value: run.value?.base_bs },
  { key: "exempt", label: localize("Exento"), value: run.value?.exempt_bs },
  { key: "iva", label: localize("IVA"), value: run.value?.iva_bs },
  { key: "igtf", label: localize("IGTF"), value: run.value?.igtf_bs },
  { key: "ret", label: localize("Retención"), value: run.value?.retencion_bs },
  { key: "total", label: localize("Total"), value: run.value?.total_bs },
]);

const vatCards = computed(() => [
  { key: "sales-iva", label: localize("IVA ventas"), value: vatSummary.value?.sales?.iva_bs, hint: localize("Libro de Ventas") },
  { key: "purchases-iva", label: localize("IVA compras"), value: vatSummary.value?.purchases?.iva_bs, hint: localize("Libro de Compras") },
  { key: "iva-pay", label: localize("IVA por pagar"), value: vatSummary.value?.iva_por_pagar_bs, hint: localize("Ventas menos compras") },
  { key: "ret-net", label: localize("Retención neta"), value: vatSummary.value?.retencion_neta_bs, hint: localize("Compras menos ventas") },
]);

const entryColumns = computed(() => [
  { key: "source_date", label: localize("Fecha"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap" },
  { key: "doc_no", label: localize("Documento"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap" },
  { key: "control_no", label: localize("N° control"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "party_name", label: localize("Razón social"), headerClass: "px-2", cellClass: "px-2" },
  { key: "party_rif", label: "RIF", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "base_bs", label: localize("Base imponible"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "exempt_bs", label: localize("Exento"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "iva_bs", label: localize("IVA"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "igtf_bs", label: localize("IGTF"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "total_bs", label: localize("Total incl. IVA"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono tabular-nums text-[11px]" },
  { key: "retencion_pct", label: localize("Retención %"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "retencion_bs", label: localize("Retención Bs"), align: "right", headerClass: "px-2 whitespace-nowrap", cellClass: "px-2 whitespace-nowrap font-mono text-[11px]" },
  { key: "row_flags", label: localize("Alertas"), headerClass: "px-2 whitespace-nowrap", cellClass: "px-2" },
]);

const withholdingColumns = computed(() => [
  { key: "certificate_no", label: localize("Comprobante"), headerClass: "px-3 whitespace-nowrap" },
  { key: "certificate_date", label: localize("Fecha"), headerClass: "px-3 whitespace-nowrap", cellClass: "px-3 whitespace-nowrap font-mono text-[11px]" },
  { key: "direction", label: localize("Dirección"), headerClass: "px-3 whitespace-nowrap" },
  { key: "subject_name", label: localize("Sujeto"), headerClass: "px-3" },
  { key: "base_bs", label: localize("Base imponible"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "iva_bs", label: localize("IVA"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "retencion_pct", label: localize("Retención %"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "retencion_bs", label: localize("Retención Bs"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "period", label: localize("Período"), headerClass: "px-3 whitespace-nowrap" },
  { key: "source_channel", label: localize("Origen"), headerClass: "px-3 whitespace-nowrap" },
  { key: "status", label: localize("Estado"), headerClass: "px-3 whitespace-nowrap" },
]);

const zColumns = computed(() => [
  { key: "z_no", label: localize("N° Z"), headerClass: "px-3" },
  { key: "business_date", label: localize("Fecha"), headerClass: "px-3 whitespace-nowrap" },
  { key: "total_bs", label: localize("Total Z"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "erp_total_bs", label: "ERP", align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "diff_bs", label: localize("Diferencia"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "status", label: localize("Estado"), headerClass: "px-3 whitespace-nowrap" },
]);

const voidedColumns = computed(() => [
  { key: "doc_no", label: localize("Documento"), headerClass: "px-3" },
  { key: "control_no", label: localize("N° control"), headerClass: "px-3 whitespace-nowrap" },
  { key: "party_name", label: localize("Razón social"), headerClass: "px-3" },
  { key: "total_bs", label: localize("Total incl. IVA"), align: "right", headerClass: "px-3 whitespace-nowrap" },
  { key: "void_reason", label: localize("Motivo"), headerClass: "px-3" },
]);

const tableMinWidth = computed(() => "min-w-[1480px]");

const withholdingTotals = computed(() => {
  if (withholdingTotalsData.value) return withholdingTotalsData.value;
  const active = withholdings.value.filter((row) => row.status !== "VOID");
  const purchases = active
    .filter((row) => row.direction === "PURCHASES")
    .reduce((sum, row) => sum + Number(row.retencion_bs || 0), 0);
  const sales = active
    .filter((row) => row.direction === "SALES")
    .reduce((sum, row) => sum + Number(row.retencion_bs || 0), 0);
  return { purchases, sales, net: purchases - sales };
});

const withholdingAutoAmount = computed(() => {
  const iva = Number(withholdingForm.iva_bs || 0);
  const pct = Number(withholdingForm.retencion_pct || 0);
  if (!iva || !pct) return localize("Calculado automáticamente");
  return money((iva * pct) / 100, false);
});

const exportFormats = computed(() => [
  { value: "pdf", label: localize("Exportar PDF") },
  { value: "txt", label: localize("Exportar TXT") },
  { value: "xml", label: localize("Exportar XML") },
]);

const terminalOptions = computed(() =>
  terminals.value.map((terminal) => ({
    value: terminal.id,
    label: `${terminal.code} · ${terminal.name}`,
  })),
);

const requiresZException = computed(
  () => isSales.value && reconciliation.value && !reconciliation.value.can_lock,
);
const canConfirmLock = computed(
  () =>
    !requiresZException.value ||
    (lockForm.allow_z_exception && lockForm.z_exception_reason.trim().length > 0),
);

const TAXPAYER_LABELS = {
  UNKNOWN: "No definido",
  ORDINARY: "Ordinario",
  SPE: "Especial (SPE)",
  STATE: "Ente público",
  PRECIOUS_METALS: "Metales preciosos",
};
const FREQUENCY_LABELS = { MONTHLY: "Mensual", BIWEEKLY: "Quincenal" };
const FLAG_LABELS = {
  CREDIT_NOTE: "Nota de crédito",
  RETENCION_75: "Retención 75%",
  RETENCION_100: "Retención 100%",
  RETENCION_REVERSED: "Reverso de retención",
  RETENCION_STANDARD: "Retención estándar",
  RETENCION_FORM_DEFECT: "Forma defectuosa",
  RETENCION_STORED: "Retención guardada",
  RETENCION_STORED_MISMATCH: "Retención no coincide",
  CREDIT_NOTE_PARENT_MISSING: "Original no encontrada",
  EXEMPT: "Exento",
  EXEMPT_WITH_IVA: "Exento con IVA",
  RIF_MISSING: "RIF inválido",
  RIF_INVALID: "RIF inválido",
  CONTROL_MISSING: "Falta control",
  INVOICE_NO_MISSING: "Falta factura",
  IVA_MISSING: "Sin IVA separado",
  RATE_MISSING: "Sin tasa BCV",
  TOTAL_MISMATCH: "Total no cuadra",
  PURCHASE_WITHHOLDING_IDENTITY_UNKNOWN: "Identidad fiscal desconocida",
};

function money(value, withSymbol = true) {
  return formatBsAmount(Number(value || 0), { withSymbol });
}

function taxpayerLabel(value) {
  return localize(TAXPAYER_LABELS[value] || value || "No definido");
}

function frequencyLabel(value) {
  return localize(FREQUENCY_LABELS[value] || value || "");
}

function statusFlagLabel(value) {
  const map = {
    OK: "Normal",
    NO_HUBO_ACTIVIDAD: "Sin actividad",
    Z_DIFF_EXCEPTION: "Diferencia Z aprobada",
  };
  return localize(map[value] || value);
}

function flagLabel(flag) {
  if (!flag || flag.startsWith("PARENT_DOCUMENT_ID:")) return "";
  return localize(FLAG_LABELS[flag] || flag.replaceAll("_", " ").toLowerCase());
}

function visibleFlags(flags = []) {
  return (flags || []).filter((flag) => flag && !flag.startsWith("PARENT_DOCUMENT_ID:")).slice(0, 4);
}

function footerValue(column) {
  if (!run.value) return "";
  const map = {
    doc_no: localize("Total del libro"),
    base_bs: money(run.value.base_bs, false),
    exempt_bs: money(run.value.exempt_bs, false),
    iva_bs: money(run.value.iva_bs, false),
    igtf_bs: money(run.value.igtf_bs, false),
    total_bs: money(run.value.total_bs, false),
    retencion_bs: money(run.value.retencion_bs, false),
  };
  return map[column] || "";
}

async function requestJson(url, options = {}) {
  const response = await apiFetch(url, options);
  if (!response.ok) {
    throw new Error(await readApiError(response));
  }
  return response.json();
}

function applyDetail(detail) {
  runDetail.value = detail;
  if (detail?.run?.book) activeBook.value = detail.run.book;
}

async function loadProfile() {
  const data = await requestJson("/api/accounting/tax-profile");
  profile.value = data.profile || null;
}

async function loadPeriods() {
  if (!profile.value) {
    periods.value = [];
    selectedPeriodKey.value = "";
    return;
  }
  const data = await requestJson("/api/accounting/tax-periods");
  profile.value = data.profile || profile.value;
  periods.value = data.periods || [];
  if (!periods.value.length) {
    selectedPeriodKey.value = "";
    return;
  }
  const stillExists = periods.value.some(
    (p) => `${p.period_start}|${p.period_end}` === selectedPeriodKey.value,
  );
  if (!stillExists) {
    selectedPeriodKey.value = `${periods.value[0].period_start}|${periods.value[0].period_end}`;
  }
}

async function loadTerminals() {
  try {
    const data = await requestJson("/api/accounting/fiscal-terminals");
    terminals.value = data.items || [];
  } catch (_) {
    terminals.value = [];
  }
}

async function loadWithholdings() {
  const period = selectedPeriod.value;
  if (!period) {
    withholdings.value = [];
    withholdingTotalsData.value = null;
    return;
  }
  withholdingLoading.value = true;
  try {
    const direction = withholdingFilter.value === "ALL" ? "" : `&direction=${withholdingFilter.value}`;
    const data = await requestJson(
      `/api/accounting/withholdings?period_start=${period.period_start}&period_end=${period.period_end}${direction}&limit=200`,
    );
    withholdings.value = data.items || [];
    withholdingTotalsData.value = data.totals || null;
  } catch (_) {
    withholdings.value = [];
    withholdingTotalsData.value = null;
  } finally {
    withholdingLoading.value = false;
  }
}

async function loadPeriodData() {
  if (!profile.value || !selectedPeriod.value) {
    runDetail.value = null;
    runs.value = [];
    vatSummary.value = null;
    withholdings.value = [];
    return;
  }
  loadError.value = "";
  const period = selectedPeriod.value;
  try {
    if (activeBook.value === "VAT") {
      const data = await requestJson(
        `/api/accounting/vat-summary?period_start=${period.period_start}&period_end=${period.period_end}`,
      );
      vatSummary.value = data.summary || null;
      runDetail.value = null;
      runs.value = [];
      await loadWithholdings();
      return;
    }
    const data = await requestJson(
      `/api/accounting/tax-books?book=${activeBook.value}&period_start=${period.period_start}&period_end=${period.period_end}`,
    );
    runs.value = data.runs || [];
    if (!runs.value.length) {
      runDetail.value = null;
      return;
    }
    const detail = await requestJson(`/api/accounting/tax-books/${runs.value[0].id}`);
    applyDetail(detail);
  } catch (err) {
    loadError.value = err.message || localize("Error al cargar");
    runDetail.value = null;
  }
}

async function loadInitial() {
  loading.value = true;
  loadError.value = "";
  try {
    await loadProfile();
    await loadPeriods();
    await loadTerminals();
    await loadPeriodData();
  } catch (err) {
    loadError.value = err.message || localize("Error al cargar");
  } finally {
    loading.value = false;
  }
}

function selectPeriod(value) {
  selectedPeriodKey.value = value || "";
  loadPeriodData();
}

function selectBook(value) {
  if (activeBook.value === value) return;
  activeBook.value = value;
  runDetail.value = null;
  runListReset();
  loadPeriodData();
}

function selectWithholdingFilter(value) {
  withholdingFilter.value = value;
  loadWithholdings();
}

function runListReset() {
  runs.value = [];
  vatSummary.value = null;
}

async function loadVersion(id) {
  if (!id || id === run.value?.id) return;
  try {
    const detail = await requestJson(`/api/accounting/tax-books/${id}`);
    applyDetail(detail);
  } catch (err) {
    showToast(err.message || localize("Error al cargar"), "error");
  }
}

function openProfile() {
  profileForm.legal_name = profile.value?.legal_name || "";
  profileForm.rif = profile.value?.rif || "";
  profileForm.taxpayer_type = profile.value?.taxpayer_type || "UNKNOWN";
  profileForm.period_frequency = profile.value?.period_frequency || "";
  profileForm.tax_start_date = profile.value?.tax_start_date || "";
  profileForm.spe_valid_until = profile.value?.spe_valid_until || "";
  profileForm.default_aliquot = profile.value?.default_aliquot ?? 16;
  profileForm.status = profile.value?.status || "ACTIVE";
  profileDialogVisible.value = true;
}

async function saveProfile() {
  if (!canManage.value) return;
  actionLoading.value = "profile";
  try {
    const payload = {
      legal_name: profileForm.legal_name.trim(),
      rif: profileForm.rif.trim(),
      taxpayer_type: profileForm.taxpayer_type,
      period_frequency: profileForm.taxpayer_type === "SPE"
        ? "BIWEEKLY"
        : profileForm.period_frequency || null,
      tax_start_date: profileForm.tax_start_date || null,
      spe_valid_until: profileForm.spe_valid_until || null,
      default_aliquot: Number(profileForm.default_aliquot || 16),
      status: profileForm.status,
    };
    const data = await requestJson("/api/accounting/tax-profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    profile.value = data.profile;
    profileDialogVisible.value = false;
    showToast(localize("Identidad fiscal guardada"));
    await loadPeriods();
    await loadPeriodData();
  } catch (err) {
    showToast(err.message || localize("No se pudo guardar"), "error");
  } finally {
    actionLoading.value = "";
  }
}

async function generateBook() {
  if (!canManage.value || !selectedPeriod.value || activeBook.value === "VAT") return;
  actionLoading.value = "generate";
  try {
    const data = await requestJson("/api/accounting/tax-books", {
      method: "POST",
      body: JSON.stringify({
        book: activeBook.value,
        period_start: selectedPeriod.value.period_start,
        period_end: selectedPeriod.value.period_end,
      }),
    });
    applyDetail(data);
    showToast(localize("Libro generado"));
  } catch (err) {
    showToast(err.message || localize("No se pudo generar"), "error");
    await loadPeriodData();
  } finally {
    actionLoading.value = "";
  }
}

function openLock() {
  lockForm.allow_z_exception = false;
  lockForm.z_exception_reason = "";
  lockDialogVisible.value = true;
}

async function confirmLock() {
  if (!run.value || !canConfirmLock.value) return;
  actionLoading.value = "lock";
  try {
    const data = await requestJson(`/api/accounting/tax-books/${run.value.id}/lock`, {
      method: "POST",
      body: JSON.stringify({
        allow_z_exception: lockForm.allow_z_exception,
        z_exception_reason: lockForm.z_exception_reason.trim() || null,
      }),
    });
    applyDetail(data);
    lockDialogVisible.value = false;
    showToast(localize("Libro bloqueado"));
  } catch (err) {
    showToast(err.message || localize("No se pudo bloquear"), "error");
    if (run.value) {
      try {
        const detail = await requestJson(`/api/accounting/tax-books/${run.value.id}`);
        applyDetail(detail);
      } catch (_) {}
    }
  } finally {
    actionLoading.value = "";
  }
}

function openReissue() {
  reissueReason.value = "";
  reissueDialogVisible.value = true;
}

async function confirmReissue() {
  if (!run.value || !reissueReason.value.trim()) return;
  actionLoading.value = "reissue";
  try {
    const data = await requestJson(`/api/accounting/tax-books/${run.value.id}/reissue`, {
      method: "POST",
      body: JSON.stringify({ reason: reissueReason.value.trim() }),
    });
    applyDetail(data);
    reissueDialogVisible.value = false;
    showToast(localize("Libro reemitido"));
  } catch (err) {
    showToast(err.message || localize("No se pudo reemitir"), "error");
  } finally {
    actionLoading.value = "";
  }
}

async function downloadExport(format) {
  if (!run.value) return;
  actionLoading.value = `export-${format}`;
  try {
    const ok = await apiDownload(
      `/api/accounting/tax-books/${run.value.id}/export?format=${format}`,
      `Libro_${run.value.book}_${format}.${format}`,
    );
    if (ok) {
      exportDialogVisible.value = false;
      showToast(localize("Exportación generada"));
    }
  } finally {
    actionLoading.value = "";
  }
}

function resetZForm() {
  const period = selectedPeriod.value;
  zForm.terminal_id = terminals.value.find((t) => t.is_default)?.id || terminals.value[0]?.id || null;
  zForm.z_no = "";
  zForm.date = period?.period_end || new Date().toISOString().slice(0, 10);
  zForm.time = "23:59";
  zForm.invoice_from = "";
  zForm.invoice_to = "";
  zForm.invoice_count = 0;
  zForm.base_bs = 0;
  zForm.exempt_bs = 0;
  zForm.tax_bs = 0;
  zForm.igtf_bs = 0;
  zForm.total_bs = 0;
  zForm.status = "CLOSED";
}

function openZForm() {
  resetZForm();
  zDialogVisible.value = true;
}

async function saveZ() {
  if (!zForm.z_no.trim()) {
    showToast(localize("Indique el número Z"), "error");
    return;
  }
  if (!zForm.date) {
    showToast(localize("Indique la fecha"), "error");
    return;
  }
  actionLoading.value = "z-save";
  try {
    const data = await requestJson("/api/accounting/z-reports", {
      method: "POST",
      body: JSON.stringify({
        terminal_id: zForm.terminal_id || null,
        z_no: zForm.z_no.trim(),
        business_date: `${zForm.date}T${zForm.time || "23:59"}:00`,
        invoice_from: zForm.invoice_from.trim() || null,
        invoice_to: zForm.invoice_to.trim() || null,
        invoice_count: Number(zForm.invoice_count || 0),
        base_bs: Number(zForm.base_bs || 0),
        exempt_bs: Number(zForm.exempt_bs || 0),
        tax_bs: Number(zForm.tax_bs || 0),
        igtf_bs: Number(zForm.igtf_bs || 0),
        total_bs: Number(zForm.total_bs || 0),
        status: zForm.status,
      }),
    });
    zDialogVisible.value = false;
    showToast(data.created ? localize("Z registrado") : localize("Z ya existía"));
    await loadPeriodData();
  } catch (err) {
    showToast(err.message || localize("No se pudo registrar el Z"), "error");
  } finally {
    actionLoading.value = "";
  }
}

function openZImport() {
  zImportErrors.value = [];
  zFile.value = null;
  zImportTerminalId.value = terminals.value.find((t) => t.is_default)?.id || null;
  zImportDialogVisible.value = true;
}

function onZFile(event) {
  zFile.value = event.target.files?.[0] || null;
}

async function importZ() {
  if (!zFile.value) return;
  actionLoading.value = "z-import";
  zImportErrors.value = [];
  try {
    const form = new FormData();
    form.append("file", zFile.value);
    if (zImportTerminalId.value) {
      form.append("terminal_id", String(zImportTerminalId.value));
    }
    const response = await apiFetch("/api/accounting/z-reports/import", {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      throw new Error(await readApiError(response));
    }
    const data = await response.json();
    if (data.status === "error") {
      zImportErrors.value = data.errors || [];
      showToast(localize("No se pudo importar el Z"), "error");
      return;
    }
    zImportDialogVisible.value = false;
    showToast(localize("Z importado"));
    await loadPeriodData();
  } catch (err) {
    showToast(err.message || localize("No se pudo importar el Z"), "error");
  } finally {
    actionLoading.value = "";
  }
}

function withholdingSourceLabel(value) {
  const map = {
    MANUAL: "Manual",
    IMPORT: "Importado",
    INTEGRATION: "Integración",
  };
  return localize(map[value] || value || "—");
}

function optionalNumber(value) {
  if (value === "" || value === null || value === undefined) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function resetWithholdingForm() {
  const period = selectedPeriod.value;
  withholdingForm.direction = "PURCHASES";
  withholdingForm.status = "RECEIVED";
  withholdingForm.agent_rif = profile.value?.rif || "";
  withholdingForm.agent_name = profile.value?.legal_name || "";
  withholdingForm.subject_rif = "";
  withholdingForm.subject_name = "";
  withholdingForm.certificate_no = "";
  withholdingForm.certificate_date = period?.period_end || new Date().toISOString().slice(0, 10);
  withholdingForm.base_bs = 0;
  withholdingForm.iva_bs = 0;
  withholdingForm.retencion_pct = 75;
  withholdingForm.retencion_bs = "";
  withholdingForm.period_start = period?.period_start || "";
  withholdingForm.period_end = period?.period_end || "";
}

function openWithholdingForm() {
  resetWithholdingForm();
  withholdingDialogVisible.value = true;
}

async function saveWithholding() {
  if (!withholdingForm.certificate_no.trim()) {
    showToast(localize("Indique el número del comprobante"), "error");
    return;
  }
  if (!withholdingForm.subject_rif.trim()) {
    showToast(localize("Indique el RIF del sujeto"), "error");
    return;
  }
  if (!withholdingForm.period_start || !withholdingForm.period_end) {
    showToast(localize("Indique el período"), "error");
    return;
  }
  actionLoading.value = "withholding-save";
  try {
    const data = await requestJson("/api/accounting/withholdings", {
      method: "POST",
      body: JSON.stringify({
        direction: withholdingForm.direction,
        status: withholdingForm.status,
        agent_rif: withholdingForm.agent_rif.trim(),
        agent_name: withholdingForm.agent_name.trim() || null,
        subject_rif: withholdingForm.subject_rif.trim(),
        subject_name: withholdingForm.subject_name.trim() || null,
        certificate_no: withholdingForm.certificate_no.trim(),
        certificate_date: withholdingForm.certificate_date || null,
        base_bs: Number(withholdingForm.base_bs || 0),
        iva_bs: Number(withholdingForm.iva_bs || 0),
        retencion_pct: Number(withholdingForm.retencion_pct || 0),
        retencion_bs: optionalNumber(withholdingForm.retencion_bs),
        period_start: withholdingForm.period_start,
        period_end: withholdingForm.period_end,
      }),
    });
    withholdingDialogVisible.value = false;
    showToast(data.created ? localize("Retención registrada") : localize("La retención ya existía"));
    await loadWithholdings();
  } catch (err) {
    showToast(err.message || localize("No se pudo registrar la retención"), "error");
  } finally {
    actionLoading.value = "";
  }
}

function openWithholdingImport() {
  withholdingImportErrors.value = [];
  withholdingFile.value = null;
  withholdingImportKey.value += 1;
  withholdingImportDirection.value = "ALL";
  withholdingImportVisible.value = true;
}

function onWithholdingFile(event) {
  withholdingFile.value = event.target.files?.[0] || null;
}

async function importWithholdingsFile() {
  if (!withholdingFile.value) return;
  actionLoading.value = "withholding-import";
  withholdingImportErrors.value = [];
  try {
    const form = new FormData();
    form.append("file", withholdingFile.value);
    if (withholdingImportDirection.value !== "ALL") {
      form.append("direction", withholdingImportDirection.value);
    }
    const response = await apiFetch("/api/accounting/withholdings/import", {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      throw new Error(await readApiError(response));
    }
    const data = await response.json();
    if (data.status === "error") {
      withholdingImportErrors.value = data.errors || [];
      showToast(localize("No se pudo importar las retenciones"), "error");
      return;
    }
    withholdingImportVisible.value = false;
    showToast(
      localize("Retenciones importadas")
        .replace("{created}", String(data.created || 0))
        .replace("{skipped}", String(data.skipped || 0)),
    );
    await loadWithholdings();
  } catch (err) {
    showToast(err.message || localize("No se pudo importar las retenciones"), "error");
  } finally {
    actionLoading.value = "";
  }
}

onMounted(loadInitial);
</script>
