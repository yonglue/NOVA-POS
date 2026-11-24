<template>
  <div class="min-h-full bg-surface-raised pb-24 relative overflow-hidden">
    <div class="relative z-10 bg-surface-raised flex flex-col min-h-screen">
      <!-- 顶部固定区 -->
      <div class="sticky top-0 z-10 flex flex-col gap-3 border-b border-line bg-surface-raised/90 px-5 pb-3 pt-6 backdrop-blur-xl">
        <div class="flex items-center justify-between gap-3">
          <h1 class="text-lg font-bold text-primary flex items-center gap-1.5">
            <Users :size="18" class="text-accent shrink-0" />
            <span>{{ labels.title }}</span>
          </h1>
          <MobileRefreshButton :action="refresh" :label="$tv('Actualizar')" />
        </div>

        <!-- 总欠款主卡 -->
        <div class="bg-gradient-to-r from-danger to-danger/80 rounded-xl p-4 shadow-sm">
          <div class="flex items-center justify-between gap-3">
            <div>
              <p class="text-[11px] font-bold text-white/80 uppercase tracking-wider">{{ labels.totalReceivable }}</p>
              <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-1">{{ formatMoney(totalDebt) }}</h2>
              <p class="text-[10px] text-white/80 font-medium mt-1">{{ labels.debtOf }} {{ debtClientCount }} {{ labels.clients }}</p>
            </div>
            <div class="w-11 h-11 ml-2 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-md shrink-0 border border-white/10">
              <HandCoins :size="22" stroke-width="2.5" class="text-white" />
            </div>
          </div>
          <div class="mt-3 grid grid-cols-4 gap-2 border-t border-white/15 pt-3">
            <div>
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.agingCurrent }}</p>
              <p class="mt-0.5 font-mono text-[11px] font-black text-white/90">{{ formatMoney(agingSummary.current || 0) }}</p>
            </div>
            <div>
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.aging1_30 }}</p>
              <p class="mt-0.5 font-mono text-[11px] font-black text-white/90">{{ formatMoney(agingSummary.overdue_1_30 || 0) }}</p>
            </div>
            <div>
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.aging31_60 }}</p>
              <p class="mt-0.5 font-mono text-[11px] font-black text-white/90">{{ formatMoney(agingSummary.overdue_31_60 || 0) }}</p>
            </div>
            <div>
              <p class="text-[9px] font-bold uppercase tracking-wider text-white/65">{{ labels.aging60Plus }}</p>
              <p class="mt-0.5 font-mono text-[11px] font-black" :class="Number(agingSummary.overdue_60_plus) > 0 ? 'text-warning' : 'text-white/90'">{{ formatMoney(agingSummary.overdue_60_plus || 0) }}</p>
            </div>
          </div>
        </div>
        
        <div class="flex flex-col gap-3">
          <!-- 状态 Tab：与 Productos / Pedidos / Compras 保持同一顺序 -->
          <div class="flex w-full bg-surface-muted p-1 rounded-xl">
            <button @click="handleTabChange('ALL')" :class="statusFilter === 'ALL' ? 'bg-surface shadow-sm text-primary' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all active:scale-95 outline-none focus:outline-none">{{ labels.tabAll }}</button>
            <button @click="handleTabChange('DEBT')" :class="statusFilter === 'DEBT' ? 'bg-surface shadow-sm text-danger' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all active:scale-95 outline-none focus:outline-none">{{ labels.tabDebt }}</button>
            <button @click="handleTabChange('CLEAN')" :class="statusFilter === 'CLEAN' ? 'bg-surface shadow-sm text-success' : 'text-muted'" class="flex-1 py-1.5 text-xs font-bold rounded-lg transition-all active:scale-95 outline-none focus:outline-none">{{ labels.tabClean }}</button>
          </div>

          <!-- 搜索框：统一放在 Tab 下方，和其余移动端模块对齐 -->
          <div class="relative w-full">
            <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input
              v-model="searchQuery" @input="handleSearchInput"
              type="text"
              :placeholder="labels.searchPlaceholder"
              class="w-full bg-surface border border-line rounded-xl pl-10 pr-10 py-3 text-sm outline-none transition-colors shadow-sm"
            />
            <button
              v-if="searchQuery"
              @click="searchQuery = ''; fetchClients(true)"
              class="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-surface-muted rounded-full text-muted hover:text-primary active:scale-90 transition-transform"
            >
              <X :size="14" />
            </button>
          </div>
        </div>
      </div>

      <!-- 骨架屏 (Skeleton) -->
      <div v-if="isLoading" class="px-5 mt-4 space-y-3">
        <div v-for="i in 5" :key="i" class="bg-surface rounded-xl p-4 border border-line shadow-sm animate-pulse">
          <div class="flex justify-between items-center mb-3">
            <div class="w-1/2 h-5 bg-surface-muted rounded"></div>
            <div class="w-6 h-6 bg-surface-muted rounded-full"></div>
          </div>
          <div class="flex justify-between items-end">
            <div class="w-16 h-6 bg-surface-muted rounded-md"></div>
            <div class="w-24 h-6 bg-surface-muted rounded"></div>
          </div>
        </div>
      </div>

      <!-- 客户列表 -->
      <div v-else class="px-5 mt-4 space-y-3">
        <div v-if="clients.length === 0" class="text-center py-20 text-xs text-muted">
          {{ searchQuery ? $tv('Aquí no hay nada :(') : labels.noClients }}
        </div>
        
        <template v-else>
          <div
            v-for="client in clients"
            :key="client.id"
            @click="openDetail(client)"
            data-testid="client-card"
            class="bg-surface rounded-xl p-4 border border-line shadow-sm active:scale-[0.98] transition-transform cursor-pointer"
          >
            <div class="flex flex-col w-full">
              <div class="flex justify-between items-center w-full">
                <h3 class="font-bold text-[15px] text-primary truncate pr-2">{{ client.name }}</h3>
                <ChevronRight :size="18" class="text-muted shrink-0" />
              </div>
              <div class="flex justify-between items-end w-full mt-3 gap-3">
                <div class="min-w-0">
                  <span class="text-xs font-black font-mono text-primary bg-surface-muted px-2.5 py-1 rounded-md border border-line shadow-sm">
                    {{ client.client_code || 'S/N' }}
                  </span>
                  <p class="mt-1 truncate text-[10px] text-muted">
                    {{ labels.lastPayment }}:
                    <span class="font-mono font-bold" :class="client.last_payment_date ? 'text-secondary' : 'text-muted'">
                      {{ client.last_payment_date || labels.noPayment }}
                    </span>
                  </p>
                </div>
                <span class="shrink-0 text-xl font-black font-mono tabular-nums tracking-tight leading-none" :class="Number(client.debt) > 0 ? 'text-danger' : 'text-muted'">
                  {{ formatMoney(client.debt) }}
                </span>
              </div>
            </div>
          </div>
        </template>
        
        <!-- 加载更多圈 -->
        <div v-if="isLoadingMore" class="py-4 text-center">
          <div class="inline-block w-6 h-6 rounded-full border-2 border-accent/30 border-t-accent animate-spin"></div>
        </div>

        <div v-if="clients.length > 0" ref="loadMoreTrigger" data-testid="list-end-sentinel" class="h-10 w-full"></div>
        <ListEndHint v-if="clients.length > 0" :has-data="true" />
      </div>
    </div>

    <!-- 悬浮新增按钮 -->
    <button
      @click="openCreateForm"
      data-testid="btn-add-client"
      data-license-write
      class="fixed bottom-[calc(85px+env(safe-area-inset-bottom))] right-5 w-14 h-14 bg-accent text-white rounded-full shadow-xl flex items-center justify-center z-[60] active:scale-95 transition-transform"
    >
      <Plus :size="24" />
    </button>

    <!-- ==================== 详情全屏页 ==================== -->
    <Teleport to="body">
      <div
        v-if="selectedClient"
        class="fixed inset-0 z-[100] flex flex-col bg-surface-raised"
        :style="{ 
          transform: drawerMode === 'read' ? `translateX(${swipeX}px)` : 'translateX(0px)', 
          transition: isSwiping ? 'none' : 'transform 0.3s cubic-bezier(0.16, 1, 0.3, 1)' 
        }"
      >
        <header class="relative px-5 py-4 flex items-center justify-center border-b border-line shrink-0 bg-surface">
          <button @click="closeDetail" class="absolute left-4 top-1/2 -translate-y-1/2 p-2 rounded-full hover:bg-surface-muted transition-colors active:scale-90"><ArrowLeft :size="20" class="text-primary" /></button>
          <h2 class="font-bold text-sm text-primary">{{ labels.detailTitle }}</h2>
        </header>

        <div class="flex-1 overflow-y-auto p-4 space-y-4 pb-24 overscroll-contain">
          
          <!-- 1. 紧凑头部与操作按钮 -->
          <div class="flex items-start gap-3">
            <div class="w-14 h-14 rounded-full bg-gradient-to-tr from-accent to-accent-hover flex items-center justify-center text-white font-black text-2xl shadow-sm shrink-0">
              {{ (selectedClient?.name || '?').charAt(0).toUpperCase() }}
            </div>
            <div class="flex-1 min-w-0 pt-0.5">
              <!-- 主显编号，副显名称 -->
              <div class="flex items-center gap-2 flex-wrap">
                <h1 class="text-lg font-bold text-primary font-mono truncate">{{ selectedClient.client_code || 'S/N' }}</h1>
                <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-surface-muted text-secondary truncate max-w-[120px]">{{ selectedClient.client_type || labels.regularClient }}</span>
              </div>
              <p class="text-sm font-bold text-primary truncate mt-0.5">{{ selectedClient.name }}</p>
              <p class="text-[11px] text-muted truncate mt-0.5">{{ selectedClient.store_name || labels.noStore }}</p>
            </div>
            <div class="flex items-center gap-0.5 shrink-0 -mr-2">
              <button @click="openEditForm" data-license-write data-testid="btn-edit-client" class="p-2 rounded-full text-accent hover:bg-accent/10 transition-colors active:scale-90"><Edit3 :size="18" /></button>
            </div>
          </div>

          <!-- 2. 欠款与信用额度 (并排紧凑版) -->
          <div class="bg-gradient-to-br from-danger to-danger/80 rounded-xl p-4 shadow-sm flex items-center justify-between">
            <div>
              <p class="text-[10px] font-bold text-white/80 uppercase tracking-widest">{{ labels.currentDebt }}</p>
              <h2 class="text-2xl font-black text-white font-mono tabular-nums mt-0.5">{{ formatMoney(selectedClient.debt) }}</h2>
            </div>
            <div class="text-right border-l border-white/20 pl-4">
              <p class="text-[10px] font-bold text-white/80 uppercase tracking-widest">{{ labels.creditLimit }}</p>
              <p class="text-base font-bold text-white font-mono mt-0.5">{{ formatMoney(selectedClient.credit_limit) }}</p>
            </div>
          </div>

          <!-- 详情页骨架屏 -->
          <div v-if="isDetailLoading" class="space-y-4 animate-pulse">
            <div class="bg-surface p-4 rounded-xl border border-line space-y-3">
              <div class="w-1/3 h-4 bg-surface-muted rounded"></div>
              <div class="h-16 bg-surface-muted rounded-xl"></div>
              <div class="h-16 bg-surface-muted rounded-xl"></div>
            </div>
          </div>

          <!-- 3. 历史订单 (提上来优先展示) -->
          <div v-else class="space-y-2">
            <div class="flex justify-between items-center mb-1">
              <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider ml-1">{{ labels.orderHistory }}</h3>
              <button
                @click="showHistoryModal = true"
                class="text-[10px] font-bold text-success bg-success/10 px-2 py-1 rounded-lg flex items-center gap-1 active:scale-95 transition-transform"
              >
                <Clock :size="12" />
                {{ labels.viewPayments }} ({{ clientPayments.length }})
              </button>
            </div>
            
            <div v-if="clientOrders.length === 0" class="text-center py-6 text-xs text-muted bg-surface rounded-xl border border-line">
              {{ labels.noOrders }}
            </div>
            
            <div
              v-else
              v-for="order in clientOrders"
              :key="order.orderId || order.id"
              @click="jumpToOrder(order.orderId)"
              class="bg-surface rounded-xl p-3 border border-line flex justify-between items-center active:scale-[0.98] transition-transform cursor-pointer"
            >
              <div class="flex-1 min-w-0 pr-3">
                <div class="flex items-center gap-2">
                  <span class="font-bold font-mono text-xs text-primary">{{ order.orderId }}</span>
                  <span
                    class="text-[9px] px-1.5 py-0.5 rounded font-bold uppercase"
                    :class="{
                      'bg-success/10 text-success': order.payment_status === 'PAID',
                      'bg-danger/10 text-danger': order.payment_status === 'UNPAID',
                      'bg-warning/10 text-warning': order.payment_status === 'PARTIAL',
                      'bg-surface-muted text-secondary': order.status === 'REFUNDED' || order.payment_status === 'REFUNDED'
                    }"
                  >
                    {{ translatePaymentStatus(order.payment_status) }}
                  </span>
                </div>
                <p class="text-[10px] text-muted mt-1 font-mono">{{ (order.time || '').substring(0, 10) }} · {{ order.paymentMethod }}</p>
              </div>
              <div class="text-right shrink-0">
                <p class="text-sm font-black text-primary font-mono tabular-nums">{{ formatMoney(order.totalUsd) }}</p>
                <p class="text-[10px] text-muted" v-if="Number(order.paid_amount_usd || 0) > 0">{{ labels.paid }}: {{ formatMoney(order.paid_amount_usd) }}</p>
              </div>
            </div>
          </div>

          <!-- 4. 账龄卡 (紧凑化) -->
          <div v-if="currentAging && !isDetailLoading" class="bg-surface p-3 rounded-xl border border-line">
            <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider mb-2">{{ labels.agingTitle }}</h3>
            <div class="grid grid-cols-4 gap-1 text-center text-xs">
              <div><p class="text-[9px] text-muted">{{ labels.agingCurrent }}</p><p class="font-bold text-primary font-mono mt-0.5">{{ formatMoney(currentAging.current) }}</p></div>
              <div><p class="text-[9px] text-muted">{{ labels.aging1_30 }}</p><p class="font-bold text-warning font-mono mt-0.5">{{ formatMoney(currentAging.overdue_1_30) }}</p></div>
              <div><p class="text-[9px] text-muted">{{ labels.aging31_60 }}</p><p class="font-bold text-danger font-mono mt-0.5">{{ formatMoney(currentAging.overdue_31_60) }}</p></div>
              <div><p class="text-[9px] text-muted">{{ labels.aging60Plus }}</p><p class="font-bold text-danger font-mono mt-0.5">{{ formatMoney(currentAging.overdue_60_plus) }}</p></div>
            </div>
          </div>

          <!-- 5. 客户基本信息卡 (放最后) -->
          <div class="bg-surface p-3 rounded-xl border border-line space-y-2">
            <h3 class="text-[11px] font-bold text-muted uppercase tracking-wider">{{ labels.clientData }}</h3>
            <div class="grid grid-cols-2 gap-2 text-xs">
              <div @click="copyToClipboard(selectedClient.phone, 'phone')" class="cursor-pointer group active:bg-surface-muted p-1.5 rounded-lg -m-1.5 transition-colors">
                <p class="text-[9px] text-muted uppercase flex items-center gap-1">{{ labels.phone }} <span class="text-accent text-[8px] opacity-0 group-hover:opacity-100">{{ labels.copy }}</span></p>
                <p data-testid="client-phone-display" class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.phone || '-' }}</p>
              </div>
              <div @click="copyToClipboard(selectedClient.rif_or_cedula, 'rif')" class="cursor-pointer group active:bg-surface-muted p-1.5 rounded-lg -m-1.5 transition-colors">
                <p class="text-[9px] text-muted uppercase flex items-center gap-1">RIF <span class="text-accent text-[8px] opacity-0 group-hover:opacity-100">{{ labels.copy }}</span></p>
                <p class="font-mono font-bold text-primary mt-0.5">{{ selectedClient.rif_or_cedula || '-' }}</p>
              </div>
              <div class="col-span-2">
                <p class="text-[9px] text-muted uppercase">{{ labels.address }}</p>
                <div class="flex items-start justify-between mt-0.5">
                  <p class="font-bold text-primary flex-1 pr-2 text-[11px]">{{ selectedClient.address || '-' }}</p>
                  <button v-if="selectedClient.address" @click.stop="openMap(selectedClient.address)" class="shrink-0 px-1.5 py-0.5 bg-accent/10 text-accent rounded text-[9px] font-bold flex items-center gap-1 active:scale-95 transition-transform"><MapPin :size="10" /> {{ labels.goBtn }}</button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 底部操作栏 -->
        <div class="absolute bottom-0 inset-x-0 p-3 bg-surface border-t border-line flex items-center gap-2 pb-[calc(env(safe-area-inset-bottom)+12px)] z-20">
          <button @click="shareMobileStatement" class="flex-1 h-12 bg-info/10 text-info rounded-xl flex items-center justify-center active:scale-95 transition-transform"><FileText :size="22" /></button>
          <button v-if="selectedClient.phone" @click="sendMobileWhatsApp" class="flex-1 h-12 bg-[#25D366]/10 text-[#25D366] rounded-xl flex items-center justify-center active:scale-95 transition-transform"><MessageCircle :size="22" /></button>
          <a v-if="selectedClient.phone" :href="`tel:${selectedClient.phone}`" class="flex-1 h-12 bg-accent/10 text-accent rounded-xl flex items-center justify-center active:scale-95 transition-transform"><Phone :size="22" /></a>
          <button v-if="Number(selectedClient.debt) > 0" @click="showPayModal = true" class="flex-1 h-12 bg-success text-white rounded-xl flex items-center justify-center active:scale-95 transition-transform"><HandCoins :size="22" /></button>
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
          <button @click="closeForm" class="text-secondary font-bold text-sm active:opacity-50">{{ labels.cancel }}</button>
          <h2 class="font-bold text-sm text-primary">{{ drawerMode === 'create' ? labels.newClient : labels.editClient }}</h2>
          <button @click="saveClient" data-license-write :disabled="isSaving" data-testid="btn-save-client" class="text-accent font-bold text-sm active:opacity-50 disabled:opacity-50">
            {{ isSaving ? '...' : labels.save }}
          </button>
        </header>
        <div class="drawer-form-container flex-1 overflow-y-auto p-5 space-y-4 pb-24" @keydown="handleEnterToNext">
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.clientCode }}</label><input v-model="formData.client_code" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.name }} *</label><input v-model="formData.name" data-testid="input-client-name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.store }}</label><input v-model="formData.store_name" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.phone }}</label><input v-model="formData.phone" data-testid="input-client-phone" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div><label class="block text-xs font-semibold text-muted mb-1">{{ labels.rifCedula }}</label><input v-model="formData.rif_or_cedula" data-testid="input-client-rif" type="text" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none" /></div>
          <div>
            <label class="block text-xs font-semibold text-muted mb-1">{{ labels.clientType }}</label>
            <select v-model="formData.client_type" class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm outline-none">
              <option value="Regular">{{ labels.typeRegular }}</option>
              <option value="Especial">{{ labels.typeEspecial }}</option>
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
            </div>
            <div class="flex-1 overflow-y-auto px-4 py-3 space-y-3 bg-surface">
              <div v-if="clientPayments.length === 0" class="text-center py-10 text-xs text-muted">{{ labels.noPayments }}</div>
              <div v-else v-for="pay in clientPayments" :key="pay.id" class="bg-success/10 rounded-xl p-4 border border-success/30 flex justify-between items-center">
                <div>
                  <p class="font-bold text-success text-lg font-mono tabular-nums">+ {{ formatMoney(pay.amount_usd) }}</p>
                  <p class="text-[11px] text-muted font-mono mt-1">{{ pay.timestamp }}</p>
                  <p v-if="pay.notes" class="text-[10px] text-muted mt-1 opacity-70">{{ pay.notes }}</p>
                </div>
                <span class="text-[11px] font-bold text-success bg-success/20 px-2.5 py-1 rounded">{{ localize(pay.payment_method) }}</span>
              </div>
              <ListEndHint :has-data="clientPayments.length > 0" />
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- 对账单图片预览弹窗 -->
    <Teleport to="body">
      <div v-if="showShareModal" class="fixed inset-0 z-[250] flex flex-col items-center justify-center bg-black/80 backdrop-blur-sm p-4" @click.self="closeShareModal">
        <div class="w-full max-w-sm bg-surface rounded-2xl p-4 flex flex-col items-center shadow-2xl">
          <h3 class="font-bold text-primary mb-1 text-sm">{{ labels.accountStatement }}</h3>
          <p class="text-[10px] text-muted mb-4 text-center">{{ labels.shareHint }}</p>
          <div class="w-full h-[60vh] bg-surface rounded-lg border border-line mb-4 overflow-hidden relative flex items-center justify-center">
            <div v-if="!shareImageUrl" class="animate-spin w-8 h-8 rounded-full border-2 border-accent/30 border-t-accent"></div>
            <img v-else :src="shareImageUrl" alt="Comprobante" class="w-full h-full object-contain" />
          </div>
          <div class="flex flex-col w-full gap-2">
            <button @click="downloadImage" class="w-full py-3 bg-success text-white rounded-xl font-bold flex items-center justify-center gap-2 active:scale-95 transition-transform">
              <Download :size="18" /> {{ $tv('Abrir para Guardar') }} </button>
            <button @click="closeShareModal" class="w-full py-3 bg-surface-muted text-primary rounded-xl font-bold active:scale-95 transition-transform">{{ labels.close }}</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 🌟 混合支付收款弹窗 -->
    <Teleport to="body">
      <div v-if="showPayModal" class="fixed inset-0 z-[200] flex flex-col justify-end">
        <div class="absolute inset-0 bg-black/60" @click="showPayModal = false"></div>
        <div class="relative w-full bg-surface rounded-t-3xl p-5 z-[210] pb-[calc(env(safe-area-inset-bottom)+20px)] max-h-[90vh] flex flex-col">
          <div class="flex justify-between items-center mb-4">
            <h2 class="font-bold text-sm text-primary">{{ labels.collectDebt }}</h2>
            <div class="text-xs font-bold text-muted bg-surface-raised px-2 py-1 rounded">
              BCV: {{ formatNumber(bcvRate) }}
            </div>
          </div>

          <div class="flex-1 overflow-y-auto space-y-3 mb-4 pr-1">
            <div v-for="(split, index) in paymentSplits" :key="index" class="flex items-center gap-2 bg-surface-raised p-2 rounded-xl border border-line">
              <select v-model="split.method" class="w-1/3 bg-transparent text-xs font-bold text-primary outline-none">
                <option value="Cash_USD">{{ $tv('Efectivo $') }}</option>
                <option value="Cash_BS">{{ $tv('Efectivo Bs') }}</option>
                <option value="Pago_Movil">{{ $tv("Pago Móvil") }}</option>
                <option value="Transfer">{{ $tv('Transferencia') }}</option>
                <option value="Zelle">Zelle</option>
              </select>
              <input type="number" v-model.number="split.amount" placeholder="0.00" class="flex-1 bg-transparent text-right font-mono font-bold text-sm outline-none" />
              <button v-if="paymentSplits.length > 1" @click="removePaymentSplit(index)" class="p-1 text-danger active:scale-90">
                <X :size="16" />
              </button>
            </div>
            <button @click="addPaymentSplit" class="w-full py-2 border border-dashed border-accent/50 text-accent rounded-xl text-xs font-bold flex items-center justify-center gap-1 active:bg-accent/5"> {{ $tv('+ Agregar método de pago') }} </button>
          </div>

          <div class="flex justify-between items-end mb-4 border-t border-line pt-3">
            <span class="text-xs font-bold text-muted">{{ $tv("Total a abonar:") }}</span>
            <span class="text-xl font-black text-success font-mono">{{ formatMoney(calcTotalUsd) }}</span>
          </div>

          <button @click="submitRepay" :disabled="isRepaying || calcTotalUsd <= 0" class="w-full py-3 bg-success text-white rounded-xl font-bold active:scale-95 transition-transform disabled:opacity-50">
            {{ isRepaying ? '...' : labels.confirm }}
          </button>
        </div>
      </div>
    </Teleport>

  </div>
