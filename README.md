# Automatización de casos hijos

Aplicación de escritorio para crear casos hijos secuencialmente en Aranda,
manteniendo una interfaz Tkinter para cargar el caso padre y los registros.

## Requisitos

- Windows
- Python 3.11 o superior
- Google Chrome
- `chromedriver.exe` compatible con la versión instalada de Chrome

## Instalación

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

También se puede instalar como proyecto:

```powershell
python -m pip install .
```

## Inicio de sesión institucional

La aplicación **no usa `Credenciales.env` ni variables de entorno**. Al abrirla
aparece el **diálogo de credenciales nativo de Windows**
(`CredUIPromptForWindowsCredentials`), el mismo que usa el sistema operativo:
no es un formulario propio de la aplicación.

Características del inicio de sesión:

- El diálogo precarga el usuario con el que se inició sesión en el equipo.
- Las credenciales se validan de verdad contra el dominio mediante la API
  nativa de Windows (`LogonUserW`). Si no son válidas, la interfaz no se abre.
- **No requiere permisos de administrador.**
- Las credenciales se conservan solo en memoria durante la ejecución actual: no
  se guardan en disco, en el Registro ni en el Administrador de credenciales, y
  no pasan al siguiente usuario del equipo.
- Las mismas credenciales validadas se usan luego para iniciar sesión en Aranda.
- Los intentos rechazados se limitan a 3 para no activar políticas de bloqueo.
  En cada reintento el propio diálogo de Windows muestra el aviso de
  credenciales incorrectas.
- Los errores (dominio no disponible, cuenta bloqueada, contraseña expirada) se
  informan con cuadros de diálogo nativos de Windows.

Si el equipo no está conectado a la red institucional o a la VPN, la validación
no podrá contactar el dominio y se mostrará un mensaje indicándolo.

## Ejecución

```powershell
python main.py
```

La aplicación procesa los registros en orden. El botón **Cancelar** solicita
la detención cooperativa; la operación web que esté en curso termina antes de
cerrar el navegador.

## Logs y capturas

Los eventos se guardan en `logs/automatizacion.log`. Si una fila falla, se
guarda una captura en `logs/captures/` con el número de fila y la fecha.
