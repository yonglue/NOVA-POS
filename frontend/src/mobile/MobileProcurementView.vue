<template>
  <div class="min-h-full bg-surface-raised pb-24">
    <header class="sticky top-0 z-10 border-b border-line bg-surface-raised/90 px-5 pb-3 pt-6 backdrop-blur-xl">
      <div class="flex items-center justify-between gap-3">
        <h1 class="flex items-center gap-2 text-xl font-black text-primary">
          <Truck :size="22" class="text-accent" />
          {{ labels.title }}
        </h1>
        <MobileRefreshButton :action="refresh" :label="$tv('Actualizar')" />
      </div>

      <div class="relative mt-3 overflow-hidden rounded-2xl bg-gradient-to-br from-accent to-accent/80 p-4 text-white shadow-lg">
        <div class="absolute -right-8 -top-10 h-32 w-32 rounded-full bg-white/10 blur-2xl"></div>
        <div class="relative z-10">
          <div class="flex items-start justify-between gap-3">
            <div>
              <p class="text-[10px] font-bold uppercase tracking-widest text-white/75">{{ labels.pendingToReceive }}</p>
              <h2 v-if="hasPermission('data:cost_view')" class="mt-1 font-mono text-3xl font-black tabular-nums">{{ formatMoney(pendingValue) }}</h2>
              <h2 v-else class="mt-1 font-mono text-3xl font-black tabular-nums">{{ pendingCount }}</h2>
            </div>
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-white/15 bg-white/15 backdrop-blur">
              <PackageCheck :size="20" />
            </div>
          </div>
          <div class="mt-3 grid grid-cols-3 gap-2 border-t border-white/15 pt-3">
            <button type="button" @click="activeTab = 'overdue'" class="text-left active:opacity-80">
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.overdue }}</p>
              <p class="mt-0.5 font-mono text-lg font-black" :class="overdueCount ? 'text-warning' : 'text-white/85'">{{ overdueCount }}</p>
            </button>
            <div>
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.next7Days }}</p>
              <p class="mt-0.5 font-mono text-lg font-black text-white/85">{{ dueSoonCount }}</p>
            </div>
            <div>
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.partial }}</p>
              <p class="mt-0.5 font-mono text-lg font-black text-white/85">{{ partialCount }}</p>
            </div>
          </div>
        </div>
      </div>

      <div class="mt-4 flex rounded-xl bg-surface-muted p-1">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          class="flex flex-1 items-center justify-center gap-1 rounded-lg py-2 text-[11px] font-bold transition-all active:scale-95"
          :class="activeTab === tab.key ? 'bg-surface text-primary shadow-sm' : 'text-muted'"
          @click="activeTab = tab.key"
        >
          {{ tab.label }}
          <span v-if="tab.count" class="font-mono text-[10px]" :class="activeTab === tab.key ? 'text-accent' : 'text-muted'">{{ tab.count }}</span>
        </button>
      </div>

      <div class="relative mt-3">
        <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          v-model="search"
          type="search"
          :placeholder="labels.searchPlaceholder"
          class="w-full rounded-xl border border-line bg-surface py-3 pl-10 pr-4 text-sm outline-none shadow-sm"
        />
      </div>
    </header>

    <main class="mt-4 space-y-3 px-5">
      <div v-if="loading && orders.length === 0" class="space-y-3">
        <div v-for="i in 4" :key="i" class="animate-pulse rounded-2xl border border-line bg-surface p-4 shadow-sm">
          <div class="mb-3 flex justify-between">
            <div class="h-4 w-32 rounded bg-surface-muted"></div>
            <div class="h-4 w-16 rounded bg-surface-muted"></div>
          </div>
          <div class="h-3 w-3/4 rounded bg-surface-muted"></div>
          <div class="mt-4 h-2 w-full rounded bg-surface-muted"></div>
        </div>
      </div>

      <div v-else-if="loadError" class="rounded-2xl border border-danger/20 bg-danger/5 p-4 text-center">
        <AlertTriangle :size="24" class="mx-auto text-danger" />
        <p class="mt-2 text-sm font-bold text-danger">{{ labels.loadError }}</p>
        <button class="mt-3 rounded-lg bg-danger/10 px-4 py-2 text-xs font-bold text-danger" @click="loadOrders">{{ labels.retry }}</button>
      </div>

      <div v-else-if="filteredOrders.length === 0" class="py-16 text-center text-xs text-muted">
        <ClipboardList :size="34" class="mx-auto mb-3 text-muted/50" />
        {{ labels.noOrders }}
      </div>

      <template v-else>
      <article
        v-for="order in filteredOrders"
        :key="order.id"
        class="overflow-hidden rounded-2xl border border-line bg-surface shadow-sm active:scale-[0.99] transition-transform"
        @click="openDetail(order)"
      >
        <div class="flex items-start justify-between gap-3 px-4 pt-4">
          <div class="min-w-0">
            <p class="truncate text-[10px] font-black uppercase tracking-wider text-accent">{{ supplierName(order.supplier_id) }}</p>
            <p class="mt-1 font-mono text-sm font-black text-primary">{{ order.po_no }}</p>
          </div>
          <span class="shrink-0 rounded-md px-2 py-1 text-[10px] font-bold" :class="statusClass(order.status)">
            {{ statusLabel(order.status) }}
          </span>
        </div>

        <div v-if="hasPermission('data:cost_view')" class="mt-3 grid grid-cols-3 gap-2 px-4 text-[11px]">
          <div>
            <p class="text-muted">{{ labels.total }}</p>
            <p class="mt-1 font-mono text-sm font-black text-primary">{{ formatMoney(order.total_amount_usd) }}</p>
          </div>
          <div>
            <p class="text-muted">{{ labels.received }}</p>
            <p class="mt-1 font-mono text-sm font-black text-success">{{ formatMoney(orderReceivedAmount(order)) }}</p>
          </div>
          <div>
            <p class="text-muted">{{ labels.pending }}</p>
            <p class="mt-1 font-mono text-sm font-black text-warning">{{ formatMoney(orderPendingAmount(order)) }}</p>
          </div>
        </div>
        <div v-else class="mt-3 flex items-center justify-between px-4 text-[11px]">
          <span class="text-muted">{{ orderItemCount(order) }} SKUs</span>
          <span class="font-mono font-bold text-primary">{{ orderProgressPercent(order) }}%</span>
        </div>

        <div v-if="orderProgressPercent(order) < 100" class="mt-3 px-4">
          <div class="flex items-center justify-between text-[10px] font-bold text-muted">
            <span>{{ labels.receiveProgress }}</span>
            <span>{{ orderProgressPercent(order) }}%</span>
          </div>
          <div class="mt-1 h-1 overflow-hidden rounded-full bg-surface-muted">
            <div
              class="h-full rounded-full bg-accent/80 transition-all"
              :style="{ width: orderProgressPercent(order) + '%' }"
            ></div>
          </div>
        </div>

        <div class="mt-3 flex items-center justify-between gap-3 border-t border-line/60 px-4 py-3">
          <div class="flex min-w-0 flex-1 items-center gap-1.5 text-[10px] text-muted">
            <CalendarDays :size="13" class="shrink-0" />
            <span class="truncate">{{ labels.expected }} {{ formatDate(order.expected_date) }}</span>
            <span v-if="isOverdue(order)" class="shrink-0 font-bold text-danger">· {{ labels.overdue }}</span>
          </div>
          <button
            v-if="isReceivable(order) && canReceive"
            type="button"
            class="flex shrink-0 items-center gap-1 rounded-lg bg-accent px-3 py-2 text-[11px] font-bold text-white shadow-sm active:scale-95"
            @click.stop="openReceive(order)"
          >
            <PackageCheck :size="14" />
            {{ labels.receive }}
          </button>
          <button
            v-else
            type="button"
            class="shrink-0 rounded-lg bg-surface-muted px-3 py-2 text-[11px] font-bold text-secondary active:scale-95"
            @click.stop="openDetail(order)"
          >
            {{ labels.detail }}
          </button>
        </div>
      </article>

      <p v-if="filteredOrders.length" class="pb-4 pt-1 text-center text-[10px] text-muted">
        {{ filteredOrders.length }} {{ labels.orders }}
      </p>
      </template>
    </main>

    <!-- Detalle de orden -->
    <Teleport to="body">
      <div v-if="detailVisible && detailOrder" data-mobile-no-top class="fixed inset-0 z-[160] flex flex-col bg-surface" :style="swipeStyle">
        <header class="flex items-center justify-between gap-3 border-b border-line bg-surface px-4 pb-3 pt-[calc(12px+env(safe-area-inset-top))]">
          <button type="button" class="flex h-10 w-10 items-center justify-center rounded-full bg-surface-muted text-primary active:scale-90" :aria-label="labels.close" @click="detailVisible = false">
            <ArrowLeft :size="21" />
          </button>
          <div class="min-w-0 text-center">
            <p class="text-[10px] font-bold uppercase tracking-widest text-muted">{{ labels.detailTitle }}</p>
            <p class="truncate font-mono text-sm font-black text-primary">{{ detailOrder.po_no }}</p>
          </div>
          <div class="w-10 shrink-0 text-right">
            <span class="rounded-md px-1.5 py-1 text-[9px] font-bold" :class="statusClass(detailOrder.status)">{{ statusLabel(detailOrder.status) }}</span>
          </div>
        </header>

        <div class="flex-1 overflow-y-auto px-4 pb-28 pt-4">
          <section class="rounded-2xl border border-line bg-surface p-4">
            <div class="flex items-start justify-between gap-3">
              <div>
                <p class="text-[10px] font-bold uppercase tracking-widest text-muted">{{ labels.supplier }}</p>
                <p class="mt-1 text-sm font-black text-primary">{{ supplierName(detailOrder.supplier_id) }}</p>
              </div>
              <div class="text-right text-[10px] text-muted">
                <p>{{ labels.created }} {{ formatDate(detailOrder.created_at) }}</p>
                <p class="mt-1">{{ labels.expected }} {{ formatDate(detailOrder.expected_date) }}</p>
              </div>
            </div>
            <div v-if="hasPermission('data:cost_view')" class="mt-4 grid grid-cols-3 gap-2 border-t border-line/60 pt-3 text-[11px]">
              <div>
                <p class="text-muted">{{ labels.total }}</p>
                <p class="mt-1 font-mono text-sm font-black text-primary">{{ formatMoney(detailOrder.total_amount_usd) }}</p>
              </div>
              <div>
                <p class="text-muted">{{ labels.received }}</p>
                <p class="mt-1 font-mono text-sm font-black text-success">{{ formatMoney(orderReceivedAmount(detailOrder)) }}</p>
              </div>
              <div>
                <p class="text-muted">{{ labels.pending }}</p>
                <p class="mt-1 font-mono text-sm font-black text-warning">{{ formatMoney(orderPendingAmount(detailOrder)) }}</p>
              </div>
            </div>
            <div v-else class="mt-4 flex items-center justify-between border-t border-line/60 pt-3 text-[11px]">
              <span class="text-muted">{{ detailItems.length }} SKUs</span>
              <span class="font-mono font-bold text-primary">{{ orderProgressPercent(detailOrder) }}%</span>
            </div>
            <div class="mt-3 flex items-center justify-between text-[10px] text-muted">
              <span>{{ labels.terms }} {{ detailOrder.payment_terms_days ?? 0 }} {{ labels.days }}</span>
              <span>{{ labels.invoice }} {{ detailOrder.supplier_invoice_no || "—" }}</span>
            </div>
            <div v-if="detailOrder.notes" class="mt-3 border-t border-line/60 pt-2 text-[11px] leading-5 text-secondary">
              {{ detailOrder.notes }}
            </div>
            <button
              type="button"
              class="mt-4 flex w-full items-center justify-center gap-2 rounded-xl border border-line bg-surface-raised py-2.5 text-xs font-bold text-primary shadow-sm active:scale-[0.98] disabled:opacity-40"
              :disabled="isDownloadingPdf"
              @click="downloadPurchaseOrderPdf(detailOrder)"
            >
              <FileDown :size="15" />
              {{ hasPermission("data:cost_view") ? labels.pdfFull : labels.pdfReceipt }}
            </button>
          </section>

          <section class="mt-4">
            <div class="mb-2 flex items-center justify-between">
              <h2 class="text-sm font-black text-primary">{{ labels.lines }}</h2>
              <span class="text-[10px] font-bold text-muted">{{ detailItems.length }} SKUs</span>
            </div>
            <div class="space-y-2">
              <div v-for="(item, index) in detailItems" :key="index" class="rounded-xl border border-line bg-surface p-3">
                <div class="flex items-start justify-between gap-2">
                  <div class="min-w-0">
                    <p class="text-sm font-bold leading-tight text-primary">{{ item.name }}</p>
                    <p class="mt-1 font-mono text-[10px] text-muted">{{ item.oem }} · {{ item.brand || "GENERAL" }}</p>
                  </div>
                  <span v-if="hasPermission('data:cost_view')" class="shrink-0 font-mono text-sm font-black text-primary">{{ formatMoney(item.unit_price) }}</span>
                  <span v-else class="shrink-0 font-mono text-xs font-bold text-muted">{{ Number(item.quantity || 0) }} ×</span>
                </div>
                <div class="mt-2 grid grid-cols-3 gap-2 rounded-lg bg-surface-raised p-2 text-[10px]">
                  <div><p class="text-muted">{{ labels.orderedQty }}</p><p class="mt-0.5 font-mono font-bold text-primary">{{ Number(item.quantity || 0) }}</p></div>
                  <div><p class="text-muted">{{ labels.receivedQty }}</p><p class="mt-0.5 font-mono font-bold text-success">{{ receivedQtyForItem(detailOrder, item) }}</p></div>
                  <div><p class="text-muted">{{ labels.pendingQty }}</p><p class="mt-0.5 font-mono font-bold text-warning">{{ pendingQtyForItem(detailOrder, item) }}</p></div>
                </div>
              </div>
            </div>
          </section>
        </div>

        <footer v-if="canReceive" class="border-t border-line bg-surface px-4 pb-[calc(14px+env(safe-area-inset-bottom))] pt-3">
          <button type="button" class="w-full rounded-xl bg-accent py-3.5 text-sm font-black text-white shadow-lg shadow-accent/20 active:scale-[0.98] disabled:opacity-40" :disabled="!isReceivable(detailOrder)" @click="openReceive(detailOrder)">
            {{ isReceivable(detailOrder) ? labels.receiveTitle : labels.nothingPending }}
          </button>
        </footer>
      </div>
    </Teleport>

    <!-- Recepción -->
    <Teleport to="body">
      <div v-if="receiveVisible && receiveOrder" data-mobile-no-top class="fixed inset-0 z-[170] flex flex-col bg-surface" :style="swipeStyle">
        <header class="flex items-center justify-between gap-3 border-b border-line bg-surface px-4 pb-3 pt-[calc(12px+env(safe-area-inset-top))]">
          <button type="button" class="flex h-10 w-10 items-center justify-center rounded-full bg-surface-muted text-primary active:scale-90" :aria-label="labels.close" @click="receiveVisible = false">
            <ArrowLeft :size="21" />
          </button>
          <div class="min-w-0 text-center">
            <p class="text-[10px] font-bold uppercase tracking-widest text-muted">{{ labels.receiveTitle }}</p>
            <p class="truncate font-mono text-sm font-black text-primary">{{ receiveOrder.po_no }}</p>
          </div>
          <div class="w-10 shrink-0"></div>
        </header>

        <div class="flex-1 overflow-y-auto px-4 pb-36 pt-4">
          <div class="rounded-2xl border border-accent/20 bg-accent/5 p-4">
            <template v-if="hasPermission('data:cost_view')">
              <p class="text-[10px] font-bold uppercase tracking-widest text-accent">{{ labels.receiveTotal }}</p>
              <div class="mt-1 flex items-end justify-between gap-2">
                <p class="font-mono text-2xl font-black text-accent">{{ formatMoney(receiveTotal) }}</p>
                <p class="text-right text-[10px] text-muted">
                  {{ labels.pendingAfter }}<br />
                  <span class="font-mono font-bold text-secondary">{{ formatMoney(receivePendingAfter) }}</span>
                </p>
              </div>
            </template>
            <template v-else>
              <p class="text-[10px] font-bold uppercase tracking-widest text-accent">{{ labels.receiveNow }}</p>
              <p class="mt-1 font-mono text-2xl font-black text-accent">{{ receiveQtyTotal }} / {{ receiveQtyPending }}</p>
            </template>
          </div>

          <p class="mt-3 text-[11px] leading-5 text-muted">{{ labels.receiveSubtitle }}</p>

          <div class="mt-3 flex items-center gap-2">
            <div class="relative flex-1">
              <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <input
                v-model="receiveFilter"
                type="search"
                :placeholder="labels.receiveFilter"
                class="w-full rounded-xl border border-line bg-surface py-2.5 pl-9 pr-3 text-xs outline-none"
              />
            </div>
            <button type="button" class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-white shadow-sm active:scale-95" :aria-label="labels.scan" @click="scannerVisible = true">
              <ScanLine :size="20" />
            </button>
          </div>

          <div class="mt-3 space-y-2">
            <div v-if="filteredReceiveLines.length === 0" class="py-8 text-center text-xs text-muted">{{ labels.noLines }}</div>
            <div v-for="line in filteredReceiveLines" :key="line.key" class="rounded-xl border border-line bg-surface p-3">
              <div class="flex items-start justify-between gap-2">
                <div class="min-w-0">
                  <p class="text-sm font-bold leading-tight text-primary">{{ line.name }}</p>
                  <p class="mt-1 font-mono text-[10px] text-muted">{{ line.oem }} · {{ line.brand || "GENERAL" }}</p>
                </div>
                <div class="shrink-0 text-right text-[10px] text-muted">
                  <p>{{ labels.orderedQty }} <span class="font-mono font-bold text-primary">{{ line.quantity }}</span></p>
                  <p class="mt-0.5">{{ labels.pendingQty }} <span class="font-mono font-bold text-warning">{{ line.pending }}</span></p>
                </div>
              </div>
              <div class="mt-3 flex items-center justify-between gap-2 border-t border-line/60 pt-2">
                <span class="text-[10px] font-bold text-muted">{{ labels.receiveNow }}</span>
                <div class="flex items-center gap-1 rounded-lg bg-surface-raised p-1">
                  <button type="button" class="flex h-8 w-8 items-center justify-center rounded-md bg-surface text-primary shadow-sm active:scale-90" :disabled="line.receive_qty <= 0" @click="changeReceiveQty(line, -1)">
                    <Minus :size="15" />
                  </button>
                  <input
                    v-model.number="line.receive_qty"
                    type="number"
                    min="0"
                    :max="line.pending"
                    class="h-8 w-12 rounded-md border border-line bg-surface text-center font-mono text-sm font-black text-primary outline-none"
                    @input="clampReceiveQty(line)"
                  />
                  <button type="button" class="flex h-8 w-8 items-center justify-center rounded-md bg-accent/10 text-accent shadow-sm active:scale-90 disabled:opacity-40" :disabled="line.receive_qty >= line.pending" @click="changeReceiveQty(line, 1)">
                    <Plus :size="15" />
                  </button>
                </div>
              </div>
              <div class="mt-2 flex items-center justify-between text-[10px]">
                <span v-if="line.receive_qty > line.pending" class="font-bold text-danger">{{ labels.exceeds }}</span>
                <span v-else-if="hasPermission('data:cost_view')" class="text-muted">{{ labels.unitCost }} {{ formatMoney(line.unit_price) }}</span>
                <span v-else class="text-muted">{{ line.receive_qty }} / {{ line.pending }}</span>
                <span v-if="hasPermission('data:cost_view')" class="font-mono font-bold text-primary">{{ formatMoney(Number(line.receive_qty || 0) * Number(line.unit_price || 0)) }}</span>
              </div>
            </div>
          </div>
        </div>

        <footer class="border-t border-line bg-surface px-4 pb-[calc(14px+env(safe-area-inset-bottom))] pt-3">
          <div class="mb-2 flex items-center justify-between text-[11px]">
            <span class="text-muted">{{ hasPermission('data:cost_view') ? labels.receiveTotal : labels.receiveNow }}</span>
            <span class="font-mono text-sm font-black text-accent">{{ hasPermission('data:cost_view') ? formatMoney(receiveTotal) : `${receiveQtyTotal} / ${receiveQtyPending}` }}</span>
          </div>
          <div class="flex gap-2">
            <button type="button" class="rounded-xl bg-surface-muted px-4 py-3 text-xs font-bold text-secondary active:scale-95 disabled:opacity-40" :disabled="!receiveHasPending" @click="fillReceiveAll">
              {{ labels.receiveAll }}
            </button>
            <button type="button" class="flex-1 rounded-xl bg-accent py-3 text-xs font-black text-white shadow-lg shadow-accent/20 active:scale-[0.98] disabled:opacity-40" data-license-write :disabled="!receiveValid || isReceiving" @click="confirmReceive()">
              {{ isReceiving ? labels.receiving : labels.receiveConfirm }}
            </button>
          </div>
        </footer>
      </div>
    </Teleport>

    <ApprovalPasswordModal
      :visible="priceAnomalyVisible"
      :title="$tv('Precio de compra anormal')"
      :message="priceAnomalyMessage"
      :require-password="priceAnomalyRequiresAdmin"
      :confirm-text="priceAnomalyRequiresAdmin ? $tv('Autorizar recepción') : $tv('Continuar')"
      :cancel-text="$tv('Cancelar')"
      :loading="isReceiving"
      :error="priceAnomalyError"
      @cancel="closePriceAnomaly"
      @confirm="handlePriceAnomalyConfirm"
    />

    <MobileScannerModal
      :visible="scannerVisible"
      mode="single"
      @close="scannerVisible = false"
      @scan="handleScanResult"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import {
  AlertTriangle,
  ArrowLeft,
  CalendarDays,
  ClipboardList,
  FileDown,
  Minus,
  PackageCheck,
  Plus,
  ScanLine,
  Search,
  Truck,
} from "lucide-vue-next";
import { formatMoney, formatPercent } from "../utils/money";
import { apiFetch, formatApiError, readApiError } from "../utils/api";
import { useI18n, localize } from "../composables/useI18n";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import MobileScannerModal from "./MobileScannerModal.vue";
import MobileRefreshButton from "./MobileRefreshButton.vue";
import ApprovalPasswordModal from "../components/ApprovalPasswordModal.vue";

