# NOVA POS — Guía rápida del cliente

## 1. Primera vez

1. Abra el navegador en la computadora donde se instaló el sistema: `http://localhost:8000`
2. Aparecerá la pantalla de **configuración inicial**.
3. Escriba el nombre de usuario y la contraseña que quiera usar (mínimo 8 caracteres).
4. Listo. Esa es su cuenta de administrador; úsela todos los días.

## 2. Uso diario

1. Abra `http://localhost:8000`
2. Usuario y contraseña → Entrar.

Desde otras computadoras o teléfonos en la misma red Wi-Fi:
`http://IP-DE-LA-COMPUTADORA:8000`

## 3. Archivo importante: superadmin.txt

Durante la instalación se creó el archivo **`superadmin.txt`** en la carpeta del sistema (`C:\NovaPOS\`).

- Es una cuenta de rescate que usa el proveedor si usted olvida su contraseña.
- **Guárdelo. Si se borra, no se puede recuperar.**

## 4. Respaldos

El sistema respalda la base de datos automáticamente todos los días a las 03:00, en `C:\NovaPOS\backups\`.

## 5. Si olvida su contraseña

Llame a su proveedor. No borre ni reinstale nada.

## 6. Si algo no abre

1. Revise que el servicio `NOVA POS Backend Service` esté **En ejecución** (services.msc).
2. Reinicie la computadora.
3. Si sigue igual, contacte a su proveedor con una foto del mensaje de error.
