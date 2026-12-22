<template>
  <div class="min-h-full bg-surface-raised">
    <!-- 顶部固定区：仅 69px 标题栏吸顶；应收汇总、筛选和搜索随内容滚动 -->
    <Teleport defer :to="headerTarget" :disabled="headerTeleportDisabled">
      <header class="flex flex-col gap-3 border-b border-line bg-surface-raised px-4 pb-3 pt-4">
      <MobilePageHeader :title="labels.title" :icon="Users" />
      <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" />
    </header>
    </Teleport>

    <div class="flex flex-col gap-3 px-4 pt-4">
      <MobileSummaryBanner tone="danger">
        <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ labels.totalReceivable }}</p>
        <p class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(totalDebt)">{{ formatMoney(totalDebt) }}</p>
        <template #meta>
          <div class="min-w-0 text-right">
            <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/65">{{ labels.totalClients }}</p>
            <p class="mt-1.5 truncate font-mono text-base font-black leading-none tabular-nums text-white/95">{{ totalClients }}</p>
          </div>
        </template>
      </MobileSummaryBanner>

      <MobileSegment
        :model-value="statusFilter"
        :options="statusOptions"
        @update:model-value="handleTabChange"
      />

      <MobileSearchInput
        v-model="searchQuery"
        :placeholder="labels.searchPlaceholder"
        :clear-label="$tv('Limpiar')"
        @input="handleSearchInput"
        @clear="clearSearch"
      />
    </div>

    <div v-if="isLoading && clients.length === 0" class="mt-4 space-y-3 px-4">
      <div v-for="i in 4" :key="i" class="animate-pulse rounded-xl border border-line bg-surface p-3 shadow-sm">
        <div class="mb-3 flex items-center justify-between">
          <div class="h-5 w-1/2 rounded bg-surface-muted"></div>
          <div class="h-6 w-6 rounded-full bg-surface-muted"></div>
        </div>
        <div class="flex items-end justify-between">
          <div class="h-6 w-16 rounded bg-surface-muted"></div>
          <div class="h-6 w-24 rounded bg-surface-muted"></div>
        </div>
      </div>
    </div>

    <div v-else-if="listError && clients.length === 0" class="mx-4 mt-4 rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="fetchClients(true)">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <div
      v-else
      class="mt-4 space-y-3 px-4 transition-opacity duration-150"
      :class="isRefreshing ? 'opacity-60' : 'opacity-100'"
      :aria-busy="isRefreshing"
    >
      <MobileEmpty v-if="clients.length === 0" :text="hasActiveClientFilters ? $tv('No hay clientes en este filtro.') : labels.noClients" />

      <template v-else>
        <div
          v-for="client in clients"
          :key="client.id"
          role="button"
          tabindex="0"
          @click="openDetail(client)"
          @keydown.enter.prevent="openDetail(client)"
          @keydown.space.prevent="openDetail(client)"
          data-testid="client-card"
          class="cursor-pointer rounded-xl border border-line bg-surface p-3 shadow-sm transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1">
                <h3 class="truncate text-[15px] font-bold" :class="Number(client.debt) > 0 ? 'text-primary' : 'text-secondary'" :title="clientDisplayName(client)">{{ clientDisplayName(client) }}</h3>
                <ChevronRight :size="15" class="shrink-0 text-muted" />
              </div>
              <p v-if="clientSecondaryName(client)" class="mt-0.5 truncate text-[10px] text-muted">{{ clientSecondaryName(client) }}</p>
              <div class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5">
                <span class="max-w-full truncate rounded-md border border-line bg-surface-muted px-2 py-0.5 font-mono text-[11px] font-black text-primary">
                  {{ client.client_code || 'S/N' }}
                </span>
                <span v-if="client.last_payment_date" class="truncate text-[10px] text-muted">
                  {{ labels.lastPayment }}:
                  <span class="font-mono font-bold text-secondary">{{ formatDateOnly(client.last_payment_date) }}</span>
                </span>
              </div>
            </div>
            <div class="min-w-0 max-w-[54%] shrink-0 text-right">
              <p v-if="Number(client.debt) > 0" class="truncate text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ labels.debt }}</p>
              <p class="truncate font-mono font-black leading-none tabular-nums" :title="formatMoney(client.debt)" :class="Number(client.debt) > 0 ? 'text-lg text-danger' : 'text-base text-muted'">
                {{ formatMoney(client.debt) }}
              </p>
            </div>
          </div>
        </div>
      </template>

      <div v-if="isLoadingMore" class="py-4 text-center">
        <div class="inline-block h-6 w-6 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></div>
      </div>

      <div v-if="clients.length > 0" ref="loadMoreTrigger" data-testid="list-end-sentinel" class="h-10 w-full"></div>
      <ListEndHint v-if="clients.length > 0" :has-data="true" />
    </div>

    <MobileDetailSheet
      :open="!!selectedClient"
      :title="labels.detailTitle"
      body-class="p-4 space-y-4"
      @close="closeDetail"
    >
      <div class="flex items-start gap-3">
        <div class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-gradient-to-tr from-accent to-accent-hover text-2xl font-black text-white shadow-sm">
          {{ (clientDisplayName(selectedClient) || '?').charAt(0).toUpperCase() }}
        </div>
        <div class="min-w-0 flex-1 pt-0.5">
          <div class="flex flex-wrap items-center gap-2">
            <h1 class="truncate font-mono text-lg font-bold text-primary">{{ selectedClient.client_code || 'S/N' }}</h1>
            <MobileBadge tone="neutral" class="max-w-[120px] truncate">{{ selectedClient.client_type === 'Mayorista' ? localize('Mayorista') : labels.regularClient }}</MobileBadge>
          </div>
          <p class="mt-0.5 line-clamp-2 text-sm font-bold leading-snug text-primary">{{ clientDisplayName(selectedClient) }}</p>
          <p v-if="clientSecondaryName(selectedClient)" class="mt-0.5 truncate text-[11px] text-muted">{{ clientSecondaryName(selectedClient) }}</p>
        </div>
      </div>

      <div class="flex items-center justify-between gap-3 rounded-xl bg-gradient-to-br from-danger to-danger/80 p-3 shadow-sm">
        <div class="min-w-0 flex-1">
          <p class="truncate text-[10px] font-bold uppercase tracking-widest text-white/80">{{ labels.currentDebt }}</p>
          <h2 class="mt-0.5 truncate font-mono text-2xl font-black tabular-nums text-white" :title="formatMoney(selectedClient.debt)">{{ formatMoney(selectedClient.debt) }}</h2>
        </div>
        <div class="shrink-0 border-l border-white/20 pl-4 text-right">
          <p class="truncate text-[10px] font-bold uppercase tracking-widest text-white/80">{{ localize("Descuento") }}</p>
          <p class="mt-0.5 font-mono text-base font-bold text-white">{{ formatDiscountPercent(selectedClient.discount_percent || 0) }}</p>
        </div>
      </div>

      <div v-if="pendingPaymentsForClient.length" class="rounded-xl border border-warning/30 bg-warning/10 p-3" data-testid="client-pending-payments">
        <p class="text-[10px] font-bold uppercase tracking-wider text-warning">{{ labels.paymentPending }}</p>
        <div v-for="pay in pendingPaymentsForClient" :key="pay.request_id" class="mt-2 border-t border-warning/20 pt-2 first:border-0 first:pt-0">
          <div class="flex items-center justify-between gap-2">
            <div class="min-w-0">
              <p class="font-mono text-sm font-black text-primary">
                {{ pay.currency === 'BS' ? formatBsAmount(pay.amount) : formatMoney(pay.amount) }}
              </p>
              <p class="text-[10px] text-muted">{{ paymentMethodLabel(pay.payment_method) }}</p>
            </div>
            <MobileBadge :tone="pay.sync_error ? 'danger' : 'warning'">
              {{ pay.sync_error ? labels.paymentFailed : labels.paymentPending }}
            </MobileBadge>
          </div>
          <p v-if="pay.sync_error" class="mt-1.5 break-words rounded-lg bg-danger/10 px-2 py-1.5 text-[10px] font-semibold leading-relaxed text-danger">
            {{ pay.sync_error }}
          </p>
        </div>
      </div>

          <div class="space-y-3 rounded-xl border border-line bg-surface p-3">
            <MobileSectionTitle :title="labels.clientData" />
            <div v-if="selectedClient.phone" class="grid grid-cols-2 gap-2">
              <a :href="telHref(selectedClient.phone)" class="flex flex-col items-center justify-center gap-1 rounded-xl border border-line bg-surface-raised py-2.5 text-accent active:scale-95">
                <Phone :size="17" />
                <span class="text-[10px] font-bold">{{ labels.call }}</span>
              </a>
              <button @click="sendMobileWhatsApp" class="flex flex-col items-center justify-center gap-1 rounded-xl border border-success/30 bg-success/10 py-2.5 text-success active:scale-95">
                <MessageCircle :size="17" />
                <span class="text-[10px] font-bold">WhatsApp</span>
              </button>
            </div>
            <div class="grid grid-cols-2 gap-2 text-xs">
              <div
                role="button"
                :tabindex="isCopyableValue(selectedClient.phone) ? 0 : -1"
                :aria-disabled="!isCopyableValue(selectedClient.phone)"
                @click="copyToClipboard(selectedClient.phone)"
                @keydown.enter.prevent="copyToClipboard(selectedClient.phone)"
                @keydown.space.prevent="copyToClipboard(selectedClient.phone)"
                class="min-w-0 rounded-lg p-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
                :class="isCopyableValue(selectedClient.phone) ? 'cursor-pointer active:bg-surface-muted' : 'cursor-default'"
              >
                <p class="text-[10px] uppercase text-muted">{{ labels.phone }}</p>
                <p data-testid="client-phone-display" class="mt-0.5 truncate font-mono font-bold text-primary">{{ selectedClient.phone || '-' }}</p>
              </div>
              <div
                role="button"
                :tabindex="isCopyableValue(selectedClient.rif_or_cedula) ? 0 : -1"
                :aria-disabled="!isCopyableValue(selectedClient.rif_or_cedula)"
                @click="copyToClipboard(selectedClient.rif_or_cedula)"
                @keydown.enter.prevent="copyToClipboard(selectedClient.rif_or_cedula)"
                @keydown.space.prevent="copyToClipboard(selectedClient.rif_or_cedula)"
                class="min-w-0 rounded-lg p-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
                :class="isCopyableValue(selectedClient.rif_or_cedula) ? 'cursor-pointer active:bg-surface-muted' : 'cursor-default'"
              >
                <p class="text-[10px] uppercase text-muted">{{ $tv("RIF") }}</p>
                <p class="mt-0.5 truncate font-mono font-bold text-primary">{{ selectedClient.rif_or_cedula || '-' }}</p>
              </div>
              <div v-if="clientCreditControlEnabled" class="rounded-lg p-1.5">
                <p class="text-[10px] uppercase text-muted">{{ labels.creditLimit }}</p>
                <p class="mt-0.5 truncate font-mono font-bold text-primary">
                  {{ Number(selectedClient.credit_limit || 0) > 0 ? formatMoney(selectedClient.credit_limit) : $tv('Sin límite') }}
                </p>
              </div>
              <div v-if="clientCreditControlEnabled" class="rounded-lg p-1.5">
                <p class="text-[10px] uppercase text-muted">{{ labels.paymentTerms }}</p>
                <p class="mt-0.5 font-bold text-primary">
                  {{ Number(selectedClient.payment_terms || 0) > 0 ? `${selectedClient.payment_terms} ${labels.days}` : $tv('Sin plazo') }}
                </p>
              </div>
              <div class="col-span-2 p-1.5">
                <p class="text-[10px] uppercase text-muted">{{ labels.address }}</p>
                <p class="mt-0.5 text-[11px] font-bold leading-relaxed text-primary">{{ selectedClient.address || '-' }}</p>
              </div>
              <div v-if="selectedClient.notes" class="col-span-2 p-1.5">
                <p class="text-[10px] uppercase text-muted">{{ labels.notes }}</p>
                <p class="mt-0.5 text-[11px] font-semibold leading-relaxed text-secondary">{{ selectedClient.notes }}</p>
              </div>
            </div>
          </div>

          <div v-if="detailError" class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center">
            <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
            <MobileButton variant="secondary" size="sm" class="mt-2" @click="retryDetail">
              {{ $tv("Reintentar") }}
            </MobileButton>
          </div>

          <div v-if="isDetailLoading" class="space-y-3 animate-pulse">
            <div class="h-24 rounded-xl border border-line bg-surface"></div>
            <div class="h-32 rounded-xl border border-line bg-surface"></div>
          </div>

          <template v-else>
          <div v-if="currentAging" class="rounded-xl border border-line bg-surface p-3">
            <MobileSectionTitle :title="labels.agingTitle" class="mb-2" />
            <div class="grid grid-cols-2 gap-2">
              <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
                <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.agingCurrent }}</p>
                <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-primary" :title="formatMoney(currentAging.current)">{{ formatMoney(currentAging.current) }}</p>
              </div>
              <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
                <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.aging1_30 }}</p>
                <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-warning" :title="formatMoney(currentAging.overdue_1_30)">{{ formatMoney(currentAging.overdue_1_30) }}</p>
              </div>
              <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
                <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.aging31_60 }}</p>
                <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-danger" :title="formatMoney(currentAging.overdue_31_60)">{{ formatMoney(currentAging.overdue_31_60) }}</p>
              </div>
              <div class="min-w-0 rounded-lg bg-surface-raised px-2.5 py-2">
                <p class="text-[11px] font-bold uppercase leading-tight text-muted">{{ labels.aging60Plus }}</p>
                <p class="mt-1 font-mono text-[15px] font-black leading-none tabular-nums text-danger" :title="formatMoney(currentAging.overdue_60_plus)">{{ formatMoney(currentAging.overdue_60_plus) }}</p>
              </div>
            </div>
          </div>

          <div
            v-if="currentAging && currentAging.unpaid_order_count > 0"
            class="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3"
          >
            <div class="min-w-0">
              <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nearestDue }}</p>
              <p class="mt-0.5 font-mono text-sm font-black" :class="currentAging.nearest_due_date ? 'text-primary' : 'text-muted'">
                {{ currentAging.nearest_due_date ? formatDateOnly(currentAging.nearest_due_date) : labels.noDueDate }}
              </p>
              <p v-if="Number(currentAging.nearest_due_amount || 0) > 0" class="mt-0.5 font-mono text-[10px] text-muted">
                {{ formatMoney(currentAging.nearest_due_amount) }}
              </p>
            </div>
            <div class="shrink-0 text-right">
              <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.overdueStatus }}</p>
              <p v-if="Number(currentAging.max_overdue_days || 0) > 0" class="mt-0.5 font-mono text-sm font-black text-danger">
                {{ currentAging.max_overdue_days }} {{ labels.overdueDays }}
              </p>
              <p v-else class="mt-0.5 text-xs font-bold text-success">{{ labels.upToDate }}</p>
            </div>
          </div>

          <div class="space-y-2">
            <MobileSectionTitle :title="labels.orderHistory">
              <template #right>
                <MobileButton variant="success" size="sm" @click="showHistoryModal = true">
                  <Clock :size="12" />
                  {{ labels.viewPayments }} ({{ clientPayments.length }})
                </MobileButton>
              </template>
            </MobileSectionTitle>

            <MobileEmpty v-if="clientOrders.length === 0" :text="labels.noOrders" class="rounded-xl border border-line bg-surface !py-6" />

            <div
              v-else
              v-for="order in sortedClientOrders"
              :key="order.orderId || order.id"
              role="button"
              tabindex="0"
              @click="jumpToOrder(order)"
              @keydown.enter.prevent="jumpToOrder(order)"
              @keydown.space.prevent="jumpToOrder(order)"
              class="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-line bg-surface p-3 transition-transform active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
            >
              <div class="min-w-0 flex-1 pr-0">
                <div class="flex items-center gap-2 min-w-0 flex-wrap">
                  <span class="truncate font-mono text-xs font-bold text-primary">{{ order.orderId }}</span>
                  <MobileBadge v-if="isFullRefund(order)" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
                  <MobileBadge v-else :tone="statusTone(order.payment_status)">{{ translatePaymentStatus(order.payment_status) }}</MobileBadge>
                  <MobileBadge v-if="hasPartialRefund(order)" tone="warning">{{ $tv("Devuelto") }}</MobileBadge>
                </div>
                  <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formatDateOnly(order.time) || '—' }} · {{ paymentMethodLabel(order.paymentMethod) }}</p>
                  <p
                    v-if="order.due_date"
                    class="mt-0.5 truncate font-mono text-[10px]"
                    :class="Number(order.overdue_days || 0) > 0 ? 'text-danger font-bold' : 'text-muted'"
                  >
                    {{ labels.dueDate }}: {{ formatDateOnly(order.due_date) }}
                    <span v-if="Number(order.overdue_days || 0) > 0"> · {{ order.overdue_days }} {{ labels.overdueDays }}</span>
                  </p>
                </div>
                <div class="min-w-0 max-w-[48%] shrink-0 text-right">
                  <p class="truncate font-mono text-sm font-black tabular-nums text-primary" :title="formatMoney(netOrderTotal(order))">{{ formatMoney(netOrderTotal(order)) }}</p>
                  <p v-if="orderRefundedAmount(order) > 0" class="truncate text-[10px] font-bold text-warning" :title="formatMoney(orderRefundedAmount(order))">{{ $tv("Devuelto") }}: {{ formatMoney(orderRefundedAmount(order)) }}</p>
                  <p v-if="Number(order.paid_amount_usd || 0) > 0" class="truncate text-[10px] text-muted" :title="formatMoney(order.paid_amount_usd)">{{ labels.paid }}: {{ formatMoney(order.paid_amount_usd) }}</p>
                  <p v-if="Number(order.unpaid_usd || 0) > 0" class="truncate text-[10px] font-bold text-danger" :title="formatMoney(order.unpaid_usd)">{{ labels.balance }}: {{ formatMoney(order.unpaid_usd) }}</p>
                </div>
              </div>
            </div>

          </template>

      <template #footer>
        <div class="flex gap-2">
          <div class="min-w-0 flex-1">
            <MobileButton variant="secondary" block class="!px-2 !text-[13px]" @click="showStatementSheet = true">
              <FileText :size="16" />
              {{ labels.statement }}
            </MobileButton>
          </div>
          <div v-if="canPay && Number(selectedClient?.debt) > 0" class="min-w-0 flex-1">
            <!-- 底部固定收款按钮：滚动到订单历史也能随时登记回款 -->
            <MobileButton block class="!px-2 !text-[13px]" @click="showPaymentSheet = true">
              <HandCoins :size="17" />
              {{ labels.registerPayment }}
            </MobileButton>
          </div>
        </div>
      </template>
    </MobileDetailSheet>

    <MobileClientStatementSheet
      :open="showStatementSheet"
      :client="selectedClient"
      @close="showStatementSheet = false"
    />

    <MobileBottomSheet
      :open="showHistoryModal"
      :title="labels.paymentHistory"
      :aria-label="labels.paymentHistory"
      panel-class="h-[85dvh] max-h-[92dvh]"
      body-class="space-y-3 bg-surface px-4 pt-3"
      @close="showHistoryModal = false"
    >
      <template #subtitle>
        <p class="mt-0.5 truncate text-[11px] text-muted">{{ selectedClient ? clientDisplayName(selectedClient) : '' }}</p>
      </template>
      <MobileEmpty v-if="clientPayments.length === 0" :text="labels.noPayments" />
      <div
        v-else
        v-for="pay in clientPayments"
        :key="pay.id"
        class="flex items-center justify-between gap-3 rounded-xl border p-4"
        :class="pay.voided_at ? 'border-danger/25 bg-danger/5 opacity-80' : 'border-success/30 bg-success/10'"
      >
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-1.5">
            <p
              class="truncate font-mono text-lg font-bold tabular-nums"
              :class="pay.voided_at ? 'text-muted line-through' : 'text-success'"
              :title="formatMoney(pay.amount_usd)"
            >+ {{ formatMoney(pay.amount_usd) }}</p>
            <MobileBadge v-if="pay.voided_at" tone="danger">{{ $tv("ANULADO") }}</MobileBadge>
          </div>
          <p v-if="pay.original_currency && pay.original_currency !== 'USD'" class="mt-0.5 truncate font-mono text-[10px] font-bold text-muted">
            {{ formatNumber(Number(pay.original_amount || 0), 2) }} {{ pay.original_currency }}
          </p>
          <p class="mt-1 truncate font-mono text-[11px] text-muted">{{ formatPaymentTimestamp(pay.timestamp) }}</p>
          <p v-if="pay.voided_at" class="mt-1 text-[10px] font-bold text-danger">
            {{ $tv("Anulado por") }} {{ pay.voided_by || '—' }}
          </p>
          <p v-if="pay.void_reason" class="mt-0.5 break-words text-[10px] text-danger">
            {{ $tv("Motivo") }}: {{ pay.void_reason }}
          </p>
          <p v-if="pay.notes" class="mt-1 break-words text-[10px] text-muted opacity-70">{{ pay.notes }}</p>
        </div>
        <span
          class="shrink-0 rounded px-2.5 py-1 text-[11px] font-bold"
          :class="pay.voided_at ? 'bg-danger/10 text-danger' : 'bg-success/20 text-success'"
        >{{ paymentMethodLabel(pay.payment_method) }}</span>
      </div>
    </MobileBottomSheet>

    <MobilePaymentSheet
      :open="showPaymentSheet"
      :client="selectedClient"
      @close="showPaymentSheet = false"
      @saved="handlePaymentSaved"
    />
  </div>