</template>

<script setup>
import { formatMoney, formatNumber } from "../utils/money";
import { useI18n, localizeReactive, localize } from "../composables/useI18n";
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import { Search, Phone, ArrowLeft, MessageCircle, HandCoins, ChevronRight, Plus, Edit3, FileText, MapPin, Clock, X, Users, Download } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobileRefreshButton from "./MobileRefreshButton.vue";

const labels = localizeReactive({
  title: "Clientes", totalReceivable: "Total por cobrar", debtOf: "Deuda de",
  clients: "clientes", searchPlaceholder: "Buscar cliente, teléfono...",
  lastPayment: "Último pago", noPayment: "sin registro",
  tabDebt: "Con Deuda", tabClean: "Sin Deuda", tabAll: "Todos",
  noClients: "No hay clientes registrados.",
  detailTitle: "Detalles del cliente", noStore: "Sin tienda", regularClient: "Regular",
  currentDebt: "Deuda actual", creditLimit: "Límite de crédito",
  clientData: "Datos del Cliente", phone: "Teléfono", copy: "(Copiar)", address: "Dirección", goBtn: "Ir",
  agingTitle: "Resumen de Antigüedad", agingCurrent: "Por Vencer", aging1_30: "1-30 Días", aging31_60: "31-60 Días", aging60Plus: "60+ Días",
  orderHistory: "Historial de Pedidos", viewPayments: "Ver Pagos", noOrders: "Sin pedidos registrados.", paid: "Pagado",
  paymentHistory: "Historial de Pagos", noPayments: "Sin pagos registrados.",
  collectDebt: "Cobro de Deuda", amount: "Monto", confirm: "Confirmar",
  cancel: "Cancelar", newClient: "Nuevo Cliente", editClient: "Editar Cliente", save: "Guardar",
  clientCode: "Código Cliente", name: "Nombre", store: "Tienda", rifCedula: "RIF / Cédula",
  clientType: "Tipo de Cliente", typeRegular: "Regular", typeEspecial: "Especial", typeMayor: "Mayorista",
  paymentTerms: "Plazo", days: "Días",
  accountStatement: "Estado de Cuenta", shareHint: "Mantén presionada la imagen para guardarla o enviarla.", close: "Cerrar"
})

