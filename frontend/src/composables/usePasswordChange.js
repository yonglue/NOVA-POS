import { ref, computed } from "vue";
import { systemApi } from "../api/system";
import { readApiError, clearAuthStorage } from "../utils/api";

/** 设置页修改当前账号密码表单与提交逻辑。 */
export function usePasswordChange({ showToast, localize }) {
  const pwdForm = ref({ old_password: "", new_password: "", confirm_password: "" });
  const isChangingPwd = ref(false);
  const showPwd = ref({ old: false, new: false, confirm: false });
  const pwdConfirmTouched = ref(false);
  const pwdConfirmError = computed(() => {
    if (!pwdConfirmTouched.value || !pwdForm.value.confirm_password) return "";
    return pwdForm.value.new_password === pwdForm.value.confirm_password
      ? ""
      : localize("Las contraseñas no coinciden");
  });
  const canChangePassword = computed(
    () =>
      Boolean(pwdForm.value.old_password) &&
      pwdForm.value.new_password.length >= 8 &&
      pwdForm.value.new_password === pwdForm.value.confirm_password,
  );

  const changePassword = async () => {
    if (!pwdForm.value.old_password) return showToast(localize("Ingresa tu contraseña actual"), "error");
    if (pwdForm.value.new_password.length < 8) return showToast(localize("La nueva contraseña debe tener al menos 8 caracteres"), "error");
    if (pwdForm.value.new_password !== pwdForm.value.confirm_password) return showToast(localize("Las contraseñas no coinciden"), "error");

    isChangingPwd.value = true;
    try {
      const res = await systemApi.changePassword(
        pwdForm.value.old_password,
        pwdForm.value.new_password,
      );
      if (res.ok) {
        showToast(localize("Contraseña actualizada. Iniciando sesión de nuevo..."), "success");
        setTimeout(() => {
          clearAuthStorage();
          window.location.reload();
        }, 1500);
      } else {
        showToast(await readApiError(res), "error");
      }
    } catch (e) { showToast(localize("Error de red"), "error"); } finally { isChangingPwd.value = false; }
  };

  return {
    pwdForm,
    isChangingPwd,
    showPwd,
    pwdConfirmTouched,
    pwdConfirmError,
    canChangePassword,
    changePassword,
  };
}
