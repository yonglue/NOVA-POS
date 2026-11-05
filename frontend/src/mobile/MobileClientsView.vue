<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <!-- 顶部固定区 -->
    <div class="sticky top-0 z-10 bg-surface-raised/90 backdrop-blur-xl px-5 pt-6 pb-3 border-b border-line">
      <h1 class="text-lg font-bold text-primary flex items-center gap-1.5 mb-3">
        <Users :size="18" class="text-accent shrink-0" />
        <span>{{ labels.title }}</span>
      </h1>

      <!-- 总欠款主卡（固有色渐变，保留） -->
      <div class="bg-gradient-to-r from-rose-500 to-rose-600 rounded-xl p-4 shadow-sm mb-4 flex items-center justify-between">
        <div>
          <p class="text-[11px] font-bold text-white/80 uppercase tracking-wider">{{ labels.totalReceivable }}</p>
          <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">$ {{ formatMoney(totalDebt) }}</h2>
          <p class="text-[10px] text-white/80 font-medium mt-1">{{ labels.debtOf }} {{ debtClientCount }} {{ labels.clients }}</p>
        </div>
        <div class="w-12 h-12 ml-2 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-md shrink-0 border border-white/10">
          <HandCoins :size="24" stroke-width="2.5" class="text-white" />
        </div>
      </div>
      
      <div class="flex flex-col gap-3">
        <!-- 搜索框 (带一键清除) -->
        <div class="relative w-full">
          <Search :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="labels.searchPlaceholder"
            class="w-full bg-surface border border-line rounded-xl pl-10 pr-10 py-2.5 text-sm outline-none transition-colors shadow-sm"
          />
          <button
            v-if="searchQuery"
            @click="searchQuery = ''"
            class="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-surface-muted rounded-full text-muted hover:text-primary active:scale-90 transition-transform"
          >
            <X :size="14" />
          </button>
        </div>
        
        <!-- 状态 Tab -->
        <div class="flex w-full bg-surface-muted p-1 rounded-xl">
          <button @click="statusFilter = 'DEBT'" :class="statusFilter === 'DEBT' ? 'bg-surface shadow-sm text-danger' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabDebt }}</button>
          <button @click="statusFilter = 'CLEAN'" :class="statusFilter === 'CLEAN' ? 'bg-surface shadow-sm text-success' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabClean }}</button>
          <button @click="statusFilter = 'ALL'" :class="statusFilter === 'ALL' ? 'bg-surface shadow-sm text-primary' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all">{{ labels.tabAll }}</button>
        </div>
      </div>
    </div>

    <!-- 客户列表 -->
    <div v-if="isLoading" class="px-5 py-20 text-center">
      <div class="inline-block w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
    </div>
    <div v-else class="px-5 mt-4 space-y-3">
      <div
        v-for="client in filteredClients"
        :key="client.id"
        @click="openDetail(client)"
        data-testid="client-card"
        class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
      >
        <div class="flex flex-col w-full">
          <!-- 第一行：名字 + 箭头 -->
          <div class="flex justify-between items-center w-full">
            <h3 class="font-bold text-[15px] text-primary truncate pr-2">{{ client.name }}</h3>
            <ChevronRight :size="18" class="text-muted shrink-0" />
          </div>

          <!-- 第二行：编号 + 欠款金额 -->
          <div class="flex justify-between items-end w-full mt-3">
            <span class="text-xs font-black font-mono text-primary bg-surface-muted px-2.5 py-1 rounded-md border border-line shadow-sm">
              {{ client.client_code || 'S/N' }}
            </span>
            <span class="text-xl font-black font-mono tabular-nums tracking-tight leading-none" :class="Number(client.debt) > 0 ? 'text-danger' : 'text-muted'">
              $ {{ formatMoney(client.debt) }}
            </span>
          </div>
        </div>
      </div>
      
      <ListEndHint :has-data="filteredClients.length > 0" />
    </div>

    <!-- 悬浮新增按钮 -->
    <button
      @click="openCreateForm"
      data-testid="btn-add-client"
      class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform"
    >
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情全屏页 ==================== -->
    <Teleport to="body">
      <div
        v-if="drawerMode === 'read' && selectedClient"
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0 bg-surface">
          <button @click="closeDetail" class="p-2 -ml-2 rounded-full hover:bg-surface-muted transition-colors"><ArrowLeft :size="20" class="text-primary" /></button>
          <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
          <div class="flex items-center gap-1">
            <button @click="openEditForm" data-testid="btn-edit-client" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors"><Edit3 :size="18" /></button>
            <button @click="confirmDelete" data-testid="btn-delete-client" class="p-2 rounded-full text-danger hover:bg-danger/10 transition-colors"><Trash2 :size="18" /></button>
          </div>
        </header>

        <div class="flex-1 overflow-y-auto p-5 space-y-6 pb-24 overscroll-contain">
          <!-- 头像与基本信息 -->
          <div class="flex flex-col items-center justify-center pt-2">
            <div class="w-20 h-20 rounded-full bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-black text-3xl shadow-sm mb-3 shrink-0">
              {{ selectedClient.name.charAt(0).toUpperCase() }}
            </div>
            <h1 class="text-xl font-bold text-primary text-center px-4">{{ selectedClient.name }}</h1>
            <p class="text-sm text-muted mt-1">{{ selectedClient.store_name || labels.noStore }}</p>
            <div class="flex items-center justify-center gap-2 mt-2">
              <p class="text-xs font-mono text-accent bg-accent/10 px-2 py-0.5 rounded">{{ selectedClient.client_code || 'S/N' }}</p>
              <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-surface-muted text-secondary">{{ selectedClient.client_type || labels.regularClient }}</span>
            </div>
          </div>

          <!-- 当前欠款主卡（固有色渐变） -->
          <div class="bg-gradient-to-br from-rose-500 to-rose-600 rounded-xl p-5 shadow-sm">
            <p class="text-[11px] font-bold text-white/80 uppercase tracking-widest">{{ labels.currentDebt }}</p>
            <h2 class="text-4xl font-black text-white font-mono tabular-nums mt-1">$ {{ formatMoney(selectedClient.debt) }}</h2>
            <div class="mt-4 pt-4 border-t border-white/20 flex justify-between text-xs text-white/80">
              <span>{{ labels.creditLimit }}</span>
              <span class="font-bold font-mono">$ {{ formatMoney(selectedClient.credit_limit) }}</span>
            </div>
          </div>

          <!-- 客户信息卡 -->
          <div class="bg-surface p-4 rounded-xl border border-line space-y-3">
            <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ labels.clientData }}</h3>
            <div class="grid grid-cols-2 gap-x-3 gap-y-3 text-xs">
              <div @click="copyToClipboard(selectedClient.phone, 'phone')" class="cursor-pointer group active:bg-surface-muted p-1.5 rounded-lg -m-1.5 transition-colors">
                <p class="text-[10px] text-muted uppercase flex items-center gap-1">{{ labels.phone }} <span class="text-accent text-[9px] opacity-0 group-hover:opacity-100">{{ labels.copy }}</span></p>
                <p data-testid="client-phone-display" class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.phone || '-' }}</p>
              </div>
              <div @click="copyToClipboard(selectedClient.rif_or_cedula, 'rif')" class="cursor-pointer group active:bg-surface-muted p-1.5 rounded-lg -m-1.5 transition-colors">
                <p class="text-[10px] text-muted uppercase flex items-center gap-1">RIF <span class="text-accent text-[9px] opacity-0 group-hover:opacity-100">{{ labels.copy }}</span></p>
                <p class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.rif_or_cedula || '-' }}</p>
              </div>
              <div class="col-span-2">
                <p class="text-[10px] text-muted uppercase">{{ labels.address }}</p>
                <div class="flex items-start justify-between mt-0.5">
                  <p class="font-bold text-primary flex-1 pr-2">{{ selectedClient.address || '-' }}</p>
                  <button v-if="selectedClient.address" @click.stop="openMap(selectedClient.address)" class="shrink-0 px-2 py-1 bg-accent/10 text-accent rounded-lg text-[10px] font-bold flex items-center gap-1 active:scale-95 transition-transform"><MapPin :size="12" /> {{ labels.goBtn }}</button>
                </div>
              </div>
            </div>
          </div>

          <!-- 账龄卡 -->
          <div v-if="currentAging" class="bg-surface p-4 rounded-xl border border-line space-y-3">
            <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ labels.agingTitle }}</h3>
            <div class="grid grid-cols-4 gap-2 text-center text-xs">
              <div><p class="text-[10px] text-muted">{{ labels.agingCurrent }}</p><p class="font-bold text-primary font-mono mt-1">${{ currentAging.current.toFixed(2) }}</p></div>
              <div><p class="text-[10px] text-muted">{{ labels.aging1_30 }}</p><p class="font-bold text-warning font-mono mt-1">${{ currentAging.overdue_1_30.toFixed(2) }}</p></div>
              <div><p class="text-[10px] text-muted">{{ labels.aging31_60 }}</p><p class="font-bold text-danger font-mono mt-1">${{ currentAging.overdue_31_60.toFixed(2) }}</p></div>
              <div><p class="text-[10px] text-muted">{{ labels.aging60Plus }}</p><p class="font-bold text-danger font-mono mt-1">${{ currentAging.overdue_60_plus.toFixed(2) }}</p></div>
            </div>
          </div>

          <!-- 历史订单 -->
          <div class="space-y-2">
            <div class="flex justify-between items-center mb-1">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider ml-1">{{ labels.orderHistory }}</h3>
              <button
                @click="showHistoryModal = true; startDate = ''; endDate = ''; paymentSearch = ''"
                class="text-[10px] font-bold text-success bg-success/10 px-2 py-1 rounded-lg flex items-center gap-1 active:scale-95 transition-transform"
              >
                <Clock :size="12" />
                {{ labels.viewPayments }} ({{ clientPayments.length }})
              </button>
            </div>
            
            <div v-if="filteredClientOrders.length === 0" class="text-center py-6 text-xs text-muted bg-surface rounded-xl border border-line">
              {{ labels.noOrders }}
            </div>
            
            <div
              v-else
              v-for="order in filteredClientOrders"
              :key="order.orderId || order.id"
              @click="jumpToOrder(order.orderId)"
              class="bg-surface rounded-xl p-3 border border-line flex justify-between items-center active:scale-[0.98] transition-transform cursor-pointer"
            >
              <div class="flex-1 min-w-0 pr-3">
                <div class="flex items-center gap-2">
                  <span class="font-bold font-mono text-xs text-primary">{{ order.order_no || order.orderNo || order.orderId }}</span>
                  <span
                    class="text-[9px] px-1.5 py-0.5 rounded font-bold uppercase"
                    :class="{
                      'bg-success/10 text-success': (order.payment_status || order.paymentStatus) === 'PAID',
                      'bg-danger/10 text-danger': (order.payment_status || order.paymentStatus) === 'UNPAID',
                      'bg-warning/10 text-warning': (order.payment_status || order.paymentStatus) === 'PARTIAL',
                      'bg-surface-muted text-secondary': (order.status === 'REFUNDED' || order.payment_status === 'REFUNDED')
                    }"
                  >
                    {{ translatePaymentStatus(order.payment_status || order.paymentStatus) }}
                  </span>
                </div>
                <p class="text-[10px] text-muted mt-1 font-mono">{{ (order.created_at || order.time || '').substring(0, 10) }} · {{ order.payment_method || order.paymentMethod }}</p>
              </div>
              <div class="text-right shrink-0">
                <p class="text-sm font-black text-primary font-mono tabular-nums">${{ Number(order.total_usd || order.totalUsd || 0).toFixed(2) }}</p>
                <p class="text-[10px] text-muted" v-if="Number(order.paid_amount_usd || order.paidAmountUsd || 0) > 0">{{ labels.paid }}: ${{ Number(order.paid_amount_usd || order.paidAmountUsd || 0).toFixed(2) }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- 底部操作栏 -->
        <div class="absolute bottom-0 inset-x-0 p-3 bg-surface border-t border-line flex items-center gap-2 pb-[calc(env(safe-area-inset-bottom)+12px)] z-20">
          <button @click="shareMobileStatement" class="flex-1 h-12 bg-info/10 text-info rounded-xl flex items-center justify-center"><FileText :size="22" /></button>
          <button v-if="selectedClient.phone" @click="sendMobileWhatsApp" class="flex-1 h-12 bg-[#25D366]/10 text-[#25D366] rounded-xl flex items-center justify-center"><MessageCircle :size="22" /></button>
          <a v-if="selectedClient.phone" :href="`tel:${selectedClient.phone}`" class="flex-1 h-12 bg-accent/10 text-accent rounded-xl flex items-center justify-center"><Phone :size="22" /></a>
          <button v-if="Number(selectedClient.debt) > 0" @click="showPayModal = true" class="flex-1 h-12 bg-success text-white rounded-xl flex items-center justify-center"><HandCoins :size="22" /></button>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 编辑/新建全屏页 ==================== -->
    <Teleport to="body">
      <div
        v-if="drawerMode === 'create' || drawerMode === 'edit'"
        class="fixed inset-0 z-[150] flex flex-col bg-surface"
        :style="{ transform: `translateX(${swipeX}px)`, transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)', boxShadow: swipeX > 0 ? '-5px 0 15px rgba(0,0,0,0.1)' : 'none' }"
      >
        <header class="px-5 py-4 flex items-center justify-between border-b border-line shrink-0">
          <button @click="closeForm" class="text-secondary font-bold text-sm">{{ labels.cancel }}</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? labels.newClient : labels.editClient }}</h2>
          <button @click="saveClient" data-testid="btn-save-client" class="text-accent font-bold text-sm">{{ labels.save }}</button>
        </header>
        <div class="flex-1 overflow-y-auto p-5 space-y-4 pb-24">
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.clientCode }}</label><input v-model="formData.client_code" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.name }} *</label><input v-model="formData.name" data-testid="input-client-name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.store }}</label><input v-model="formData.store_name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.phone }}</label><input v-model="formData.phone" data-testid="input-client-phone" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.rifCedula }}</label><input v-model="formData.rif_or_cedula" data-testid="input-client-rif" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{ labels.clientType }}</label>
            <select v-model="formData.client_type" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none">
              <option value="Regular">{{ labels.typeRegular }}</option>
              <option value="Taller">{{ labels.typeTaller }}</option>
              <option value="Mayorista">{{ labels.typeMayor }}</option>
            </select>
          </div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.address }}</label><input v-model="formData.address" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.creditLimit }} ($)</label><input v-model.number="formData.credit_limit" data-testid="input-client-limit" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
            <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.paymentTerms }} ({{ labels.days }})</label><input v-model.number="formData.payment_terms" type="number" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ==================== 还款记录弹窗 ==================== -->
    <Teleport to="body">
      <Transition name="slide-up">
        <div v-if="showHistoryModal" class="fixed inset-0 z-[9999] bg-black/50 flex flex-col justify-end" @click.self="showHistoryModal = false">
          <div class="bg-surface w-full h-[85vh] rounded-t-3xl flex flex-col shadow-2xl overflow-hidden">
            <div class="shrink-0 bg-surface z-20">
              <div class="px-4 py-3 border-b border-line flex justify-between items-center">
                <div>
                  <h2 class="font-bold text-lg text-primary">{{ labels.paymentHistory }}</h2>
                  <p class="text-[10px] text-muted mt-0.5">{{ selectedClient?.name }}</p>
                </div>
                <button @click="showHistoryModal = false" class="p-2 bg-surface-raised rounded-full text-muted active:scale-90 transition-transform">
                  <X :size="20" />
                </button>
              </div>
              
              <div class="px-4 py-3 border-b border-line bg-surface-raised/50 flex flex-col gap-2.5">
                <div class="relative">
                  <Search :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                  <input v-model="paymentSearch" type="text" :placeholder="labels.searchPayment" class="w-full pl-8 pr-3 py-1.5 bg-surface border border-line rounded-lg text-xs outline-none" />
                </div>
                <div class="flex items-center gap-2">
                  <div class="relative flex-1 bg-surface border border-line rounded-lg flex items-center px-3 h-[38px] overflow-hidden">
                    <Calendar :size="14" class="text-muted mr-2 shrink-0" />
                    <span v-if="!startDate" class="text-muted text-[11px]">{{ labels.from }}</span>
                    <span v-else class="text-primary text-[11px] font-bold">{{ startDate }}</span>
                    <input type="date" v-model="startDate" class="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
                  </div>
                  <span class="text-muted text-xs">-</span>
                  <div class="relative flex-1 bg-surface border border-line rounded-lg flex items-center px-3 h-[38px] overflow-hidden">
                    <Calendar :size="14" class="text-muted mr-2 shrink-0" />
                    <span v-if="!endDate" class="text-muted text-[11px]">{{ labels.to }}</span>
                    <span v-else class="text-primary text-[11px] font-bold">{{ endDate }}</span>
                    <input type="date" v-model="endDate" class="absolute inset-0 opacity-0 cursor-pointer w-full h-full" />
                  </div>
                </div>
              </div>
            </div>

            <div class="flex-1 overflow-y-auto px-4 py-3 space-y-3 bg-surface">
              <div v-for="pay in filteredPayments" :key="pay.id" class="bg-success/10 rounded-xl p-4 border border-success/30 flex justify-between items-center">
                <div>
                  <p class="font-bold text-success text-lg font-mono tabular-nums">+ ${{ Number(pay.amount_usd).toFixed(2) }}</p>
                  <p class="text-[11px] text-muted font-mono mt-1">{{ pay.timestamp }}</p>
                  <p v-if="pay.notes" class="text-[10px] text-muted mt-1 opacity-70">{{ pay.notes }}</p>
                </div>
                <span class="text-[11px] font-bold text-success bg-success/20 px-2.5 py-1 rounded">{{ pay.payment_method }}</span>
              </div>
              <ListEndHint :has-data="filteredPayments.length > 0" />
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- 复制轻提示 -->
    <Teleport to="body">
      <Transition name="toast">
        <div v-if="copiedField || toastMsg" class="fixed top-14 left-0 right-0 z-[999999] flex justify-center pointer-events-none">
          <div class="bg-slate-800 text-white text-[11px] font-bold px-4 py-2 rounded-full shadow-lg flex items-center gap-1.5 tracking-wide">
            <CheckCircle2 :size="14" class="text-success" /> {{ toastMsg || labels.copied }}
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- 收款弹窗 -->
    <Teleport to="body">
      <div v-if="showPayModal" class="fixed inset-0 z-[200] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60" @click="showPayModal = false"></div>
        <div class="relative w-full bg-surface rounded-t-3xl p-5 z-[210] pb-[calc(env(safe-area-inset-bottom)+20px)]">
          <h2 class="font-bold text-sm text-primary mb-4">{{ labels.collectDebt }}</h2>
          <input type="number" v-model="payAmount" :placeholder="labels.amount" class="w-full bg-surface-raised border border-line rounded-xl p-3 mb-4" />
          <button @click="submitRepay" class="w-full py-3 bg-success text-white rounded-xl font-bold">{{ labels.confirm }}</button>
        </div>
      </div>
    </Teleport>

    <!-- 分享图片弹窗 -->
    <Teleport to="body">
      <div v-if="showShareModal" class="fixed inset-0 z-[250] flex flex-col items-center justify-center bg-black/80 backdrop-blur-sm p-4">
        <div class="w-full max-w-sm bg-surface rounded-2xl p-4 flex flex-col items-center shadow-2xl">
          <h3 class="font-bold text-primary mb-2 text-sm">{{ labels.accountStatement }}</h3>
          <p class="text-xs text-muted mb-4 text-center">{{ labels.shareHint }}</p>
          <img :src="shareImageUrl" class="w-full h-auto object-contain rounded-lg border border-line mb-4" />
          <button @click="showShareModal = false" class="w-full py-3 bg-accent text-white rounded-xl font-bold">{{ labels.close }}</button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { useI18n } from "../composables/useI18n";
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import { Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Plus, Edit3, Trash2, FileText, MapPin, CheckCircle2, Clock, X, Calendar, ChevronDown, Users } from "lucide-vue-next";
import { apiFetch } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { useTheme } from "../composables/useTheme";
import ListEndHint from "../components/ui/ListEndHint.vue";

