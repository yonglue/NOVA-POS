<!-- src/components/FmcgWalletView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6">

    <div class="grid grid-cols-1 lg:grid-cols-5 gap-6">
      <div class="lg:col-span-3 space-y-4">
        <!-- 统一工具栏 -->
        <div
          class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
        >
          <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
            <div class="w-56 shrink-0">
              <input
                v-model="queryPhone"
                @keyup.enter="doQuery"
                type="text"
                :placeholder="phonePlaceholder"
                class="w-full h-10 bg-surface border border-line text-sm rounded-xl px-3 outline-none focus:border-accent font-bold"
              />
            </div>
            <div class="w-36 shrink-0">
              <BaseSelect
                v-model="queryCurrency"
                :options="[
                  { label: 'USD', value: 'USD' },
                  { label: 'VES', value: 'VES' },
                  { label: 'USDT', value: 'USDT' },
                ]"
              />
            </div>
          </div>
          <div class="flex items-center gap-3 shrink-0">
            <button
              @click="doQuery"
              :disabled="queryLoading"
              data-testid="fmcg-wallet-search"
              class="flex items-center justify-center gap-2 h-10 px-5 rounded-xl bg-accent hover:bg-accent-hover disabled:opacity-50 text-white text-sm font-bold shadow-sm transition-all cursor-pointer"
            >
              {{ queryLoading ? loadingLabel : searchLabel }}
            </button>
          </div>
        </div>

        <div
          v-if="wallet"
          data-testid="fmcg-wallet-balance-card"
          class="bg-gradient-to-br from-accent to-accent-hover text-white p-6 rounded-xl shadow-lg"
        >
          <div class="flex items-start justify-between">
            <div>
              <div
                class="text-[11px] font-bold uppercase tracking-wider text-accent"
              >
                {{ balanceLabel }}
              </div>
              <div class="text-4xl font-bold font-mono mt-2">
                {{ wallet.balance }}
                <span class="text-lg opacity-70">{{ wallet.currency }}</span>
              </div>
              <div class="text-xs text-accent mt-2">{{ wallet.phone }}</div>
            </div>
            <div class="flex justify-center">
              <Wallet :size="32" class="text-accent dark:text-accent" />
            </div>
          </div>
        </div>

        <div
          v-else-if="queryDone"
          data-testid="fmcg-wallet-empty"
          class="bg-surface p-6 rounded-xl border text-warning  text-sm"
        >
          {{ notFoundLabel }}
        </div>

        <div
          v-if="
            wallet && wallet.recent_ledger && wallet.recent_ledger.length > 0
          "
          class="bg-surface rounded-xl border border-line/80 shadow-xs overflow-hidden"
        >
          <div class="px-6 py-4 border-b border-line flex flex-wrap items-center justify-between gap-3">
            <h3 class="text-sm font-bold text-primary">{{ ledgerLabel }}</h3>
            <BaseDateRange
              v-model:start-date="walletStartDate"
              v-model:end-date="walletEndDate"
              size="sm"
            />
          </div>
          <BaseTable
            :columns="ledgerColumns"
            :data="wallet.recent_ledger"
            embedded
            min-width="min-w-[600px]"
            :empty-text="ledgerLabel"
            :empty-icon="Wallet"
          >
            <template #cell-created_at="{ row }">
              <span class="font-mono text-xs">{{ formatTime(row.created_at) }}</span>
            </template>

            <template #cell-tx_type="{ row }">
              <span
                class="font-bold text-xs"
                :class="row.tx_type === 'credit' ? 'text-success' : 'text-danger'"
              >{{ row.tx_type === "credit" ? "IN" : "OUT" }}</span>
            </template>

            <template #cell-amount="{ row }">
              <span
                class="font-mono font-bold"
                :class="row.tx_type === 'credit' ? 'text-success' : 'text-danger'"
              >{{ row.amount }}</span>
            </template>

            <template #cell-balance_after="{ row }">
              <span class="font-mono text-xs">{{ row.balance_after }}</span>
            </template>

            <template #cell-ref="{ row }">
              <span class="text-xs">
                {{ row.ref_type }}
                <span v-if="row.ref_id" class="text-muted">/ {{ row.ref_id }}</span>
              </span>
            </template>
          </BaseTable>
        </div>
      </div>

      <div class="lg:col-span-2">
        <div
          class="bg-surface p-6 rounded-xl border border-line/80 shadow-xs space-y-4"
        >
          <h3 class="text-sm font-bold text-primary flex items-center gap-2">
            <span></span> {{ creditTitle }}
          </h3>
          <div class="space-y-3">
            <div>
              <label
                class="block text-[11px] font-bold uppercase tracking-wider text-muted mb-1"
                >{{ phoneLabel }}</label
              >
              <input
                v-model="form.phone"
                type="text"
                :placeholder="phonePlaceholder"
                class="w-full bg-surface-raised border border-line text-sm rounded-xl px-4 py-2.5 outline-none focus:border-accent font-bold"
              />
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="block text-[11px] font-bold uppercase tracking-wider text-muted mb-1"
                  >{{ amountLabel }}</label
                >
                <input
                  v-model="form.amount"
                  type="number"
                  step="0.0001"
                  min="0.0001"
                  class="w-full bg-surface-raised border border-line text-sm rounded-xl px-4 py-2.5 outline-none focus:border-accent font-mono font-bold"
                />
              </div>
              <div>
                <label
                  class="block text-[11px] font-bold uppercase tracking-wider text-muted mb-1"
                  >{{ currencyLabel }}</label
                >
                <select
                  v-model="form.currency"
                  class="w-full bg-surface-raised border border-line text-sm rounded-xl px-4 py-2.5 outline-none focus:border-accent font-bold"
                >
                  <option value="USD">USD</option>
                  <option value="VES">VES</option>
                  <option value="USDT">USDT</option>
                </select>
              </div>
            </div>
            <div>
              <label
                class="block text-[11px] font-bold uppercase tracking-wider text-muted mb-1"
                >{{ refTypeLabel }}</label
              >
              <input
                v-model="form.ref_type"
                type="text"
                :placeholder="refTypePlaceholder"
                class="w-full bg-surface-raised border border-line text-sm rounded-xl px-4 py-2.5 outline-none focus:border-accent font-bold"
              />
            </div>
            <div>
              <label
                class="block text-[11px] font-bold uppercase tracking-wider text-muted mb-1"
                >{{ refIdLabel }}</label
              >
              <input
                v-model="form.ref_id"
                type="text"
                :placeholder="refIdPlaceholder"
                class="w-full bg-surface-raised border border-line text-sm rounded-xl px-4 py-2.5 outline-none focus:border-accent font-bold"
              />
            </div>
            <div>
              <label
                class="block text-[11px] font-bold uppercase tracking-wider text-muted mb-1"
                >{{ noteLabel }}</label
              >
              <input
                v-model="form.note"
                type="text"
                :placeholder="notePlaceholder"
                class="w-full bg-surface-raised border border-line text-sm rounded-xl px-4 py-2.5 outline-none focus:border-accent font-bold"
              />
            </div>
            <button
              @click="doCredit"
              data-license-write
              :disabled="creditLoading"
              data-testid="fmcg-wallet-credit"
              class="w-full px-5 py-3 rounded-xl bg-success  hover:bg-success/90 disabled:opacity-50 text-white text-sm font-bold shadow-sm transition-all"
            >
              {{ creditLoading ? loadingLabel : creditBtnLabel }}
            </button>
            <div
              v-if="creditResult"
              class="text-xs text-success  bg-success/10  rounded-lg p-3"
            >
              ✓ {{ creditResult }}
            </div>
            <div
              v-if="creditError"
              class="text-xs text-danger  bg-danger/10  rounded-lg p-3"
            >
              {{ creditError }}
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
const ledgerColumns = computed(() => [
  { key: "created_at", label: timeLabel.value },
  { key: "tx_type", label: typeLabel.value },
  { key: "amount", label: amountLabel.value, align: "right" },
  { key: "balance_after", label: afterLabel.value, align: "right" },
  { key: "ref", label: refLabel.value },
]);

