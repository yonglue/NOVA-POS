<template>
  <div class="flex items-center gap-2 shrink-0 h-10">
    <!-- 快捷按钮组 -->
    <div class="flex items-center bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-1 h-10 shrink-0">
      <button type="button" @click="setQuick(7)" :class="['px-2.5 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer', activeQuick === 7 ? 'bg-white dark:bg-slate-700 text-accent shadow-sm' : 'text-slate-500 hover:text-slate-700 dark:hover:text-slate-300']">7 Días</button>
      <button type="button" @click="setQuick(30)" :class="['px-2.5 py-1.5 rounded-lg text-xs font-bold transition-colors cursor-pointer', activeQuick === 30 ? 'bg-white dark:bg-slate-700 text-accent shadow-sm' : 'text-slate-500 hover:text-slate-700 dark:hover:text-slate-300']">30 Días</button>
    </div>

    <!-- 自定义日期框（伪装成输入框的外观） -->
    <div class="flex items-center bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-3 h-10 shadow-2xs relative focus-within:border-accent transition-colors shrink-0">
      
      <!-- 开始日期 -->
      <div class="relative h-full flex items-center cursor-pointer w-[92px] group">
        <span class="text-xs font-mono font-bold" :class="localStart ? 'text-slate-700 dark:text-slate-300' : 'text-slate-400'">
          {{ localStart || 'dd/mm/aaaa' }}
        </span>
        <input type="date" lang="es" v-model="localStart" @change="onManualChange" class="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
      </div>

      <span class="text-slate-400 text-xs mx-1">~</span>

      <!-- 结束日期 -->
      <div class="relative h-full flex items-center cursor-pointer w-[92px] group">
        <span class="text-xs font-mono font-bold" :class="localEnd ? 'text-slate-700 dark:text-slate-300' : 'text-slate-400'">
          {{ localEnd || 'dd/mm/aaaa' }}
        </span>
        <input type="date" lang="es" v-model="localEnd" @change="onManualChange" class="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
      </div>

      <button v-if="localStart || localEnd" @click="clear" class="text-xs text-rose-500 hover:text-rose-600 px-1 ml-1 z-20 shrink-0 cursor-pointer">✕</button>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  startDate: { type: String, default: '' },
  endDate: { type: String, default: '' }
})
const emit = defineEmits(['update:startDate', 'update:endDate'])

const localStart = ref(props.startDate)
const localEnd = ref(props.endDate)
const activeQuick = ref(0)

watch(() => props.startDate, (val) => { localStart.value = val; checkQuick() })
watch(() => props.endDate, (val) => { localEnd.value = val; checkQuick() })

function checkQuick() {
  if (!localStart.value || !localEnd.value) { activeQuick.value = 0; return }
  const diff = Math.round((new Date(localEnd.value) - new Date(localStart.value)) / (1000 * 60 * 60 * 24))
  if (diff === 6) activeQuick.value = 7
  else if (diff === 29) activeQuick.value = 30
  else activeQuick.value = 0
}

function formatDate(date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function setQuick(days) {
  activeQuick.value = days
  const end = new Date()
  const start = new Date()
  start.setDate(end.getDate() - (days - 1))
  localStart.value = formatDate(start)
  localEnd.value = formatDate(end)
  emit('update:startDate', localStart.value)
  emit('update:endDate', localEnd.value)
}

function onManualChange() {
  emit('update:startDate', localStart.value)
  emit('update:endDate', localEnd.value)
  checkQuick()
}

function clear() {
  localStart.value = ''
  localEnd.value = ''
  activeQuick.value = 0
  emit('update:startDate', '')
  emit('update:endDate', '')
}
</script>
