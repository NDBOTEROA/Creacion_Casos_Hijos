"""Autenticación institucional contra el dominio de Windows (Active Directory).

Este módulo sustituye al antiguo `auth.py` basado en `Credenciales.env`.
Las credenciales se solicitan al abrir el programa, se validan realmente contra
el dominio y se conservan únicamente en memoria durante la ejecución actual.

Reglas de seguridad aplicadas:

- Se usa el diálogo de credenciales nativo de Windows, no un formulario propio.
- No se escriben credenciales en disco, logs ni consola.
- No se usa el Administrador de credenciales de Windows (no se persiste nada).
- No se requieren privilegios de administrador (se usa LOGON32_LOGON_NETWORK,
- que solo verifica la identidad y no crea una sesión interactiva).
- Los intentos fallidos se limitan para no activar políticas de bloqueo.
"""

import ctypes
from ctypes import wintypes
from enum import Enum, auto

# Dominio institucional. El usuario nunca lo escribe: se aplica internamente.
DOMINIO_WINDOWS = "CINFO"

# Límite de intentos rechazados antes de cerrar el diálogo. Evita que una
# política institucional bloquee la cuenta por reintentos repetidos.
MAX_INTENTOS = 3

# --- API nativa de Windows -------------------------------------------------

LOGON32_LOGON_NETWORK = 3
LOGON32_PROVIDER_DEFAULT = 0

