<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Etiquetas por lista')"
    size="2xl"
    @update:visible="$emit('update:visible', $event)"
  >
    <div class="space-y-4">
      <p class="text-sm leading-relaxed text-secondary">
        {{ $tv("Sube un Excel/CSV o pega una lista con códigos y cantidad, una línea por producto. La marca es opcional cuando el código se repite.") }}
      </p>

      <div class="flex flex-wrap items-center gap-2">
        <input
          ref="fileInput"
          data-testid="label-file-input"
          type="file"
          accept=".xlsx,.xlsm,.csv,.txt"
          class="hidden"
          @change="handleFile"
        />
        <AppButton
          variant="secondary"
          size="md"
          data-testid="label-upload-btn"
          :icon="Upload"
          :disabled="importing"
          @click="fileInput?.click()"
        >
          {{ importing ? $tv("Leyendo…") : $tv("Subir Excel / CSV") }}
        </AppButton>
        <span v-if="importedName" class="max-w-[18rem] truncate text-xs text-muted">
          {{ importedName }}
        </span>
      </div>

      <p v-if="importError" class="text-xs font-semibold leading-relaxed text-danger">
        {{ importError }}
      </p>

      <textarea
        v-model="raw"
        rows="9"
        spellcheck="false"
        class="w-full resize-y rounded-xl border border-line bg-surface px-3 py-2 font-mono text-sm text-primary outline-none transition-colors focus:border-accent"
        :placeholder="$tv('ABC-123, 5 | DEF-456, 2, GENERAL')"
      ></textarea>

      <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
        <span class="font-bold text-primary">
          {{ $tv("Etiquetas a imprimir") }}: {{ labels.length }}
        </span>
        <span v-if="unmatched.length" class="font-bold text-danger">
          {{ $tv("No encontrados") }}: {{ unmatched.length }}
        </span>
        <span v-if="ambiguous.length" class="font-bold text-warning">
          {{ $tv("Código repetido") }}: {{ ambiguous.length }}
        </span>
        <span v-if="invalid.length" class="font-bold text-danger">
          {{ $tv("Filas inválidas") }}: {{ invalid.length }}
        </span>
      </div>

      <div
        v-if="ambiguous.length"
        class="max-h-28 overflow-auto rounded-lg border border-warning/25 bg-warning/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-warning"
      >
        <div class="mb-1 font-sans font-bold">
          {{ $tv("Este código existe en varios productos. Agregue la marca para elegir uno.") }}
        </div>
        <div v-for="item in ambiguous" :key="item.line">
          {{ item.line }} — {{ item.count }} {{ $tv("productos") }}
        </div>
      </div>

      <div
        v-if="unmatched.length"
        class="max-h-28 overflow-auto rounded-lg border border-danger/25 bg-danger/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-danger"
      >
        <div v-for="line in unmatched" :key="line">{{ line }}</div>
      </div>

      <div
        v-if="invalid.length"
        class="max-h-28 overflow-auto rounded-lg border border-danger/25 bg-danger/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-danger"
      >
        <div v-for="line in invalid" :key="line">{{ line }}</div>
      </div>

      <div
        v-if="importErrors.length"
        class="max-h-28 overflow-auto rounded-lg border border-danger/25 bg-danger/5 px-3 py-2 font-mono text-[11px] leading-relaxed text-danger"
      >
        <div v-for="line in importErrors" :key="line">{{ line }}</div>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <AppButton variant="secondary" size="md" @click="$emit('update:visible', false)">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          :disabled="labels.length === 0"
          @click="print"
        >
          {{ $tv("Imprimir etiqueta") }} ({{ labels.length }})
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Upload } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiFetch } from "../../utils/api";

const props = defineProps({
  visible: { type: Boolean, default: false },
  partsList: { type: Array, default: () => [] },
});

const emit = defineEmits(["update:visible", "print"]);

const fileInput = ref(null);
const importing = ref(false);
const importedName = ref("");
const importError = ref("");
const importErrors = ref([]);
const raw = ref("");

const norm = (value) => String(value || "").trim().toUpperCase();
const normBrand = (value) => norm(value || "GENERAL") || "GENERAL";

const partIndex = computed(() => {
  const index = new Map();
  const add = (key, part) => {
    const code = norm(key);
    if (!code) return;
    const list = index.get(code) || [];
    if (!list.includes(part)) list.push(part);
    index.set(code, list);
  };
  for (const part of props.partsList || []) {
    add(part?.code, part);
    add(part?.internal_code, part);
  }
  return index;
});

