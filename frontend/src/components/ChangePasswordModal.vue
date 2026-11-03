<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
    @click.self="close"
  >
    <div class="bg-surface rounded-xl shadow-xl w-full max-w-md p-6 space-y-4">
      <div class="flex items-center justify-between">
        <h3 class="text-lg font-bold text-primary">修改密码</h3>
        <button
          @click="close"
          class="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-surface-muted hover:bg-surface-raised text-muted"
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            class="w-4 h-4"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            stroke-width="2"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              d="M6 18L18 6M6 6l12 12"
            />
          </svg>
        </button>
      </div>

      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="block text-xs font-semibold text-secondary mb-1"
            >原密码</label
          >
          <input
            v-model="form.old_password"
            type="password"
            autocomplete="current-password"
            class="w-full px-3 py-2 rounded-lg border border-line-strong bg-surface text-sm"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-secondary mb-1"
            >新密码（至少 8 位）</label
          >
          <input
            v-model="form.new_password"
            type="password"
            autocomplete="new-password"
            class="w-full px-3 py-2 rounded-lg border border-line-strong bg-surface text-sm"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-secondary mb-1"
            >确认新密码</label
          >
          <input
            v-model="form.confirm"
            type="password"
            autocomplete="new-password"
            class="w-full px-3 py-2 rounded-lg border border-line-strong bg-surface text-sm"
          />
        </div>
      </form>

      <div class="flex justify-end gap-2 pt-2">
        <button
          @click="close"
          class="px-4 py-2 rounded-lg text-sm text-secondary hover:bg-surface-muted hover:bg-surface-raised"
        >
          取消
        </button>
        <button
          type="submit"
          :disabled="loading"
          class="px-4 py-2 rounded-lg text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50"
        >
          {{ loading ? "提交中…" : "确认" }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, watch } from "vue";
import { apiFetch, clearAuthStorage } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";

const props = defineProps({ modelValue: Boolean });
const emit = defineEmits(["update:modelValue", "changed"]);

const visible = ref(props.modelValue);
watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
  },
);

const { showToast } = useNotifications();

const loading = ref(false);
const form = reactive({ old_password: "", new_password: "", confirm: "" });

function close() {
  emit("update:modelValue", false);
  form.old_password = "";
  form.new_password = "";
  form.confirm = "";
}

async function submit() {
  if (form.new_password.length < 8)
    return showToast("新密码至少 8 位", "error");
  if (form.new_password !== form.confirm)
    return showToast("两次输入不一致", "error");
  if (form.old_password === form.new_password)
    return showToast("新密码不能与原密码相同", "error");

  loading.value = true;
  try {
    const res = await apiFetch("/api/auth/password", {
      method: "PUT",
      body: JSON.stringify({
        old_password: form.old_password,
        new_password: form.new_password,
      }),
      silent: true,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      showToast(data.detail || `修改失败（${res.status}）`, "error");
      return;
    }
    showToast("密码已修改，请重新登录", "success");
    emit("changed");
    close();
    setTimeout(() => {
      clearAuthStorage();
      window.location.href = "/login";
    }, 1200);
  } catch (e) {
    // apiFetch 已对网络异常做全局广播；这里兜底一次 toast
    showToast("网络异常，请稍后重试", "error");
  } finally {
    loading.value = false;
  }
}
</script>
