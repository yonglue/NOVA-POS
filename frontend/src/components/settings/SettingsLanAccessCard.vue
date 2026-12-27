<template>
<!-- 多电脑接入：主机地址 + 生成客户端桌面图标 -->
<div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
  <div class="flex items-center gap-3 border-b border-line pb-4">
    <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
      <Network :size="20" />
    </div>
    <div>
      <h3 class="font-bold text-primary text-base">{{ $tv("Acceso desde otras computadoras") }}</h3>
      <p class="text-xs text-muted mt-0.5">{{ $tv("Varias cajas, una misma tienda: cada equipo entra por la red local") }}</p>
    </div>
  </div>

  <div class="grid gap-4 sm:grid-cols-2">
    <div class="bg-surface-raised p-5 rounded-xl border border-line">
      <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Dirección de esta computadora (servidor)") }}</p>
      <p class="font-mono text-xl font-black text-primary">{{ lanInfo.ip || '—' }}</p>
      <p data-testid="system-lan-url" class="text-[11px] text-muted mt-2 break-all">{{ lanInfo.url }}</p>
    </div>
    <div class="bg-surface-raised p-5 rounded-xl border border-line flex flex-col gap-3">
      <p class="text-xs text-muted font-bold uppercase">{{ $tv("Icono para las demás cajas") }}</p>
      <AppButton variant="secondary" size="md" data-testid="system-download-shortcut" block :icon="Download" @click="$emit('download-shortcut')">
        {{ $tv("Descargar icono NOVA POS") }}
      </AppButton>
      <p class="text-[11px] text-muted leading-relaxed">{{ $tv("Archivo .bat: en la otra computadora se ejecuta con doble clic y crea el icono en el escritorio.") }}</p>
    </div>
  </div>

  <ol class="text-xs text-muted leading-relaxed list-decimal pl-5 space-y-1">
    <li>{{ $tv("En el router de la tienda, reserve una IP fija por MAC para esta computadora (se hace una sola vez).") }}</li>
    <li>{{ $tv("En cada caja, abra esta misma página y descargue el icono, o copie el archivo que viene en la carpeta client-setup de la instalación.") }}</li>
    <li>{{ $tv("Doble clic en el archivo: se crea NOVA POS en el escritorio y se abre en modo aplicación, sin barra de direcciones.") }}</li>
  </ol>
</div>
</template>

<script setup>
import { Network, Download } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

defineProps({
  lanInfo: { type: Object, default: () => ({}) },
});

defineEmits(["download-shortcut"]);
</script>