</template>

<script setup>
import { useClientCreditControl } from "../composables/useClientCreditControl";
import { computed, ref, onMounted, onUnmounted, onActivated, onDeactivated, watch } from "vue";
import { Phone, MessageCircle, HandCoins, ChevronRight, Clock, Users, FileText } from "lucide-vue-next";
import {
  fetchMobileCached,
  getPendingMobilePaymentsForClient,
  MOBILE_QUEUE_CHANGED_EVENT,
  MOBILE_PAYMENT_SYNCED_EVENT,
} from "./offline";
import { formatMoney, formatNumber, formatBsAmount } from "../utils/money";
import { clientDisplayName, clientSecondaryName, formatDiscountPercent } from "../utils/clientDisplay";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localize, localizeReactive, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobilePaymentSheet from "./MobilePaymentSheet.vue";
import MobileClientStatementSheet from "./MobileClientStatementSheet.vue";
import MobilePageHeader from "./ui/MobilePageHeader.vue";
import { useMobileHeaderSlot } from "./ui/useMobileHeaderSlot.js";
// 顶栏交给布局的固定槽位，页面内不再各写 sticky
const { target: headerTarget, disabled: headerTeleportDisabled } = useMobileHeaderSlot();
import MobileButton from "./ui/MobileButton.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSearchInput from "./ui/MobileSearchInput.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";

