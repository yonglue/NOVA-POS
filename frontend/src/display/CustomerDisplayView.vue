<!--
  客户副屏（客显）。

  运行方式：POS 主屏点「Pantalla cliente」→ window.open('/?display=1')，
  由收银员拖到第二块屏（HDMI 扩展屏）全屏。

  数据走 BroadcastChannel，不走后端：
    * 同一台机器、同一个浏览器，两个窗口天然同源；
    * 不占数据库、不需要轮询，购物车一变立刻到；
    * 断网也照常显示（店里网络抖动不该让客显黑屏）。

  将来要做「另一台机器当客显」再补后端推送，接口留在这里不影响。
-->
<template>
  <div class="flex h-screen w-screen select-none flex-col bg-[#0b1220] text-white">
    <!-- 顶栏：店名 + 时间，副屏也需要一点生气 -->
    <header class="flex shrink-0 items-center justify-between px-10 pt-8">
      <div class="flex items-center gap-3">
        <div class="h-9 w-1.5 rounded-full bg-[#3b82f6]" />
        <div>
          <div class="text-xl font-black tracking-tight">{{ companyName }}</div>
          <div class="text-[11px] font-bold uppercase tracking-[0.2em] text-white/40">
            {{ $tv("Pantalla del cliente") }}
          </div>
        </div>
      </div>
      <div class="font-mono text-lg font-bold tabular-nums text-white/60">{{ clock }}</div>
    </header>

    <!-- 支付完成：整屏接管，只留一句谢谢和找零 -->
    <main v-if="state.mode === 'thanks'" class="flex flex-1 flex-col items-center justify-center gap-6 px-10">
      <div class="flex h-28 w-28 items-center justify-center rounded-full bg-emerald-500/15">
        <Check class="h-16 w-16 text-emerald-400" :stroke-width="2.5" />
      </div>
      <div class="text-5xl font-black tracking-tight">{{ $tv("¡Pago recibido!") }}</div>
      <div class="text-2xl font-bold text-white/60">{{ $tv("Gracias por su compra") }}</div>
      <div v-if="changeUsd > 0" class="mt-4 rounded-2xl border border-white/10 bg-white/5 px-8 py-5 text-center">
        <div class="text-sm font-bold uppercase tracking-widest text-white/50">{{ $tv("Su cambio") }}</div>
        <div class="mt-1 font-mono text-5xl font-black tabular-nums text-emerald-400">
          {{ money(changeUsd) }}
        </div>
        <div v-if="state.changeBs > 0" class="mt-1 font-mono text-xl font-bold tabular-nums text-white/50">
          Bs. {{ bs(state.changeBs) }}
        </div>
      </div>
    </main>

    <!-- 购物中 -->
    <main v-else class="flex min-h-0 flex-1 flex-col px-10 pt-8">
      <div v-if="!items.length" class="flex flex-1 flex-col items-center justify-center gap-4 text-center">
        <div class="text-4xl font-black tracking-tight text-white/80">{{ $tv("Bienvenido") }}</div>
        <div class="text-lg font-bold text-white/35">{{ $tv("Estamos listos para atenderle") }}</div>
      </div>

      <template v-else>
        <div v-if="state.customerName" class="mb-4 shrink-0 text-2xl font-bold text-white/70">
          {{ state.customerName }}
        </div>

        <ul class="min-h-0 flex-1 space-y-1 overflow-hidden">
          <li
            v-for="row in visibleItems"
            :key="row.key"
            class="flex items-baseline justify-between gap-6 border-b border-white/[0.06] py-3"
          >
            <div class="flex min-w-0 items-baseline gap-4">
              <span class="w-12 shrink-0 font-mono text-xl font-bold tabular-nums text-[#60a5fa]">
                {{ row.quantity }}×
              </span>
              <span class="truncate text-2xl font-bold">{{ row.name }}</span>
            </div>
            <span class="shrink-0 font-mono text-2xl font-bold tabular-nums">{{ money(row.lineTotalUsd) }}</span>
          </li>
        </ul>

        <div v-if="hiddenCount > 0" class="shrink-0 pt-2 text-center text-lg font-bold text-white/40">
          + {{ hiddenCount }} {{ $tv("artículos más") }}
        </div>
      </template>
    </main>

    <!-- 底部合计：永远在最下面，一眼能看到 -->
    <footer v-if="state.mode !== 'thanks'" class="shrink-0 border-t border-white/10 px-10 py-7">
      <div class="flex items-end justify-between gap-6">
        <div>
          <div class="text-xs font-bold uppercase tracking-[0.25em] text-white/40">{{ $tv("Total a pagar") }}</div>
          <div class="mt-1 font-mono text-6xl font-black leading-none tabular-nums">{{ money(state.totalUsd) }}</div>
        </div>
        <div class="text-right">
          <div v-if="state.totalBs > 0" class="font-mono text-2xl font-bold tabular-nums text-white/55">
            Bs. {{ bs(state.totalBs) }}
          </div>
          <div v-if="state.bcvRate > 0" class="mt-1 text-xs font-bold text-white/30">
            BCV {{ bs(state.bcvRate) }}
          </div>
        </div>
      </div>
      <div class="mt-4 flex items-center justify-between text-[11px] font-bold text-white/25">
        <span>{{ $tv("Precios en dólares; el total en bolívares se calcula a la tasa BCV del día") }}</span>
        <span v-if="!linked" class="text-amber-400/80">{{ $tv("Esperando la caja…") }}</span>
      </div>
    </footer>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { Check } from "lucide-vue-next";
