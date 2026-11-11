# Automatización de casos hijos

Aplicación de escritorio para crear casos hijos de forma secuencial en Aranda.
La interfaz (Tkinter) recibe el caso padre y la lista de registros; el navegador
hace el resto y se cierra automáticamente al finalizar cada lote.

**Versión 1.0.0** — descarga `CreacionCasosHijos.exe` desde
[Releases](https://github.com/NDBOTEROA/Creacion_Casos_Hijos/releases/latest).
Es un único archivo: no requiere instalar Python ni copiar el `chromedriver`.

---

## 1. Requisitos previos

Instala esto **antes** de ejecutar el programa:

| Requisito | Versión | Cómo obtenerlo |
|---|---|---|
| Google Chrome | **157 o superior** | https://www.google.com/chrome/ |
| Python *(solo para ejecutar desde el código fuente)* | 3.11 o superior | https://www.python.org/downloads/windows/ (marca *Add python.exe to PATH*) |

Además necesitas:

- Estar en la **red institucional o conectado a la VPN** (la validación de
  credenciales consulta el dominio).
- Una **cuenta del dominio con acceso a Aranda**.

### Verificar la versión de Chrome

Abre Chrome → `⋮` → **Ayuda** → **Información de Google Chrome**, o pega
`chrome://settings/help` en la barra de direcciones. Debe decir **157** o más.

### Verificar que Python quedó instalado

```powershell
py --version
```

### Si Chrome se actualiza a una versión mayor

`chromedriver.exe` debe tener la **misma versión mayor** que Chrome. Si Chrome
pasa a 158 y el programa deja de abrir el navegador, descarga el driver nuevo de
https://googlechromelabs.github.io/chrome-for-testing/ y reemplaza el
`chromedriver.exe` de esta carpeta. En el ejecutable el driver va incluido: hay
que publicar una versión nueva con el driver actualizado.

---

## 2. Uso del ejecutable (recomendado)

1. Descarga `CreacionCasosHijos.exe` del release más reciente.
2. Guárdalo en una carpeta donde tengas permisos de escritura (por ejemplo
   `Documentos\CasosHijos`); allí se crearán `logs\` y las capturas. Si la
   carpeta es de solo lectura, los registros van a
   `%LOCALAPPDATA%\CreacionCasosHijos`.
3. Haz doble clic. La primera vez Windows SmartScreen puede advertir que el
   archivo no está firmado: **Más información → Ejecutar de todas formas**.
4. Para comprobar la instalación sin abrir Aranda:

```powershell
.\CreacionCasosHijos.exe --autoprueba
```

Escribe `logs\autoprueba.log` con el estado de las imágenes, el chromedriver,
la interfaz y la escritura de registros; termina con `RESULTADO: OK`.

---

## 3. Instalación desde el código fuente

Desde PowerShell, dentro de la carpeta del proyecto:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Eso instala las tres dependencias del programa:

- `selenium` — maneja Chrome.
- `openpyxl` — lee y genera la plantilla de Excel.
- `Pillow` — carga el logo y las animaciones de la interfaz.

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

La aplicación **no usa `Credenciales.env` ni variables de entorno**. Al abrirla
aparece el **diálogo de credenciales nativo de Windows**
(`CredUIPromptForWindowsCredentials`), el mismo que usa el sistema operativo:
no es un formulario propio de la aplicación.

- El diálogo precarga el usuario con el que se inició sesión en el equipo.
- Las credenciales se validan contra el dominio con la API nativa de Windows
  (`LogonUserW`). Si no son válidas, la interfaz no se abre.
- **No requiere permisos de administrador.**
- Solo viven en memoria durante la ejecución: no se guardan en disco, en el
  Registro ni en el Administrador de credenciales.
- Las mismas credenciales validadas se usan para entrar a Aranda.
- Los intentos rechazados se limitan a 3 para no activar políticas de bloqueo.
- Los errores (dominio no disponible, cuenta bloqueada, contraseña expirada) se
  informan con cuadros de diálogo nativos de Windows.

Si el equipo no está en la red institucional ni en la VPN, la validación no
podrá contactar el dominio y se mostrará un mensaje indicándolo.

---

## 6. Cómo se usa

1. Elige el tipo de caso y escribe el identificador del **caso padre**.
2. Agrega los registros a mano, o usa **Plantilla** para bajar el Excel de
   ejemplo y **Cargar Excel** para subirlo lleno.
3. Presiona **Continuar**. Se abre Chrome y los registros se procesan en orden.

### La plantilla de Excel

En la hoja **Datos**:

| Celda | Contenido |
|---|---|
| **B1** | Número del caso padre (`123456` o `RF-2024-1-123`). **Opcional**: si lo escribes, al cargar el archivo la aplicación lo pone sola en la casilla de caso padre. |
| **A4** en adelante | CI o activo, uno por fila (máx. 6 caracteres). |
| **B4** en adelante | Asunto del caso hijo (máx. 130 caracteres). |

El **tipo de caso** (Requerimiento o Incidente) se sigue eligiendo en la
aplicación, no en el Excel. Si el caso padre del archivo tiene un formato que no
se reconoce, se carga igual en la casilla y la aplicación avisa para que lo
corrijas antes de continuar. Las plantillas viejas (sin la celda de caso padre)
se siguen cargando sin problema.

Mientras corre:

- Cada fila muestra su estado y el panel superior indica procesados, completados,
  fallidos, pendientes, tiempo transcurrido y última acción.
- El botón **Cancelar** solicita la detención; la operación web en curso
  termina antes de parar.
- Si se detectan registros con el mismo CI y asunto, puedes continuar igualmente
  o cancelar la carga antes de iniciar Chrome.

Al terminar:

- Si **todos** los registros se crearon, aparece la tarjeta **¡Todo listo!** con
  el conteo y **el navegador se cierra automáticamente**.
- Si alguno falló, aparece **Terminó con novedades** con el resumen separado por
  completados, fallidos, cancelados y pendientes. El navegador se cierra
  automáticamente; **Reintentar fallidos** vuelve a intentar solo esas filas.

---

## 7. Logs y capturas

- Log y resumen JSON por ejecución: `logs/ejecuciones/ejecucion_<fecha>.log` y
  `logs/ejecuciones/ejecucion_<fecha>.json`.
- Capturas de pantalla de las filas que fallaron: `logs/captures/`, nombradas
  con el número de fila y la fecha.
- El resumen JSON guarda conteos, caso padre y tipo, pero no credenciales ni
  valores de CI/asunto.
- El modo normal no requiere una terminal para finalizar. Para depuración local,
  `ARANDA_MODO_DIAGNOSTICO=1` permite revisar Chrome antes de cerrarlo tras un error.
- En el ejecutable (sin consola) todo lo que iría a la terminal queda en
  `logs/consola.log`, y un fallo al arrancar se muestra en un aviso y se guarda
  en `logs/error_inicio.log`.
- La carpeta base de `logs/` es la del ejecutable (o la del proyecto al correr
  desde el código) y, si no permite escritura, `%LOCALAPPDATA%\CreacionCasosHijos`.

---

## 8. Generar el ejecutable

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean main.spec
```

El resultado es `dist\CreacionCasosHijos.exe`, un archivo único que incluye
Python, las dependencias, las imágenes de `images/` y `chromedriver.exe`.
`main.spec` define el ícono (`images/icon.ico`) y `version_info.txt` la versión
que Windows muestra en las propiedades del archivo.

Antes de publicar una versión nueva:

```powershell
python -m unittest discover -s tests
.\dist\CreacionCasosHijos.exe --autoprueba
```

Luego se etiqueta el commit (`git tag -a v1.0.0`) y se adjunta el `.exe` al
release correspondiente en GitHub.