const { showToast } = useNotifications();


// ============ 分页与搜索状态 ============
const clients = ref([]);
const searchQuery = ref("");
const statusFilter = ref("ALL");
const page = ref(1);
const pageSize = 20;
const hasMore = ref(true);
const isLoading = ref(true);
const isLoadingMore = ref(false);
const totalDebt = ref(0);
const debtClientCount = ref(0);
const agingSummary = ref({
  current: 0,
  overdue_1_30: 0,
  overdue_31_60: 0,
  overdue_60_plus: 0,
  total_debt: 0,
});
let searchTimeout = null;

// ============ 详情弹窗状态 ============
const selectedClient = ref(null);
const drawerMode = ref("read");
const currentAging = ref(null);
const clientOrders = ref([]);
const clientPayments = ref([]);
const showHistoryModal = ref(false);
const isSaving = ref(false);
const isRepaying = ref(false);
const isDetailLoading = ref(false);
const showShareModal = ref(false);
const shareImageUrl = ref("");
const isGeneratingPdf = ref(false);


const translatePaymentStatus = (status) => {
  if (status === 'PAID') return 'PAGADO';
  if (status === 'PARTIAL') return 'ABONADO';
  if (status === 'UNPAID') return 'PENDIENTE';
  return status || 'PENDIENTE';
};


