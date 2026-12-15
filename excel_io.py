"""Lectura y escritura de la plantilla XLSX para la carga masiva de casos hijos."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Sequence
from zipfile import BadZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.datavalidation import DataValidation

HOJA_DATOS = "Datos"
HOJA_INSTRUCCIONES = "Instrucciones"
COLUMNA_CI = "CI / ACTIVO"
COLUMNA_ASUNTO = "ASUNTO"
ETIQUETA_CASO_PADRE = "CASO PADRE"
MAX_CI = 6
MAX_ASUNTO = 130

# Hasta dónde se extienden validaciones y filtros de la plantilla vacía.
_FILAS_PLANTILLA = 500
# Bloque superior: A1 lleva la etiqueta y B1 el número del caso padre.
_FILA_CASO_PADRE = 1
_FILA_ENCABEZADO = 3
_PRIMERA_FILA_DATOS = _FILA_ENCABEZADO + 1
_ULTIMA_FILA = _PRIMERA_FILA_DATOS + _FILAS_PLANTILLA - 1
# Hasta qué fila se busca el encabezado al leer, para seguir aceptando
# plantillas antiguas que lo tenían en la fila 1.
_LIMITE_BUSQUEDA_ENCABEZADO = 15

_RELLENO_ENCABEZADO = PatternFill("solid", fgColor="C56B45")
_RELLENO_CASO_PADRE = PatternFill("solid", fgColor="F8EDE6")
_FUENTE_ENCABEZADO = Font(name="Segoe UI", bold=True, color="FFFFFF", size=11)
_FUENTE_TITULO = Font(name="Segoe UI", bold=True, size=14, color="292D32")
_FUENTE_CUERPO = Font(name="Segoe UI", size=10)
_FUENTE_CASO_PADRE = Font(name="Segoe UI", bold=True, size=11, color="A94F2E")
_FUENTE_PISTA = Font(name="Segoe UI", size=9, italic=True, color="77736C")

_INSTRUCCIONES = [
    "Ve a la hoja Datos.",
    f"En la celda B1 («{ETIQUETA_CASO_PADRE}») escribe el número del caso padre; "
    "la aplicación lo carga solo al subir el archivo.",
    "El caso padre admite el número (por ejemplo 123456) o el código completo "
    "(por ejemplo RF-2024-1-123). Puedes dejarlo vacío y escribirlo en la aplicación.",
    "Escribe un CI o activo por fila en la columna CI / ACTIVO.",
    "Escribe el asunto que debe llevar el caso hijo en la columna ASUNTO.",
    f"El CI admite máximo {MAX_CI} caracteres y el asunto máximo {MAX_ASUNTO}.",
    "No cambies los nombres de las columnas ni agregues columnas adicionales.",
    "Las filas vacías se ignoran; puedes pegar muchas filas de una sola vez.",
    "El tipo de caso (Requerimiento o Incidente) se elige en la aplicación, no aquí.",
    "Guarda el archivo como XLSX y cárgalo desde la aplicación.",
]


class ErrorPlantilla(Exception):
    """Agrupa los problemas encontrados al leer la plantilla."""

    def __init__(self, errores: list[str]) -> None:
        self.errores = errores
        super().__init__("\n".join(errores))


def _texto(valor: Any) -> str:
    """Convierte una celda a texto sin notación científica ni decimales falsos."""
    if valor is None or isinstance(valor, bool):
        return ""
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, float):
        try:
            return format(Decimal(str(valor)).normalize(), "f")
        except InvalidOperation:
            return str(valor).strip()
    # Colapsa saltos de línea y espacios repetidos que suelen venir al pegar
    # desde Excel; así el asunto y el CI quedan limpios antes de validarlos.
    return " ".join(str(valor).split())


def crear_plantilla(ruta: str | Path) -> Path:
    """Escribe la plantilla base en `ruta` y devuelve la ruta final."""
    destino = Path(ruta)
    libro = Workbook()

    datos = libro.active
    assert datos is not None
    datos.title = HOJA_DATOS

    # Bloque del caso padre, encima de la tabla.
    celda_etiqueta = datos.cell(row=_FILA_CASO_PADRE, column=1, value=ETIQUETA_CASO_PADRE)
    celda_etiqueta.fill = _RELLENO_ENCABEZADO
    celda_etiqueta.font = _FUENTE_ENCABEZADO
    celda_etiqueta.alignment = Alignment(horizontal="left", vertical="center")
    celda_valor = datos.cell(row=_FILA_CASO_PADRE, column=2)
    celda_valor.fill = _RELLENO_CASO_PADRE
    celda_valor.font = _FUENTE_CASO_PADRE
    celda_valor.alignment = Alignment(horizontal="left", vertical="center")
    # Formato texto: evita que Excel convierta el número a notación científica.
    celda_valor.number_format = "@"
    celda_pista = datos.cell(
        row=_FILA_CASO_PADRE,
        column=3,
        value="Opcional. Si lo escribes aquí, la aplicación lo carga sola.",
    )
    celda_pista.font = _FUENTE_PISTA
    datos.row_dimensions[_FILA_CASO_PADRE].height = 22
    datos.row_dimensions[_FILA_CASO_PADRE + 1].height = 8

    encabezados = ((1, COLUMNA_CI), (2, COLUMNA_ASUNTO))
    for columna, titulo in encabezados:
        celda = datos.cell(row=_FILA_ENCABEZADO, column=columna, value=titulo)
        celda.fill = _RELLENO_ENCABEZADO
        celda.font = _FUENTE_ENCABEZADO
        celda.alignment = Alignment(horizontal="left", vertical="center")
    datos.row_dimensions[_FILA_ENCABEZADO].height = 22
    datos.column_dimensions["A"].width = 18
    datos.column_dimensions["B"].width = 72
    datos.freeze_panes = f"A{_PRIMERA_FILA_DATOS}"
    datos.auto_filter.ref = f"A{_FILA_ENCABEZADO}:B{_ULTIMA_FILA}"

    for columna, maximo, etiqueta in (
        ("A", MAX_CI, "El CI o activo"),
        ("B", MAX_ASUNTO, "El asunto"),
    ):
        validacion = DataValidation(
            type="textLength",
            operator="lessThanOrEqual",
            formula1=str(maximo),
            allow_blank=True,
            showErrorMessage=True,
        )
        validacion.errorTitle = "Texto demasiado largo"
        validacion.error = f"{etiqueta} admite máximo {maximo} caracteres."
        datos.add_data_validation(validacion)
        validacion.add(f"{columna}{_PRIMERA_FILA_DATOS}:{columna}{_ULTIMA_FILA}")

    instrucciones = libro.create_sheet(HOJA_INSTRUCCIONES)
    instrucciones.column_dimensions["A"].width = 8
    instrucciones.column_dimensions["B"].width = 90
    instrucciones["A1"] = "Plantilla para crear casos hijos"
    instrucciones["A1"].font = _FUENTE_TITULO
    instrucciones["A3"] = "Paso"
    instrucciones["B3"] = "Instrucción"
    for celda in (instrucciones["A3"], instrucciones["B3"]):
        celda.fill = _RELLENO_ENCABEZADO
        celda.font = _FUENTE_ENCABEZADO
    for numero, texto in enumerate(_INSTRUCCIONES, start=1):
        instrucciones.cell(row=3 + numero, column=1, value=numero).font = _FUENTE_CUERPO
        celda_texto = instrucciones.cell(row=3 + numero, column=2, value=texto)
        celda_texto.font = _FUENTE_CUERPO
        celda_texto.alignment = Alignment(wrap_text=True, vertical="top")

    destino.parent.mkdir(parents=True, exist_ok=True)
    libro.save(destino)
    return destino


_ETIQUETAS_ESTADO = {
    "pendiente": "Pendiente",
    "procesando": "Procesando",
    "completado": "Completado",
    "fallido": "Fallido",
    "cancelado": "Cancelado",
}


def exportar_resultados(
    ruta: str | Path,
    tipo_caso: str,
    caso_padre: str,
    registros: Sequence[tuple[str, str, str]],
    fecha: datetime | None = None,
) -> Path:
    """Guarda en Excel el resultado de cada registro de una ejecución."""
    destino = Path(ruta)
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Resultados"

    hoja["A1"] = "Resultados de creación de casos hijos"
    hoja["A1"].font = _FUENTE_TITULO
    hoja["A3"] = "Tipo de caso:"
    hoja["B3"] = tipo_caso
    hoja["A4"] = "Caso padre:"
    hoja["B4"] = caso_padre
    hoja["A5"] = "Generado:"
    hoja["B5"] = (fecha or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    for celda in ("A3", "A4", "A5"):
        hoja[celda].font = _FUENTE_CASO_PADRE

    encabezados = ("#", COLUMNA_CI, COLUMNA_ASUNTO, "ESTADO")
    fila_encabezado = 7
    for columna, titulo in enumerate(encabezados, start=1):
        celda = hoja.cell(row=fila_encabezado, column=columna, value=titulo)
        celda.fill = _RELLENO_ENCABEZADO
        celda.font = _FUENTE_ENCABEZADO
        celda.alignment = Alignment(horizontal="left", vertical="center")
    hoja.row_dimensions[fila_encabezado].height = 22
    hoja.column_dimensions["A"].width = 8
    hoja.column_dimensions["B"].width = 18
    hoja.column_dimensions["C"].width = 72
    hoja.column_dimensions["D"].width = 18
    hoja.freeze_panes = f"A{fila_encabezado + 1}"

    for numero, (ci, asunto, estado) in enumerate(registros, start=1):
        fila = fila_encabezado + numero
        valores = (
            numero,
            ci,
            asunto,
            _ETIQUETAS_ESTADO.get(str(estado).lower(), str(estado)),
        )
        for columna, valor in enumerate(valores, start=1):
            celda = hoja.cell(row=fila, column=columna, value=valor)
            celda.font = _FUENTE_CUERPO
            celda.alignment = Alignment(vertical="center")

    if registros:
        hoja.auto_filter.ref = (
            f"A{fila_encabezado}:D{fila_encabezado + len(registros)}"
        )
    destino.parent.mkdir(parents=True, exist_ok=True)
    libro.save(destino)
    return destino


def _buscar_caso_padre(filas_previas: list[tuple]) -> str:
    """Toma el valor de la celda contigua a la etiqueta «CASO PADRE».

    Solo mira la celda de al lado: si se recorriera toda la fila, el texto de
    ayuda que acompaña a la etiqueta se confundiría con el caso padre.
    """
    etiqueta = ETIQUETA_CASO_PADRE.casefold()
    for celdas in filas_previas:
        for posicion, celda in enumerate(celdas):
            if _texto(celda).casefold().rstrip(":").strip() != etiqueta:
                continue
            if posicion + 1 < len(celdas):
                return _texto(celdas[posicion + 1])
            return ""
    return ""


def leer_casos_desde_excel(ruta: str | Path) -> tuple[str, list[tuple[str, str]]]:
    """Devuelve (caso_padre, [(ci, asunto), ...]) de la hoja Datos.

    `caso_padre` es el texto crudo de la celda, o "" si la plantilla no lo trae;
    quien llama decide si es válido. Lanza `ErrorPlantilla` con el detalle por
    fila si algún registro es inválido, de modo que la carga se cancele completa
    en vez de entrar a medias.
    """
    try:
        libro = load_workbook(Path(ruta), read_only=True, data_only=True)
    except FileNotFoundError as error:
        raise ErrorPlantilla(
            ["No se encontró el archivo seleccionado. Verifica que siga en esa carpeta."]
        ) from error
    except PermissionError as error:
        raise ErrorPlantilla(
            ["No se pudo abrir el archivo. Ciérralo en Excel e inténtalo de nuevo."]
        ) from error
    except (BadZipFile, InvalidFileException, OSError, ValueError) as error:
        raise ErrorPlantilla(
            [
                "No se pudo abrir el archivo. Asegúrate de que sea un libro "
                ".xlsx válido y que no esté dañado."
            ]
        ) from error
    try:
        if HOJA_DATOS not in libro.sheetnames:
            raise ErrorPlantilla(
                [f"El archivo no tiene la hoja «{HOJA_DATOS}». Usa la plantilla oficial."]
            )
        hoja = libro[HOJA_DATOS]
        filas = hoja.iter_rows(values_only=True)

        # El encabezado se busca en las primeras filas en vez de darlo por hecho
        # en la 1: así siguen sirviendo las plantillas anteriores al caso padre.
        titulos: list[str] = []
        fila_encabezado = 0
        filas_previas: list[tuple] = []
        for numero_fila, celdas in enumerate(filas, start=1):
            posibles = [_texto(celda).casefold() for celda in celdas]
            if COLUMNA_CI.casefold() in posibles and COLUMNA_ASUNTO.casefold() in posibles:
                titulos = posibles
                fila_encabezado = numero_fila
                break
            filas_previas.append(celdas)
            if numero_fila >= _LIMITE_BUSQUEDA_ENCABEZADO:
                break

        if not titulos:
            if not filas_previas:
                raise ErrorPlantilla(["La hoja Datos está vacía."])
            raise ErrorPlantilla(
                [f"Faltan las columnas «{COLUMNA_CI}» y «{COLUMNA_ASUNTO}» en la hoja Datos."]
            )

        caso_padre = _buscar_caso_padre(filas_previas)
        col_ci = titulos.index(COLUMNA_CI.casefold())
        col_asunto = titulos.index(COLUMNA_ASUNTO.casefold())

        casos: list[tuple[str, str]] = []
        errores: list[str] = []
        for numero_fila, celdas in enumerate(filas, start=fila_encabezado + 1):
            ci = _texto(celdas[col_ci]) if col_ci < len(celdas) else ""
            asunto = _texto(celdas[col_asunto]) if col_asunto < len(celdas) else ""
            if not ci and not asunto:
                continue
            if not ci:
                errores.append(f"Fila {numero_fila}: el CI o activo está vacío.")
            elif len(ci) > MAX_CI:
                errores.append(
                    f"Fila {numero_fila}: el CI «{ci}» supera los {MAX_CI} caracteres."
                )
            if not asunto:
                errores.append(f"Fila {numero_fila}: el asunto está vacío.")
            elif len(asunto) > MAX_ASUNTO:
                errores.append(
                    f"Fila {numero_fila}: el asunto supera los {MAX_ASUNTO} caracteres."
                )
            casos.append((ci, asunto))

        if errores:
            raise ErrorPlantilla(errores)
        if not casos:
            raise ErrorPlantilla(["La hoja Datos no tiene registros para cargar."])
        return caso_padre, casos
    finally:
        libro.close()