const labels = localizeReactive({
  title: "Clientes",
  totalReceivable: "Total por cobrar",
  totalClients: "Clientes totales",
  searchPlaceholder: "Buscar cliente, teléfono...",
  lastPayment: "Último pago",
  noPayment: "sin registro",
  tabDebt: "Con Deuda",
  tabClean: "Sin Deuda",
  tabAll: "Todos",
  noClients: "No hay clientes registrados.",
  detailTitle: "Detalles del cliente",
  noStore: "Sin tienda",
  regularClient: "Normal",
  currentDebt: "Deuda actual",
  debt: "Deuda",
  creditLimit: "Límite de crédito",
  paymentTerms: "Plazo de pago",
  days: "días",
  notes: "Notas",
  clientData: "Datos del Cliente",
  phone: "Teléfono",
  address: "Dirección",
  call: "Llamar",
  agingTitle: "Resumen de Antigüedad",
  agingCurrent: "Por Vencer",
  aging1_30: "1-30 Días",
  aging31_60: "31-60 Días",
  aging60Plus: "60+ Días",
  orderHistory: "Historial de facturas",
  nearestDue: "Vencimiento más próximo",
  noDueDate: "Sin fecha de vencimiento",
  overdueStatus: "Estado de vencimiento",
  overdueDays: "días vencido(s)",
  upToDate: "Al día",
  dueDate: "Vence",
  viewPayments: "Ver Pagos",
  noOrders: "Sin pedidos registrados.",
  paid: "Pagado",
  balance: "Saldo",
  paymentHistory: "Historial de Pagos",
  noPayments: "Sin pagos registrados.",
  registerPayment: "Registrar cobro",
  statement: "Estado de cuenta",
  paymentPending: "Pendiente de sincronizar",
  paymentFailed: "Error al sincronizar"
});