// 临时硬编码文案（下一步接入 useI18n 后统一替换为 t.xxx）
const labels = {
  title: "Clientes",
  totalReceivable: "Total por cobrar",
  debtOf: "Deuda de",
  clients: "clientes",
  searchPlaceholder: "Buscar cliente, teléfono...",
  tabDebt: "Con Deuda",
  tabClean: "Sin Deuda",
  tabAll: "Todos",
  noClients: "No hay clientes registrados.",
  detailTitle: "Detalles del cliente",
  noStore: "Sin tienda",
  regularClient: "Regular",
  currentDebt: "Deuda actual",
  creditLimit: "Límite de crédito",
  clientData: "Datos del Cliente",
  phone: "Teléfono",
  copy: "(Copiar)",
  address: "Dirección",
  goBtn: "Ir",
  agingTitle: "Resumen de Antigüedad",
  agingCurrent: "Por Vencer",
  aging1_30: "1-30 Días",
  aging31_60: "31-60 Días",
  aging60Plus: "60+ Días",
  orderHistory: "Historial de Pedidos",
  viewPayments: "Ver Pagos",
  noOrders: "Sin pedidos registrados.",
  paid: "Pagado",
  paymentHistory: "Historial de Pagos",
  searchPayment: "Buscar pago...",
  from: "Desde",
  to: "Hasta",
  noPayments: "Sin pagos registrados.",
  copied: "Copiado con éxito",
  collectDebt: "Cobro de Deuda",
  amount: "Monto",
  confirm: "Confirmar",
  accountStatement: "Estado de Cuenta",
  shareHint: "Mantén presionada la imagen para guardarla en tu galería.",
  close: "Cerrar",
  cancel: "Cancelar",
  newClient: "Nuevo Cliente",
  editClient: "Editar Cliente",
  save: "Guardar",
  clientCode: "Código Cliente",
  name: "Nombre",
  store: "Tienda",
  rifCedula: "RIF / Cédula",
  clientType: "Tipo de Cliente",
  typeRegular: "Regular",
  typeTaller: "Taller",
  typeMayor: "Mayorista",
  paymentTerms: "Plazo",
  days: "Días",
};