import { localize, useI18n } from "../composables/useI18n";
import { formatMoney } from "../utils/money";

const { currentLang } = useI18n();

const CHANNEL = "nova-pos-display";
const MAX_ROWS = 9;

const state = ref({
  mode: "idle",
  items: [],
  totalUsd: 0,
  totalBs: 0,
  bcvRate: 0,
  customerName: "",
  changeUsd: 0,
  changeBs: 0,
});
const linked = ref(false);
const clock = ref("");
const companyName = ref("NOVA POS");

let channel = null;
let tick = null;
let lastMessageAt = 0;

const items = computed(() =>
  (state.value.items || []).map((row, index) => ({
    key: `${index}-${row.name}`,
    ...row,
  })),
);
const visibleItems = computed(() => items.value.slice(0, MAX_ROWS));
const hiddenCount = computed(() => Math.max(0, items.value.length - MAX_ROWS));
const changeUsd = computed(() => Number(state.value.changeUsd || 0));

function money(value) {
  return formatMoney(value);
}

function bs(value) {
  const amount = Number(value || 0);
  return amount.toLocaleString(
    currentLang.value === "zh" ? "zh-CN" : currentLang.value === "en" ? "en-US" : "es-VE",
    { minimumFractionDigits: 2, maximumFractionDigits: 2 },
  );
}

function paintClock() {
  const now = new Date();
  clock.value = now.toLocaleTimeString("es-VE", { hour: "2-digit", minute: "2-digit", hour12: false });
}

function applyMessage(payload) {
  if (!payload || typeof payload !== "object") return;
  lastMessageAt = Date.now();
  linked.value = true;
  state.value = {
    mode: payload.mode === "thanks" ? "thanks" : payload.mode === "cart" ? "cart" : "idle",
    items: Array.isArray(payload.items) ? payload.items : [],
    totalUsd: Number(payload.totalUsd || 0),
    totalBs: Number(payload.totalBs || 0),
    bcvRate: Number(payload.bcvRate || 0),
    customerName: payload.customerName || "",
    changeUsd: Number(payload.changeUsd || 0),
    changeBs: Number(payload.changeBs || 0),
  };
  if (payload.companyName) companyName.value = payload.companyName;
}

onMounted(() => {
  paintClock();
  tick = window.setInterval(paintClock, 15000);

  if (typeof BroadcastChannel === "undefined") {
    // 老 WebView 没有 BroadcastChannel：副屏只能停在欢迎页，但不该白屏报错。
    return;
  }
  channel = new BroadcastChannel(CHANNEL);
  channel.onmessage = (event) => applyMessage(event.data);

  // 刚打开的副屏先跟主屏要一次当前状态，免得收银员已加了几件商品还在显示欢迎页。
  channel.postMessage({ type: "display:hello" });

  window.setInterval(() => {
    // 主屏关掉或断线超过 10 秒，回到等待态，不把旧金额一直挂着。
    if (linked.value && Date.now() - lastMessageAt > 10_000) {
      linked.value = false;
      state.value = { ...state.value, mode: "idle", items: [] };
    }
  }, 3000);
});

onBeforeUnmount(() => {
  if (tick) window.clearInterval(tick);
  channel?.close();
});
</script>