const { showToast } = useNotifications();
const { currentLang } = useI18n();

const clients = ref([]);
const searchQuery = ref("");
const statusFilter = ref("ALL");
const page = ref(1);
const pageSize = 20;
const hasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const isRefreshing = ref(false);
const hasLoadedClients = ref(false);
const listError = ref(false);
let listRequestId = 0;
let lastLoadedAt = 0;
const totalDebt = ref(0);
const totalClients = ref(0);
const debtClients = ref(0);
const cleanClients = ref(0);
let searchTimeout = null;

const selectedClient = ref(null);
const currentAging = ref(null);
const clientOrders = ref([]);
const clientPayments = ref([]);
const clientPendingPayments = ref([]);
const localPendingPayments = ref([]);
const detailError = ref(false);
const pendingPaymentsForClient = computed(() => {
  const seen = new Set();
  const rows = [];
  for (const item of localPendingPayments.value) {
    if (!item?.request_id || seen.has(item.request_id)) continue;
    seen.add(item.request_id);
    rows.push({
      request_id: item.request_id,
      amount: item.payload?.amount,
      currency: item.payload?.currency,
      payment_method: item.payload?.payment_method,
      local_pending: true,
      sync_error: item.sync_error || "",
    });
  }
  for (const pay of clientPendingPayments.value) {
    if (!pay?.request_id || seen.has(pay.request_id)) continue;
    seen.add(pay.request_id);
    rows.push(pay);
  }
  return rows;
});
let detailRequestId = 0;
// 客户详情里的订单：未付/部分付款的排前面，已付清的排后面，同组按时间倒序
const sortedClientOrders = computed(() => {
  const hasBalance = (order) => (Number(order.unpaid_usd || 0) > 0 ? 1 : 0);
  return [...clientOrders.value].sort((a, b) => {
    if (hasBalance(a) !== hasBalance(b)) return hasBalance(b) - hasBalance(a);
    return String(b.time || "").localeCompare(String(a.time || ""));
  });
});
const showHistoryModal = ref(false);
const showPaymentSheet = ref(false);
const showStatementSheet = ref(false);
const canPay = ref(false);
const isDetailLoading = ref(false);

