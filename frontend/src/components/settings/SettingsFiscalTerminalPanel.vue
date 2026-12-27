<template>
<div v-if="activeTab === 'fiscal_terminal' && canSettings" class="space-y-6">
  <div class="grid gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
    <!-- 左栏：操作 + 终端列表（同宽） -->
    <div class="min-w-0 space-y-6">
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5" data-testid="terminal-main-card">
      <div class="flex items-start gap-3 border-b border-line pb-4">
        <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center shadow-sm">
          <Usb :size="20" />
        </div>
        <div class="min-w-0">
          <h3 class="font-bold text-primary text-base">{{ $tv("Terminal Fiscal") }} · {{ fiscalDriverLabel }}</h3>
          <p class="text-xs text-muted mt-0.5">
            {{ $tv("Solo lectura de estado e identidad. No imprime, no abre Z y no transmite al SENIAT.") }}
          </p>
        </div>
        <span
          class="ml-auto shrink-0 rounded-lg px-2.5 py-1 text-[10px] font-black uppercase tracking-wider"
          :class="fiscalProbe ? (fiscalProbeOk ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning') : 'border border-line bg-surface text-muted'"
        >
          {{ fiscalProbe ? (fiscalProbeOk ? $tv("Listo") : $tv("Revisar")) : $tv("Sin probar") }}
        </span>
      </div>

      <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div class="space-y-2">
          <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Modelo de máquina") }}</label>
          <select
            v-model="fiscalForm.driver_key"
            class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary outline-none focus:border-accent"
          >
            <option value="pp9">ACLAS PP9 Plus</option>
            <option value="hka80">FISCAT HKA80</option>
            <option value="agent">{{ $tv("Por agente de impresión (red)") }}</option>
          </select>
        </div>
        <div class="space-y-2">
          <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Modo de operación") }}</label>
          <select
            v-model="fiscalForm.mode"
            class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary outline-none focus:border-accent"
          >
            <option value="training">{{ $tv("Entrenamiento (no fiscal)") }}</option>
            <option value="fiscal">{{ $tv("Fiscal (facturación real)") }}</option>
          </select>
          <p class="text-[11px] text-muted leading-relaxed">
            {{ $tv("En Entrenamiento las facturas quedan marcadas como TEST y no cuentan como crédito fiscal.") }}
          </p>
        </div>
      </div>

      <div v-if="fiscalForm.mode === 'training'" class="flex items-start gap-2.5 rounded-xl border border-warning/30 bg-warning/10 px-4 py-3">
        <AlertTriangle :size="16" class="mt-0.5 shrink-0 text-warning" />
        <p class="text-[11px] leading-relaxed text-warning">
          {{ $tv("Modo Entrenamiento: las facturas salen con marca NO FISCAL y NOVA POS las registra como TEST.") }}
        </p>
      </div>

      <div class="border-t border-line pt-5">
        <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
          <!-- Agent：串口在收银机本地，后端只认地址与钥匙 -->
          <div v-if="isAgentDriver" class="space-y-2">
            <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Dirección del agente") }}</label>
            <input
              v-model.trim="fiscalForm.agent_url"
              type="text"
              spellcheck="false"
              placeholder="http://192.168.1.50:8799"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm font-mono outline-none focus:border-accent transition-colors"
            />
            <p class="text-[11px] text-muted leading-relaxed">
              {{ $tv("Es la dirección de NOVA POS Print Agent en la caja, no la del servidor.") }}
            </p>

            <label class="block pt-1 text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Clave del agente") }}</label>
            <input
              v-model.trim="fiscalForm.agent_key"
              type="password"
              autocomplete="off"
              :placeholder="$tv('No cambiar')"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 font-mono text-sm outline-none focus:border-accent transition-colors"
            />
            <p class="text-[11px] text-muted leading-relaxed">
              {{ $tv("La clave solo se escribe; nunca se vuelve a mostrar. Vacía = conservar la actual.") }}
            </p>

            <label class="block pt-1 text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Máquina detrás del agente") }}</label>
            <select
              v-model="fiscalForm.upstream_driver_key"
              class="w-full bg-surface-raised border border-line rounded-xl px-3 py-2.5 text-sm font-bold text-primary outline-none focus:border-accent"
            >
              <option value="pp9">ACLAS PP9 Plus</option>
              <option value="hka80">FISCAT HKA80</option>
            </select>

            <div class="flex flex-wrap gap-2 pt-1">
              <AppButton
                variant="primary"
                size="sm"
                :icon="Network"
                :loading="isProbingFiscal"
                :disabled="!fiscalForm.agent_url"
                @click="$emit('probe-fiscal')"
              >
                {{ $tv("Probar conexión") }}
              </AppButton>
            </div>
          </div>

          <div v-else class="space-y-2">
            <label class="block text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Puerto serial") }}</label>
            <input
              v-model.trim="fiscalForm.port"
              list="fiscal-port-list"
              type="text"
              spellcheck="false"
              :placeholder="$tv('/dev/cu.usbmodem...')"
              class="w-full bg-surface-raised border border-line rounded-xl px-4 py-2.5 text-sm font-mono outline-none focus:border-accent transition-colors"
            />
            <datalist id="fiscal-port-list">
              <option v-for="port in fiscalPorts" :key="port.device" :value="port.device">
                {{ port.description || port.device }}
              </option>
            </datalist>
            <div class="flex flex-wrap gap-2 pt-1">
              <AppButton variant="secondary" size="sm" :icon="RefreshCw" :loading="isLoadingFiscalPorts" @click="$emit('load-fiscal-ports')">
                {{ $tv("Detectar puertos") }}
              </AppButton>
              <AppButton
                variant="primary"
                size="sm"
                :icon="Usb"
                :loading="isProbingFiscal"
                :disabled="!fiscalForm.port"
                @click="$emit('probe-fiscal')"
              >
                {{ $tv("Probar conexión") }}
              </AppButton>
            </div>
            <p class="text-[11px] text-muted leading-relaxed">
              {{ $tv("Si no aparece el puerto, reconecte el USB y actualice. En macOS use /dev/cu.*, no /dev/tty.*.") }}
            </p>
          </div>

          <div class="rounded-xl border border-line bg-surface-raised p-4 space-y-3">
            <div class="flex items-center justify-between gap-3">
              <p class="text-xs font-bold text-muted uppercase tracking-wider">{{ $tv("Estado de conexión") }}</p>
              <span v-if="fiscalProbe" :class="fiscalProbeOk ? 'bg-success/10 text-success' : 'bg-warning/10 text-warning'" class="rounded-lg px-2.5 py-1 text-[10px] font-black uppercase tracking-wider">
                {{ fiscalProbeOk ? $tv("Listo") : $tv("Revisar") }}
              </span>
              <span v-else class="rounded-lg bg-surface px-2.5 py-1 text-[10px] font-black uppercase tracking-wider text-muted">
                {{ $tv("Sin probar") }}
              </span>
            </div>
            <template v-if="fiscalProbe">
              <div class="flex items-center gap-2 text-sm">
                <CheckCircle2 v-if="fiscalProbeOk" :size="16" class="text-success" />
                <XCircle v-else :size="16" class="text-warning" />
                <span class="font-bold text-primary">
                  {{ isAgentDriver
                    ? (fiscalProbeOk ? $tv("Agente en línea") : $tv("No se pudo verificar el agente"))
                    : (fiscalProbeOk ? $tv("Máquina fiscal detectada") : $tv("Máquina no lista")) }}
                </span>
              </div>
              <div v-if="isAgentDriver" class="grid grid-cols-2 gap-2 text-[11px]">
                <div class="rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("Versión") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5">{{ fiscalProbe.version || "-" }}</p>
                </div>
                <div class="rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("La caja reporta") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ fiscalProbe.agent_terminal_id || "-" }}</p>
                </div>
                <div class="col-span-2 rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("Puertos seriales") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ (fiscalProbe.serial_ports || []).join(", ") || "-" }}</p>
                </div>
              </div>
              <p v-if="isAgentDriver && agentTerminalMismatch" class="text-[11px] text-warning leading-relaxed">
                {{ $tv("El agente dice ser otra caja. Si guarda así, esta caja imprimirá en la máquina de la otra.") }}
              </p>
              <div v-if="!isAgentDriver" class="grid grid-cols-2 gap-2 text-[11px]">
                <div class="rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("Modo") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5">{{ fiscalModeLabel(fiscalProbe.mode) }}</p>
                </div>
                <div class="rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("Última factura") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5">{{ fiscalProbe.identity?.last_invoice_no || fiscalProbe.last_invoice_no || "-" }}</p>
                </div>
                <div class="rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("RIF") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ fiscalProbe.identity?.rif || fiscalProbe.rif || "-" }}</p>
                </div>
                <div class="rounded-lg bg-surface p-2.5 border border-line">
                  <p class="text-muted">{{ $tv("Registro") }}</p>
                  <p class="font-mono font-bold text-primary mt-0.5 break-all">{{ fiscalProbe.identity?.machine_registration || fiscalProbe.machine_registration || "-" }}</p>
                </div>
              </div>
              <p v-if="!isAgentDriver && fiscalProbe.identity_error" class="text-[11px] text-warning leading-relaxed">
                {{ $tv("Estado disponible, pero S1 no respondió:") }} {{ fiscalProbe.identity_error }}
              </p>
            </template>
            <p v-else class="text-xs text-muted leading-relaxed">
              {{ isAgentDriver
                ? $tv("Escriba la dirección del agente y pruebe. Nada se guarda hasta confirmar.")
                : $tv("Seleccione el puerto y pruebe. No se guarda nada hasta confirmar.") }}
            </p>
          </div>
        </div>
      </div>

      <div v-if="fiscalProbeError" class="rounded-xl border border-danger/20 bg-danger/10 p-4 text-xs text-danger leading-relaxed">
        <p class="font-bold">{{ isAgentDriver ? $tv("No se pudo contactar el agente") : $tv("No se pudo detectar la máquina") }}</p>
        <p class="mt-1">{{ fiscalProbeError }}</p>
      </div>

      <div v-if="fiscalProbe && !fiscalProbeOk" class="rounded-xl border border-warning/20 bg-warning/10 p-4 text-xs text-warning leading-relaxed">
        <p class="font-bold">{{ $tv("La máquina respondió, pero no está lista para facturar.") }}</p>
        <p class="mt-1">{{ $tv("Puede guardar el puerto para diagnóstico, pero no se recomienda ponerla como predeterminada.") }}</p>
      </div>

      <div class="border-t border-line pt-5 space-y-4">
        <button
          type="button"
          class="flex w-full items-center justify-between gap-3 text-left"
          @click="showFiscalAdvanced = !showFiscalAdvanced"
        >
          <div>
            <p class="text-sm font-black text-primary">{{ $tv("Opciones avanzadas") }}</p>
            <p class="text-[11px] text-muted mt-0.5">{{ $tv("Solo para instalación o soporte. El cajero no debe modificarlas.") }}</p>
          </div>
          <ChevronDown :size="18" class="text-muted transition-transform" :class="showFiscalAdvanced ? 'rotate-180' : ''" />
        </button>

        <div v-if="showFiscalAdvanced" class="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Código del terminal") }}</label>
            <input v-model.trim="fiscalForm.code" type="text" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
          </div>
          <div>
            <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Nombre") }}</label>
            <input v-model.trim="fiscalForm.name" type="text" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm outline-none transition-colors focus:border-accent" />
          </div>
          <div>
            <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Serial fiscal") }}</label>
            <input v-model.trim="fiscalForm.fiscal_serial" type="text" placeholder="Z7C7022986" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
          </div>
          <div>
            <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Clave de cajero (opcional)") }}</label>
            <input v-model.trim="fiscalForm.cashier_secret" type="password" autocomplete="off" :placeholder="$tv('No cambiar')" class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 font-mono text-sm outline-none transition-colors focus:border-accent" />
            <p class="mt-1 text-[11px] text-muted">{{ $tv("Es el código CAJERO dentro de la máquina fiscal, no la contraseña de NOVA POS.") }}</p>
          </div>
          <div class="md:col-span-2">
            <div class="flex flex-wrap items-end justify-between gap-2">
              <div>
                <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Medios de pago de la máquina") }}</label>
                <p class="text-[11px] text-muted">{{ $tv("Se graban en la impresora y salen con ese nombre en la factura, X y Z.") }}</p>
              </div>
              <div class="flex flex-wrap gap-2">
                <AppButton
                  variant="secondary"
                  size="sm"
                  :icon="Printer"
                  :loading="isProgrammingMethods"
                  :disabled="!fiscalTerminalForForm"
                  @click="$emit('program-fiscal-methods')"
                >
                  {{ $tv("Grabar en la máquina") }}
                </AppButton>
                <AppButton
                  variant="ghost"
                  size="sm"
                  :icon="FileText"
                  :loading="isPrintingProgramReport"
                  :disabled="!fiscalTerminalForForm"
                  @click="$emit('print-fiscal-program-report')"
                >
                  {{ $tv("Reporte D") }}
                </AppButton>
              </div>
            </div>

            <div class="mt-2 space-y-1.5">
              <div
                v-for="method in fiscalForm.methods"
                :key="method.key"
                class="grid grid-cols-[1fr_4.5rem_1fr] items-center gap-2"
              >
                <span class="truncate text-[11px] font-bold text-muted">{{ $tv(method.label) }}</span>
                <input
                  v-model.trim="method.code"
                  type="text"
                  inputmode="numeric"
                  maxlength="2"
                  class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 text-center font-mono text-xs outline-none focus:border-accent"
                />
                <input
                  v-model.trim="method.name"
                  type="text"
                  maxlength="14"
                  class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 font-mono text-xs uppercase outline-none focus:border-accent"
                />
              </div>
            </div>
            <p class="mt-2 text-[11px] text-muted leading-relaxed">
              {{ $tv("Los medios 20–24 están reservados para IGTF. Nombres de 14 caracteres como máximo.") }}
            </p>
          </div>

          <div class="md:col-span-2 rounded-xl border border-line bg-surface px-4 py-4">
            <div class="flex flex-wrap items-end justify-between gap-2">
              <div>
                <label class="mb-1.5 block text-xs font-bold text-muted">{{ $tv("Reimpresión de documentos") }}</label>
                <p class="text-[11px] text-muted">{{ $tv("Para cuando faltó papel o el ticket salió mal. No genera número nuevo.") }}</p>
              </div>
              <div class="flex flex-wrap gap-2">
                <AppButton
                  variant="secondary"
                  size="sm"
                  :icon="Printer"
                  :loading="isReprintingLast"
                  :disabled="!fiscalTerminalForForm"
                  @click="$emit('reprint-fiscal-last')"
                >
                  {{ $tv("Reimprimir el último") }}
                </AppButton>
                <AppButton
                  variant="ghost"
                  size="sm"
                  :icon="FileText"
                  :loading="isReprintingNumber"
                  :disabled="!fiscalTerminalForForm || !fiscalReprintNumber.trim()"
                  @click="$emit('reprint-fiscal-number')"
                >
                  {{ $tv("Por número") }}
                </AppButton>
              </div>
            </div>

            <div class="mt-3 grid grid-cols-[7.5rem_1fr_1fr] items-center gap-2">
              <select
                v-model="fiscalReprintType"
                class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 text-xs outline-none focus:border-accent"
              >
                <option value="F">{{ $tv("Factura") }}</option>
                <option value="Z">{{ $tv("Reporte Z") }}</option>
              </select>
              <input
                v-model.trim="fiscalReprintNumber"
                type="text"
                inputmode="numeric"
                maxlength="7"
                :placeholder="$tv('Número inicial')"
                class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 font-mono text-xs outline-none focus:border-accent"
              />
              <input
                v-model.trim="fiscalReprintEnd"
                type="text"
                inputmode="numeric"
                maxlength="7"
                :placeholder="$tv('Hasta (opcional)')"
                class="w-full rounded-lg border border-line bg-surface-raised px-2 py-1.5 font-mono text-xs outline-none focus:border-accent"
              />
            </div>
            <p class="mt-2 text-[11px] text-muted leading-relaxed">
              {{ $tv("El último se resuelve por el tipo elegido: factura por el número de S1, Z por el contador de cierres. Nunca reimprime «lo que sea».") }}
            </p>
          </div>
        </div>

        <label class="flex items-start gap-2 text-xs text-secondary cursor-pointer">
          <input v-model="fiscalForm.is_default" type="checkbox" class="mt-0.5 accent-accent" />
          <span>{{ $tv("Usar este terminal como predeterminado para facturar.") }}</span>
        </label>

        <div class="flex justify-end">
          <AppButton
            variant="primary"
            size="md"
            :icon="Save"
            :loading="isSavingFiscal"
            :disabled="!fiscalProbeOk"
            write-action
            @click="$emit('save-fiscal-terminal')"
          >
            {{ $tv("Guardar terminal") }}
          </AppButton>
        </div>

        <div
          v-if="isAgentDriver && fiscalTerminalForForm && fiscalTerminalForForm.driver_key === 'agent'"
          class="rounded-xl border border-line bg-surface-raised p-4 space-y-3"
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p class="text-sm font-black text-primary">{{ $tv("Emparejar el agente") }}</p>
              <p class="text-[11px] text-muted mt-0.5">
                {{ $tv("Genere la clave que el agente usará en esta caja. Rotarla invalida la anterior al instante.") }}
              </p>
            </div>
            <AppButton
              variant="secondary"
              size="sm"
              :icon="KeyRound"
              :loading="isGeneratingKey"
              @click="$emit('generate-pairing-key')"
            >
              {{ $tv("Generar clave") }}
            </AppButton>
          </div>
          <div v-if="pairingKey" class="space-y-2">
            <div class="rounded-lg border border-warning/30 bg-warning/10 p-3">
              <p class="text-[11px] font-bold text-warning">{{ $tv("Cópiela ahora: no se vuelve a mostrar.") }}</p>
              <div class="mt-2 flex flex-wrap items-center gap-2">
                <code class="min-w-0 flex-1 break-all rounded-lg bg-surface px-3 py-2 font-mono text-xs text-primary">{{ pairingKey }}</code>
                <AppButton variant="ghost" size="sm" :icon="Copy" @click="$emit('copy-pairing-key')">
                  {{ $tv("Copiar") }}
                </AppButton>
              </div>
            </div>
            <p class="text-[11px] text-muted leading-relaxed">
              {{ $tv("Péguela en agent.config.json (server_key) y reinicie el agente de esta caja.") }}
            </p>
          </div>
        </div>
      </div>
    </div>

    <FiscalBindingsCard />
    <FiscalReportHistory class="mt-4" />

    <!-- 终端列表：与上方 Terminal fiscal 卡片同宽 -->
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-3" data-testid="terminal-list-card">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-black text-primary">{{ $tv("Terminales registrados") }}</h4>
          <p class="text-[11px] text-muted mt-0.5">{{ $tv("Puede volver a Mock sin apagar la máquina fiscal.") }}</p>
        </div>
        <AppButton variant="secondary" size="sm" :icon="RotateCcw" :loading="isSettingFiscalDefault" @click="$emit('restore-mock-terminal')">
          {{ $tv("Restablecer Mock") }}
        </AppButton>
      </div>

      <div v-if="fiscalTerminals.length" class="grid gap-2">
        <div
          v-for="terminal in fiscalTerminals"
          :key="terminal.id"
          class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised px-4 py-3"
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-bold text-primary text-sm">{{ terminal.code }}</span>
              <span class="rounded-md bg-surface px-2 py-0.5 text-[10px] font-bold text-muted uppercase">{{ fiscalDriverKeyLabel(terminal.driver_key) }}</span>
              <span v-if="terminal.is_default" class="rounded-md bg-success/10 px-2 py-0.5 text-[10px] font-black text-success uppercase">{{ $tv("Predeterminado") }}</span>
              <span v-if="!terminal.enabled" class="rounded-md bg-warning/10 px-2 py-0.5 text-[10px] font-black text-warning uppercase">{{ $tv("Deshabilitado") }}</span>
            </div>
            <p class="mt-1 text-[11px] text-muted break-all">
              {{ terminal.name || terminal.code }}
              <span v-if="terminal.port"> · {{ terminal.port }}</span>
              <span v-if="terminal.agent_url"> · {{ terminal.agent_url }}</span>
              <span v-if="terminal.last_invoice_no"> · {{ $tv("Última factura") }} {{ terminal.last_invoice_no }}</span>
            </p>
          </div>
          <AppButton
            v-if="!terminal.is_default && terminal.enabled"
            variant="secondary"
            size="sm"
            :loading="isSettingFiscalDefault"
            @click="$emit('make-fiscal-default', terminal)"
          >
            {{ $tv("Usar este") }}
          </AppButton>
        </div>
      </div>
      <p v-else class="text-xs text-muted">{{ $tv("Todavía no hay terminales registrados.") }}</p>
    </div>
    </div>

    <!-- 右栏：说明 -->
    <div class="space-y-6">
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
        <h3 class="font-bold text-primary text-base">{{ $tv("Guía rápida") }}</h3>
        <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
          <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Conecte la máquina fiscal por USB y enciéndala.") }}</span></li>
          <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Actualice los puertos y elija el que empieza por /dev/cu.") }}</span></li>
          <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Pruebe la conexión. Solo con la máquina lista puede guardar.") }}</span></li>
        </ol>
      </div>

      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
        <h3 class="font-bold text-primary text-base">{{ $tv("Modo de operación") }}</h3>
        <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
          <li class="flex gap-2"><span class="text-success">•</span><span>{{ $tv("Fiscal: cada factura es real y se declara al SENIAT.") }}</span></li>
          <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Entrenamiento: sale con marca NO FISCAL y NOVA POS la guarda como TEST.") }}</span></li>
          <li class="flex gap-2"><span class="text-muted">•</span><span>{{ $tv("Cambiar de modo es decisión del técnico, no del cajero.") }}</span></li>
        </ul>
      </div>

      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm">
        <h3 class="font-bold text-primary text-base">{{ $tv("Si no detecta la máquina") }}</h3>
        <ul class="mt-3 space-y-2 text-xs leading-relaxed text-muted">
          <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Verifique que esté encendida y en modo facturación.") }}</span></li>
          <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Revise el cable USB y vuelva a pulsar Detectar puertos.") }}</span></li>
          <li class="flex gap-2"><span class="text-warning">•</span><span>{{ $tv("Cierre el programa del fabricante que tenga el puerto abierto.") }}</span></li>
        </ul>
      </div>
    </div>
  </div>
