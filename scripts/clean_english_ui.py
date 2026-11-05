import os
import re

# 常见的高频 UI 英文及对应的西语翻译
TRANSLATIONS = {
    "Search": "Buscar",
    "Search...": "Buscar...",
    "Search here...": "Buscar aquí...",
    "Add": "Agregar",
    "Create": "Crear",
    "New": "Nuevo",
    "Edit": "Editar",
    "Delete": "Eliminar",
    "Remove": "Quitar",
    "Save": "Guardar",
    "Save Changes": "Guardar Cambios",
    "Cancel": "Cancelar",
    "Confirm": "Confirmar",
    "Close": "Cerrar",
    "Back": "Volver",
    "Next": "Siguiente",
    "Previous": "Anterior",
    "Submit": "Enviar",
    "Loading...": "Cargando...",
    "No data": "Sin datos",
    "No results found": "Sin resultados",
    "Total": "Total",
    "Subtotal": "Subtotal",
    "Price": "Precio",
    "Quantity": "Cantidad",
    "Date": "Fecha",
    "Time": "Hora",
    "Name": "Nombre",
    "Phone": "Teléfono",
    "Address": "Dirección",
    "Client": "Cliente",
    "Supplier": "Proveedor",
    "Product": "Producto",
    "Order": "Pedido",
    "Invoice": "Factura",
    "History": "Historial",
    "Settings": "Configuración",
    "Profile": "Perfil",
    "Dashboard": "Panel",
    "Logout": "Cerrar Sesión",
    "Login": "Iniciar Sesión",
    "Email": "Correo",
    "Password": "Contraseña",
    "Status": "Estado",
    "Active": "Activo",
    "Inactive": "Inactivo",
    "Print": "Imprimir",
    "Download": "Descargar",
    "Upload": "Subir",
    "Select": "Seleccionar",
    "All": "Todos",
    "None": "Ninguno",
    "Yes": "Sí",
    "No": "No",
    "Warning": "Advertencia",
    "Error": "Error",
    "Success": "Éxito",
}

def clean_ui_english():
    print("🚀 开始扫描前端 UI 中的硬编码英文...")
    
    # 1. 扫描前端 Vue 文件
    for root, _, files in os.walk("frontend/src"):
        for file in files:
            if file.endswith(".vue"):
                filepath = os.path.join(root, file)
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()

                original_content = content

                # 规则A: 替换 > English < (纯文本节点)
                for en, es in TRANSLATIONS.items():
                    # 避免替换 i18n 字典里的 en: 'xxx'
                    if f"en: '{en}'" in content or f'en: "{en}"' in content:
                        continue
                    
                    # 匹配按钮/标签内的纯文本，如 <button>Save</button>
                    content = re.sub(rf">\s*{re.escape(en)}\s*<", f">{es}<", content, flags=re.IGNORECASE)
                    
                    # 规则B: 匹配 placeholder="English"
                    content = re.sub(rf'placeholder="\s*{re.escape(en)}\s*"', f'placeholder="{es}"', content, flags=re.IGNORECASE)
                    
                    # 规则C: 匹配 title="English"
                    content = re.sub(rf'title="\s*{re.escape(en)}\s*"', f'title="{es}"', content, flags=re.IGNORECASE)
                    
                    # 规则D: 匹配 alert('English') 或 showToast('English')
                    content = re.sub(rf"(alert|showToast|showSuccessModal)\(\s*['\"]{re.escape(en)}['\"]\s*\)", rf"\1('{es}')", content, flags=re.IGNORECASE)

                if content != original_content:
                    with open(filepath, "w", encoding="utf-8") as f:
                        f.write(content)
                    print(f"  ✅ 已汉化(西语化): {filepath}")

    print("\n🚀 开始扫描后端 Python 报错提示...")
    # 2. 扫描后端 Python 文件中的 HTTPException 错误提示
    for root, _, files in os.walk("app/routers"):
        for file in files:
            if file.endswith(".py"):
                filepath = os.path.join(root, file)
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()

                original_content = content
                
                for en, es in TRANSLATIONS.items():
                    # 只匹配 detail="English"
                    content = re.sub(rf'detail="\s*{re.escape(en)}\s*"', f'detail="{es}"', content, flags=re.IGNORECASE)

                if content != original_content:
                    with open(filepath, "w", encoding="utf-8") as f:
                        f.write(content)
                    print(f"  ✅ 后端提示西语化: {filepath}")

    print("\n🎉 大清洗完成！")

if __name__ == "__main__":
    clean_ui_english()