const { isDark } = useTheme();
const { showSuccessModal } = useNotifications();

const clients = ref([]);
const searchQuery = ref("");
const statusFilter = ref("DEBT");
const isLoading = ref(true);
const selectedClient = ref(null);
const drawerMode = ref("read");
const currentAging = ref(null);
const activeAgingFilter = ref(null);
const { t, lang } = useI18n();
const clientOrders = ref([]);

const translatePaymentStatus = (status) => {
  if (status === 'PAID') return 'PAGADO';
  if (status === 'PARTIAL') return 'ABONADO';
  if (status === 'UNPAID') return 'PENDIENTE';
  return status || 'PENDIENTE';
};

const filteredClientOrders = computed(() => {
  if (!activeAgingFilter.value) return clientOrders.value;
  
  const now = new Date();
  return clientOrders.value.filter(o => {
    if ((o.payment_status || o.paymentStatus) === 'PAID') return false;
    
    const orderDate = new Date(o.time || o.created_at);
    const diffTime = Math.abs(now - orderDate);
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    
    if (activeAgingFilter.value === '1_30' && diffDays > 0 && diffDays <= 30) return true;
    if (activeAgingFilter.value === '31_60' && diffDays > 30 && diffDays <= 60) return true;
    if (activeAgingFilter.value === '60_plus' && diffDays > 60) return true;
    if (activeAgingFilter.value === 'current' && diffDays === 0) return true;
    
    return false;
  });
});
const copiedField = ref(null);
const toastMsg = ref("");
const clientPayments = ref([]);
const showHistoryModal = ref(false);
const startDate = ref("");
const endDate = ref("");
const paymentSearch = ref("");

