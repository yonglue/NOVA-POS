# NOVA POS — Manual de entrega y operación

> **Versión 4.12.8 · Actualizado: 23 de diciembre de 2026**
>
> **Documento interno para el responsable, instaladores y personal de soporte. No se entrega al cliente final.**
>
> Uso: entorno de desarrollo, empaquetado, instalación y actualización en Windows, emisión de licencias, respaldo, recuperación, solución de problemas y reinicio de datos. Para la operación diaria de la tienda consulte el Manual del usuario.

## 1. Base actual y entorno

### 1.1 Datos del proyecto

| Elemento | Detalle |
|---|---|
| Directorio de trabajo (Mac de desarrollo) | `~/NOVA-POS` |
| Repositorio remoto | `git@github.com:yonglue/NOVA-POS.git` (`main`) |
| Versión actual del código | `4.12.8` (debe coincidir en `app/__init__.py`, `frontend/package.json` y `deploy/NovaPOS.iss`) |
| Última versión formal publicada | GitHub Release `v4.12.8-build.32` (instalada, activada y verificada en Windows) |
| Instalador formal | `NovaPOS_Setup_4.12.8.exe` (aprox. 410 MB; la release incluye `SHA256SUMS.txt`) |
| Tecnología | FastAPI + PostgreSQL 16 (backend) / Vue 3 + Vite (frontend) / PyInstaller onedir + Inno Setup (instalador Windows) |
| Puerto por defecto | `8000` (API y archivos estáticos del frontend en el mismo origen) |

> **Atención:** la rama local `main` puede contener optimizaciones posteriores a `v4.12.8-build.32` aún no publicadas. Antes de generar otro instalador o release, verifique versiones, pruebas y CI/E2E, y vuelva a construir el paquete. No asuma que “último código” equivale a “instalador publicado”.

### 1.2 Entorno de desarrollo

```bash
cd ~/NOVA-POS
source .venv/bin/activate                 # entorno virtual del backend
uvicorn app.main:app --port 8000           # backend local
cd frontend && npm run dev -- --port 5173  # servidor de desarrollo del frontend
```

Verificaciones habituales:

```bash
# Frontend
cd frontend
npm run test:unit        # Vitest
npm run build            # compilación de producción a frontend/dist
npm run i18n:check       # textos no traducidos
npm run ui:check         # revisión de guías de UI (puede tener avisos no bloqueantes ya existentes)

# Backend
cd ~/NOVA-POS
.venv/bin/python -m pytest -q
```

- El backend de desarrollo debe reiniciarse para cargar cambios nuevos si no se inició con `--reload`.
- Tras compilar el frontend, el backend sirve `frontend/dist` con `StaticFiles`; para probar gzip y recursos estáticos use el backend real, no solo el servidor de desarrollo de Vite.
- No mezcle datos de pruebas con datos de clientes. Si una configuración E2E incluye `globalSetup`, puede insertar productos, clientes, turnos y dispositivos de prueba en la base de datos activa; confirme primero cuál es la base objetivo.

---

## 2. Empaquetado y publicación

### 2.1 Lista previa al empaquetado

- [ ] Versión idéntica en `app/__init__.py`, `frontend/package.json` y `deploy/NovaPOS.iss`;
- [ ] Existe `keys/license_public.pem` (`NovaPOS.spec` lo incluye en `datas`; si falta, la app instalada falla con `LicenseError`);
- [ ] Existen `assets/fonts/NotoSans-Regular.ttf` y `NotoSans-Bold.ttf`;
- [ ] `alembic.ini` es ASCII puro: `LC_ALL=C grep -n '[^ -~]' alembic.ini` sin salida;
- [ ] `scripts/get_machine_id.ps1` está incluido en el paquete (el cliente lo necesita para obtener su código de máquina);
- [ ] `frontend/dist` está recién compilado e incluye los últimos cambios;
- [ ] Pruebas unitarias y compilación de producción aprobadas;
- [ ] Migraciones probadas sobre una copia de base antigua;
- [ ] Si usa GitHub Actions: commit enviado y CI/E2E en verde antes de crear el tag formal.