const statusOptions = computed(() => [
  { key: "ALL", label: labels.tabAll, tone: "primary", count: totalClients.value },
  { key: "DEBT", label: labels.tabDebt, tone: "danger", count: debtClients.value },
  { key: "CLEAN", label: labels.tabClean, tone: "primary", count: cleanClients.value },
]);

const hasActiveClientFilters = computed(
  () => Boolean(searchQuery.value.trim()) || statusFilter.value !== "ALL",
);

const translatePaymentStatus = (status) => {
  void currentLang.value;
  if (status === 'PAID') return localize("PAGADO");
  if (status === 'PARTIAL') return localize("ABONADO");
  if (status === 'UNPAID') return localize("PENDIENTE");
  return status || localize("PENDIENTE");
};

const normalizeWhatsApp = (phone) => {
  const digits = String(phone || "").replace(/\D/g, "");
  if (!digits) return "";
  return digits.startsWith("58") ? digits : `58${digits.replace(/^0/, "")}`;
};

const telHref = (phone) => `tel:${String(phone || "").replace(/[^\d+]/g, "")}`;

const statusTone = (status) => {
  if (status === 'PAID') return 'success';
  if (status === 'UNPAID') return 'danger';
  if (status === 'PARTIAL') return 'warning';
  return 'neutral';
};