const filteredPayments = computed(() => {
  let result = clientPayments.value;
  
  const sDate = startDate.value;
  const eDate = endDate.value;

  if (sDate || eDate) {
    result = result.filter(p => {
      const pDate = (p.timestamp || "").substring(0, 10);
      if (sDate && pDate < sDate) return false;
      if (eDate && pDate > eDate) return false;
      return true;
    });
  }
  
  if (paymentSearch.value.trim()) {
    const q = paymentSearch.value.toLowerCase();
    result = result.filter(p => 
      (p.payment_method && p.payment_method.toLowerCase().includes(q)) ||
      (p.notes && p.notes.toLowerCase().includes(q)) ||
      (p.reference_no && p.reference_no.toLowerCase().includes(q))
    );
  }
  
  return result;
});
let toastTimer = null;
const showToast = (msg) => {
  toastMsg.value = msg;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastMsg.value = ""; }, 2500);
};

const formData = ref({ client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" });

const showPayModal = ref(false);
const payAmount = ref(0);
const showShareModal = ref(false);
const shareImageUrl = ref("");

const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0;
let touchStartY = 0;

const formatMoney = (n) => Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const debtClientCount = computed(() => {
  return clients.value.filter(c => (Number(c.debt) || 0) > 0).length;
});

const totalDebt = computed(() => clients.value.reduce((sum, c) => sum + (Number(c.debt) || 0), 0));

// ★ 核心修复：有搜索词时忽略 tab 过滤，全库搜索
const filteredClients = computed(() => {
  let result = clients.value;
  const hasQuery = searchQuery.value.trim().length > 0;

  if (hasQuery) {
    // 有搜索词：跨 tab 全库搜索，用户体验更好
    const q = searchQuery.value.toLowerCase().trim();
    result = result.filter(c =>
      (c.name && c.name.toLowerCase().includes(q)) ||
      (c.client_code && c.client_code.toLowerCase().includes(q)) ||
      (c.phone && c.phone.toLowerCase().includes(q)) ||
      (c.store_name && c.store_name.toLowerCase().includes(q)) ||
      (c.rif_or_cedula && c.rif_or_cedula.toLowerCase().includes(q))
    );
  } else {
    // 无搜索词：按 tab 过滤
    if (statusFilter.value === 'DEBT') {
      result = result.filter(c => (Number(c.debt) || 0) >= 0.01);
    } else if (statusFilter.value === 'CLEAN') {
      result = result.filter(c => (Number(c.debt) || 0) <= 0);
    }
  }

  result = [...result];
  result.sort((a, b) => (b.id || 0) - (a.id || 0));

  return result;
});

const fetchClients = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch("/api/clients");
    if (res.ok) clients.value = await res.json();
  } finally { isLoading.value = false; }
};