### 2.2 Construcción en Windows

En la máquina de compilación Windows:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-prod.txt pyinstaller

cd frontend
npm ci
npm run build
cd ..

.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean NovaPOS.spec
```

Después, genere el instalador:

```powershell
deploy\build_setup.bat
```

También puede usar `scripts\build_windows.ps1`. El orden no se debe invertir: **primero PyInstaller, luego Inno Setup**; ejecutar solo Inno no actualiza el ejecutable del backend.

Productos principales:

- `dist\NovaPOS\NovaPOS.exe` (directorio onedir)
- `deploy\build_setup\NovaPOS_Setup_<versión>.exe`
- `SHA256SUMS.txt` de la misma compilación

Las compilaciones nuevas ya no generan portable por defecto; el portable sirve solo para pruebas, diagnóstico o emergencia, no para instalación formal del cliente. No modifique manualmente archivos dentro del directorio instalado después de empaquetar.

### 2.3 Publicación en GitHub

1. Envíe el commit y confirme CI y E2E en verde;
2. Ejecute `windows-build.yml` (normalmente mediante tag) y espere a que termine;
3. Verifique tamaño y hash del instalador y descárguelo para archivo;
4. Publique la Release formal con notas en español y `SHA256SUMS.txt`, y marque esa Release como Latest;
5. Verifique que no queden compilaciones temporales ni tags que hayan disparado ejecuciones innecesarias.

---

## 3. Instalación nueva

1. Ejecute `NovaPOS_Setup_<versión>.exe` como administrador.
2. Si no encuentra PostgreSQL 16, el instalador lo instala en silencio; si ya existe, lo reutiliza. Introduzca la contraseña del superusuario `postgres`; si es incorrecta, el asistente se detiene sin copiar archivos.
3. **Rol de impresión**:
   - PC con impresora térmica USB conectada: marque `Esta PC tiene la impresora térmica USB (servidor de impresión)`; el instalador escribe `relayEnabled=true`, detecta `PrinterPOS-80` y abre TCP 9100.
   - PC que imprime a través de otra PC: no marque la casilla anterior; el asistente exige la IPv4 de la PC de impresión (por ejemplo `192.168.0.8`) y crea la cola `POS-80` apuntando a `NOVA_RELAY_9100`.
   - Si no desea agente de impresión: desmarque la instalación del agente.
4. Espere a que termine y confirme que los servicios están en ejecución:
   - `NovaPOS-Backend`: Running
   - `postgresql-x64-16`: Running
5. Verifique después de instalar:
   - `C:\NovaPOS\.env` creado;
   - `instance\setup_required` existe (instalación nueva entra a Setup);
   - `superadmin.txt` existe (cuenta y contraseña aleatoria de rescate);
   - `http://127.0.0.1:8000/api/health` responde;
   - la ventana del instalador o `C:\NovaPOS\instance\lan_info.txt` contiene la dirección IP local.
6. Abra `http://localhost:8000` y deje que el cliente cree su cuenta de administrador en Setup (contraseña mínimo 8 caracteres).
7. Entregue `superadmin.txt` por separado al responsable; no se usa a diario. **Desde 4.12.0, `superadmin` solo puede iniciar sesión desde la PC servidor.**

### 3.1 Verificación posterior a la instalación

- [ ] Ambos servicios en Running;
- [ ] `GET /api/health` responde y muestra la versión correcta;
- [ ] Sin licencia: prueba de 30 días, `/api/license/status` con `edition=trial`;
- [ ] Con licencia formal: `edition=full`, `valid=true`;
- [ ] El administrador inicia sesión y realiza una venta de prueba;
- [ ] Impresión 80 mm o A4 correcta (autodiagnóstico del agente con `doctor.passed=true`);
- [ ] Tarea `NovaPOS-Backup` registrada;
- [ ] Otras PC/teléfonos de la red abren `http://<IP del servidor>:8000`.

---

## 4. Licencia y código de máquina