_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_credui = ctypes.WinDLL("credui", use_last_error=True)
_ole32 = ctypes.WinDLL("ole32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)

_advapi32.LogonUserW.argtypes = [
    wintypes.LPCWSTR,                  # lpszUsername
    wintypes.LPCWSTR,                  # lpszDomain
    wintypes.LPCWSTR,                  # lpszPassword
    wintypes.DWORD,                    # dwLogonType
    wintypes.DWORD,                    # dwLogonProvider
    ctypes.POINTER(wintypes.HANDLE),   # phToken
]
_advapi32.LogonUserW.restype = wintypes.BOOL

_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL

_advapi32.GetUserNameW.argtypes = [wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
_advapi32.GetUserNameW.restype = wintypes.BOOL


class CREDUI_INFOW(ctypes.Structure):
    """Encabezado del diálogo de credenciales nativo de Windows."""

    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hwndParent", wintypes.HWND),
        ("pszMessageText", wintypes.LPCWSTR),
        ("pszCaptionText", wintypes.LPCWSTR),
        ("hbmBanner", wintypes.HBITMAP),
    ]


_credui.CredUIPromptForWindowsCredentialsW.argtypes = [
    ctypes.POINTER(CREDUI_INFOW),           # pUiInfo
    wintypes.DWORD,                         # dwAuthError
    ctypes.POINTER(wintypes.ULONG),         # pulAuthPackage
    wintypes.LPCVOID,                       # pvInAuthBuffer
    wintypes.ULONG,                         # ulInAuthBufferSize
    ctypes.POINTER(wintypes.LPVOID),        # ppvOutAuthBuffer
    ctypes.POINTER(wintypes.ULONG),         # pulOutAuthBufferSize
    ctypes.POINTER(wintypes.BOOL),          # pfSave
    wintypes.DWORD,                         # dwFlags
]
_credui.CredUIPromptForWindowsCredentialsW.restype = wintypes.DWORD

_credui.CredUnPackAuthenticationBufferW.argtypes = [
    wintypes.DWORD,                         # dwFlags
    wintypes.LPVOID,                        # pAuthBuffer
    wintypes.DWORD,                         # cbAuthBuffer
    wintypes.LPWSTR,                        # pszUserName
    ctypes.POINTER(wintypes.DWORD),         # pcchMaxUserName
    wintypes.LPWSTR,                        # pszDomainName
    ctypes.POINTER(wintypes.DWORD),         # pcchMaxDomainName
    wintypes.LPWSTR,                        # pszPassword
    ctypes.POINTER(wintypes.DWORD),         # pcchMaxPassword
]
_credui.CredUnPackAuthenticationBufferW.restype = wintypes.BOOL

_credui.CredPackAuthenticationBufferW.argtypes = [
    wintypes.DWORD,                         # dwFlags
    wintypes.LPWSTR,                        # pszUserName
    wintypes.LPWSTR,                        # pszPassword
    wintypes.LPBYTE,                        # pPackedCredentials
    ctypes.POINTER(wintypes.DWORD),         # pcbPackedCredentials
]
_credui.CredPackAuthenticationBufferW.restype = wintypes.BOOL

_ole32.CoTaskMemFree.argtypes = [wintypes.LPVOID]
_ole32.CoTaskMemFree.restype = None

_user32.MessageBoxW.argtypes = [
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.UINT,
]
_user32.MessageBoxW.restype = ctypes.c_int

# Diálogo genérico de usuario/contraseña, sin casilla de "recordar".
CREDUIWIN_GENERIC = 0x00000001
CRED_PACK_GENERIC_CREDENTIALS = 0x00000004

CREDUI_MAX_USERNAME_LENGTH = 513
CREDUI_MAX_PASSWORD_LENGTH = 256
CREDUI_MAX_DOMAIN_LENGTH = 337

_ERROR_CANCELLED = 1223
_ERROR_INSUFFICIENT_BUFFER = 122

_MB_OK = 0x00000000
_MB_ICONERROR = 0x00000010
_MB_ICONWARNING = 0x00000030
_MB_SETFOREGROUND = 0x00010000

_TITULO = "AutoCase"

# Códigos de error de Windows relevantes para el diagnóstico.
_ERROR_DOWNGRADE_DETECTED = 1265
_ERROR_NO_LOGON_SERVERS = 1311
_ERROR_NO_SUCH_USER = 1317
_ERROR_LOGON_FAILURE = 1326
_ERROR_ACCOUNT_RESTRICTION = 1327
_ERROR_INVALID_LOGON_HOURS = 1328
_ERROR_INVALID_WORKSTATION = 1329
_ERROR_PASSWORD_EXPIRED = 1330
_ERROR_ACCOUNT_DISABLED = 1331
_ERROR_NO_SUCH_DOMAIN = 1355
_ERROR_TRUSTED_RELATIONSHIP_FAILURE = 1789
_ERROR_NETLOGON_NOT_STARTED = 1792
_ERROR_PASSWORD_MUST_CHANGE = 1907
_ERROR_ACCOUNT_LOCKED_OUT = 1909

_ERRORES_DOMINIO_NO_DISPONIBLE = frozenset(
    {
        _ERROR_DOWNGRADE_DETECTED,
        _ERROR_NO_LOGON_SERVERS,
        _ERROR_NO_SUCH_DOMAIN,
        _ERROR_TRUSTED_RELATIONSHIP_FAILURE,
        _ERROR_NETLOGON_NOT_STARTED,
    }
)

# Se agrupan como "rechazadas" para no revelar si falló el usuario o la clave.
_ERRORES_RECHAZO = frozenset(
    {
        _ERROR_NO_SUCH_USER,
        _ERROR_LOGON_FAILURE,
    }
)

_ERRORES_CUENTA_BLOQUEADA = frozenset(
    {
        _ERROR_ACCOUNT_RESTRICTION,
        _ERROR_INVALID_LOGON_HOURS,
        _ERROR_INVALID_WORKSTATION,
        _ERROR_ACCOUNT_DISABLED,
        _ERROR_ACCOUNT_LOCKED_OUT,
    }
)

_ERRORES_PASSWORD_EXPIRADA = frozenset(
    {
        _ERROR_PASSWORD_EXPIRED,
        _ERROR_PASSWORD_MUST_CHANGE,
    }
)


class ResultadoValidacion(Enum):
    """Resultado de verificar una identidad contra el dominio."""

    VALIDAS = auto()
    RECHAZADAS = auto()
    DOMINIO_NO_DISPONIBLE = auto()
    CUENTA_BLOQUEADA = auto()
    PASSWORD_EXPIRADA = auto()
    ERROR_DEL_SISTEMA = auto()


# Mensajes mostrados al usuario. Nunca revelan si falló el usuario o la clave.
MENSAJES = {
    ResultadoValidacion.RECHAZADAS: (
        f"No fue posible validar las credenciales institucionales en el dominio "
        f"{DOMINIO_WINDOWS}.\nVerifica el usuario y la contraseña."
    ),
    ResultadoValidacion.DOMINIO_NO_DISPONIBLE: (
        "No se pudo contactar el dominio institucional.\n"
        "Conéctate a la red de la universidad o a la VPN e inténtalo nuevamente."
    ),
    ResultadoValidacion.CUENTA_BLOQUEADA: (
        "La cuenta tiene una restricción activa o está bloqueada.\n"
        "Contacta a la mesa de servicio."
    ),
    ResultadoValidacion.PASSWORD_EXPIRADA: (
        "La contraseña institucional expiró o debe cambiarse.\n"
        "Actualízala en Windows e inténtalo nuevamente."
    ),
    ResultadoValidacion.ERROR_DEL_SISTEMA: (
        "Ocurrió un error del sistema al validar las credenciales.\n"
        "Inténtalo nuevamente."
    ),
}


def _clasificar_error(codigo: int) -> ResultadoValidacion:
    """Traduce un código de error de Windows a un resultado de validación."""
    if codigo in _ERRORES_RECHAZO:
        return ResultadoValidacion.RECHAZADAS
    if codigo in _ERRORES_DOMINIO_NO_DISPONIBLE:
        return ResultadoValidacion.DOMINIO_NO_DISPONIBLE
    if codigo in _ERRORES_CUENTA_BLOQUEADA:
        return ResultadoValidacion.CUENTA_BLOQUEADA
    if codigo in _ERRORES_PASSWORD_EXPIRADA:
        return ResultadoValidacion.PASSWORD_EXPIRADA
    return ResultadoValidacion.ERROR_DEL_SISTEMA


def normalizar_usuario(usuario: str) -> str:
    """Devuelve el identificador simple a partir de lo que escriba la persona.

    Acepta `ndboteroa`, `CINFO\\ndboteroa` o `ndboteroa@eafit.edu.co` y en todos
    los casos devuelve `ndboteroa`, que es el formato que espera Aranda.
    """
    limpio = (usuario or "").strip()
    if "\\" in limpio:
        limpio = limpio.rsplit("\\", 1)[-1]
    if "/" in limpio:
        limpio = limpio.rsplit("/", 1)[-1]
    if "@" in limpio:
        limpio = limpio.split("@", 1)[0]
    return limpio.strip()


def validar_credenciales(
    usuario: str,
    password: str,
    dominio: str = DOMINIO_WINDOWS,
) -> ResultadoValidacion:
    """Valida la identidad contra el dominio de Windows.

    No registra ni imprime la contraseña bajo ninguna circunstancia.
    """
    usuario = normalizar_usuario(usuario)
    if not usuario or not password:
        return ResultadoValidacion.RECHAZADAS

    token = wintypes.HANDLE()
    try:
        exito = _advapi32.LogonUserW(
            usuario,
            dominio,
            password,
            LOGON32_LOGON_NETWORK,
            LOGON32_PROVIDER_DEFAULT,
            ctypes.byref(token),
        )
    except OSError:
        # Nunca se propaga la excepción original: podría arrastrar argumentos.
        return ResultadoValidacion.ERROR_DEL_SISTEMA

    if exito:
        # El token solo sirve para comprobar la identidad; se cierra enseguida.
        if token:
            _kernel32.CloseHandle(token)
        return ResultadoValidacion.VALIDAS

    return _clasificar_error(ctypes.get_last_error())



# --- Diálogo de credenciales nativo de Windows -----------------------------


def _mostrar_mensaje(texto: str, icono: int = _MB_ICONERROR) -> None:
    """Muestra un cuadro de diálogo nativo de Windows."""
    _user32.MessageBoxW(None, texto, _TITULO, _MB_OK | icono | _MB_SETFOREGROUND)


def _usuario_de_windows() -> str:
    """Devuelve el usuario con el que se inició sesión en el equipo."""
    tamano = wintypes.DWORD(CREDUI_MAX_USERNAME_LENGTH)
    buffer = ctypes.create_unicode_buffer(tamano.value)
    if _advapi32.GetUserNameW(buffer, ctypes.byref(tamano)):
        return buffer.value
    return ""


def _empaquetar_usuario(usuario: str) -> tuple[ctypes.Array | None, int]:
    """Prepara el búfer que precarga el usuario en el diálogo nativo."""
    if not usuario:
        return None, 0
    tamano = wintypes.DWORD(0)
    # Primera llamada: solo para conocer el tamaño necesario.
    _credui.CredPackAuthenticationBufferW(
        CRED_PACK_GENERIC_CREDENTIALS, usuario, "", None, ctypes.byref(tamano)
    )
    if not tamano.value:
        return None, 0
    buffer = (ctypes.c_byte * tamano.value)()
    exito = _credui.CredPackAuthenticationBufferW(
        CRED_PACK_GENERIC_CREDENTIALS,
        usuario,
        "",
        ctypes.cast(buffer, wintypes.LPBYTE),
        ctypes.byref(tamano),
    )
    if not exito:
        return None, 0
    return buffer, tamano.value


def _desempaquetar(buffer: wintypes.LPVOID, tamano: int) -> tuple[str, str]:
    """Extrae usuario y contraseña del búfer devuelto por el diálogo."""
    cch_usuario = wintypes.DWORD(CREDUI_MAX_USERNAME_LENGTH)
    cch_dominio = wintypes.DWORD(CREDUI_MAX_DOMAIN_LENGTH)
    cch_password = wintypes.DWORD(CREDUI_MAX_PASSWORD_LENGTH)

    for _intento in range(2):
        buf_usuario = ctypes.create_unicode_buffer(cch_usuario.value)
        buf_dominio = ctypes.create_unicode_buffer(cch_dominio.value)
        buf_password = ctypes.create_unicode_buffer(cch_password.value)
        exito = _credui.CredUnPackAuthenticationBufferW(
            0,
            buffer,
            tamano,
            buf_usuario,
            ctypes.byref(cch_usuario),
            buf_dominio,
            ctypes.byref(cch_dominio),
            buf_password,
            ctypes.byref(cch_password),
        )
        if exito:
            usuario, password = buf_usuario.value, buf_password.value
            # Se limpian los búferes intermedios (especialmente la contraseña).
            ctypes.memset(buf_password, 0, ctypes.sizeof(buf_password))
            ctypes.memset(buf_usuario, 0, ctypes.sizeof(buf_usuario))
            ctypes.memset(buf_dominio, 0, ctypes.sizeof(buf_dominio))
            return usuario, password
        if ctypes.get_last_error() != _ERROR_INSUFFICIENT_BUFFER:
            break
        # Windows ya dejó en cch_* los tamaños requeridos: se reintenta.

    return "", ""


def solicitar_credenciales(
    dominio: str = DOMINIO_WINDOWS,
    error_previo: int = 0,
    usuario_previo: str = "",
) -> tuple[str, str] | None:
    """Abre el diálogo de credenciales nativo de Windows.

    Devuelve `(usuario, password)` o `None` si la persona cancela. Si
    `error_previo` es un código de error de Windows, el propio diálogo muestra
    el aviso correspondiente ("el usuario o la contraseña son incorrectos").
    """
    info = CREDUI_INFOW()
    info.cbSize = ctypes.sizeof(info)
    info.hwndParent = None
    info.pszCaptionText = _TITULO
    info.pszMessageText = (
        f"Escribe tu usuario y contraseña del dominio {dominio}."
    )
    info.hbmBanner = None

    paquete = wintypes.ULONG(0)
    salida = wintypes.LPVOID()
    salida_tam = wintypes.ULONG(0)
    guardar = wintypes.BOOL(False)

    entrada, entrada_tam = _empaquetar_usuario(usuario_previo)

    resultado = _credui.CredUIPromptForWindowsCredentialsW(
        ctypes.byref(info),
        error_previo,
        ctypes.byref(paquete),
        ctypes.cast(entrada, wintypes.LPCVOID) if entrada is not None else None,
        entrada_tam,
        ctypes.byref(salida),
        ctypes.byref(salida_tam),
        ctypes.byref(guardar),
        CREDUIWIN_GENERIC,
    )

    if resultado == _ERROR_CANCELLED:
        return None
    if resultado != 0 or not salida:
        _mostrar_mensaje(
            "No se pudo abrir el diálogo de credenciales de Windows.",
            _MB_ICONERROR,
        )
        return None

    try:
        usuario, password = _desempaquetar(salida, salida_tam.value)
    finally:
        # La contraseña queda en memoria nativa: se borra y se libera siempre.
        ctypes.memset(salida, 0, salida_tam.value)
        _ole32.CoTaskMemFree(salida)

    if not usuario and not password:
        return None
    return usuario, password


def solicitar_y_validar_credenciales(
    dominio: str = DOMINIO_WINDOWS,
    max_intentos: int = MAX_INTENTOS,
) -> tuple[str, str] | None:
    """Pide credenciales en el diálogo nativo y las valida contra el dominio.

    Devuelve `(usuario, password)` solo si el dominio confirmó la identidad.
    Devuelve `None` si la persona cancela o si se agotan los intentos.
    """
    error_previo = 0
    rechazos = 0
    max_intentos = max(1, max_intentos)
    usuario_previo = _usuario_de_windows()

    while True:
        credenciales = solicitar_credenciales(dominio, error_previo, usuario_previo)
        if credenciales is None:
            return None

        usuario = normalizar_usuario(credenciales[0])
        password = credenciales[1]
        usuario_previo = usuario

        resultado = (
            ResultadoValidacion.RECHAZADAS
            if not usuario or not password
            else validar_credenciales(usuario, password, dominio)
        )

        if resultado is ResultadoValidacion.VALIDAS:
            return usuario, password

        if resultado is ResultadoValidacion.RECHAZADAS:
            rechazos += 1
            if rechazos >= max_intentos:
                _mostrar_mensaje(
                    "Se alcanzó el número máximo de intentos.\n"
                    "La aplicación se cerrará.",
                    _MB_ICONWARNING,
                )
                return None
            # El propio diálogo de Windows mostrará el aviso de credenciales
            # incorrectas la próxima vez que se abra.
            error_previo = _ERROR_LOGON_FAILURE
            continue

        # Dominio caído, cuenta bloqueada o contraseña expirada.
        _mostrar_mensaje(MENSAJES[resultado])
        if resultado is ResultadoValidacion.DOMINIO_NO_DISPONIBLE:
            # Sin red institucional no tiene sentido reintentar.
            return None
        error_previo = 0