const orderRefundedAmount = (order) =>
  Math.max(0, Number(order?.refundedAmountUsd ?? order?.refunded_amount_usd ?? 0));
const isFullRefund = (order) =>
  order?.status === 'REFUNDED' || order?.refund_status === 'FULL';
const hasPartialRefund = (order) =>
  !isFullRefund(order) && (order?.refund_status === 'PARTIAL' || orderRefundedAmount(order) > 0);
const netOrderTotal = (order) =>
  Math.max(0, Number(order?.totalUsd || order?.total_usd || 0) - orderRefundedAmount(order));

const fetchClients = async (reset = false, silent = false, preserveLoaded = false) => {
  let requestId = listRequestId;
  const resumePage = page.value;
  const previousCount = clients.value.length;
  if (reset) {
    const initialLoad = !hasLoadedClients.value;
    requestId = ++listRequestId;
    page.value = 1;
    hasMore.value = true;
    listError.value = false;
    isLoadingMore.value = false;
    // 保留旧列表直到新数据返回；只有首屏才清空并显示骨架屏。
    if (!silent) {
      if (initialLoad) {
        clients.value = [];
        isLoading.value = true;
        isRefreshing.value = false;
      } else {
        isRefreshing.value = true;
      }
    }
  } else {
    if (!hasMore.value || isLoadingMore.value || isLoading.value || isRefreshing.value) return;
    isLoadingMore.value = true;
  }

  try {
    const q = encodeURIComponent(searchQuery.value.trim());
    const res = await fetchMobileCached(`/api/clients/paginated?page=${page.value}&page_size=${pageSize}&q=${q}&status=${statusFilter.value}`);
    if (!res.ok) throw new Error("clients_load_failed");
    const data = res.data || {};
    if (requestId !== listRequestId) return;
    const items = Array.isArray(data.items) ? data.items : [];
    const total = Number(data.total || 0);
    if (reset && preserveLoaded && previousCount > items.length) {
      // 切回页面只刷新第一页并与已加载的后续页合并，保留列表长度和滚动位置。
      const freshIds = new Set(items.map((item) => item.id));
      const tail = clients.value.filter((item) => !freshIds.has(item.id));
      clients.value = [...items, ...tail];
      page.value = resumePage;
      hasMore.value = clients.value.length < total;
    } else if (reset) {
      clients.value = items;
      if (clients.value.length >= total) {
        hasMore.value = false;
      } else {
        hasMore.value = true;
        page.value += 1;
      }
    } else {
      const seenIds = new Set(clients.value.map((item) => item.id));
      clients.value = [...clients.value, ...items.filter((item) => !seenIds.has(item.id))];
      if (clients.value.length >= total) {
        hasMore.value = false;
      } else {
        hasMore.value = true;
        page.value += 1;
      }
    }
    hasLoadedClients.value = true;
    lastLoadedAt = Date.now();
    totalDebt.value = Number(data.total_debt || 0);
    totalClients.value = Number(data.client_count || 0);
    debtClients.value = Number(data.debt_client_count || 0);
    cleanClients.value = Number(data.clean_client_count || 0);
    listError.value = false;
  } catch (error) {
    if (requestId !== listRequestId) return;
    console.error(error);
    if (reset && !hasLoadedClients.value) {
      listError.value = true;
    } else {
      showToast(localize("No se pudieron cargar los datos."), "error");
    }
  } finally {
    if (requestId === listRequestId) {
      isLoading.value = false;
      isRefreshing.value = false;
      isLoadingMore.value = false;
    }
  }
};