### 4.1 Prueba y modo de solo lectura

- Toda instalación nueva dispone de 30 días de prueba; no es obligatorio entregar `license.json` de inmediato;
- La ausencia de `license.json` no impide arrancar: entra en prueba;
- Solo una prueba vencida o alterada sin licencia formal válida pasa a modo de solo lectura;
- La licencia formal es `C:\NovaPOS\license.json` o se pega en el diálogo de activación.

### 4.2 Obtener el código de máquina del cliente

Opción A: el cliente inicia sesión como administrador y consulta `Machine ID` y `Sources` en la pantalla de licencia.

Opción B (recomendada para archivo): ejecutar en la PC del cliente:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\NovaPOS\scripts\get_machine_id.ps1"
```

El script imprime y guarda:

- `C:\NovaPOS\scripts\machine_id.txt`
- `C:\NovaPOS\scripts\machine_id.json` (con `machine_id` y `sources`)

Pida al cliente el archivo `machine_id.json` completo, o las dos líneas `Machine ID` y `Sources`. El orden y contenido de `Sources` se usan tal cual; formas frecuentes:

- `machine_guid,cpu`
- `machine_guid,baseboard,cpu`
- `machine_guid`

### 4.3 Emitir en la máquina firmante

La clave privada `keys/license_private.pem` permanece solo en el equipo firmante: **nunca va en el instalador, Git, chats o al cliente**.

Asistente interactivo (recomendado):

```bash
cd ~/NOVA-POS
.venv/bin/python scripts/make_license.py
```

Indique la ruta de la clave privada (Enter para la predeterminada), pegue el `machine_id.json` / JSON multilínea / ruta de archivo / dos líneas de texto / código de máquina de 16 caracteres, complete cliente, `Sources` (si el JSON los trae se leen automáticamente) y días de vigencia. El script genera `license_*.json` y verifica la firma con la clave pública.

Para emisión por lotes use `--json`; si falta `--sources` falla directamente. No agregue `--trial` a licencias formales. Revise la fecha de vencimiento y verifique la activación en la PC del cliente antes de entregar.

### 4.4 Activación y diagnóstico

- Coloque `license.json` en `C:\NovaPOS\license.json` o péguelo en el diálogo de activación;
- Consulte `GET /api/license/status`: licencia formal con `edition=full`, `valid=true`;
- Código de máquina distinto: confirme `Sources` y si cambió el hardware o la máquina virtual;
- Licencia inválida: reemita con el código actual; no use licencias de prueba en producción.

---

## 5. Actualización por sobrescritura

Se puede instalar encima, pero **debe ejecutarse el instalador**; copiar `NovaPOS.exe` o archivos del instalador al directorio del cliente no cuenta como actualización.

### 5.1 Qué hace el instalador

- Detiene `NovaPOS-Backend`, cierra `NovaPOS.exe` y el agente de impresión anterior, y reemplaza los archivos;
- Conserva: base de datos, `license.json`, `.backup_key`, `logs`, `backups`, `uploads`, y las cuentas/contraseñas de administrador;
- Rota: reescribe `.env`, cambia la contraseña de `tos_erp`, JWT y `TK_MASTER_PIN`; genera nueva contraseña aleatoria de `superadmin` en `.env` y `superadmin.txt`, pero no sobrescribe la contraseña de un `superadmin` ya existente en la base;
- Respalda antes de actualizar `.env`, `license.json`, `.backup_key`, `pg_dump` de `database.sql` y `uploads/` en `C:\NovaPOS\backups\pre-upgrade-YYYYMMDD-HHMMSS\`;
- Si falla el respaldo de la base, el instalador se detiene y no ejecuta migraciones Alembic;
- Si ya hay administrador, elimina `instance\setup_required` y la actualización entra directo al login; solo una base vacía entra a Setup;
- Tras rotar JWT, los tokens anteriores dejan de servir y los clientes deben iniciar sesión de nuevo;
- Protección de impresión: respalda y restaura `agent.config.json`; conserva `relayEnabled=true` y `relayPrinter` del servidor; el cliente debe volver a escribir la IP del servidor para no quedar apuntando a un `NOVA_RELAY_9100` viejo.

### 5.2 Verificación posterior

```powershell
cd C:\NovaPOS
powershell -ExecutionPolicy Bypass -File .\deploy\verify_upgrade.ps1 -Phase After -AdminPassword "contraseña actual del administrador"
```

Verifique conteos de tablas principales, login de administrador, licencia, `.backup_key`, cantidad de archivos en `uploads` y que `database.sql` exista y no esté vacío en el directorio pre-upgrade.

### 5.3 Puntos de atención

- **Límite de `superadmin.txt`**: la actualización reescribe el archivo, pero el backend solo crea `superadmin` si no existe y no sobrescribe su contraseña. Si existía antes, vale la contraseña anterior; si es necesario, use `POST /api/auth/reset-admin` + el nuevo `TK_MASTER_PIN` de `.env`.
- **Terminales**: fije cada acceso directo como `http://<IP del servidor>:8000/?t=caja1`, `caja2`, `caja3`…, un solo terminal por máquina. Si una caja OPEN quedó en el terminal anterior, el cajero debe usar **«Reclamar esta caja para este terminal»** en `Cierre de caja`; no abra otra caja. La reclamación solo la permite el mismo operador; mantenga un usuario por cajero.
- Antes de actualizar confirme que existe respaldo y anote la versión actual; no salte varias versiones mayores sin probar la actualización en una copia.