const walletStartDate = ref("");
const walletEndDate = ref("");

import { Plus, Wallet } from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";
import BaseTable from "./ui/BaseTable.vue";

import { ref, reactive, computed } from "vue";
import { useI18n, localize } from "../composables/useI18n";
import { apiFetch, readApiError } from "../utils/api";

const title = computed(() => localize("Monedero"));
const subtitle = computed(() => localize("Gestión del saldo a favor del cliente."));
const phoneLabel = computed(() => localize("Teléfono"));
const phonePlaceholder = computed(() => localize("Ej: 0414-123-4567"));
const currencyLabel = computed(() => localize("Moneda"));
const searchLabel = computed(() => localize("Buscar"));
const loadingLabel = computed(() => localize("Cargando..."));
const balanceLabel = computed(() => localize("Saldo Actual"));
const notFoundLabel = computed(
  () => "Wallet no encontrada. Crea una con un ingreso.",
);
const ledgerLabel = computed(() => localize("Movimientos Recientes"));
const timeLabel = computed(() => localize("Hora"));
const typeLabel = computed(() => localize("Tipo"));
const amountLabel = computed(() => localize("Monto"));
const afterLabel = computed(() => localize("Saldo"));
const refLabel = computed(() => localize("Ref"));
const creditTitle = computed(() => localize("Ingreso Manual"));
const refTypeLabel = computed(() => localize("Tipo Negocio"));
const refTypePlaceholder = computed(() => localize("ej manual / change_short"));
const refIdLabel = computed(() => localize("ID Negocio"));
const refIdPlaceholder = computed(() => localize("Opcional, para idempotencia"));
const noteLabel = computed(() => localize("Nota"));
const notePlaceholder = computed(() => localize("Opcional"));
const creditBtnLabel = computed(() => localize("Confirmar Ingreso"));

