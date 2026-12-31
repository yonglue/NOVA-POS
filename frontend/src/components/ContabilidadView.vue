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
        <div class="flex flex-wrap items-center gap-2">
          <div class="w-52" data-testid="accounting-store-select">
            <BaseSelect
              :model-value="selectedStoreId"
              :options="storeOptions"
              :placeholder="$tv('Sucursal')"
              searchable
              size="md"
              @update:model-value="selectStore"
            />
          </div>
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
        </div>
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

        <AccountingWithholdingsPanel
          :withholdings="withholdings"
          :loading="withholdingLoading"
          :filter="withholdingFilter"
          :filter-items="withholdingFilterItems"
          :columns="withholdingColumns"
          :totals="withholdingTotals"
          :can-manage="canManage"
          @update:filter="selectWithholdingFilter"
          @import="openWithholdingImport"
          @create="openWithholdingForm"
        />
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
import { getActiveStoreSelection } from "../utils/api";
import { computed, onMounted, ref } from "vue";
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
import { localize } from "../composables/useI18n";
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
import AccountingWithholdingsPanel from "./accounting/AccountingWithholdingsPanel.vue";
import {
  buildEntryColumns,
  buildWithholdingColumns,
  buildZColumns,
  buildVoidedColumns,
  money,
  taxpayerLabel,
  frequencyLabel,
  statusFlagLabel,
  flagLabel,
  visibleFlags,
} from "./accounting/contabilidadConfig";
import { useAccountingWithholdings } from "../composables/useAccountingWithholdings";
import { useAccountingActions } from "../composables/useAccountingActions";

const { hasPermission } = usePermissions();
const { showToast } = useNotifications();

const canManage = computed(() => hasPermission("accounting:manage"));
const canReissue = computed(() => hasPermission("accounting:reissue"));
const canExport = computed(() => hasPermission("accounting:export"));

const loading = ref(true);
const loadError = ref("");
const actionLoading = ref("");
const profile = ref(null);
const stores = ref([]);
const selectedStoreId = ref("");
const periods = ref([]);
const selectedPeriodKey = ref("");
const activeBook = ref("SALES");
const runs = ref([]);
const runDetail = ref(null);
const vatSummary = ref(null);
const terminals = ref([]);

const storeOptions = computed(() =>
  stores.value.map((store) => ({
    value: String(store.id),
    label: `${store.code} · ${store.name}`,
  })),
);

function storeQuery() {
  return selectedStoreId.value ? `store_id=${encodeURIComponent(selectedStoreId.value)}` : "";
}

function withStore(url) {
  const query = storeQuery();
  if (!query) return url;
  return `${url}${url.includes("?") ? "&" : "?"}${query}`;
}

const bookItems = computed(() => [
  { value: "SALES", label: localize("Libro de Ventas"), testId: "accounting-book-tab-sales" },
  { value: "PURCHASES", label: localize("Libro de Compras"), testId: "accounting-book-tab-purchases" },
  { value: "VAT", label: localize("Resumen de IVA"), testId: "accounting-book-tab-vat" },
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

const {
  withholdings,
  withholdingLoading,
  withholdingFilter,
  withholdingFilterItems,
  withholdingDialogVisible,
  withholdingImportVisible,
  withholdingImportKey,
  withholdingFile,
  withholdingImportDirection,
  withholdingImportErrors,
  withholdingImportDirectionOptions,
  withholdingDirectionOptions,
  withholdingStatusOptions,
  withholdingForm,
  withholdingTotals,
  withholdingAutoAmount,
  loadWithholdings,
  selectWithholdingFilter,
  openWithholdingForm,
  saveWithholding,
  openWithholdingImport,
  onWithholdingFile,
  importWithholdingsFile,
} = useAccountingWithholdings({
  selectedPeriod,
  profile,
  selectedStoreId,
  actionLoading,
  showToast,
  requestJson,
});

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

const entryColumns = computed(() => buildEntryColumns());
const withholdingColumns = computed(() => buildWithholdingColumns());
const zColumns = computed(() => buildZColumns());
const voidedColumns = computed(() => buildVoidedColumns());

const tableMinWidth = computed(() => "min-w-[1480px]");

const requiresZException = computed(
  () => isSales.value && reconciliation.value && !reconciliation.value.can_lock,
);

const {
  profileDialogVisible,
  lockDialogVisible,
  reissueDialogVisible,
  exportDialogVisible,
  zDialogVisible,
  zImportDialogVisible,
  zImportErrors,
  zFile,
  zImportTerminalId,
  reissueReason,
  profileForm,
  lockForm,
  zForm,
  templateVersion,
  taxpayerOptions,
  frequencyOptions,
  zStatusOptions,
  exportFormats,
  terminalOptions,
  canConfirmLock,
  openProfile,
  saveProfile,
  openLock,
  confirmLock,
  openReissue,
  confirmReissue,
  downloadExport,
  openZForm,
  saveZ,
  openZImport,
  onZFile,
  importZ,
} = useAccountingActions({
  selectedPeriod,
  profile,
  terminals,
  run,
  activeBook,
  actionLoading,
  canManage,
  requiresZException,
  showToast,
  requestJson,
  applyDetail,
  loadPeriods,
  loadPeriodData,
});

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

async function loadStores() {
  try {
    const data = await requestJson("/api/stores");
    stores.value = data.items || data || [];
    if (!selectedStoreId.value && stores.value.length) {
      const globalId = getActiveStoreSelection();
      const preferred = stores.value.find((item) => String(item.id) === String(globalId))
        || stores.value.find((item) => (item.code || "").toUpperCase() === "S01")
        || stores.value[0];
      selectedStoreId.value = String(preferred.id);
    }
  } catch (_) {
    stores.value = [];
  }
}

async function loadProfile() {
  const data = await requestJson(withStore("/api/accounting/tax-profile"));
  profile.value = data.profile || null;
}

async function loadPeriods() {
  if (!profile.value) {
    periods.value = [];
    selectedPeriodKey.value = "";
    return;
  }
  const data = await requestJson(withStore("/api/accounting/tax-periods"));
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
        withStore(`/api/accounting/vat-summary?period_start=${period.period_start}&period_end=${period.period_end}`),
      );
      vatSummary.value = data.summary || null;
      runDetail.value = null;
      runs.value = [];
      await loadWithholdings();
      return;
    }
    const data = await requestJson(
      withStore(`/api/accounting/tax-books?book=${activeBook.value}&period_start=${period.period_start}&period_end=${period.period_end}`),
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
    await loadStores();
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

async function selectStore(value) {
  if (selectedStoreId.value === value) return;
  selectedStoreId.value = value || "";
  selectedPeriodKey.value = "";
  runDetail.value = null;
  runs.value = [];
  vatSummary.value = null;
  loading.value = true;
  try {
    await loadProfile();
    await loadPeriods();
    await loadPeriodData();
  } catch (err) {
    loadError.value = err.message || localize("Error al cargar");
  } finally {
    loading.value = false;
  }
}

async function generateBook() {
  if (!canManage.value || !selectedPeriod.value || activeBook.value === "VAT") return;
  actionLoading.value = "generate";
  try {
    const data = await requestJson(withStore("/api/accounting/tax-books"), {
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

onMounted(loadInitial);
</script>