const parseLine = (original) => {
  const line = original.trim();
  const cells = line.split(/[\t,;]+/).map((cell) => cell.trim()).filter(Boolean);
  let code = cells[0] || "";
  let quantity = 1;
  let brand = "";

  if (cells.length === 1) {
    const match = line.match(/^(.+?)\s+(\d+)\s*$/);
    if (match) {
      code = match[1].trim();
      quantity = Number(match[2]);
    }
  } else if (cells.length > 1) {
    const numericIndexes = cells
      .map((cell, index) => (index > 0 && /^\d+(?:[.,]\d+)?$/.test(cell) ? index : -1))
      .filter((index) => index >= 0);
    if (numericIndexes.length) {
      const qtyIndex = numericIndexes[numericIndexes.length - 1];
      quantity = Number(cells[qtyIndex].replace(",", "."));
      brand = cells
        .slice(1)
        .filter((_, offset) => offset + 1 !== qtyIndex)
        .join(" ")
        .trim();
    } else {
      brand = cells.slice(1).join(" ").trim();
    }
  }
  return { code, quantity, brand, raw: line };
};

const parsed = computed(() => {
  const rows = [];
  const missing = [];
  const ambiguous = [];
  const invalid = [];

  for (const original of raw.value.split(/\r?\n/)) {
    if (!original.trim()) continue;
    const line = parseLine(original);
    if (!line.code) continue;
    if (!Number.isFinite(line.quantity) || line.quantity <= 0) {
      invalid.push(line.raw);
      continue;
    }

    const candidates = partIndex.value.get(norm(line.code)) || [];
    let part = null;
    if (line.brand) {
      const brand = normBrand(line.brand);
      const exact = candidates.filter((candidate) => normBrand(candidate.brand) === brand);
      if (exact.length === 1) {
        part = exact[0];
      } else if (exact.length > 1) {
        ambiguous.push({ line: line.raw, code: line.code, count: exact.length });
        continue;
      } else {
        missing.push(line.raw);
        continue;
      }
    } else if (candidates.length === 1) {
      part = candidates[0];
    } else if (candidates.length > 1) {
      ambiguous.push({ line: line.raw, code: line.code, count: candidates.length });
      continue;
    } else {
      missing.push(line.raw);
      continue;
    }

    const count = Math.max(1, Math.min(99, Math.trunc(line.quantity) || 1));
    for (let i = 0; i < count; i += 1) rows.push(part);
  }

  return { rows, missing, ambiguous, invalid };
});

const labels = computed(() => parsed.value.rows);
const unmatched = computed(() => parsed.value.missing);
const ambiguous = computed(() => parsed.value.ambiguous);
const invalid = computed(() => parsed.value.invalid);

const readDetail = (data, fallback) => {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message;
  return fallback;
};

const handleFile = async (event) => {
  const file = event?.target?.files?.[0];
  if (event?.target) event.target.value = "";
  if (!file) return;

  importing.value = true;
  importError.value = "";
  importErrors.value = [];
  importedName.value = file.name;
  try {
    const form = new FormData();
    form.append("file", file);
    const res = await apiFetch("/api/products/labels/parse", {
      method: "POST",
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(readDetail(data, "No se pudo leer el archivo."));
    }
    const rows = Array.isArray(data.rows) ? data.rows : [];
    raw.value = rows
      .map((row) =>
        [row.code, row.quantity, row.brand]
          .filter((value) => value !== null && value !== "")
          .join(", "),
      )
      .join("\n");
    importErrors.value = (Array.isArray(data.errors) ? data.errors : []).map(
      (error) => `${error.line}: ${error.message}`,
    );
    if (!rows.length) importError.value = "El archivo no contiene filas válidas.";
  } catch (error) {
    importError.value = error?.message || "No se pudo leer el archivo.";
  } finally {
    importing.value = false;
  }
};

watch(
  () => props.visible,
  (visible) => {
    if (visible) {
      raw.value = "";
      importedName.value = "";
      importError.value = "";
      importErrors.value = [];
    }
  },
);

const print = () => {
  if (!labels.value.length) return;
  emit("print", labels.value);
  emit("update:visible", false);
};
</script>