---

## 6. Red local y varias cajas

- Solo el servidor principal instala NOVA POS; las demás cajas usan el navegador. Una licencia de servidor no limita la cantidad de clientes de la red local.
- El instalador muestra la dirección local del servidor (por ejemplo `http://192.168.1.50:8000`) y la guarda en `C:\NovaPOS\instance\lan_info.txt`.
- Reserve en el router una **IP fija por MAC** para el servidor; si la IP cambia, las demás cajas se desconectan.
- En cada caja abra `http://<IP del servidor>:8000`, vaya a `Sistema → Versión` y pulse **«Descargar icono NOVA POS»**; ejecute el `.bat` para crear un acceso directo en modo aplicación sin barra de direcciones.
- Sin red o sin permiso de descarga, copie por USB `C:\NovaPOS\client-setup\crear-acceso-novapos.bat` y ejecútelo indicando la IP del servidor.
- No se usa una carpeta compartida ni descubrimiento automático de servidor; todas las terminales comparten la misma base de datos.
- La cuenta de rescate `superadmin` solo puede iniciar sesión en la PC servidor; el rechazo desde otras PC es intencional.

---

## 7. Respaldos, recuperación y operación

### 7.1 Mecanismo de respaldo

- Respaldo automático: tarea programada `NovaPOS-Backup` todos los días a las **03:00**, salida `C:\NovaPOS\backups\tos_erp_*.zip` (`database.sql` + `uploads/`, retención 30 días), restaurable desde la aplicación;
- Respaldo manual desde la aplicación: archivo cifrado `backup_*.zip.enc` (AES-256-GCM, base + uploads);
- Clave de cifrado: `C:\NovaPOS\.backup_key` (32 bytes, permisos 600), **no está dentro del respaldo**; si se pierde, no se pueden restaurar los `.zip.enc`;
- Los `.dump` / `.db` antiguos se mueven automáticamente a `backups\_legacy\` al iniciar, sin borrarse; los `.zip` antiguos con `.dump` no traen `database.sql` y no se restauran desde la aplicación (requieren `pg_restore`);
- Auditoría de respaldo: `BACKUP_CREATE`, `BACKUP_RESTORE`, `BACKUP_RESTORE_UPLOAD`;
- Logs: `C:\NovaPOS\logs\backend.log`, `service-stdout.log`, `service-stderr.log`, `init_db.log`.

### 7.2 Comandos de operación

```powershell
Get-Service NovaPOS-Backend, postgresql-x64-16
Restart-Service NovaPOS-Backend
```

- Reinicie `NovaPOS-Backend` tras cambiar `.env`, certificados o el backend;
- No reemplace archivos de la base de datos con el servicio en ejecución;
- Pida al cliente descargar respaldos a USB o nube; dejarlos solo en el equipo no protege contra daño de disco.

### 7.3 Reglas de restauración

- Restaurar sobrescribe la base y las imágenes; haga un respaldo manual antes;
- Si la restauración falla, el sistema debe volver al estado anterior, pero el respaldo previo sigue siendo necesario;
- No restaure respaldos antiguos en estructuras nuevas sin revisar la cadena de migraciones y el formato.

---

## 8. Diagnóstico y rescate

### 8.1 Servicio y acceso

- **El servicio no arranca**: revise `logs\service-stderr.log` y `logs\backend.log`; confirme que PostgreSQL esté en ejecución y que el puerto 8000 no esté ocupado.
- **Un cliente no abre**: revise la regla de firewall `NovaPOS-8000`, la IP del servidor y que `NovaPOS-Backend` esté Running.
- **Error 429 al iniciar sesión**: límite por intentos fallidos; reiniciar el backend limpia el bloqueo en memoria; con varios workers use Redis para el límite.
- **El puerto 8000 debe quedar solo en la red local o en una red confiable**; no lo exponga directamente a Internet.

### 8.2 Rescate de cuentas y contraseñas

Si el cliente olvida su contraseña:

1. Entre en la **PC servidor** con el usuario y contraseña de `superadmin.txt` (desde 4.12.0 solo se permite inicio local);
2. Abra la gestión de usuarios y restablezca la contraseña del cliente.

Si tampoco puede entrar con `superadmin`:

```text
POST /api/auth/reset-admin
```

Envíe el `TK_MASTER_PIN` de `.env` y la nueva contraseña. Los `.env` anteriores quedan respaldados en `backups\pre-upgrade-*\`. Guarde la contraseña nueva en un lugar seguro.

### 8.3 Tabla rápida de fallas

| Síntoma | Revisión y acción |
|---|---|
| El instalador dice `password authentication failed for user "postgres"` | No es un instalador dañado: la contraseña del superusuario de PostgreSQL es incorrecta. Compruebe con `psql -U postgres -h 127.0.0.1 -c "SELECT 1"`. Si se olvidó, cambie temporalmente `127.0.0.1/32` y `::1/128` en `pg_hba.conf` a `trust`, reinicie, ejecute `ALTER USER postgres WITH PASSWORD '...'`, y después restaure `scram-sha-256` y reinicie. Ejecute una instrucción por vez. |
| Después de actualizar no coincide la contraseña de `superadmin.txt` | La actualización no sobrescribe la contraseña existente en la base; use la anterior o `reset-admin` + nuevo `TK_MASTER_PIN`. |
| Licencia inválida | Revise huella del equipo y orden de `Sources`; reemita para el código actual y verifique el vencimiento. |
| El respaldo no se ejecutó | Ejecute manualmente `NovaPOS-Backup` en el Programador de tareas y revise `backups\` y los logs. |
| Problema del agente de impresión | Revise `logs\print-role.log`, `print-agent-doctor.log`, `print-agent-install.log`, `instance\print_diag.json`; si `doctor.passed=false`, corríjalo antes de cobrar. |
| Falla la facturación fiscal | No borre pedidos, no modifique la base ni invente números; conserve número de pedido, mensaje y revise `Sistema → Terminal Fiscal`. |
| Instalación interrumpida o fallida | Revise `C:\NovaPOS\logs\post_install.log`, `init_db.log` y el log del instalador. |

---

## 9. Reinicio de datos del cliente (solo sin datos reales)

**Requisito: el cliente confirma que no hay ventas, inventario ni facturas fiscales reales. Si existen facturas fiscales reales, está prohibido borrar la base; solo se permite restaurar un respaldo o actualizar conservando datos.**

1. Respalde base, `.env` y `license.json`:

```powershell
$env:PGPASSWORD="<contraseña de postgres>"
& "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -U postgres -h 127.0.0.1 -Fc -f "C:\NovaPOS\backups\pre-reset.dump" tos_erp
Copy-Item "C:\NovaPOS\.env" "C:\NovaPOS\backups\pre-reset.env" -Force
Copy-Item "C:\NovaPOS\license.json" "C:\NovaPOS\backups\pre-reset-license.json" -Force
```

2. Detenga NovaPOS y confirme que PostgreSQL sigue activo:

```powershell
Get-Service *Nova* | Stop-Service -Force
Get-Service postgresql-x64-16
```

3. Elimine la base de negocio:

```powershell
$env:PGPASSWORD="<contraseña de postgres>"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -c "DROP DATABASE tos_erp WITH (FORCE);"
```

Debe aparecer `DROP DATABASE`. Luego ejecute de nuevo `NovaPOS_Setup_<versión>.exe`: el instalador recrea la base y la aplicación entra a Setup.

4. Verifique la base vacía:

```powershell
$env:PGPASSWORD="<contraseña de postgres>"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -h 127.0.0.1 -d tos_erp -tAc "select count(*) from orders;"
```

Debe devolver `0`. El `license.json` conservado sigue siendo válido; `.env`, la contraseña de base y JWT se generan de nuevo.

### 9.1 Limpieza total solo para desarrollo/demostración (prohibida en clientes)

```bash
cd ~/NOVA-POS
.venv/bin/python scripts/factory_reset.py --hard
```

Borra todas las tablas de negocio (incluidas las fiscales) y los archivos de uploads/respaldos, dejando el sistema como instalación nueva. **Nunca ejecute esto en una PC de cliente**; para clientes use el procedimiento de la sección 9 y confirme que no existen datos fiscales reales.

---

## 10. Entrega y seguridad

### 10.1 Lista de entrega al cliente

- [ ] Instalador formal `NovaPOS_Setup_<versión>.exe` y `SHA256SUMS.txt`;
- [ ] `license.json` del cliente (emitido con su código de máquina, fuera del instalador genérico);
- [ ] `superadmin.txt` entregado por separado al responsable, fuera de carpetas compartidas;
- [ ] Dirección local del servidor e instrucciones de IP fija;
- [ ] Manual del usuario en PDF (chino o español según necesidad);
- [ ] Cuentas de administrador y operadores creadas por el cliente y probadas;
- [ ] Impresión de ticket/A4, respaldo y acceso desde otras PC de la red verificados;
- [ ] Si usa facturación fiscal: autodiagnóstico del terminal y explicación del `Reporte Z` confirmados en sitio.

### 10.2 Reglas de seguridad

- `keys/license_private.pem` permanece solo en el equipo firmante: no va a Git, instaladores, chats ni equipos del cliente;
- `C:\NovaPOS\.env`, `TK_MASTER_PIN`, `.backup_key` y `superadmin.txt` son información sensible; no los comparta con personas ajenas;
- No exponga el puerto 8000 local directamente a Internet; para acceso remoto use el esquema independiente de `docs/CLOUD_DEPLOY_CHECKLIST.md`;
- Prohibido borrar la base con facturas fiscales reales, actualizar sin respaldo o editar la base directamente;
- Antes de entregar, elimine datos de prueba o confirme que no se mezclaron con la base formal del cliente.

---

## 11. Documentos relacionados

| Documento | Contenido |
|---|---|
| `docs/OPERATIONS.md` | Entrega, instalación, operación y base de referencia |
| `docs/deploy-guide.md` | Empaquetado Windows, instalación manual, licencia y verificación |
| `docs/RELEASE_NOTES_4.12.6-4.12.8.md` | Cambios y notas de la versión actual |
| `docs/BACKLOG.md` | Prioridades pendientes y elementos cerrados |
| `docs/ARCHITECTURE.md` | Arquitectura y límites de módulos |
| `docs/manuals/` | Juego de cuatro manuales de usuario y uso interno (chino y español) |

---

*NOVA POS 4.12.8 · Manual de entrega y operación (español) · Documento interno, no distribuir al cliente final.*