const refresh = async () => {
  await fetchClients(true, true, true);
};
defineExpose({ refresh });

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    searchTimeout = null;
    fetchClients(true);
  }, 500);
};

const clearSearch = () => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  fetchClients(true);
};

const handleTabChange = (tab) => {
  if (searchTimeout) {
    clearTimeout(searchTimeout);
    searchTimeout = null;
  }
  statusFilter.value = tab;
  fetchClients(true);
};

// 同一个客户再次打开时先展示上次的详情，再后台静默更新，避免每次都闪骨架屏。
const detailCache = new Map();

const applyDetailData = (data) => {
  currentAging.value = data?.aging || null;
  clientOrders.value = data?.orders || [];
  clientPayments.value = data?.payments || [];
  clientPendingPayments.value = data?.pendingPayments || [];
};

const loadLocalPendingPayments = async (clientId = selectedClient.value?.id) => {
  if (!clientId) {
    localPendingPayments.value = [];
    return;
  }
  localPendingPayments.value = await getPendingMobilePaymentsForClient(clientId).catch(() => []);
};

const openDetail = (client) => {
  selectedClient.value = client;
  detailError.value = false;
  loadLocalPendingPayments(client.id);
  const cached = detailCache.get(client.id);
  if (cached) {
    applyDetailData(cached);
    isDetailLoading.value = false;
    loadDetailData(client, { background: true });
    return;
  }
  currentAging.value = null;
  clientOrders.value = [];
  clientPayments.value = [];
  clientPendingPayments.value = [];
  loadDetailData(client);
};

const closeDetail = () => {
  selectedClient.value = null;
};

const retryDetail = () => {
  if (!selectedClient.value) return;
  loadDetailData(selectedClient.value, {
    background: detailCache.has(selectedClient.value.id),
  });
};

const loadDetailData = async (client, { background = false } = {}) => {
  if (!client?.id) return;
  const requestId = ++detailRequestId;
  detailError.value = false;
  if (!background) isDetailLoading.value = true;
  try {
    const [agingRes, ordersRes, paymentsRes, pendingRes] = await Promise.all([
      fetchMobileCached(`/api/clients/${client.id}/aging`),
      fetchMobileCached(`/api/pos/orders/paginated?client_id=${client.id}&page=1&page_size=100`),
      fetchMobileCached(`/api/clients/${client.id}/payments`),
      canPay.value
        ? fetchMobileCached(`/api/mobile/payments?client_id=${client.id}&status=PENDING&limit=20`)
        : Promise.resolve(null),
    ]);
    if (requestId !== detailRequestId || selectedClient.value?.id !== client.id) return;

    const failed = !agingRes.ok || !ordersRes.ok || !paymentsRes.ok || (pendingRes && !pendingRes.ok);
    detailError.value = Boolean(failed);

    if (agingRes.ok) currentAging.value = agingRes.data;
    if (ordersRes.ok) clientOrders.value = ordersRes.data?.items || [];
    if (paymentsRes.ok) clientPayments.value = paymentsRes.data || [];
    if (pendingRes?.ok) clientPendingPayments.value = pendingRes.data?.items || [];
    await loadLocalPendingPayments(client.id);
    if (!failed) {
      detailCache.set(client.id, {
        aging: currentAging.value,
        orders: clientOrders.value,
        payments: clientPayments.value,
        pendingPayments: clientPendingPayments.value,
      });
    }
  } catch (error) {
    if (requestId !== detailRequestId || selectedClient.value?.id !== client.id) return;
    console.error(error);
    detailError.value = true;
  } finally {
    if (requestId === detailRequestId) isDetailLoading.value = false;
  }
};

const fetchPaymentAccess = async () => {
  try {
    const res = await fetchMobileCached("/api/mobile/payments/access");
    if (!res.ok) {
      canPay.value = false;
      return;
    }
    canPay.value = Boolean(res.data?.can_write);
  } catch (error) {
    canPay.value = false;
  }
};