const fetchClientPayments = async (client) => {
  if (!client) return;
  try {
    const res = await apiFetch(`/api/clients/${encodeURIComponent(client.name)}/payments`);
    if (res.ok) {
      clientPayments.value = await res.json();
    } else {
      console.error("加载还款记录失败:", await res.text());
    }
  } catch (e) { console.error(e); }
};

const fetchClientOrders = async (client) => {
  if (!client) return;
  try {
    const resOrders = await apiFetch(`/api/pos/orders?q=${encodeURIComponent(client.name)}`);
    if (resOrders.ok) {
      const data = await resOrders.json();
      clientOrders.value = data.filter(
        (o) => o.client_id === client.id || o.clientId === client.id || o.clientName === client.name || o.client_name === client.name
      ).sort((a, b) => new Date(b.created_at || b.time) - new Date(a.created_at || a.time));
    }
  } catch (e) {}
};

const openDetail = async (client) => {
  selectedClient.value = client;
  drawerMode.value = "read";
  currentAging.value = null;
  clientOrders.value = [];
  activeAgingFilter.value = null;
  swipeX.value = 0;

  try {
    const res = await apiFetch(`/api/clients/${client.id}/aging`);
    if (res.ok) currentAging.value = await res.json();
  } catch (e) {}

  await fetchClientOrders(client);
  await fetchClientPayments(client);
};