// ============ 数据请求逻辑 ============
const fetchClients = async (reset = false, silent = false) => {
  if (reset) {
    page.value = 1;
    hasMore.value = true;
    clients.value = [];
    if (!silent) isLoading.value = true;
  } else {
    if (!hasMore.value || isLoadingMore.value) return;
    isLoadingMore.value = true;
  }

  try {
    const q = encodeURIComponent(searchQuery.value.trim());
    const res = await apiFetch(`/api/clients/paginated?page=${page.value}&page_size=${pageSize}&q=${q}&status=${statusFilter.value}`);
    if (res.ok) {
      const data = await res.json();
      clients.value = reset ? data.items : [...clients.value, ...data.items];
      totalDebt.value = data.total_debt;
      debtClientCount.value = data.debt_client_count;
      
      if (clients.value.length >= data.total) {
        hasMore.value = false;
      } else {
        hasMore.value = true;
        page.value++;
      }
    }
  } finally {
    isLoading.value = false;
    isLoadingMore.value = false;
  }
};

const fetchAgingSummary = async () => {
  try {
    const res = await apiFetch("/api/finance/aging-summary?side=ar");
    if (res.ok) {
      const data = await res.json();
      agingSummary.value = {
        ...agingSummary.value,
        ...data,
      };
    }
  } catch (e) {
    // 账龄失败不影响客户列表主流程
  }
};