const { currentLang } = useI18n();
const { showToast } = useNotifications();

const LABELS = {
  es: {
    title: "Compras", refresh: "Actualizar",
    pendingToReceive: "Por recibir", pendingOrders: "órdenes pendientes", partial: "parciales",
    next7Days: "Próx. 7 días", overdueLabel: "Vencidas",
    tabPending: "Por recibir", tabOverdue: "Vencidas", tabReceived: "Recibidas", tabAll: "Todas",
    searchPlaceholder: "Buscar orden, proveedor o código...",
    noOrders: "No hay órdenes en este filtro.", loadError: "No se pudieron cargar las compras.", retry: "Reintentar",
    total: "Total", received: "Recibido", pending: "Pendiente", receiveProgress: "Progreso",
    expected: "Llegada estimada", overdue: "Vencida", receive: "Recibir", detail: "Detalle", close: "Cerrar",
    detailTitle: "Detalle de compra", supplier: "Proveedor", created: "Creada", terms: "Plazo", days: "días",
    invoice: "Factura", lines: "Productos", orderedQty: "Pedido", receivedQty: "Recibido", pendingQty: "Pendiente",
    pdfFull: "PDF con precios", pdfReceipt: "PDF de recepción",
    receiveTitle: "Recibir mercancía", nothingPending: "Nada pendiente por recibir",
    receiveSubtitle: "Registra la cantidad real recibida. Solo lo que marques aquí entrará al inventario y a la cuenta por pagar.",
    receiveTotal: "Total a recibir", pendingAfter: "Quedará pendiente", receiveAll: "Recibir todo", receiveNow: "Recibir ahora",
    receiveConfirm: "Confirmar recepción", receiving: "Procesando...", invalid: "Cantidad inválida", exceeds: "No puede superar lo pendiente.",
    noLines: "No hay productos que coincidan.", receiveFilter: "Buscar producto o código...",
    scan: "Escanear", scanNotFound: "Código no encontrado en esta orden.", scanComplete: "Este producto ya se recibió completo.",
    scanAdded: "agregado a la recepción", success: "Recepción registrada.", partialSuccess: "Recepción parcial registrada.",
    error: "No se pudo registrar la recepción.", order: "orden", orders: "órdenes",
    stPending: "Pendiente", stPartial: "Parcial", stReceived: "Recibida", stCancelled: "Anulada",
  },
  zh: {
    title: "采购", refresh: "刷新",
    pendingToReceive: "待收货金额", pendingOrders: "待收订单", partial: "部分收货",
    next7Days: "未来 7 天", overdueLabel: "已逾期",
    tabPending: "待收货", tabOverdue: "已逾期", tabReceived: "已收货", tabAll: "全部",
    searchPlaceholder: "搜索采购单、供应商或编码...",
    noOrders: "当前筛选下没有采购单。", loadError: "采购单加载失败。", retry: "重试",
    total: "订单总额", received: "已收", pending: "待收", receiveProgress: "收货进度",
    expected: "预计到货", overdue: "已逾期", receive: "收货", detail: "详情", close: "关闭",
    detailTitle: "采购单详情", supplier: "供应商", created: "创建", terms: "账期", days: "天",
    invoice: "发票", lines: "商品明细", orderedQty: "订购", receivedQty: "已收", pendingQty: "待收",
    pdfFull: "PDF（含价格）", pdfReceipt: "PDF 收货联",
    receiveTitle: "收货", nothingPending: "没有待收数量",
    receiveSubtitle: "填写实际收到的数量。只有这里填写的数量会进入库存和供应商应付。",
    receiveTotal: "本次收货金额", pendingAfter: "收货后仍待收", receiveAll: "全部收货", receiveNow: "本次收货",
    receiveConfirm: "确认收货", receiving: "提交中...", invalid: "数量无效", exceeds: "不能超过待收数量。",
    noLines: "没有匹配的商品。", receiveFilter: "搜索商品或编码...",
    scan: "扫码", scanNotFound: "该编码不在本采购单中。", scanComplete: "该商品已全部收完。",
    scanAdded: "已加入本次收货", success: "收货已登记。", partialSuccess: "部分收货已登记。",
    error: "收货登记失败。", order: "采购单", orders: "采购单",
    stPending: "待收货", stPartial: "部分收货", stReceived: "已收货", stCancelled: "已取消",
  },
  en: {
    title: "Purchases", refresh: "Refresh",
    pendingToReceive: "To receive", pendingOrders: "pending orders", partial: "partial",
    next7Days: "Next 7 days", overdueLabel: "Overdue",
    tabPending: "To receive", tabOverdue: "Overdue", tabReceived: "Received", tabAll: "All",
    searchPlaceholder: "Search order, supplier or code...",
    noOrders: "No purchase orders in this filter.", loadError: "Could not load purchases.", retry: "Retry",
    total: "Total", received: "Received", pending: "Pending", receiveProgress: "Progress",
    expected: "Expected", overdue: "Overdue", receive: "Receive", detail: "Detail", close: "Close",
    detailTitle: "Purchase order detail", supplier: "Supplier", created: "Created", terms: "Terms", days: "days",
    invoice: "Invoice", lines: "Items", orderedQty: "Ordered", receivedQty: "Received", pendingQty: "Pending",
    pdfFull: "PDF with prices", pdfReceipt: "Receipt PDF",
    receiveTitle: "Receive goods", nothingPending: "Nothing pending to receive",
    receiveSubtitle: "Enter the actual quantity received. Only what you enter here will update inventory and accounts payable.",
    receiveTotal: "Receipt total", pendingAfter: "Still pending", receiveAll: "Receive all", receiveNow: "Receive now",
    receiveConfirm: "Confirm receipt", receiving: "Processing...", invalid: "Invalid quantity", exceeds: "Cannot exceed pending quantity.",
    noLines: "No matching items.", receiveFilter: "Search item or code...",
    scan: "Scan", scanNotFound: "Code not found in this purchase order.", scanComplete: "This item is already fully received.",
    scanAdded: "added to receipt", success: "Receipt registered.", partialSuccess: "Partial receipt registered.",
    error: "Could not register receipt.", order: "order", orders: "orders",
    stPending: "Pending", stPartial: "Partial", stReceived: "Received", stCancelled: "Cancelled",
  },
};

