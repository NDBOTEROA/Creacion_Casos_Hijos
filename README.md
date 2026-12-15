# Automatización de casos hijos

Aplicación de escritorio para crear casos hijos de forma secuencial en Aranda.
La interfaz (Tkinter) recibe el caso padre y la lista de registros; el navegador
hace el resto y se cierra automáticamente al finalizar cada lote.

**Versión 1.1.1** — descarga `AutoCase-Setup-1.1.1.exe` (instalador) o
`AutoCase.exe` (portable) desde
[Releases](https://github.com/NDBOTEROA/Creacion_Casos_Hijos/releases/latest).

Creado por **Nilson Daniel Botero Alzate**.

---

## 1. Requisitos previos

| Requisito | Notas |
|---|---|
| **Google Chrome** (actualizado) | La aplicación lo maneja automáticamente. Si Chrome no está instalado, el programa no puede abrir el navegador. |
| **Red institucional o VPN** | Necesaria para validar las credenciales contra el dominio y acceder a Aranda. |
| **Cuenta del dominio con acceso a Aranda** | Se pide al iniciar la aplicación. |
| **Python 3.11 o superior** *(solo para ejecutar desde el código fuente)* | https://www.python.org/downloads/windows/ — marca *Add python.exe to PATH* al instalar. |


## 2. Instalación y uso del ejecutable (recomendado)

1. Descarga `AutoCase-Setup-1.1.1.exe` del release más reciente y ejecútalo.
   Se instala por usuario en `%LOCALAPPDATA%\Programs\AutoCase`, sin pedir
   permisos de administrador, y crea el acceso directo **AutoCase** en el menú
   Inicio. En **Configuración → Aplicaciones → Aplicaciones instaladas** (o
   **Panel de control → Programas y características**) aparece únicamente como
   **AutoCase**.
2. La primera vez Windows SmartScreen puede advertir que el instalador no está
   firmado: **Más información → Ejecutar de todas formas**.
3. También puedes usar `AutoCase.exe` de forma portable: guárdalo en una carpeta
   con permisos de escritura (por ejemplo `Documentos\CasosHijos`); allí se
   crearán `logs\` y las capturas de error. Si la carpeta no permite escritura,
   los registros van a `%LOCALAPPDATA%\AutoCase`.
4. Para comprobar la instalación sin abrir Aranda:

```powershell
.\AutoCase.exe --autoprueba
```

Escribe `logs\autoprueba.log` con el estado de las imágenes, el selenium-manager,
la interfaz, la escritura de registros y la creación/lectura de la plantilla
Excel; termina con `RESULTADO: OK`.

---

## 3. Instalación desde el código fuente

Desde PowerShell, dentro de la carpeta del proyecto:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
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

## 4. Ejecución desde el código fuente

```powershell
.\.venv\Scripts\Activate.ps1   # si no está activado
python main.py
```

---

## 5. Inicio de sesión institucional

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

---

## 6. Cómo se usa

1. Elige el tipo de caso y escribe el identificador del **caso padre**.
2. Agrega los registros a mano, o usa **Plantilla** para bajar el Excel de
   ejemplo y **Cargar Excel** para subirlo lleno.
3. Presiona **Continuar**. Se abre Chrome y los registros se procesan en orden.
   Al entrar a Requerimientos o Incidentes, el listado se configura
   automáticamente en **1000 casos por página** para encontrar el caso padre
   aunque haya muchos registros.
4. El botón **Acerca de** (o la tecla `F1`) abre la ventana con la descripción
   del programa, la versión y el creador **Nilson Daniel Botero Alzate**.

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
- El botón **Cancelar** solicita la detención; la operación web en curso termina,
  el navegador se cierra y la ventana se cierra automáticamente al finalizar.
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

---

## 7. Logs y capturas

| Archivo | Contenido |
|---|---|
| `logs/ejecuciones/ejecucion_<fecha>.log` | Log detallado de la ejecución. |
| `logs/ejecuciones/ejecucion_<fecha>.json` | Resumen con conteos, resultado final, duración, fechas, caso padre, tipo y error (sin credenciales ni valores de CI/asunto). |
| `logs/captures/fila_<n>_<fecha>.png` | Captura de pantalla de cada fila que falló. |
| `logs/consola.log` | En el ejecutable (sin consola), todo lo que iría a la terminal. |
| `logs/error_inicio.log` | Fallo al arrancar el programa. |

La carpeta base de `logs/` es la del ejecutable (o la del proyecto al correr
desde el código) y, si no permite escritura, `%LOCALAPPDATA%\AutoCase`.

**Modo diagnóstico:** `ARANDA_MODO_DIAGNOSTICO=1` mantiene Chrome abierto tras
un error para poder inspeccionar el estado del navegador antes de cerrar.

Las esperas de la automatización se pueden ajustar con variables de entorno
(en segundos) si Aranda responde más lento o para pruebas:
`AUTOCASE_ESPERA_ALERTA` (10), `AUTOCASE_ESPERA_OPCION` (0.6),
`AUTOCASE_ESPERA_PESTANA` (0.8), `AUTOCASE_ESPERA_GUARDADO` (10) y
`AUTOCASE_ESPERA_SALIDA` (5).

---

## 8. Generar el ejecutable

Instala PyInstaller en el entorno del proyecto y compila:

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm main.spec
```

El resultado es `dist\AutoCase.exe`, un archivo único que incluye Python, las
dependencias, las imágenes de `images/`, y `selenium-manager.exe` (que gestiona
ChromeDriver en tiempo de ejecución). `main.spec` define el ícono
(`images/icon.ico`) y `version_info.txt` la versión que Windows muestra en las
propiedades del archivo.

Para generar también el instalador (requiere NSIS 3 instalado):

```powershell
.\build_installer.ps1
```

Esto reconstruye `dist\AutoCase.exe` y crea
`dist\AutoCase-Setup-1.1.1.exe`. El script del instalador está en
`installer\AutoCase.nsi` y registra la entrada **AutoCase** en Aplicaciones
instaladas con el editor **Nilson Daniel Botero Alzate**.

Antes de publicar una versión nueva, ejecuta las pruebas y la autoprueba:

```powershell
python -m unittest discover -s tests -v
python main.py --autoprueba
.\dist\AutoCase.exe --autoprueba
```

Luego etiqueta el commit y adjunta el `.exe` y el instalador al release en GitHub:

```powershell
git tag -a v1.1.1 -m "v1.1.1"
git push origin v1.1.1
```