const toggleAgingFilter = (type) => {
  if (activeAgingFilter.value === type) {
    activeAgingFilter.value = null;
  } else {
    activeAgingFilter.value = type;
  }
  document.getElementById('order-list-section')?.scrollIntoView({ behavior: 'smooth' });
};

const jumpToOrder = (orderId) => {
  closeDetail();
  setTimeout(() => {
    window.dispatchEvent(new CustomEvent('navigate-to-order', { detail: orderId }));
  }, 300);
};

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedClient.value = null;
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

const openCreateForm = () => {
  formData.value = { client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" };
  drawerMode.value = "create";
  swipeX.value = 0;
};

const openEditForm = () => {
  formData.value = { ...selectedClient.value };
  drawerMode.value = "edit";
  swipeX.value = 0;
};

const closeForm = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

const saveClient = async () => {
  if (!formData.value.name) return showSuccessModal("El nombre es obligatorio");
  const isCreate = drawerMode.value === "create";
  const url = isCreate ? "/api/clients" : `/api/clients/${formData.value.id}`;
  const method = isCreate ? "POST" : "PUT";
  try {
    const res = await apiFetch(url, { method, body: JSON.stringify(formData.value) });
    if (res.ok) {
      showSuccessModal(isCreate ? "Cliente creado" : "Cliente actualizado");
      if (!isCreate) selectedClient.value = { ...selectedClient.value, ...formData.value };
      drawerMode.value = "read";
      await fetchClients();
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || "Desconocido"}`);
    }
  } catch (e) { showSuccessModal("Error de red"); }
};

const confirmDelete = async () => {
  if (!confirm("¿Eliminar este cliente?")) return;
  try {
    const res = await apiFetch(`/api/clients/${selectedClient.value.id}`, { method: "DELETE" });
    if (res.ok) { showSuccessModal("Cliente eliminado"); selectedClient.value = null; await fetchClients(); }
  } catch (e) { showSuccessModal("Error de red"); }
};

const copyToClipboard = (text, field) => {
  if (!text) return;
  const textArea = document.createElement("textarea");
  textArea.value = text;
  textArea.style.position = "fixed"; textArea.style.opacity = "0";
  document.body.appendChild(textArea);
  textArea.select();
  try { document.execCommand('copy'); }
  catch (err) { prompt("Copiar manualmente:", text); }
  textArea.remove();
  
  copiedField.value = field;
  if (window.__copyTimer) clearTimeout(window.__copyTimer);
  window.__copyTimer = setTimeout(() => { copiedField.value = null; }, 1000);
};

const openMap = (address) => {
  if (!address) return;
  const query = encodeURIComponent(address);
  if (/iPhone|iPad|iPod/.test(navigator.userAgent)) window.location.href = `maps://maps.apple.com/?q=${query}`;
  else window.location.href = `geo:0,0?q=${query}`;
};

const sendMobileWhatsApp = () => {
  if (!selectedClient.value || !selectedClient.value.phone) return;
  let phone = selectedClient.value.phone.replace(/[^0-9]/g, "");
  if (phone.startsWith("0")) phone = "58" + phone.substring(1);
  else if (!phone.startsWith("58")) phone = "58" + phone;
  const msg = `*Estimado(a) ${selectedClient.value.name},*%0A%0ALe saluda *TOS-ERP*.%0A%0A*Saldo Pendiente:* $${selectedClient.value.debt.toFixed(2)}%0A%0A¡Gracias!`;
  window.location.href = `https://wa.me/${phone}?text=${msg}`;
};

const shareMobileStatement = async () => {
  try {
    const res = await apiFetch(`/api/clients/${selectedClient.value.id}/statement-image`);
    if (!res.ok) throw new Error("Failed");
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `Estado_Cuenta_${selectedClient.value.name}.png`;
    document.body.appendChild(a); a.click(); a.remove();
    window.URL.revokeObjectURL(url);
    showSuccessModal("Imagen descargada");
  } catch (e) { showSuccessModal("Error al descargar imagen"); }
};

const submitRepay = async () => {
  if (payAmount.value <= 0) return showSuccessModal("Monto inválido");
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({ client_name: selectedClient.value.name, amount_paid: payAmount.value, currency: "USD", payment_method: "Cash_USD" }),
    });
    if (res.ok) {
      const data = await res.json();
      const newDebt = data.remaining_debt || 0;
      selectedClient.value.debt = newDebt;
      showPayModal.value = false;
      
      showToast(`Cobro exitoso. Saldo: $${Number(newDebt).toFixed(2)}`);
      
      await fetchClients();
      await fetchClientOrders(selectedClient.value);
      await fetchClientPayments(selectedClient.value);
      window.dispatchEvent(new Event('refresh-app-data'));
    } else {
      const err = await res.json();
      showSuccessModal(`Error: ${err.detail || 'Desconocido'}`);
    }
  } catch (e) { showSuccessModal("Error de red"); }
};

