# Automatización de casos hijos

Aplicación de escritorio para crear casos hijos de forma secuencial en Aranda.
La interfaz (Tkinter) recibe el caso padre y la lista de registros; el navegador
hace el resto y se cierra automáticamente al finalizar cada lote.

**Versión 1.4.2** — descarga desde
[Releases](https://github.com/NDBOTEROA/Creacion_Casos_Hijos/releases/latest):

- **Windows:** `AutoCase-Setup-1.4.2.exe` (instalador) o
  `AutoCase-1.4.2-portable.zip` (portable).
- **Linux (Debian/Ubuntu):** `AutoCase_1.4.2_amd64.deb` (instalador) o
  `AutoCase-linux-x86_64` (portable).

Creado por **Nilson Daniel Botero Alzate**.

---

## 1. Requisitos previos

| Requisito | Notas |
|---|---|
| **Google Chrome o Chromium** (actualizado) | La aplicación lo maneja automáticamente. Si no está instalado, el programa no puede abrir el navegador. |
| **Red institucional o VPN** | Necesaria para acceder a Aranda y, en Windows, para validar las credenciales contra el dominio. |
| **Cuenta del dominio con acceso a Aranda** | Se pide al iniciar la aplicación. |
| **Python 3.11 o superior** *(solo para ejecutar desde el código fuente)* | En Windows: https://www.python.org/downloads/windows/ — marca *Add python.exe to PATH*. En Linux: `sudo apt install python3 python3-venv python3-tk`. |


## 2. Instalación y uso del ejecutable (recomendado)

1. Descarga `AutoCase-Setup-1.4.2.exe` del release más reciente y ejecútalo.
   Se instala por usuario en `%LOCALAPPDATA%\Programs\AutoCase`, sin pedir
   permisos de administrador, y crea el acceso directo **AutoCase** en el menú
   Inicio. El **acceso directo en el escritorio** viene preseleccionado en la
   página de componentes; puedes desmarcarlo si no lo quieres. En
   **Configuración → Aplicaciones → Aplicaciones instaladas** (o
   **Panel de control → Programas y características**) aparece únicamente como
   **AutoCase**.
2. La primera vez Windows SmartScreen puede advertir que el instalador no está
   firmado: **Más información → Ejecutar de todas formas**.
3. La instalación guarda `AutoCase.exe` junto a su carpeta `_internal` (Python y
   dependencias). Mantén ambos juntos y no separes el `.exe`. El inicio es casi
   inmediato porque no se descomprime nada en `%TEMP%` cada vez.
4. También puedes usar la versión portable: descarga
   `AutoCase-1.4.2-portable.zip`, extráelo completo en una carpeta con permisos
   de escritura (por ejemplo `Documentos\CasosHijos`) y ejecuta
   `AutoCase\AutoCase.exe`; allí se crearán `logs\` y las capturas de error. Si
   la carpeta no permite escritura, los registros van a
   `%LOCALAPPDATA%\AutoCase`.
5. Para comprobar la instalación sin abrir Aranda:

```powershell
cd "$env:LOCALAPPDATA\Programs\AutoCase"
.\AutoCase.exe --autoprueba
```

Escribe `logs\autoprueba.log` con el estado de las imágenes, el selenium-manager,
la interfaz, la escritura de registros y la creación/lectura de la plantilla
Excel; termina con `RESULTADO: OK`.

---

## 3. Instalación en Linux (Debian/Ubuntu)

1. Descarga `AutoCase_1.4.2_amd64.deb` del release más reciente e instálalo:

```bash
sudo apt install ./AutoCase_1.4.2_amd64.deb
```

   El paquete instala la aplicación en `/opt/autocase/AutoCase`, crea el
   comando `autocase` y agrega **AutoCase** al menú de aplicaciones. Para
   desinstalarlo: `sudo apt remove autocase`.

2. También puedes usar el ejecutable portable `AutoCase-linux-x86_64`: dale
   permisos de ejecución y ábrelo desde una carpeta con permisos de escritura
   (allí se crearán `logs/` y las capturas). Si la carpeta no permite escritura,
   los registros van a `~/.local/share/AutoCase`.

```bash
chmod +x AutoCase-linux-x86_64
./AutoCase-linux-x86_64
```

3. Para comprobar la instalación sin abrir Aranda:

```bash
autocase --autoprueba
# o, con el portable:
./AutoCase-linux-x86_64 --autoprueba
```

Necesitas Google Chrome o Chromium instalado y conexión con la red
institucional o VPN. En Linux las credenciales se piden en una ventana de la
aplicación y las valida Aranda al iniciar sesión.

---

## 4. Instalación desde el código fuente

En Windows, desde PowerShell, dentro de la carpeta del proyecto:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

En Linux (Debian/Ubuntu):

```bash
sudo apt install python3 python3-venv python3-tk
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Dependencias instaladas:

| Paquete | Para qué sirve |
|---|---|
| `selenium` | Controla Chrome. |
| `openpyxl` | Lee y genera la plantilla de Excel. |
| `Pillow` | Carga el logo y las animaciones de la interfaz. |

> Si PowerShell bloquea el script de activación, ejecuta una sola vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

---

## 5. Ejecución desde el código fuente

Windows:

```powershell
.\.venv\Scripts\Activate.ps1   # si no está activado
python main.py
```

Linux:

```bash
source .venv/bin/activate
python main.py
```

---

## 6. Inicio de sesión institucional

### Windows

Al abrirla aparece el **diálogo de credenciales nativo de Windows**
(`CredUIPromptForWindowsCredentials`):

- Precarga el usuario con el que se inició sesión en el equipo.
- Valida las credenciales contra el dominio con la API nativa de Windows
  (`LogonUserW`). Si no son válidas, la interfaz no se abre.
- **No requiere permisos de administrador.**
- Las credenciales solo viven en memoria durante la ejecución: no se guardan en
  disco, en el Registro ni en el Administrador de credenciales.
- Las mismas credenciales se usan para entrar a Aranda.
- Los intentos rechazados se limitan a 3 para no activar políticas de bloqueo de cuenta.
- Los errores (dominio no disponible, cuenta bloqueada, contraseña expirada) se
  muestran con cuadros de diálogo nativos de Windows.

Si el equipo no está en la red institucional ni en la VPN, la validación no
podrá contactar el dominio y se mostrará un mensaje indicándolo.

### Linux / macOS

Se muestra una ventana de inicio de sesión propia que pide usuario y
contraseña. Las credenciales solo viven en memoria, nunca se escriben en disco
y las valida Aranda al iniciar sesión en el navegador. Requiere conexión con la
red institucional o VPN.

---

## 7. Cómo se usa

1. Elige el tipo de caso y escribe el identificador del **caso padre**.
2. Agrega los registros a mano, o usa **Plantilla** para bajar el Excel de
   ejemplo y **Cargar Excel** para subirlo lleno.
3. Presiona **Continuar**. La interfaz queda acoplada a la mitad derecha de la
   pantalla y Chrome se abre en la mitad izquierda, ambos a toda la altura
   útil (Windows). Los registros se procesan en orden.
   Al entrar a Requerimientos o Incidentes, el listado se configura
   automáticamente en **1000 casos por página** para encontrar el caso padre
   aunque haya muchos registros.
4. El botón **Acerca de** (o la tecla `F1`) abre la ventana con la descripción
   del programa, la versión y el creador **Nilson Daniel Botero Alzate**.
5. La aplicación recuerda el tipo de caso seleccionado y la última carpeta
   usada en los diálogos de archivo.

### La plantilla de Excel

En la hoja **Datos**:

| Celda | Contenido |
|---|---|
| **B1** | Número del caso padre (`123456` o `RF-2024-1-123`). **Opcional**: si lo escribes, al cargar el archivo la aplicación lo pone sola en la casilla de caso padre. |
| **A4** en adelante | CI o activo, uno por fila (máx. 6 caracteres). |
| **B4** en adelante | Asunto del caso hijo (máx. 130 caracteres). |

El **tipo de caso** (Requerimiento o Incidente) se elige en la aplicación, no en
el Excel. Las plantillas viejas (sin la celda de caso padre) se siguen cargando
sin problema.

### Mientras corre

- Cada fila muestra su estado; el panel superior indica procesados, completados,
  fallidos, pendientes, tiempo transcurrido y última acción.
- La lista se desplaza automáticamente para mantener visible el registro activo
  y el siguiente pendiente cuando el lote es más largo que la ventana.
- El botón **Pausar** detiene el lote al terminar el registro actual y cambia a
  **Reanudar** para continuar donde quedó.
- El botón **Cancelar** solicita la detención; la operación web en curso termina,
  el navegador se cierra y la ventana se cierra automáticamente al finalizar.
- Si un registro falla por un error temporal antes de guardar, AutoCase vuelve
  al listado e intenta de nuevo con espera progresiva (2 s, 4 s, 8 s…). Si la
  sesión de Aranda expiró, inicia sesión otra vez automáticamente. Si el fallo
  ocurre al guardar, no se reintenta solo para evitar crear casos duplicados.
- Los errores se muestran con un mensaje entendible y la traza técnica queda en
  el log de la ejecución.
- Si hay registros con el mismo CI y asunto (comparando sin distinguir
  mayúsculas ni espacios repetidos), puedes continuar igualmente o cancelar
  antes de iniciar Chrome.
- Al cargar un Excel se limpian los filtros de la tabla para mostrar el lote
  completo recién cargado.

### Al terminar

- **Todos exitosos** → tarjeta **¡Todo listo!** con el conteo; el navegador se
  cierra automáticamente.
- **Con novedades** → **Terminó con novedades** con el resumen separado por
  completados, fallidos, cancelados y pendientes. El botón **Reintentar
  fallidos y pendientes** vuelve a intentar las filas que no quedaron
  completadas (por ejemplo, si se perdió la sesión a mitad del lote).
- El botón **Exportar resultados** guarda un archivo Excel con el número de
  fila, CI, asunto y estado final de cada registro.
- En Windows se emite un aviso breve, parpadea el botón de la aplicación en la
  barra de tareas y se muestra una **notificación del sistema** con el resumen
  del lote. Puedes desactivar solo la notificación con
  `AUTOCASE_SIN_NOTIFICACIONES=1`.

### Reanudar un lote sin terminar

El avance del lote se guarda automáticamente después de cada fila. Si AutoCase
se cierra de forma inesperada, el equipo se apaga o el lote termina con filas
pendientes o fallidas, al volver a abrir la aplicación se ofrece retomar el
lote:

- **Sí:** carga el lote y continúa solo con los registros pendientes o fallidos.
- **No:** carga el lote en la interfaz para revisarlo antes de continuar.
- **Cancelar:** descarta el lote guardado.

Los registros ya completados se conservan marcados y no se vuelven a enviar.
El archivo con el último lote pendiente está en `lote_pendiente.json` dentro de
la carpeta de datos y nunca contiene credenciales.

### Actualización automática (Windows)

Al abrir la interfaz, AutoCase consulta en segundo plano si hay una versión más
reciente publicada. Si existe, muestra el botón **Actualizar a vX.Y.Z**, descarga
el instalador y ofrece ejecutarlo (la aplicación se cierra para completar la
instalación). Mientras haya una automatización en curso no permite actualizar.

La consulta usa GitHub Releases. Como el repositorio es privado, para que la
comprobación funcione sin intervención se debe configurar el token de solo
lectura en la variable de entorno `AUTOCASE_GITHUB_TOKEN` (o `GITHUB_TOKEN`), o
apuntar `AUTOCASE_UPDATE_URL` a un manifiesto público con el mismo formato de
la API de GitHub (`tag_name` y `assets`). Sin acceso a la consulta, el aviso se
omite silenciosamente. Para desactivar la búsqueda automática se puede definir
`AUTOCASE_SIN_ACTUALIZACIONES=1`.

---

## 8. Logs y capturas

| Archivo | Contenido |
|---|---|
| `logs/ejecuciones/ejecucion_<fecha>.log` | Log detallado de la ejecución. |
| `logs/ejecuciones/ejecucion_<fecha>.json` | Resumen con conteos, resultado final, duración, fechas, caso padre, tipo y error (sin credenciales ni valores de CI/asunto). |
| `logs/captures/fila_<n>_intento_<i>_<fecha>.png` | Captura de pantalla de cada intento de fila que falló. |
| `lote_pendiente.json` | Último lote sin terminar para poder reanudarlo al reabrir (solo caso padre, tipo, filas y estados; sin credenciales). |
| `logs/consola.log` | En el ejecutable (sin consola), todo lo que iría a la terminal. |
| `logs/error_inicio.log` | Fallo al arrancar el programa. |

La carpeta base de `logs/` es la del ejecutable (o la del proyecto al correr
desde el código) y, si no permite escritura, se usa la carpeta de datos del
usuario: `%LOCALAPPDATA%\AutoCase` en Windows o `~/.local/share/AutoCase`
(`$XDG_DATA_HOME/AutoCase`) en Linux.

La preferencia de tipo de caso y última carpeta se guarda en
`preferencias.json` dentro de la carpeta de datos del usuario.

**Modo diagnóstico:** `ARANDA_MODO_DIAGNOSTICO=1` mantiene Chrome abierto tras
un error para poder inspeccionar el estado del navegador antes de cerrar.

Las esperas de la automatización se pueden ajustar con variables de entorno
(en segundos) si Aranda responde más lento o para pruebas:
`AUTOCASE_ESPERA_ALERTA` (10), `AUTOCASE_ESPERA_OPCION` (0.6),
`AUTOCASE_ESPERA_PESTANA` (0.8), `AUTOCASE_ESPERA_GUARDADO` (10) y
`AUTOCASE_ESPERA_SALIDA` (5). Los reintentos se ajustan con
`AUTOCASE_REINTENTOS` (3 intentos máximos por fila) y
`AUTOCASE_ESPERA_REINTENTO` (2 segundos base, se duplica en cada intento).

---

## 9. Generar los ejecutables

### Windows

Para compilar en Windows usa **Python 3.14.11 o superior** (incluye OpenSSL
3.5.10; el script de compilación rechaza versiones anteriores de OpenSSL).
Instala las dependencias fijadas del proyecto y PyInstaller:

```powershell
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm main_windows.spec
```

El resultado es la carpeta `dist\AutoCase\` con `AutoCase.exe` y `_internal\`
(Python, dependencias, imágenes de `images/` y `selenium-manager.exe`, que
gestiona ChromeDriver en tiempo de ejecución). `main_windows.spec` usa el modo
carpeta (*onedir*) para evitar que cada inicio descomprima archivos en `%TEMP%`,
lo que también evita el error `Failed to load Python DLL` cuando el antivirus o
un EDR bloquea esa extracción. El spec define el ícono (`images/icon.ico`) y
`version_info.txt` la versión que Windows muestra en las propiedades del
archivo.

Para generar también el portable `.zip` y el instalador (requiere NSIS 3
instalado):

```powershell
.\build_installer.ps1
```

Esto reconstruye `dist\AutoCase\` y crea
`dist\AutoCase-1.4.2-portable.zip`, `dist\AutoCase-Setup-1.4.2.exe`,
`dist\AutoCase-1.4.2-SBOM.cdx.json` y `dist\SHA256SUMS-1.4.2.txt`. Antes de
compilar comprueba que el Python usado tenga OpenSSL 3.5.10 o superior y,
después, verifica el `libssl-3.dll` empaquetado. Si necesitas indicar un
intérprete concreto (por ejemplo un entorno virtual), define `AUTOCASE_PYTHON`
con la ruta de `python.exe`. El script del instalador está en
`installer\AutoCase.nsi` y registra la entrada **AutoCase** en Aplicaciones
instaladas con el editor **Nilson Daniel Botero Alzate**.

### Seguridad e integridad (Windows)

- **Dependencias fijadas:** `requirements.txt` fija las versiones exactas de
  `openpyxl`, `Pillow` y `selenium`; conviene revisarlas y actualizarlas en cada
  versión.
- **OpenSSL actualizado:** el paquete se compila con Python 3.14.11+ para
  Windows, que incorpora OpenSSL 3.5.10 con las correcciones de seguridad de la
  rama 3.5. El script de compilación falla si OpenSSL es anterior a 3.5.10.
- **SBOM:** cada compilación genera un inventario CycloneDX
  (`AutoCase-<versión>-SBOM.cdx.json`) con los paquetes de Python y los
  componentes nativos (Python, OpenSSL, Tcl/Tk y Selenium Manager).
- **Sumas SHA-256:** el release publica `SHA256SUMS-<versión>.txt`. Para
  verificar una descarga:
  `Get-FileHash .\AutoCase-Setup-1.4.2.exe -Algorithm SHA256`.
- **Instalación sin elevación:** el instalador usa `asInvoker` y se instala por
  usuario en `%LOCALAPPDATA%\Programs\AutoCase`. No requiere administrador y el
  actualizador se ejecuta con el mismo usuario, nunca elevado. La carpeta de
  instalación es propiedad del usuario que instala, como corresponde a una
  instalación por usuario.
- **Selenium Manager:** AutoCase usa el Chrome/Chromium instalado y actualizado
  del equipo (`SE_AVOID_BROWSER_DOWNLOAD=true`) y no le permite descargar un
  navegador; solo obtiene el controlador compatible mediante HTTPS. Además
  desactiva el envío de estadísticas (`SE_AVOID_STATS=true`).
- **Firma Authenticode:** el ejecutable y el instalador todavía no están
  firmados digitalmente; por eso SmartScreen puede advertir al abrirlos. La
  verificación de integridad por ahora se apoya en HTTPS de GitHub Releases y
  en las sumas SHA-256 publicadas.

### Linux (Debian/Ubuntu)

Requiere `python3`, `python3-venv`, `python3-tk`, PyInstaller y `dpkg-deb`:

```bash
sudo apt install python3 python3-venv python3-tk dpkg-dev
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pyinstaller
bash build_linux.sh
```

Genera:

- `dist/AutoCase-linux-x86_64` — ejecutable portable.
- `dist/AutoCase_1.4.2_amd64.deb` — instalador para Debian/Ubuntu.

El flujo `.github/workflows/build-linux.yml` ejecuta estas pruebas y compila
automáticamente ambos archivos en Ubuntu cuando se publica una etiqueta `v*`,
y los adjunta al release de GitHub. También se puede lanzar a mano desde la
pestaña **Actions** del repositorio.

### Antes de publicar

Ejecuta las pruebas y la autoprueba:

```powershell
python -m unittest discover -s tests -v
python main.py --autoprueba
.\dist\AutoCase\AutoCase.exe --autoprueba
```

En Linux:

```bash
python3 -m unittest discover -s tests -v
./dist/AutoCase-linux-x86_64 --autoprueba
```

Luego etiqueta el commit y sube la etiqueta; el flujo de Linux adjunta el
`.deb` y el portable Linux, y los archivos de Windows se adjuntan al release:

```powershell
git tag -a v1.4.2 -m "v1.4.2"
git push origin v1.4.2
```