const queryPhone = ref("");
const queryCurrency = ref("USD");
const queryLoading = ref(false);
const queryDone = ref(false);
const wallet = ref(null);

const form = reactive({
  phone: "",
  amount: "",
  currency: "USD",
  ref_type: "manual",
  ref_id: "",
  note: "",
});
const creditLoading = ref(false);
const creditResult = ref("");
const creditError = ref("");

const formatTime = (iso) => {
  if (!iso) return "-";
  try {
    return new Date(iso).toLocaleString("es-VE", { hour12: false });
  } catch {
    return iso;
  }
};

const doQuery = async () => {
  const phone = queryPhone.value.trim();
  if (!phone) {
    wallet.value = null;
    queryDone.value = false;
    return;
  }
  queryLoading.value = true;
  try {
    const res = await apiFetch(
      `/api/fmcg/wallets/${encodeURIComponent(phone)}?currency=${encodeURIComponent(queryCurrency.value)}`,
    );
    if (res.ok) {
      wallet.value = await res.json();
      queryDone.value = true;
    } else if (res.status === 404) {
      wallet.value = null;
      queryDone.value = true;
    } else {
      creditError.value = await readApiError(res);
      wallet.value = null;
    }
  } catch (e) {
    creditError.value = String(e);
  } finally {
    queryLoading.value = false;
  }
};

const doCredit = async () => {
  creditResult.value = "";
  creditError.value = "";
  const amount = String(form.amount || "").trim();
  if (!form.phone || !amount) {
    creditError.value = localize("Teléfono y monto requeridos");
    return;
  }
  creditLoading.value = true;
  try {
    const res = await apiFetch("/api/fmcg/wallets/credit", {
      method: "POST",
      body: JSON.stringify({
        phone: form.phone.trim(),
        currency: form.currency,
        amount,
        ref_type: form.ref_type || "manual",
        ref_id: form.ref_id || null,
        note: form.note || null,
      }),
    });
    if (res.ok) {
      const body = await res.json();
      creditResult.value = `+${body.amount} -> ${body.balance_after} (${form.currency})`;
      if (
        queryPhone.value.trim() === form.phone.trim() &&
        queryCurrency.value === form.currency
      ) {
        await doQuery();
      }
    } else {
      creditError.value = await readApiError(res);
    }
  } catch (e) {
    creditError.value = String(e);
  } finally {
    creditLoading.value = false;
  }
};
</script>