const refresh = async () => {
  await Promise.all([fetchClients(true, true), fetchAgingSummary()]);
};
defineExpose({ refresh });

const handleSearchInput = () => {
  if (searchTimeout) clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => fetchClients(true), 500);
};

const handleTabChange = (tab) => {
  statusFilter.value = tab;
  fetchClients(true);
};

// ============ 详情页数据获取 ============
const openDetail = async (client) => {
  selectedClient.value = client;
  drawerMode.value = "read";
  currentAging.value = null;
  clientOrders.value = [];
  clientPayments.value = [];
  isDetailLoading.value = true;

  // 并发拉取三个接口，提升速度
  await Promise.allSettled([
    (async () => {
      try {
        const res = await apiFetch(`/api/clients/${client.id}/aging`);
        if (res.ok) currentAging.value = await res.json();
      } catch (e) {}
    })(),
    (async () => {
      try {
        const res = await apiFetch(`/api/pos/orders/paginated?client_id=${client.id}&page=1&page_size=50`);
        if (res.ok) clientOrders.value = (await res.json()).items;
      } catch (e) {}
    })(),
    (async () => {
      try {
        const res = await apiFetch(`/api/clients/${encodeURIComponent(client.name)}/payments`);
        if (res.ok) clientPayments.value = await res.json();
      } catch (e) {}
    })()
  ]);

  isDetailLoading.value = false;
};