const handlePaymentSaved = async () => {
  showPaymentSheet.value = false;
  if (!selectedClient.value) return;
  try {
    const res = await fetchMobileCached(`/api/clients/${selectedClient.value.id}`);
    if (res.ok) {
      selectedClient.value = { ...selectedClient.value, ...(res.data || {}) };
    }
  } catch (error) {
    console.error(error);
  }
  if (selectedClient.value) {
    await loadDetailData(selectedClient.value, { background: true });
    await loadLocalPendingPayments(selectedClient.value.id);
  }
  fetchClients(true, true);
};

const handleOfflineQueueChanged = () => {
  if (selectedClient.value) loadLocalPendingPayments(selectedClient.value.id);
};
const handleOfflinePaymentSynced = () => {
  if (selectedClient.value) {
    loadDetailData(selectedClient.value, { background: true });
    loadLocalPendingPayments(selectedClient.value.id);
  }
  fetchClients(true, true);
};

const formatDateOnly = (value) => {
  const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return value ? String(value) : "";
  const lang = currentLang.value;
  if (lang === "zh") return `${match[1]}-${match[2]}-${match[3]}`;
  if (lang === "en") return `${match[2]}/${match[3]}/${match[1]}`;
  return `${match[3]}/${match[2]}/${match[1]}`;
};

const formatPaymentTimestamp = (value) => {
  const raw = String(value || "");
  const match = raw.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return formatDateOnly(raw);
  const lang = currentLang.value;
  const datePart = lang === "zh"
    ? `${match[1]}-${match[2]}-${match[3]}`
    : lang === "en"
      ? `${match[2]}/${match[3]}/${match[1]}`
      : `${match[3]}/${match[2]}/${match[1]}`;
  return `${datePart} ${match[4]}:${match[5]}`;
};

const jumpToOrder = (order) => {
  if (!order?.orderId) return;
  // 直接切到订单页并带上整单数据：详情层在原位置接力打开，中间不露出列表。
  window.dispatchEvent(
    new CustomEvent('navigate-to-order', { detail: { orderId: order.orderId, order } }),
  );
};

const isCopyableValue = (value) => {
  const text = String(value ?? "").trim();
  if (!text) return false;
  return !["-", "—", "–", "n/a", "null", "undefined"].includes(text.toLowerCase());
};

const copyToClipboard = async (value) => {
  if (!isCopyableValue(value)) return;
  const text = String(value).trim();
  let copied = false;
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      copied = true;
    }
  } catch (error) {
    copied = false;
  }
  if (!copied) {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    textArea.style.position = "fixed";
    textArea.style.opacity = "0";
    textArea.setAttribute("readonly", "");
    document.body.appendChild(textArea);
    textArea.select();
    try {
      copied = document.execCommand("copy");
    } catch (error) {
      copied = false;
    }
    textArea.remove();
  }
  showToast(
    copied ? localize("Copiado con éxito") : localize("No se pudo copiar"),
    copied ? "success" : "error",
  );
};

const sendMobileWhatsApp = () => {
  if (!selectedClient.value?.phone) return;
  const phone = normalizeWhatsApp(selectedClient.value.phone);
  if (!phone) return;
  const name = clientDisplayName(selectedClient.value);
  const lang = currentLang.value;
  const greeting = lang === "zh"
    ? `您好 ${name}，我们是 NOVA POS。`
    : lang === "en"
      ? `Hello ${name}, greetings from NOVA POS.`
      : `Hola ${name}, le saludamos de NOVA POS.`;
  const text = encodeURIComponent(greeting);
  window.open(`https://wa.me/${phone}?text=${text}`, '_blank', 'noopener');
};

const loadMoreTrigger = ref(null);
let observer = null;

const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();

onMounted(async () => {
  loadClientCreditControl();
  fetchClients(true);
  fetchPaymentAccess();
  window.addEventListener(MOBILE_QUEUE_CHANGED_EVENT, handleOfflineQueueChanged);
  window.addEventListener(MOBILE_PAYMENT_SYNCED_EVENT, handleOfflinePaymentSynced);
  observer = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && hasMore.value && !isLoading.value && !isLoadingMore.value && !isRefreshing.value) {
      fetchClients(false);
    }
  }, { rootMargin: "200px" });
});

const ACTIVATE_REFRESH_MS = 30_000;
let hasActivated = false;
onActivated(() => {
  if (!hasActivated) {
    hasActivated = true;
    return;
  }
  if (lastLoadedAt && Date.now() - lastLoadedAt < ACTIVATE_REFRESH_MS) return;
  refresh();
});

onUnmounted(() => {
  if (observer) observer.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
  window.removeEventListener(MOBILE_QUEUE_CHANGED_EVENT, handleOfflineQueueChanged);
  window.removeEventListener(MOBILE_PAYMENT_SYNCED_EVENT, handleOfflinePaymentSynced);
});

onDeactivated(() => {
  showHistoryModal.value = false;
  showPaymentSheet.value = false;
  showStatementSheet.value = false;
  selectedClient.value = null;
});

watch(loadMoreTrigger, (element) => {
  if (!observer) return;
  observer.disconnect();
  if (element) observer.observe(element);
});

watch(selectedClient, (client) => {
  if (client) return;
  showHistoryModal.value = false;
  showPaymentSheet.value = false;
  showStatementSheet.value = false;
  detailRequestId += 1;
  isDetailLoading.value = false;
});
</script>
