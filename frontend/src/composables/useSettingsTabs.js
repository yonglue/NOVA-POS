import { computed } from "vue";

/** 系统设置页一级页签：按权限与极简模式过滤可见页签。 */
export function useSettingsTabs({ localize, canSettings, canRate, canUsers, canDb, isSimpleMode }) {
  const tabs = computed(() =>
    [
      { key: "empresa", label: localize("Empresa"), visible: canSettings },
      {
        key: "tiendas",
        label: localize("Sucursales y almacenes"),
        visible: canSettings,
      },
      { key: "tasas", label: localize("Tasas BCV"), visible: canRate },
      { key: "usuarios", label: localize("Usuarios"), visible: canUsers },
      { key: "respaldos", label: localize("Respaldos"), visible: canDb },
      {
        key: "exportar",
        label: localize("Exportación"),
        visible: canSettings || canDb,
      },
      {
        key: "dispositivos",
        label: localize("Dispositivos"),
        // 极简模式不强制设备绑定：隐藏设备管理页签。
        visible: canSettings && !isSimpleMode.value,
      },
      {
        key: "fiscal_terminal",
        label: localize("Terminal Fiscal"),
        visible: canSettings,
      },
      {
        key: "formatos",
        label: localize("Formatos de impresión"),
        visible: canSettings,
      },
      {
        key: "impresora",
        label: localize("Impresora"),
        visible: canSettings || canDb,
      },
      { key: "seguridad", label: localize("Seguridad"), visible: true },
      { key: "sistema", label: localize("Versión"), visible: true },
    ].filter((tab) => tab.visible),
  );
  const backupTabItems = computed(() =>
    tabs.value.map((tab) => ({ value: tab.key, label: tab.label })),
  );
  return { tabs, backupTabItems };
}