const jumpToOrder = (orderId) => {
  selectedClient.value = null;
  setTimeout(() => {
    window.dispatchEvent(new CustomEvent('navigate-to-order', { detail: orderId }));
  }, 300);
};

const closeDetail = () => {
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    selectedClient.value = null;
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};

// ============ 表单与逻辑 ============
const formData = ref({ client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" });
const showPayModal = ref(false);

// 🌟 监听收款弹窗打开，自动填入当前欠款作为默认金额
watch(showPayModal, (val) => {
  if (val && selectedClient.value) {
    const debt = Number(selectedClient.value.debt || 0);
    // 🌟 强制重置为只有一行：美元现金，金额等于全部欠款
    paymentSplits.value = [{ 
      method: 'Cash_USD', 
      amount: debt, 
      reference_no: '' 
    }];
  }
});
    
// 监听收款弹窗打开，自动填入默认值

// 🌟 混合支付状态
const paymentSplits = ref([
  { method: 'Cash_USD', amount: 0, reference_no: '' }
]);
const bcvRate = ref(36.50); // 假设你可以从某处获取，暂时默认

const addPaymentSplit = () => {
  paymentSplits.value.push({ method: 'Cash_BS', amount: 0, reference_no: '' });
};
const removePaymentSplit = (index) => {
  paymentSplits.value.splice(index, 1);
};

const calcTotalUsd = computed(() => {
  let total = 0;
  for (const split of paymentSplits.value) {
    const amt = Number(split.amount) || 0;
    if (['BS', 'VES', 'PAGO_MOVIL', 'TRANSFER_BS', 'CASH_BS'].includes(split.method.toUpperCase())) {
      total += amt / bcvRate.value;
    } else {
      total += amt;
    }
  }
  return total;
});
const swipeX = ref(0);
const isSwiping = ref(false);
let touchStartX = 0, touchStartY = 0;

const openCreateForm = () => {
  formData.value = { client_code: "", name: "", store_name: "", phone: "", rif_or_cedula: "", address: "", credit_limit: 500, payment_terms: 30, client_type: "Regular" };
  drawerMode.value = "create";
  selectedClient.value = { name: 'Nuevo' }; // 避免渲染时为空
};

const openEditForm = () => {
  formData.value = { ...selectedClient.value };
  drawerMode.value = "edit";
};

const closeForm = () => { 
  swipeX.value = window.innerWidth;
  setTimeout(() => {
    drawerMode.value = "read";
    requestAnimationFrame(() => { swipeX.value = 0; });
  }, 300);
};
const closeShareModal = () => {
  showShareModal.value = false;
  if (shareImageUrl.value) {
    setTimeout(() => {
      URL.revokeObjectURL(shareImageUrl.value);
      shareImageUrl.value = "";
    }, 300); // 等动画结束再释放
  }
};

const saveClient = async () => {
  if (!formData.value.name || isSaving.value) return showToast(t.common_extra.nameRequired);
  isSaving.value = true;
  
  const isCreate = drawerMode.value === "create";
  const url = isCreate ? "/api/clients" : `/api/clients/${formData.value.id}`;
  const method = isCreate ? "POST" : "PUT";
  try {
    const res = await apiFetch(url, { method, body: JSON.stringify(formData.value) });
    if (res.ok) {
      showToast(isCreate ? localize("Cliente creado") : localize("Cliente actualizado"));
      if (!isCreate) selectedClient.value = { ...selectedClient.value, ...formData.value };
      drawerMode.value = "read";
      await fetchClients(true);
    } else {
      showToast(`Error: ${await readApiError(res)}`);
    }
  } catch (e) { 
    showToast(t.common_extra.networkError); 
  } finally {
    isSaving.value = false;
  }
};

const submitRepay = async () => {
  if (isRepaying.value) return;
  
  // 过滤掉金额为 0 或者空的行
  const validSplits = paymentSplits.value.filter(s => Number(s.amount) > 0);
  if (validSplits.length === 0) {
    return showToast(localize("El monto debe ser mayor a 0"), "error");
  }
  
  // 前端校验总额是否超过欠款 (可选，后端也有强校验)
  const totalPaying = calcTotalUsd.value;
  if (totalPaying <= 0) return showToast(localize("Monto inválido"), "error");

  isRepaying.value = true;
  try {
    const res = await apiFetch("/api/clients/repay", {
      method: "POST",
      body: JSON.stringify({
        client_id: selectedClient.value.id,
        client_name: selectedClient.value.name,
        splits: validSplits // 🌟 发送多行支付明细
      })
    });
    
    if (res.ok) {
      showToast(localize("Cobro registrado"), "success"); // 🌟 改用绿色全局轻提示
      showPayModal.value = false;
      // 刷新客户数据
      fetchClients(true);
      // 如果你需要刷新当前详情页的欠款金额，可以重新拉取一下
      openDetail(selectedClient.value);
    } else {
      const errMsg = await readApiError(res);
      showToast(errMsg, 'error');
    }
  } catch (e) {
    showToast(localize("Error de conexión"), "error");
  } finally {
    isRepaying.value = false;
  }
};

const copyToClipboard = (text, field) => {
  if (!text) return;
  const textArea = document.createElement("textarea");
  textArea.value = text;
  textArea.style.position = "fixed"; textArea.style.opacity = "0";
  document.body.appendChild(textArea);
  textArea.select();
  try { document.execCommand('copy'); } catch (err) {}
  textArea.remove();
  showToast(localize("Copiado con éxito"), "success");
};

const openMap = (address) => {
  if (!address) return;
  const query = encodeURIComponent(address);
  if (/iPhone|iPad|iPod/.test(navigator.userAgent)) window.location.href = `maps://maps.apple.com/?q=${query}`;
  else window.location.href = `geo:0,0?q=${query}`;
};

const shareMobileStatement = async () => {
  // 如果一直卡住，加个强制解锁
  if (isGeneratingPdf.value) {
    isGeneratingPdf.value = false;
    return;
  }
  isGeneratingPdf.value = true;
  showToast(localize("Generando estado de cuenta..."), "info");
  
  try {
    const res = await apiFetch(`/api/clients/${selectedClient.value.id}/statement-image`);
    if (res.ok) {
      const blob = await res.blob();
      if (shareImageUrl.value) URL.revokeObjectURL(shareImageUrl.value);
      shareImageUrl.value = URL.createObjectURL(blob);
      showShareModal.value = true;
    } else {
      showToast(localize("Error al generar PDF"), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isGeneratingPdf.value = false;
  }
};

const downloadImage = () => {
  if (!shareImageUrl.value) return;
  // 在 HTTP 局域网环境下，浏览器严禁直接下载动态生成的 Blob。
  // 最稳的办法是直接在新标签页打开，让用户长按图片保存。
  window.open(shareImageUrl.value, '_blank');
  showToast(localize("Mantén presionada la imagen para guardar"), "info");
};

const sendMobileWhatsApp = () => {
  if (!selectedClient.value.phone) return;
  const phone = selectedClient.value.phone.replace(/\D/g, '');
  const text = encodeURIComponent(`Hola ${selectedClient.value.name}, le saludamos de TOS ERP.`);
  window.open(`https://wa.me/${phone}?text=${text}`, '_blank');
};

// ============ 触底加载监听 ============
const loadMoreTrigger = ref(null);
let observer = null;


const keyboardHeight = ref(0);
const onViewportResize = () => {
  if (!window.visualViewport) return;
  const diff = window.innerHeight - window.visualViewport.height;
  keyboardHeight.value = diff > 100 ? diff : 0;
};



onUnmounted(() => {
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd); window.visualViewport?.removeEventListener('resize', onViewportResize); });




const onGlobalTouchStart = (e) => {
  if (!selectedClient.value) return;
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

  if (deltaX > 0 && Math.abs(deltaX) > Math.abs(deltaY) && touchStartX < 50) {
    swipeX.value = Math.pow(deltaX, 1.05);
  }
};
const onGlobalTouchEnd = () => {
  if (!isSwiping.value) return;
  isSwiping.value = false;
  if (swipeX.value > 100) {
    if (drawerMode.value === 'create' || drawerMode.value === 'edit') {
      closeForm();
    } else {
      closeDetail();
    }
  } else {
    swipeX.value = 0;
  }
};



// 🌟 按回车自动聚焦当前容器内的下一个输入框
const handleEnterToNext = (e) => {
  if (e.key !== 'Enter') return;
  const target = e.target;
  if (target.tagName !== 'INPUT' && target.tagName !== 'SELECT') return;
  
  e.preventDefault(); // 阻止任何可能的表单默认提交
  
  // 找出当前抽屉内所有可见的、未被禁用的输入框和下拉框
  const container = target.closest('.drawer-form-container');
  if (!container) return;
  
  const focusable = Array.from(container.querySelectorAll('input, select'))
    .filter(el => !el.disabled && el.offsetParent !== null);
    
  const index = focusable.indexOf(target);
  if (index > -1 && index < focusable.length - 1) {
    focusable[index + 1].focus();
  }
};

onMounted(() => {
  window.addEventListener('touchstart', onGlobalTouchStart, { passive: true });
  window.addEventListener('touchmove', onGlobalTouchMove, { passive: false });
  window.addEventListener('touchend', onGlobalTouchEnd, { passive: true });
  fetchClients(true);
  fetchAgingSummary();
  observer = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && hasMore.value && !isLoading.value && !isLoadingMore.value) {
      fetchClients(false);
    }
  }, { rootMargin: "200px" });
});

onUnmounted(() => {
  window.removeEventListener('touchstart', onGlobalTouchStart);
  window.removeEventListener('touchmove', onGlobalTouchMove);
  window.removeEventListener('touchend', onGlobalTouchEnd);
  if (observer) observer.disconnect();
  if (searchTimeout) clearTimeout(searchTimeout);
});

watch(loadMoreTrigger, (el) => {
  if (!observer) return;
  observer.disconnect();
  if (el) observer.observe(el);
});
</script>

<style scoped>
.slide-up-enter-active { transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1); }
.slide-up-leave-active { transition: all 0.25s cubic-bezier(0.4, 0, 1, 1); }
.slide-up-enter-from { opacity: 0; transform: translateY(100%); }
.slide-up-leave-to { opacity: 0; transform: translateY(100%); }
</style>
