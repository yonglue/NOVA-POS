<template>
  <div class="flex-1 overflow-y-auto p-2.5">
    <table data-testid="cart-table" class="w-full text-left border-collapse">
      <thead>
        <tr
          class="border-b-2 border-line text-secondary text-xs font-extrabold uppercase bg-surface-muted/50"
        >
          <th class="py-3 px-3">{{ tExt.cartOem }}</th>
          <th class="py-3 px-3">{{ tExt.cartName }}</th>
          <th class="py-3 px-3 text-right">{{ tExt.cartPrice }}</th>
          <th class="py-3 px-3 text-center">{{ tExt.cartQty }}</th>
          <th class="py-3 px-3 text-center">{{ tExt.cartUnit }}</th>
          <th class="py-3 px-3 text-right">{{ tExt.cartSubtotal }}</th>
          <th class="py-3 px-3 text-center">{{ tExt.cartAction }}</th>
        </tr>
      </thead>
      <tbody class="text-sm font-medium">
        <tr
          v-for="(item, index) in cartItems"
          :key="`${item.oem}-${item.unit_code || 'base'}`"
          @click="$emit('select-item', index)"
          :class="[
            selectedCartIndex === index
              ? 'bg-accent/10 dark:bg-accent/20 /30 border-l-4 border-l-blue-500'
              : index % 2 === 0
                ? 'bg-surface/80'
                : 'bg-surface-raised/70 border-l-4 border-l-transparent',
            'border-b border-line/70 hover:bg-accent/10 dark:bg-accent/20 transition-all shadow-2xs cursor-pointer',
          ]"
        >
          <td class="py-3 px-3 font-mono font-black text-accent dark:text-accent text-sm">
            {{ item.oem }}
          </td>
          <td class="py-3 px-3 text-primary font-bold">{{ item.name }}</td>
          <td
            class="py-3 px-3 text-right font-mono text-primary font-bold relative group"
          >
            <div class="flex items-center justify-end gap-1">
              <span class="text-muted text-sm">$</span>
              <input
                v-model.number="item.price"
                type="number"
                step="0.01"
                class="w-20 text-right bg-transparent border hover:border-line-strong focus:border-blue-500 focus:bg-surface dark:focus:bg-slate-800 rounded px-1 py-0.5 outline-none transition-all"
                :class="{
                  'text-rose-600 dark:text-rose-400 dark:text-rose-400 border-rose-400 ':
                  item.price < item.cost_price * (item.unit_code === 'box' ? item.packaging_qty : 1),
                }"
                @focus="$event.target.select()"
                @blur="
                  (e) => {
                    item.price = Number(Number(e.target.value).toFixed(2));
                  }
                "
                @keyup.enter="
                  (e) => {
                    item.price = Number(Number(e.target.value).toFixed(2));
                    e.target.blur();
                  }
                "
              />
              <div
                v-if="item.price < item.cost_price * (item.unit_code === 'box' ? item.packaging_qty : 1)"
                class="text-rose-500 dark:text-rose-400 dark:text-rose-400 cursor-help flex items-center"
                :title="
                  t.pos.cartBelowCost.replace(
                    '{price}',
                    `$${Number(item.cost_price || 0).toFixed(2)}`,
                  )
                "
              >
                <AlertTriangle :size="16" />
              </div>
            </div>
            <div class="text-xs text-muted font-normal mt-0.5">
              Bs. {{ (item.price * bcvRate).toFixed(2) }}
            </div>
          </td>
          <td class="py-3 px-3 text-center" @click.stop>
            <!-- 数量加减器 -->
            <div
              class="inline-flex items-center h-8 border border-line-strong rounded-md overflow-hidden bg-surface shadow-sm focus-within:ring-2 focus-within:ring-blue-500 focus-within:border-blue-500"
            >
              <button
                @click="
                  item.quantity > 1
                    ? (item.quantity--,
                      $emit('update-qty', index, item.quantity))
                    : null
                "
                class="w-8 h-full flex items-center justify-center text-secondary hover:bg-surface-raised hover:text-red-500 transition-colors font-bold text-lg select-none cursor-pointer"
              >
                -
              </button>
              <input
                v-model="itemInputQuantities[index]"
                @focus="$event.target.select()"
                @blur="$emit('apply-qty', index)"
                @keydown.enter="$emit('apply-qty', index)"
                type="text"
                class="w-10 h-full text-center bg-transparent text-primary text-sm font-mono outline-none font-black border-x border-line"
              />
              <button
                @click="
                  item.quantity++;
                  itemInputQuantities[index] = item.quantity;
                  $emit('update-qty', index, item.quantity);
                "
                class="w-8 h-full flex items-center justify-center text-secondary hover:bg-surface-raised hover:text-emerald-500 transition-colors font-bold text-lg select-none cursor-pointer"
              >
                +
              </button>
            </div>
          </td>
          <td class="py-3 px-3 text-center" @click.stop>
            <select
              :value="item.unit_code || 'base'"
              class="max-w-28 rounded-md border border-line bg-surface px-2 py-1.5 text-xs font-bold text-primary outline-none focus:border-accent"
              :aria-label="tExt.cartUnit"
              @change="$emit('unit-change', index, $event.target.value)"
            >
              <option value="base">{{ item.base_unit || "个" }}</option>
              <option value="box">{{ item.packaging_unit || "箱" }}</option>
            </select>
          </td>
          <td
            class="py-3 px-3 text-right font-mono font-black text-emerald-600 dark:text-emerald-400 dark:text-emerald-400"
          >
            <div>${{ (item.price * item.quantity).toFixed(2) }}</div>
            <div class="text-xs text-emerald-700 dark:text-emerald-400/80 font-normal">
              Bs. {{ (item.price * item.quantity * bcvRate).toFixed(2) }}
            </div>
          </td>
          <td class="py-3 px-3 text-center" @click.stop>
            <button
              @click="$emit('remove-item', index)"
              class="text-rose-600 dark:text-rose-400 dark:text-rose-400 text-xs font-bold px-2.5 py-1 bg-rose-500/10 hover:bg-rose-500/20 rounded-lg transition-all cursor-pointer shadow-2xs"
            >
              X
            </button>
          </td>
        </tr>
        <tr v-if="cartItems.length === 0">
          <td
            colspan="7"
            class="text-center py-20 text-muted text-sm font-bold"
          >
            <div class="flex flex-col items-center gap-2 text-muted">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="48"
                height="48"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
                class="opacity-20 mb-2"
              >
                <circle cx="8" cy="21" r="1" />
                <circle cx="19" cy="21" r="1" />
                <path
                  d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"
                />
              </svg>
              {{ tExt.cartEmpty }}
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
import { AlertTriangle } from "lucide-vue-next";
import { useI18n } from "../../composables/useI18n";

const { t } = useI18n();
defineProps({
  cartItems: { type: Array, required: true },
  itemInputQuantities: { type: Object, required: true },
  selectedCartIndex: { type: Number, required: true },
  bcvRate: { type: Number, required: true },
  tExt: { type: Object, required: true },
});

defineEmits(["select-item", "update-qty", "apply-qty", "unit-change", "remove-item"]);
</script>