</div>
</template>

<script setup>
import { defineAsyncComponent } from "vue";
import {
  Usb, AlertTriangle, Network, RefreshCw, CheckCircle2, XCircle, ChevronDown,
  Printer, FileText, Save, KeyRound, Copy, RotateCcw,
} from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

const FiscalBindingsCard = defineAsyncComponent(() => import("../FiscalBindingsCard.vue"));
const FiscalReportHistory = defineAsyncComponent(() => import("../FiscalReportHistory.vue"));

const fiscalForm = defineModel("fiscalForm", { type: Object, required: true });
const showFiscalAdvanced = defineModel("showFiscalAdvanced", { type: Boolean, default: false });
const fiscalReprintType = defineModel("fiscalReprintType", { type: String, default: "F" });
const fiscalReprintNumber = defineModel("fiscalReprintNumber", { type: String, default: "" });
const fiscalReprintEnd = defineModel("fiscalReprintEnd", { type: String, default: "" });

defineProps({
  fiscalDriverLabel: { type: String, default: "" },
  fiscalProbe: { type: Object, default: null },
  fiscalProbeOk: { type: Boolean, default: false },
  isAgentDriver: { type: Boolean, default: false },
  agentTerminalMismatch: { type: Boolean, default: false },
  fiscalPorts: { type: Array, default: () => [] },
  isLoadingFiscalPorts: { type: Boolean, default: false },
  isProbingFiscal: { type: Boolean, default: false },
  fiscalProbeError: { type: String, default: "" },
  isProgrammingMethods: { type: Boolean, default: false },
  fiscalTerminalForForm: { type: Object, default: null },
  isPrintingProgramReport: { type: Boolean, default: false },
  isReprintingLast: { type: Boolean, default: false },
  isReprintingNumber: { type: Boolean, default: false },
  isSavingFiscal: { type: Boolean, default: false },
  isGeneratingKey: { type: Boolean, default: false },
  pairingKey: { type: String, default: "" },
  isSettingFiscalDefault: { type: Boolean, default: false },
  fiscalTerminals: { type: Array, default: () => [] },
  fiscalDriverKeyLabel: { type: Function, required: true },
  fiscalModeLabel: { type: Function, required: true },
});

defineEmits([
  "probe-fiscal",
  "load-fiscal-ports",
  "program-fiscal-methods",
  "print-fiscal-program-report",
  "reprint-fiscal-last",
  "reprint-fiscal-number",
  "save-fiscal-terminal",
  "generate-pairing-key",
  "copy-pairing-key",
  "restore-mock-terminal",
  "make-fiscal-default",
]);
</script>
