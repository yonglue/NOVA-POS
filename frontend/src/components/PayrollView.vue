<!-- src/components/PayrollView.vue -->
<!--
  Nómina：薪资档案 → 法定概念 → 期间快照 → 审批成本过账 → 逐人/部分付款 → A4 工资单。
  审批只进 Finanzas 利润表；实际付款才进 Caja 现金/银行渠道。
-->
<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-12">
    <!-- 操作栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center justify-between gap-3"
    >
      <div class="flex items-center gap-3">
        <div
          class="w-9 h-9 rounded-lg bg-accent-soft border border-accent/25 flex items-center justify-center text-accent"
        >
          <Wallet :size="18" />
        </div>
        <div>
          <h2 class="text-sm font-black text-primary">{{ t.menu.payroll }}</h2>
          <p class="text-[11px] text-muted">{{ $tv('Perfiles, conceptos, costos, aprobación y pagos por empleado.') }}</p>
        </div>
      </div>
      <AppButton
        v-if="canManage && viewMode === 'periods'"
        variant="primary"
        size="md"
        :icon="Plus"
        write-action
        data-testid="payroll-create-btn"
        @click="openCreate"
      >{{ $tv('Nuevo período') }}</AppButton>
    </div>

    <div class="flex items-center justify-between gap-3 flex-wrap">
      <div class="inline-flex items-center gap-1 rounded-lg border border-line bg-surface p-1 shadow-xs">
        <button
          type="button"
          data-testid="payroll-tab-periods"
          class="px-3 py-1.5 rounded-md text-xs font-bold transition-colors"
          :class="viewMode === 'periods' ? 'bg-accent text-white' : 'text-secondary hover:bg-surface-raised'"
          @click="switchView('periods')"
        >{{ $tv('Períodos') }}</button>
        <button
          type="button"
          data-testid="payroll-tab-profiles"
          class="px-3 py-1.5 rounded-md text-xs font-bold transition-colors"
          :class="viewMode === 'profiles' ? 'bg-accent text-white' : 'text-secondary hover:bg-surface-raised'"
          @click="switchView('profiles')"
        >{{ $tv('Perfiles salariales') }}</button>
        <button
          type="button"
          data-testid="payroll-tab-employees"
          class="px-3 py-1.5 rounded-md text-xs font-bold transition-colors"
          :class="viewMode === 'employees' ? 'bg-accent text-white' : 'text-secondary hover:bg-surface-raised'"
          @click="switchView('employees')"
        >{{ $tv('Empleados') }}</button>
        <button
          type="button"
          data-testid="payroll-tab-concepts"
          class="px-3 py-1.5 rounded-md text-xs font-bold transition-colors"
          :class="viewMode === 'concepts' ? 'bg-accent text-white' : 'text-secondary hover:bg-surface-raised'"
          @click="switchView('concepts')"
        >{{ $tv('Conceptos') }}</button>
      </div>
      <p class="text-[11px] text-muted">
        {{ $tv('Aprobación = costo en Finanzas; pago = salida de caja o banco.') }}
      </p>
    </div>

    <PayrollProfilesView
      v-if="viewMode === 'profiles'"
      :can-manage="canManage"
      @changed="fetchPeriods"
      @manage-employees="switchView('employees')"
    />

    <EmployeesView
      v-else-if="viewMode === 'employees'"
      :can-manage="canManage"
      :can-manage-users="canManageUsers"
      @changed="fetchPeriods"
    />

    <PayrollConceptsView
      v-else-if="viewMode === 'concepts'"
      :can-manage="canManage"
      @changed="fetchPeriods"
    />

    <template v-else>
      <!-- 期间列表 -->
      <div class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden">
        <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex items-center justify-between">
          <h3 class="font-bold text-sm text-primary">{{ $tv('Períodos registrados') }}</h3>
          <span class="text-[11px] font-mono text-muted">{{ periods.length }}</span>
        </div>
        <BaseTable
          :columns="periodColumns"
          :data="periods"
          embedded
          row-key="id"
          min-width="min-w-[760px]"
          :is-row-active="(row) => row.id === selectedId"
          :empty-text="$tv('Aún no hay períodos de nómina')"
          :empty-icon="Wallet"
          :row-attrs="(row) => ({ 'data-testid': `payroll-row-${row.id}` })"
          @row-click="selectPeriod"
        >
          <template #cell-id="{ row: p }">
            <span class="font-mono text-xs text-muted">#{{ p.id }}</span>
          </template>
          <template #cell-range="{ row: p }">
            <span class="font-bold text-primary text-xs">{{ p.period_start }}</span>
            <span class="text-muted text-xs"> → </span>
            <span class="font-bold text-primary text-xs">{{ p.period_end }}</span>
          </template>
          <template #cell-items="{ row: p }">
            <span class="text-xs font-mono text-secondary">{{ p.items_count }}</span>
          </template>
          <template #cell-total="{ row: p }">
            <span class="text-xs font-mono font-bold text-primary">{{ money(p.total_net_usd ?? p.total_net) }}</span>
            <span v-if="p.total_net_ves > 0" class="block text-[10px] font-mono text-muted">{{ money(p.total_net_ves, 'VES') }}</span>
          </template>
          <template #cell-status="{ row: p }">
            <span class="px-2 py-0.5 rounded-sm text-[11px] font-bold border" :class="statusClass(p.status)">
              {{ statusLabel(p.status) }}
            </span>
          </template>
          <template #cell-arrow="{ row: p }">
            <div class="flex justify-end">
              <ChevronRight :size="16" :class="p.id === selectedId ? 'text-accent' : 'text-faint'" />
            </div>
          </template>
        </BaseTable>
      </div>

      <!-- 期间详情 -->
      <div
        v-if="selectedPeriod"
        class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
        data-testid="payroll-detail"
      >
        <div class="px-6 py-4 border-b border-line bg-surface-raised/50 flex flex-wrap items-center justify-between gap-3">
          <div class="min-w-0">
            <h3 class="font-bold text-sm text-primary">
              {{ $tv('Nómina') }} #{{ selectedPeriod.id }}
              <span class="text-muted font-mono text-xs ml-2">{{ selectedPeriod.period_start }} → {{ selectedPeriod.period_end }}</span>
            </h3>
            <p class="text-[11px] text-muted">
              {{ selectedPeriod.items_count }} {{ $tv('Empleados') }}
              · {{ selectedPeriod.paid_count || 0 }}/{{ selectedPeriod.items_count }} {{ $tv('pagados') }}
              <span v-if="selectedPeriod.created_by"> · {{ $tv('Creada por') }} {{ selectedPeriod.created_by }}</span>
              <span v-if="selectedPeriod.approved_by"> · {{ $tv('Aprobada por') }} {{ selectedPeriod.approved_by }}</span>
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2 py-0.5 rounded-sm text-[11px] font-bold border" :class="statusClass(selectedPeriod.status)">
              {{ statusLabel(selectedPeriod.status) }}
            </span>
            <span
              v-if="selectedPeriod.cost_status && selectedPeriod.cost_status !== 'NONE'"
              class="px-2 py-0.5 rounded-sm text-[11px] font-bold border"
              :class="costStatusClass(selectedPeriod.cost_status)"
            >
              {{ costStatusLabel(selectedPeriod.cost_status) }} · {{ money(selectedPeriod.cost_total_usd) }}
            </span>
            <AppButton
              variant="secondary"
              size="sm"
              :icon="FileDown"
              data-testid="payroll-pdf-btn"
              @click="downloadPdf"
            >PDF</AppButton>
            <AppButton
              v-if="canApprove && selectedPeriod.status === 'DRAFT'"
              variant="primary"
              size="sm"
              :icon="CheckCircle2"
              write-action
              :loading="statusBusy"
              data-testid="payroll-approve-btn"
              @click="approvePeriod"
            >{{ $tv('Aprobar y costear') }}</AppButton>
            <AppButton
              v-if="canApprove && selectedPeriod.status === 'APPROVED' && (selectedPeriod.paid_count || 0) === 0"
              variant="secondary"
              size="sm"
              :icon="RotateCcw"
              write-action
              :loading="statusBusy"
              data-testid="payroll-reopen-btn"
              @click="openReopen"
            >{{ $tv('Reabrir período') }}</AppButton>
          </div>
        </div>

        <div
          v-if="selectedPeriod.reopen_count > 0"
          class="mx-6 mt-4 rounded-lg border border-warning/30 bg-warning-soft px-4 py-2 text-[11px] text-warning"
        >
          {{ $tv('Reabierta') }} {{ selectedPeriod.reopen_count }}× · {{ selectedPeriod.reopen_reason || '—' }}
          <span v-if="selectedPeriod.reopened_by"> · {{ selectedPeriod.reopened_by }}</span>
        </div>

        <div class="px-6 py-5">
          <div class="flex items-center justify-between pb-3">
            <h4 class="text-[10px] font-black text-primary uppercase tracking-wider">{{ $tv('Detalle por empleado') }}</h4>
            <span v-if="dirty" class="text-[11px] font-bold text-warning">{{ $tv('Cambios sin guardar') }}</span>
            <span v-else-if="selectedPeriod.status === 'APPROVED'" class="text-[11px] font-bold text-accent flex items-center gap-1">
              <Lock :size="12" />
              {{ $tv('Aprobada: montos bloqueados') }}
            </span>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full text-xs min-w-[1120px]">
              <thead>
                <tr class="border-b border-line text-[10px] uppercase tracking-wider text-muted">
                  <th class="text-left py-2 pr-3 font-black">{{ $tv('Empleado') }}</th>
                  <th class="text-right py-2 px-2 font-black w-28">{{ $tv('Sueldo base') }}</th>
                  <th class="text-right py-2 px-2 font-black w-24">{{ $tv('Bono') }}</th>
                  <th class="text-right py-2 px-2 font-black w-28">{{ $tv('Otras deducciones') }}</th>
                  <th class="text-right py-2 px-2 font-black w-24">{{ $tv('Aportes') }}</th>
                  <th class="text-right py-2 px-2 font-black w-28">{{ $tv('Costo empresa') }}</th>
                  <th class="text-right py-2 px-2 font-black w-24">{{ $tv('Neto') }}</th>
                  <th class="text-left py-2 px-2 font-black w-24">{{ $tv('Moneda') }}</th>
                  <th class="text-left py-2 px-2 font-black w-28">{{ $tv('Forma de pago') }}</th>
                  <th class="text-left py-2 px-2 font-black w-28">{{ $tv('Pago') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in items"
                  :key="row.id"
                  class="border-b border-line/60 align-middle"
                  :data-testid="`payroll-item-${row.id}`"
                >
                  <td class="py-2 pr-3">
                    <p class="font-bold text-primary">{{ row.employee_name || row.staff_full_name || row.staff_username }}</p>
                    <p class="text-[10px] font-mono text-muted">{{ row.employee_code || row.staff_username }}</p>
                  </td>
                  <td class="py-2 px-2">
                    <BaseInput v-model="row.base_salary" type="number" size="sm" :disabled="!editable" @update:modelValue="markDirty" />
                  </td>
                  <td class="py-2 px-2">
                    <BaseInput v-model="row.bonus" type="number" size="sm" :disabled="!editable" @update:modelValue="markDirty" />
                  </td>
                  <td class="py-2 px-2">
                    <BaseInput v-model="row.manual_deductions" type="number" size="sm" :disabled="!editable" @update:modelValue="markDirty" />
                    <p v-if="legalDeductionsOf(row) > 0" class="text-[10px] text-muted mt-0.5">
                      {{ $tv('Legal') }}: {{ money(legalDeductionsOf(row), row.currency) }}
                    </p>
                  </td>
                  <td class="py-2 px-2 text-right font-mono text-warning">
                    {{ money(row.employer_contributions || 0, row.currency) }}
                  </td>
                  <td class="py-2 px-2 text-right font-mono font-bold text-primary">
                    {{ money(companyCostOf(row), row.currency) }}
                  </td>
                  <td class="py-2 px-2 text-right font-mono font-bold" :class="netOf(row) < 0 ? 'text-danger' : 'text-primary'">
                    {{ money(netOf(row), row.currency) }}
                  </td>
                  <td class="py-2 px-2">
                    <BaseSelect
                      v-model="row.currency"
                      :options="currencyOptions"
                      size="sm"
                      :disabled="!editable"
                      @update:modelValue="markDirty"
                    />
                  </td>
                  <td class="py-2 px-2">
                    <BaseSelect
                      v-model="row.payment_method"
                      :options="paymentOptionsFor(row)"
                      size="sm"
                      :disabled="!editable"
                      @update:modelValue="markDirty"
                    />
                  </td>
                  <td class="py-2 px-2">
                    <div v-if="row.payment_status === 'PAID'" class="space-y-1">
                      <span class="px-2 py-0.5 rounded-sm text-[10px] font-bold border bg-success-soft text-success border-success/40">
                        {{ $tv('Pagado') }}
                      </span>
                      <p class="text-[10px] text-muted font-mono">{{ row.payment_reference || '—' }} · {{ row.paid_by || '—' }}</p>
                    </div>
                    <div v-else-if="selectedPeriod.status === 'APPROVED'" class="flex flex-wrap items-center gap-1.5">
                      <span
                        class="px-2 py-0.5 rounded-sm text-[10px] font-bold border"
                        :class="row.payment_status === 'PARTIAL' ? 'bg-accent-soft text-accent border-accent/30' : 'bg-warning-soft text-warning border-warning/40'"
                      >{{ row.payment_status === 'PARTIAL' ? $tv('Parcial') : $tv('Pendiente') }}</span>
                      <p class="text-[10px] text-muted font-mono">
                        {{ $tv('Saldo') }}: {{ money(remainingOf(row), row.currency) }}
                      </p>
                      <AppButton
                        v-if="canPay"
                        variant="success"
                        size="xs"
                        :icon="Banknote"
                        write-action
                        :data-testid="`payroll-pay-${row.id}`"
                        @click.stop="openPayment(row)"
                      >{{ $tv('Pagar saldo') }}</AppButton>
                    </div>
                    <span v-else class="text-muted">—</span>
                  </td>
                </tr>
                <tr v-if="items.length === 0">
                  <td colspan="10" class="py-8 text-center text-muted text-xs">{{ $tv('Sin empleados en este período') }}</td>
                </tr>
              </tbody>
              <tfoot>
                <tr class="border-t border-line">
                  <td class="py-3 pr-3 text-[11px] font-black text-secondary uppercase tracking-wider">{{ $tv('Totales') }}</td>
                  <td class="py-3 px-2 text-right font-mono text-xs">{{ money(totals.base) }}</td>
                  <td class="py-3 px-2 text-right font-mono text-xs">{{ money(totals.bonus) }}</td>
                  <td class="py-3 px-2 text-right font-mono text-xs">{{ money(totals.manual) }}</td>
                  <td class="py-3 px-2 text-right font-mono text-xs text-warning">{{ money(totals.employer) }}</td>
                  <td class="py-3 px-2 text-right font-mono font-bold text-primary">{{ money(totals.cost) }}</td>
                  <td class="py-3 px-2 text-right font-mono font-black text-accent">
                    {{ money(totals.net) }}
                    <span v-if="totals.vesNet > 0" class="block text-[10px] text-muted font-normal">{{ money(totals.vesNet, 'VES') }}</span>
                  </td>
                  <td colspan="3"></td>
                </tr>
              </tfoot>
            </table>
          </div>

          <div class="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <p class="text-[11px] text-muted max-w-2xl">
              {{ $tv('Aprobar bloquea los montos; registrar el pago por empleado no genera gastos ni movimientos de caja.') }}
            </p>
            <AppButton
              v-if="canManage && selectedPeriod.status === 'DRAFT'"
              variant="primary"
              size="md"
              :icon="Save"
              write-action
              :loading="saving"
              :disabled="!dirty"
              data-testid="payroll-save-btn"
              @click="saveItems"
            >{{ $tv('Guardar detalle') }}</AppButton>
          </div>
        </div>
      </div>
    </template>

    <!-- 新建期间 -->
    <BaseModal
      :visible="createVisible"
      :title="$tv('Nuevo período de nómina')"
      size="lg"
      @close="createVisible = false"
    >
      <div class="space-y-4">
        <div class="grid grid-cols-2 gap-4">
          <BaseInput v-model="createForm.period_start" type="date" :label="$tv('Desde')" />
          <BaseInput v-model="createForm.period_end" type="date" :label="$tv('Hasta')" />
        </div>
        <div>
          <label class="block text-[11px] font-bold text-secondary mb-1.5">{{ $tv('Nota (opcional)') }}</label>
          <textarea
            v-model="createForm.note"
            rows="2"
            class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary resize-y focus:outline-none focus:ring-2 focus:ring-accent/30"
            :placeholder="$tv('Ej: quincena 1 de noviembre')"
          ></textarea>
        </div>

        <div class="rounded-lg border border-line overflow-hidden">
          <div class="px-4 py-3 bg-surface-raised/50 border-b border-line flex flex-wrap items-center justify-between gap-2">
            <div>
              <p class="text-xs font-bold text-primary">{{ $tv('Empleados a incluir') }}</p>
              <p class="text-[10px] text-muted">
                {{ createForm.employee_ids.length }} / {{ eligibleProfiles.length }} {{ $tv('seleccionados') }}
              </p>
            </div>
            <button
              type="button"
              class="text-[11px] font-bold text-accent hover:underline"
              :disabled="eligibleProfiles.length === 0"
              @click="toggleAllProfiles"
            >{{ allProfilesSelected ? $tv('Quitar todos') : $tv('Seleccionar todos') }}</button>
          </div>

          <div v-if="profileOptionsLoading" class="px-4 py-6 text-center text-xs text-muted">
            {{ $tv('Cargando empleados...') }}
          </div>
          <div v-else-if="eligibleProfiles.length === 0" class="px-4 py-4 space-y-3">
            <p class="text-xs text-warning">
              {{ $tv('No hay perfiles activos y vigentes para estas fechas. Configura salarios antes de crear el período.') }}
            </p>
            <AppButton
              v-if="canManage"
              variant="secondary"
              size="sm"
              :icon="UserCog"
              @click="goProfiles"
            >{{ $tv('Configurar perfiles') }}</AppButton>
          </div>
          <div v-else class="max-h-52 overflow-y-auto custom-scrollbar divide-y divide-line/60">
            <label
              v-for="profile in eligibleProfiles"
              :key="profile.employee_id"
              class="flex items-center gap-3 px-4 py-2.5 cursor-pointer hover:bg-surface-raised/40"
              :data-testid="`payroll-select-${profile.employee_id}`"
            >
              <input
                v-model="createForm.employee_ids"
                type="checkbox"
                :value="profile.employee_id"
                class="h-4 w-4 rounded border-line text-accent"
              />
              <div class="min-w-0 flex-1">
                <p class="text-xs font-bold text-primary truncate">{{ profile.employee_name || profile.full_name }}</p>
                <p class="text-[10px] text-muted">
                  {{ profile.employee_code }}<span v-if="profile.linked_username"> · @{{ profile.linked_username }}</span>
                  · {{ profile.position || $tv('Sin cargo') }}
                </p>
              </div>
              <div class="text-right">
                <p class="text-xs font-mono font-bold text-primary">{{ money(profile.base_salary, profile.currency) }}</p>
                <p class="text-[10px] text-muted">{{ salaryTypeLabel(profile.salary_type) }}</p>
              </div>
            </label>
          </div>
        </div>

        <p v-if="createForm.employee_ids.length === 0" class="text-[11px] font-bold text-warning">
          {{ $tv('Selecciona al menos un empleado para crear el período.') }}
        </p>
        <p class="text-[11px] text-muted">
          {{ $tv('El monto base del perfil se copia como valor inicial; puedes ajustarlo en el detalle.') }}
        </p>
      </div>
      <template #footer>
        <div class="flex items-center justify-end gap-3 w-full">
          <AppButton variant="secondary" size="md" @click="createVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            write-action
            :loading="creating"
            :disabled="createForm.employee_ids.length === 0"
            data-testid="payroll-create-confirm"
            @click="submitCreate"
          >{{ $tv('Crear período') }}</AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 重开期间 -->
    <BaseModal
      :visible="reopenVisible"
      :title="$tv('Reabrir período')"
      size="sm"
      @close="reopenVisible = false"
    >
      <div class="space-y-3">
        <p class="text-xs text-secondary">
          {{ $tv('Reabrir devuelve el período a borrador y permite editar montos. No se permite si ya hay pagos registrados.') }}
        </p>
        <div>
          <label class="block text-[11px] font-bold text-secondary mb-1.5">{{ $tv('Motivo de reapertura') }}</label>
          <textarea
            v-model="reopenReason"
            rows="3"
            class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary resize-y focus:outline-none focus:ring-2 focus:ring-accent/30"
            :placeholder="$tv('Ej: comisión omitida')"
          ></textarea>
        </div>
      </div>
      <template #footer>
        <div class="flex items-center justify-end gap-3 w-full">
          <AppButton variant="secondary" size="md" @click="reopenVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="danger"
            size="md"
            write-action
            :loading="statusBusy"
            data-testid="payroll-reopen-confirm"
            @click="submitReopen"
          >{{ $tv('Reabrir') }}</AppButton>
        </div>
      </template>
    </BaseModal>

    <!-- 登记付款 -->
    <BaseModal
      :visible="paymentVisible"
      :title="$tv('Registrar pago')"
      size="sm"
      @close="paymentVisible = false"
    >
      <div v-if="paymentRow" class="space-y-3">
        <div class="rounded-lg border border-line bg-surface-raised/50 px-4 py-3">
          <p class="text-sm font-bold text-primary">{{ paymentRow.employee_name || paymentRow.staff_full_name || paymentRow.staff_username }}</p>
          <div class="grid grid-cols-3 gap-2 mt-2 text-[11px] font-mono">
            <div>
              <p class="text-muted">{{ $tv('Neto') }}</p>
              <p class="font-bold text-primary">{{ money(paymentRow.net_salary, paymentRow.currency) }}</p>
            </div>
            <div>
              <p class="text-muted">{{ $tv('Pagado') }}</p>
              <p class="font-bold text-success">{{ money(paymentRow.paid_amount || 0, paymentRow.currency) }}</p>
            </div>
            <div>
              <p class="text-muted">{{ $tv('Saldo') }}</p>
              <p class="font-bold text-warning">{{ money(remainingOf(paymentRow), paymentRow.currency) }}</p>
            </div>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <BaseInput
            v-model="paymentAmount"
            type="number"
            :label="$tv('Monto a pagar')"
            data-testid="payroll-payment-amount"
          />
          <div data-testid="payroll-payment-method">
            <BaseSelect
              v-model="paymentMethod"
              :options="paymentMethodOptions"
              :label="$tv('Forma de pago')"
              :placeholder="$tv('Selecciona...')"
            />
          </div>
        </div>
        <div>
          <label class="block text-[11px] font-bold text-secondary mb-1.5">{{ $tv('Referencia de pago (opcional)') }}</label>
          <BaseInput v-model="paymentReference" :placeholder="$tv('Ej: TRF-001, recibo 123')" />
        </div>
        <p v-if="paymentMethodIsCash" class="rounded-lg border border-warning/40 bg-warning-soft px-3 py-2 text-[11px] text-warning">
          {{ $tv('El pago en efectivo requiere una caja abierta y descuenta el canal de efectivo.') }}
        </p>
        <p class="text-[11px] text-muted">
          {{ $tv('El pago queda asociado al empleado. Cuando todos estén pagados, el período se cierra automáticamente.') }}
        </p>
      </div>
      <template #footer>
        <div class="flex items-center justify-end gap-3 w-full">
          <AppButton variant="secondary" size="md" @click="paymentVisible = false">{{ t.common.cancel }}</AppButton>
          <AppButton
            variant="success"
            size="md"
            write-action
            :loading="paymentBusy"
            data-testid="payroll-payment-confirm"
            @click="submitPayment"
          >{{ $tv('Registrar pago') }}</AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import BaseTable from "./ui/BaseTable.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import PayrollProfilesView from "./PayrollProfilesView.vue";
import EmployeesView from "./EmployeesView.vue";
import PayrollConceptsView from "./PayrollConceptsView.vue";
import {
  Wallet,
  Plus,
  FileDown,
  CheckCircle2,
  RotateCcw,
  Save,
  ChevronRight,
  Lock,
  Banknote,
  UserCog,
} from "lucide-vue-next";
import { ref, computed, onMounted, watch } from "vue";
import { useI18n, localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const props = defineProps({
  initialTab: { type: String, default: "" },
});
const { t } = useI18n();
const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const emit = defineEmits(["navigate"]);

const canManage = computed(() => hasPermission("payroll:manage"));
const canApprove = computed(() => hasPermission("payroll:approve"));
const canPay = computed(() => hasPermission("payroll:pay"));
const canManageUsers = computed(() => hasPermission("users:manage"));

const viewMode = ref(
  ["periods", "profiles", "employees", "concepts"].includes(props.initialTab)
    ? props.initialTab
    : "periods",
);
const periods = ref([]);
const selectedId = ref(null);
const items = ref([]);
const dirty = ref(false);
const saving = ref(false);
const statusBusy = ref(false);
const createVisible = ref(false);
const creating = ref(false);
const reopenVisible = ref(false);
const reopenReason = ref("");
const paymentVisible = ref(false);
const paymentRow = ref(null);
const paymentReference = ref("");
const paymentAmount = ref(0);
const paymentMethod = ref("");
const paymentBusy = ref(false);
const profileOptions = ref([]);
const profileOptionsLoading = ref(false);
const profileSelectionInitialized = ref(false);
const profileRequestSeq = ref(0);

const today = new Date();
const monthStart = new Date(today.getFullYear(), today.getMonth(), 1);
const monthEnd = new Date(today.getFullYear(), today.getMonth() + 1, 0);
const iso = (date) => date.toISOString().slice(0, 10);

const createForm = ref({
  period_start: iso(monthStart),
  period_end: iso(monthEnd),
  note: "",
  employee_ids: [],
});

const currencyOptions = [
  { value: "USD", label: "USD" },
  { value: "VES", label: "VES" },
];

const periodColumns = computed(() => [
  { key: "id", label: "ID", headerClass: "px-3 w-16", cellClass: "px-3" },
  { key: "range", label: localize("Período"), headerClass: "px-3", cellClass: "px-3" },
  { key: "items", label: localize("Empleados"), headerClass: "px-3", cellClass: "px-3" },
  { key: "total", label: localize("Total neto"), headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "arrow", label: "", headerClass: "px-2 w-10", cellClass: "px-2", align: "right" },
]);

const selectedPeriod = computed(
  () => periods.value.find((p) => p.id === selectedId.value) || null,
);

const eligibleProfiles = computed(() =>
  profileOptions.value.filter((row) => row.eligible && row.configured),
);
const allProfilesSelected = computed(
  () =>
    eligibleProfiles.value.length > 0 &&
    eligibleProfiles.value.every((row) => createForm.value.employee_ids.includes(row.employee_id)),
);

const salaryTypeLabel = (value) =>
  ({
    MONTHLY: localize("Mensual"),
    BIWEEKLY: localize("Quincenal"),
    WEEKLY: localize("Semanal"),
    DAILY: localize("Diario"),
    HOURLY: localize("Por hora"),
  })[value] || value || "—";

const editable = computed(() => canManage.value && selectedPeriod.value?.status === "DRAFT");

const statusLabel = (status) =>
  ({
    DRAFT: localize("Borrador"),
    APPROVED: localize("Aprobada"),
    PAID: localize("Pagada"),
  })[status] || status;

const statusClass = (status) =>
  ({
    DRAFT: "bg-warning-soft text-warning border-warning/40",
    APPROVED: "bg-accent-soft text-accent border-accent/30",
    PAID: "bg-success-soft text-success border-success/40",
  })[status] || "bg-surface-raised text-muted border-line";

const costStatusLabel = (status) =>
  ({
    POSTED: localize("Costo en Finanzas"),
    REVERSED: localize("Costo revertido"),
  })[status] || status;

const costStatusClass = (status) =>
  ({
    POSTED: "bg-success-soft text-success border-success/40",
    REVERSED: "bg-danger/10 text-danger border-danger/30",
  })[status] || "bg-surface-raised text-muted border-line";

const money = (value, currency = "USD") => {
  const symbol = String(currency).toUpperCase() === "VES" ? "Bs " : "$";
  return `${symbol}${Number(value || 0).toLocaleString("es-VE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
};

const legalDeductionsOf = (row) =>
  Math.max(Number(row.deductions || 0) - Number(row.manual_deductions || 0), 0);
const companyCostOf = (row) =>
  Number(row.total_cost || 0) > 0
    ? Number(row.total_cost)
    : Number(row.base_salary || 0) + Number(row.bonus || 0) + Number(row.employer_contributions || 0);
const netOf = (row) => {
  const base = Number(row.base_salary) || 0;
  const bonus = Number(row.bonus) || 0;
  const deductions = Number(row.deductions) || 0;
  const manual = Number(row.manual_deductions || 0);
  const legal = Math.max(deductions - manual, 0);
  return Math.round((base + bonus - (manual + legal)) * 100) / 100;
};

const totals = computed(() => {
  const usd = { base: 0, bonus: 0, deductions: 0, manual: 0, employer: 0, cost: 0, net: 0 };
  const ves = { base: 0, bonus: 0, deductions: 0, manual: 0, employer: 0, cost: 0, net: 0 };
  for (const row of items.value) {
    const bucket = String(row.currency).toUpperCase() === "VES" ? ves : usd;
    bucket.base += Number(row.base_salary) || 0;
    bucket.bonus += Number(row.bonus) || 0;
    bucket.deductions += Number(row.deductions) || 0;
    bucket.manual += Number(row.manual_deductions) || 0;
    bucket.employer += Number(row.employer_contributions) || 0;
    bucket.cost += companyCostOf(row);
    bucket.net += netOf(row);
  }
  return {
    base: usd.base,
    bonus: usd.bonus,
    deductions: usd.deductions,
    manual: usd.manual,
    employer: usd.employer,
    cost: usd.cost,
    net: usd.net,
    vesNet: ves.net,
    vesCost: ves.cost,
  };
});

const markDirty = () => {
  dirty.value = true;
};

const switchView = async (mode) => {
  if (viewMode.value === mode) return;
  if (dirty.value && !window.confirm(localize("Hay cambios sin guardar. ¿Descartar?"))) return;
  dirty.value = false;
  viewMode.value = mode;
  if (mode === "periods") await fetchPeriods();
};

const fetchPeriods = async () => {
  try {
    const res = await apiFetch("/api/payroll/periods");
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    if (!Array.isArray(payload)) {
      throw new Error(localize("Respuesta inválida del servidor"));
    }
    periods.value = payload;
    if (selectedId.value && !periods.value.some((p) => p.id === selectedId.value)) {
      selectedId.value = null;
      items.value = [];
    } else if (selectedId.value) {
      const fresh = periods.value.find((p) => p.id === selectedId.value);
      if (fresh) selectedId.value = fresh.id;
    }
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const loadDetail = async (id) => {
  try {
    const res = await apiFetch(`/api/payroll/periods/${id}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const data = await res.json();
    if (!data || !Array.isArray(data.items)) {
      throw new Error(localize("Respuesta inválida del servidor"));
    }
    items.value = data.items.map((row) => ({
      ...row,
      payment_method: normalizePaymentMethod(row.payment_method, row.currency),
    }));
    dirty.value = false;
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

const selectPeriod = async (row) => {
  if (dirty.value && selectedId.value !== row.id) {
    if (!window.confirm(localize("Hay cambios sin guardar. ¿Descartar?"))) return;
  }
  selectedId.value = row.id;
  await loadDetail(row.id);
};

const fetchEligibleProfiles = async (autoSelect = false) => {
  const start = createForm.value.period_start;
  const end = createForm.value.period_end;
  if (!start || !end || start > end) {
    profileOptions.value = [];
    return;
  }
  const requestId = ++profileRequestSeq.value;
  profileOptionsLoading.value = true;
  try {
    const query = new URLSearchParams({ period_start: start, period_end: end });
    const res = await apiFetch(`/api/payroll/profiles?${query.toString()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const payload = await res.json();
    if (!Array.isArray(payload)) {
      throw new Error(localize("Respuesta inválida del servidor"));
    }
    if (requestId !== profileRequestSeq.value) return;
    profileOptions.value = payload;
    const eligibleIds = payload
      .filter((row) => row.eligible && row.configured)
      .map((row) => row.employee_id);
    if (autoSelect || !profileSelectionInitialized.value) {
      createForm.value.employee_ids = eligibleIds;
      profileSelectionInitialized.value = true;
    } else {
      createForm.value.employee_ids = createForm.value.employee_ids.filter((id) =>
        eligibleIds.includes(id),
      );
    }
  } catch (e) {
    if (requestId !== profileRequestSeq.value) return;
    profileOptions.value = [];
    showToast(String(e.message || e), "error");
  } finally {
    if (requestId === profileRequestSeq.value) profileOptionsLoading.value = false;
  }
};

const toggleAllProfiles = () => {
  createForm.value.employee_ids = allProfilesSelected.value
    ? []
    : eligibleProfiles.value.map((row) => row.employee_id);
};

const goProfiles = () => {
  createVisible.value = false;
  dirty.value = false;
  viewMode.value = "profiles";
};

const openCreate = async () => {
  const now = new Date();
  createForm.value = {
    period_start: iso(new Date(now.getFullYear(), now.getMonth(), 1)),
    period_end: iso(new Date(now.getFullYear(), now.getMonth() + 1, 0)),
    note: "",
    employee_ids: [],
  };
  profileOptions.value = [];
  profileSelectionInitialized.value = false;
  createVisible.value = true;
  await fetchEligibleProfiles(true);
};

watch(
  () => [createForm.value.period_start, createForm.value.period_end],
  () => {
    if (createVisible.value) fetchEligibleProfiles(false);
  },
);

const submitCreate = async () => {
  if (creating.value) return;
  const start = createForm.value.period_start;
  const end = createForm.value.period_end;
  if (!start || !end) {
    showToast(localize("Selecciona las fechas del período"), "error");
    return;
  }
  if (start > end) {
    showToast(localize("El inicio no puede ser posterior al fin"), "error");
    return;
  }
  if (createForm.value.employee_ids.length === 0) {
    showToast(localize("Selecciona al menos un empleado"), "error");
    return;
  }
  creating.value = true;
  try {
    const res = await apiFetch("/api/payroll/periods", {
      method: "POST",
      body: JSON.stringify({
        ...createForm.value,
        note: createForm.value.note || null,
        employee_ids: createForm.value.employee_ids,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const created = await res.json();
    createVisible.value = false;
    await fetchPeriods();
    selectedId.value = created.id;
    await loadDetail(created.id);
    showToast(localize("Período creado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    creating.value = false;
  }
};

const buildItemsPayload = () =>
  items.value.map((row) => ({
    id: row.id,
    base_salary: Number(row.base_salary) || 0,
    bonus: Number(row.bonus) || 0,
    manual_deductions: Number(row.manual_deductions) || 0,
    currency: row.currency || "USD",
    bcv_rate: Number(row.bcv_rate) || 0,
    payment_method: row.payment_method || null,
    notes: row.notes || null,
  }));

const saveItems = async () => {
  if (!selectedPeriod.value || saving.value) return;
  saving.value = true;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/items`, {
      method: "PUT",
      body: JSON.stringify({ items: buildItemsPayload() }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    dirty.value = false;
    const id = selectedPeriod.value.id;
    await fetchPeriods();
    selectedId.value = id;
    await loadDetail(id);
    showToast(localize("Detalle guardado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    saving.value = false;
  }
};

const approvePeriod = async () => {
  if (!selectedPeriod.value || statusBusy.value) return;
  statusBusy.value = true;
  try {
    if (dirty.value) await saveItems();
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}`, {
      method: "PUT",
      body: JSON.stringify({ status: "APPROVED" }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const id = selectedPeriod.value.id;
    await fetchPeriods();
    selectedId.value = id;
    await loadDetail(id);
    showToast(localize("Período aprobado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    statusBusy.value = false;
  }
};

const openReopen = () => {
  reopenReason.value = "";
  reopenVisible.value = true;
};

const submitReopen = async () => {
  if (!selectedPeriod.value || statusBusy.value) return;
  const reason = reopenReason.value.trim();
  if (!reason) {
    showToast(localize("Indica el motivo de reapertura"), "error");
    return;
  }
  statusBusy.value = true;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}`, {
      method: "PUT",
      body: JSON.stringify({ status: "DRAFT", reason }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    const id = selectedPeriod.value.id;
    reopenVisible.value = false;
    await fetchPeriods();
    selectedId.value = id;
    await loadDetail(id);
    showToast(localize("Período reabierto"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    statusBusy.value = false;
  }
};

const remainingOf = (row) => {
  if (!row) return 0;
  if (row.remaining_amount !== undefined && row.remaining_amount !== null) return Number(row.remaining_amount);
  return Math.max(Number(row.net_salary || 0) - Number(row.paid_amount || 0), 0);
};
const normalizePaymentMethod = (value, currency) => {
  const method = String(value || "").trim().toUpperCase();
  if (["EFECTIVO", "CASH", "CASH_USD", "CASH_BS"].includes(method)) {
    return String(currency || "USD").toUpperCase() === "VES" ? "CASH_BS" : "CASH_USD";
  }
  if (["TRANSFERENCIA", "TRANSFER"].includes(method)) return "TRANSFER";
  if (["PAGO MOVIL", "PAGO_MOVIL", "PAGOMOVIL"].includes(method)) return "PAGO_MOVIL";
  if (["TARJETA", "CARD", "PUNTO"].includes(method)) return "CARD";
  return method;
};
const paymentOptionsFor = (row) => {
  const cash = String(row?.currency || "USD").toUpperCase() === "VES" ? "CASH_BS" : "CASH_USD";
  return [
    { value: cash, label: localize("Efectivo") },
    { value: "TRANSFER", label: localize("Transferencia") },
    { value: "PAGO_MOVIL", label: localize("Pago Móvil") },
    { value: "CARD", label: localize("Tarjeta / Punto") },
    { value: "ZELLE", label: "Zelle" },
    { value: "USDT", label: "USDT" },
  ];
};
const paymentMethodOptions = computed(() => paymentOptionsFor(paymentRow.value));
const paymentMethodIsCash = computed(() => ["CASH_USD", "CASH_BS"].includes(String(paymentMethod.value || "")));
const openPayment = (row) => {
  paymentRow.value = row;
  paymentReference.value = "";
  paymentAmount.value = remainingOf(row);
  paymentMethod.value = normalizePaymentMethod(row.payment_method, row.currency) || paymentMethodOptions.value[0].value;
  paymentVisible.value = true;
};

const submitPayment = async () => {
  if (!selectedPeriod.value || !paymentRow.value || paymentBusy.value) return;
  const amount = Number(paymentAmount.value) || 0;
  if (amount <= 0) {
    showToast(localize("El monto del pago debe ser mayor que cero"), "error");
    return;
  }
  if (amount > remainingOf(paymentRow.value) + 0.009) {
    showToast(localize("El monto supera el saldo pendiente"), "error");
    return;
  }
  if (!String(paymentMethod.value || "").trim()) {
    showToast(localize("Indica la forma de pago"), "error");
    return;
  }
  paymentBusy.value = true;
  try {
    const periodId = selectedPeriod.value.id;
    const res = await apiFetch(
      `/api/payroll/periods/${periodId}/items/${paymentRow.value.id}/payment`,
      {
        method: "POST",
        body: JSON.stringify({
          reference: paymentReference.value.trim() || null,
          amount: Number(paymentAmount.value) || 0,
          payment_method: paymentMethod.value.trim() || null,
        }),
      },
    );
    if (!res.ok) throw new Error(await readApiError(res));
    paymentVisible.value = false;
    await fetchPeriods();
    selectedId.value = periodId;
    await loadDetail(periodId);
    showToast(localize("Pago registrado"), "success");
  } catch (e) {
    showToast(String(e.message || e), "error");
  } finally {
    paymentBusy.value = false;
  }
};

const downloadPdf = async () => {
  if (!selectedPeriod.value) return;
  try {
    const res = await apiFetch(`/api/payroll/periods/${selectedPeriod.value.id}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nomina_${selectedPeriod.value.period_start}_${selectedPeriod.value.period_end}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    showToast(String(e.message || e), "error");
  }
};

onMounted(fetchPeriods);
</script>