const labels = computed(() => LABELS[currentLang.value] || LABELS.es);
const { hasPermission } = usePermissions();
const canReceive = hasPermission("procurement:receive");

const orders = ref([]);
const suppliers = ref([]);
const loading = ref(false);
const loadError = ref(false);
const activeTab = ref("pending");
const search = ref("");

const detailVisible = ref(false);
const detailOrder = ref(null);
const isDownloadingPdf = ref(false);
const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0;
let touchStartY = 0;

const swipeStyle = computed(() => ({
  transform: `translateX(${swipeX.value}px)`,
  transition: isSwiping.value ? "none" : "transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)",
}));

const onSwipeStart = (event) => {
  if (priceAnomalyVisible.value) return;
  if (!detailVisible.value && !receiveVisible.value) return;
  touchStartX = event.touches[0].clientX;
  touchStartY = event.touches[0].clientY;
  isSwiping.value = true;
};

const onSwipeMove = (event) => {
  if (!isSwiping.value) return;
  const deltaX = event.touches[0].clientX - touchStartX;
  const deltaY = event.touches[0].clientY - touchStartY;
  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY) && touchStartX < 50) {
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};

const onSwipeEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) {
    if (receiveVisible.value) {
      receiveVisible.value = false;
    } else if (detailVisible.value) {
      detailVisible.value = false;
    }
  }
  swipeX.value = 0;
};
const receiveVisible = ref(false);
const receiveOrder = ref(null);
const priceAnomalyVisible = ref(false);
const priceAnomalyItems = ref([]);
const priceAnomalyRequiresAdmin = ref(false);
const priceAnomalyError = ref("");
const priceAnomalyHeader = ref("");
const receiveLines = ref([]);
const receiveFilter = ref("");
const isReceiving = ref(false);
const scannerVisible = ref(false);