const onGlobalTouchStart = (e) => {
  if (drawerMode.value === 'read' || drawerMode.value === 'create' || drawerMode.value === 'edit') {
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
    isSwiping.value = true;
  }
};

const onGlobalTouchMove = (e) => {
  if (!isSwiping.value) return;
  const currentX = e.touches[0].clientX;
  const currentY = e.touches[0].clientY;
  const deltaX = currentX - touchStartX;
  const deltaY = currentY - touchStartY;

  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY)) {
    if (touchStartX < 50) {
      swipeX.value = Math.pow(deltaX, 1.05);
    }
  }
};

const onGlobalTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) {
    if (drawerMode.value === 'read') closeDetail();
    else closeForm();
  } else {
    swipeX.value = 0;
  }
};

const handleGlobalRefresh = () => { fetchClients(); };
onMounted(() => {
  window.addEventListener('refresh-app-data', handleGlobalRefresh);
  window.addEventListener('touchstart', onGlobalTouchStart, { passive: true });
  window.addEventListener('touchmove', onGlobalTouchMove, { passive: false });
  window.addEventListener('touchend', onGlobalTouchEnd, { passive: true });
  fetchClients();
});

onUnmounted(() => {
  window.removeEventListener('refresh-app-data', handleGlobalRefresh);
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd);
});
</script>

<style scoped>
.toast-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.toast-leave-active { transition: all 0.25s cubic-bezier(0.4, 0, 1, 1); }
.toast-enter-from { opacity: 0; transform: translateY(-10px) scale(0.96); }
.toast-leave-to { opacity: 0; transform: translateY(-5px) scale(0.96); }
</style>