const statusLabel = (status) => ({
  PENDING: labels.value.stPending,
  PARTIALLY_RECEIVED: labels.value.stPartial,
  RECEIVED: labels.value.stReceived,
  CANCELLED: labels.value.stCancelled,
}[status] || status);

const statusClass = (status) => ({
  PENDING: "bg-warning/10 text-warning",
  PARTIALLY_RECEIVED: "bg-accent/10 text-accent",
  RECEIVED: "bg-success/10 text-success",
  CANCELLED: "bg-surface-muted text-muted",
}[status] || "bg-surface-muted text-muted");

const supplierName = (id) => {
  const supplier = suppliers.value.find((s) => s.id === id);
  return supplier?.name || `#${id}`;
};

const parseItems = (order) => {
  if (!order?.items_json) return [];
  try {
    const parsed = JSON.parse(order.items_json);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
};

const parseReceivedMap = (order) => {
  if (!order?.received_items_json) return {};
  try {
    const rows = JSON.parse(order.received_items_json);
    return (Array.isArray(rows) ? rows : []).reduce((map, item) => {
      if (item.received_quantity !== undefined && item.received_quantity !== null) {
        map[itemKey(item.oem, item.brand)] = Number(item.received_quantity || 0);
      }
      return map;
    }, {});
  } catch {
    return {};
  }
};

const itemKey = (oem, brand) => `${String(oem || "").trim().toUpperCase()}::${String(brand || "GENERAL").trim().toUpperCase() || "GENERAL"}`;

const receivedQtyForItem = (order, item) => {
  const map = parseReceivedMap(order);
  const key = itemKey(item.oem, item.brand);
  if (key in map) return map[key];
  return order?.status === "RECEIVED" ? Number(item.quantity || 0) : 0;
};

const pendingQtyForItem = (order, item) => Math.max(0, Number(item.quantity || 0) - receivedQtyForItem(order, item));

const orderReceivedAmount = (order) => {
  if (Number(order?.received_amount_usd) > 0) return Number(order.received_amount_usd);
  return order?.status === "RECEIVED" ? Number(order.total_amount_usd || 0) : 0;
};

const orderPendingAmount = (order) => Math.max(0, Number(order?.total_amount_usd || 0) - orderReceivedAmount(order));

const orderTotalQty = (order) =>
  parseItems(order).reduce((sum, item) => sum + Number(item.quantity || 0), 0);

const orderReceivedQty = (order) =>
  parseItems(order).reduce((sum, item) => sum + receivedQtyForItem(order, item), 0);

const orderProgressPercent = (order) => {
  const total = orderTotalQty(order);
  if (!total) return order?.status === "RECEIVED" ? 100 : 0;
  return Math.min(100, Math.round((orderReceivedQty(order) / total) * 100));
};

const orderItemCount = (order) => {
  if (order?.items_count != null) return Number(order.items_count);
  return parseItems(order).length;
};

const isReceivable = (order) => ["PENDING", "PARTIALLY_RECEIVED"].includes(order?.status);

const isOverdue = (order) => {
  if (!isReceivable(order) || !order?.expected_date) return false;
  return String(order.expected_date).slice(0, 10) < localDateKey();
};

const localDateKey = (date = new Date()) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const formatDate = (value) => {
  if (!value) return "—";
  return String(value).replace("T", " ").slice(0, 10);
};

const pendingOrders = computed(() => orders.value.filter(isReceivable));
const pendingCount = computed(() => pendingOrders.value.length);
const partialCount = computed(() => pendingOrders.value.filter((o) => o.status === "PARTIALLY_RECEIVED").length);
const pendingValue = computed(() => pendingOrders.value.reduce((sum, order) => sum + orderPendingAmount(order), 0));
const overdueCount = computed(() => pendingOrders.value.filter(isOverdue).length);
const dueSoonCount = computed(() => {
  const today = localDateKey();
  const date = new Date();
  date.setDate(date.getDate() + 7);
  const weekAhead = localDateKey(date);
  return pendingOrders.value.filter((order) => {
    const expected = String(order.expected_date || "").slice(0, 10);
    return expected >= today && expected <= weekAhead;
  }).length;
});

const tabs = computed(() => [
  { key: "pending", label: labels.value.tabPending, count: pendingCount.value },
  { key: "overdue", label: labels.value.tabOverdue, count: overdueCount.value },
  { key: "received", label: labels.value.tabReceived, count: orders.value.filter((o) => o.status === "RECEIVED").length },
  { key: "all", label: labels.value.tabAll, count: orders.value.length },
]);

const filteredOrders = computed(() => {
  const query = search.value.trim().toLowerCase();
  const statusRank = { PENDING: 0, PARTIALLY_RECEIVED: 1, RECEIVED: 2, CANCELLED: 3 };
  return orders.value
    .filter((order) => {
      if (activeTab.value === "pending" && !isReceivable(order)) return false;
      if (activeTab.value === "overdue" && !isOverdue(order)) return false;
      if (activeTab.value === "received" && order.status !== "RECEIVED") return false;
      if (!query) return true;
      return [order.po_no, supplierName(order.supplier_id), order.items_json]
        .join(" ")
        .toLowerCase()
        .includes(query);
    })
    .sort((a, b) => {
      const rankDiff = (statusRank[a.status] ?? 9) - (statusRank[b.status] ?? 9);
      if (rankDiff) return rankDiff;
      const dateA = a.expected_date || "9999-12-31";
      const dateB = b.expected_date || "9999-12-31";
      if (dateA !== dateB) return dateA < dateB ? -1 : 1;
      return Number(b.id) - Number(a.id);
    });
});

const detailItems = computed(() => (detailOrder.value ? parseItems(detailOrder.value) : []));

const openDetail = (order) => {
  detailOrder.value = order;
  detailVisible.value = true;
};

const downloadPurchaseOrderPdf = async (order) => {
  const id = Number(order?.id ?? order?.po_id);
  if (!Number.isInteger(id) || id <= 0 || isDownloadingPdf.value) return;
  isDownloadingPdf.value = true;
  try {
    const copy = hasPermission("data:cost_view") ? "full" : "receipt";
    const res = await apiFetch(`/api/purchase-orders/${id}/pdf?copy=${copy}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    const filename = `PO_${order.po_no || id}_${copy}.pdf`;
    const file = new File([blob], filename, { type: "application/pdf" });

    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: filename });
      return;
    }

    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  } catch (e) {
    if (e?.name !== "AbortError") {
      showToast(e?.message || localize("Error al generar PDF"), "error");
    }
  } finally {
    isDownloadingPdf.value = false;
  }
};

const openReceive = (order) => {
  receiveOrder.value = order;
  receiveFilter.value = "";
  receiveLines.value = parseItems(order).map((item) => {
    const received = receivedQtyForItem(order, item);
    const pending = Math.max(0, Number(item.quantity || 0) - received);
    return {
      ...item,
      key: itemKey(item.oem, item.brand),
      received,
      pending,
      receive_qty: pending,
    };
  });
  isReceiving.value = false;
  detailVisible.value = false;
  receiveVisible.value = true;
};

const filteredReceiveLines = computed(() => {
  const query = receiveFilter.value.trim().toLowerCase();
  if (!query) return receiveLines.value;
  return receiveLines.value.filter((line) => [line.name, line.oem, line.brand].join(" ").toLowerCase().includes(query));
});

const clampReceiveQty = (line) => {
  const value = Number(line.receive_qty || 0);
  if (!Number.isFinite(value) || value < 0) line.receive_qty = 0;
  if (value > line.pending) line.receive_qty = line.pending;
};

const changeReceiveQty = (line, delta) => {
  const next = Number(line.receive_qty || 0) + delta;
  line.receive_qty = Math.max(0, Math.min(line.pending, next));
};

const receiveHasPending = computed(() => receiveLines.value.some((line) => Number(line.pending || 0) > 0));

const fillReceiveAll = () => {
  receiveLines.value.forEach((line) => {
    line.receive_qty = line.pending;
  });
};

const receiveTotal = computed(() => receiveLines.value.reduce((sum, line) => sum + Number(line.receive_qty || 0) * Number(line.unit_price || 0), 0));
const receiveQtyTotal = computed(() => receiveLines.value.reduce((sum, line) => sum + Number(line.receive_qty || 0), 0));
const receiveQtyPending = computed(() => receiveLines.value.reduce((sum, line) => sum + Number(line.pending || 0), 0));

const priceAnomalyMessage = computed(() => {
  if (!hasPermission("data:cost_view")) {
    return `${priceAnomalyHeader.value}\n${labels.value.receiveSubtitle}`;
  }
  const lines = priceAnomalyItems.value.map((item) => {
    const direction = Number(item.deviation_pct || 0) > 0 ? "+" : "";
    return `${item.oem}: ${formatMoney(item.unit_price)} vs costo ${formatMoney(item.baseline_cost)} (${direction}${formatPercent(Number(item.deviation_pct || 0), 2)})`;
  });
  return [priceAnomalyHeader.value, ...lines].filter(Boolean).join("\n");
});

const receivePendingAfter = computed(() => receiveLines.value.reduce((sum, line) => sum + Math.max(0, Number(line.pending || 0) - Number(line.receive_qty || 0)) * Number(line.unit_price || 0), 0));

const receiveValid = computed(() => {
  if (!receiveLines.value.some((line) => Number(line.receive_qty || 0) > 0)) return false;
  return receiveLines.value.every((line) => {
    const qty = Number(line.receive_qty || 0);
    return Number.isFinite(qty) && qty >= 0 && qty <= Number(line.pending || 0);
  });
});

const handleScanResult = ({ code, matches }) => {
  scannerVisible.value = false;
  const first = matches?.[0];
  if (!first) {
    showToast(labels.value.scanNotFound, "error");
    return;
  }
  const line = receiveLines.value.find((entry) => entry.key === itemKey(first.oem, first.brand));
  if (!line) {
    showToast(labels.value.scanNotFound, "error");
    return;
  }
  if (line.pending <= 0) {
    showToast(labels.value.scanComplete, "error");
    return;
  }
  line.receive_qty = Math.min(line.pending, Number(line.receive_qty || 0) + 1);
  showToast(`${code} · ${line.name} ${labels.value.scanAdded}`);
};

const closePriceAnomaly = () => {
  if (isReceiving.value) return;
  priceAnomalyVisible.value = false;
  priceAnomalyError.value = "";
  priceAnomalyItems.value = [];
};

const handlePriceAnomalyConfirm = (pin = null) => {
  if (priceAnomalyRequiresAdmin.value && !pin) {
    priceAnomalyError.value = "Ingrese la contraseña de administrador.";
    return;
  }
  priceAnomalyVisible.value = false;
  priceAnomalyError.value = "";
  confirmReceive(true, pin);
};

const confirmReceive = async (confirmAnomaly = false, approvalPin = null) => {
  if (!receiveValid.value || !receiveOrder.value || isReceiving.value) return;
  isReceiving.value = true;
  try {
    const payload = {
      items: receiveLines.value
        .filter((line) => Number(line.receive_qty || 0) > 0)
        .map((line) => ({
          oem: line.oem,
          brand: line.brand,
          quantity: Number(line.receive_qty),
        })),
      ...(confirmAnomaly ? { confirm_price_anomaly: true } : {}),
      ...(approvalPin ? { approval_pin: approvalPin } : {}),
    };
    const res = await apiFetch(`/api/purchase-orders/${receiveOrder.value.id}/receive`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let errorPayload = null;
      try { errorPayload = await res.json(); } catch (e) {}
      const detail = errorPayload?.detail;
      if (res.status === 409 && (detail?.code === "PURCHASE_PRICE_ANOMALY" || detail?.code === "PURCHASE_PRICE_REQUIRES_ADMIN")) {
        priceAnomalyItems.value = detail.items || [];
        priceAnomalyRequiresAdmin.value = !!detail.requires_admin;
        priceAnomalyHeader.value = detail.message || "";
        priceAnomalyError.value = detail.code === "PURCHASE_PRICE_REQUIRES_ADMIN" ? (detail.message || "") : "";
        priceAnomalyVisible.value = true;
        return;
      }
      showToast(errorPayload ? formatApiError(errorPayload, res.status) : await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    showToast(data.po_status === "RECEIVED" ? labels.value.success : labels.value.partialSuccess);
    receiveVisible.value = false;
    detailVisible.value = false;
    await loadOrders();
  } catch (error) {
    console.error(error);
    showToast(labels.value.error, "error");
  } finally {
    isReceiving.value = false;
  }
};

const loadOrders = async () => {
  if (loading.value) return;
  loading.value = true;
  loadError.value = false;
  try {
    const [ordersRes, suppliersRes] = await Promise.all([
      apiFetch("/api/purchase-orders"),
      apiFetch("/api/suppliers"),
    ]);
    if (!ordersRes.ok || !suppliersRes.ok) {
      loadError.value = true;
      return;
    }
    orders.value = await ordersRes.json();
    suppliers.value = await suppliersRes.json();
    if (detailVisible.value && detailOrder.value) {
      const refreshed = orders.value.find((o) => o.id === detailOrder.value.id);
      if (refreshed) detailOrder.value = refreshed;
    }
  } catch (error) {
    console.error(error);
    loadError.value = true;
  } finally {
    loading.value = false;
  }
};

const refresh = () => loadOrders();
defineExpose({ refresh });

onMounted(() => {
  loadOrders();
  window.addEventListener("touchstart", onSwipeStart, { passive: true });
  window.addEventListener("touchmove", onSwipeMove, { passive: false });
  window.addEventListener("touchend", onSwipeEnd, { passive: true });
});

onUnmounted(() => {
  window.removeEventListener("touchstart", onSwipeStart);
  window.removeEventListener("touchmove", onSwipeMove);
  window.removeEventListener("touchend", onSwipeEnd);
});
</script>
