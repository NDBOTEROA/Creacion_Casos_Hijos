"""Lectura y escritura de la plantilla XLSX para la carga masiva de casos hijos."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HOJA_DATOS = "Datos"
HOJA_INSTRUCCIONES = "Instrucciones"
COLUMNA_CI = "CI / ACTIVO"
COLUMNA_ASUNTO = "ASUNTO"
MAX_CI = 6
MAX_ASUNTO = 130

# Hasta dónde se extienden validaciones y filtros de la plantilla vacía.
_FILAS_PLANTILLA = 500

_RELLENO_ENCABEZADO = PatternFill("solid", fgColor="C56B45")
_FUENTE_ENCABEZADO = Font(name="Segoe UI", bold=True, color="FFFFFF", size=11)
_FUENTE_TITULO = Font(name="Segoe UI", bold=True, size=14, color="292D32")
_FUENTE_CUERPO = Font(name="Segoe UI", size=10)

_INSTRUCCIONES = [
    "Ve a la hoja Datos.",
    "Escribe un CI o activo por fila en la columna CI / ACTIVO.",
    "Escribe el asunto que debe llevar el caso hijo en la columna ASUNTO.",
    f"El CI admite máximo {MAX_CI} caracteres y el asunto máximo {MAX_ASUNTO}.",
    "No cambies los nombres de las columnas ni agregues columnas adicionales.",
    "Las filas vacías se ignoran; puedes pegar muchas filas de una sola vez.",
    "El caso padre y el tipo de caso se eligen en la aplicación, no aquí.",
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
    return str(valor).strip()


def crear_plantilla(ruta: str | Path) -> Path:
    """Escribe la plantilla base en `ruta` y devuelve la ruta final."""
    destino = Path(ruta)
    libro = Workbook()

    datos = libro.active
    assert datos is not None
    datos.title = HOJA_DATOS
    datos.append([COLUMNA_CI, COLUMNA_ASUNTO])
    for celda in datos[1]:
        celda.fill = _RELLENO_ENCABEZADO
        celda.font = _FUENTE_ENCABEZADO
        celda.alignment = Alignment(horizontal="left", vertical="center")
    datos.row_dimensions[1].height = 22
    datos.column_dimensions["A"].width = 18
    datos.column_dimensions["B"].width = 72
    datos.freeze_panes = "A2"
    datos.auto_filter.ref = f"A1:B{_FILAS_PLANTILLA}"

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
        validacion.add(f"{columna}2:{columna}{_FILAS_PLANTILLA}")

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

    libro.save(destino)
    return destino


def leer_casos_desde_excel(ruta: str | Path) -> list[tuple[str, str]]:
    """Devuelve los pares (ci, asunto) de la hoja Datos.

    Lanza `ErrorPlantilla` con el detalle por fila si algún registro es inválido,
    de modo que la carga se cancele completa en vez de entrar a medias.
    """
    libro = load_workbook(Path(ruta), read_only=True, data_only=True)
    try:
        if HOJA_DATOS not in libro.sheetnames:
            raise ErrorPlantilla(
                [f"El archivo no tiene la hoja «{HOJA_DATOS}». Usa la plantilla oficial."]
            )
        hoja = libro[HOJA_DATOS]
        filas = hoja.iter_rows(values_only=True)

        encabezado = next(filas, None)
        if encabezado is None:
            raise ErrorPlantilla(["La hoja Datos está vacía."])

        titulos = [_texto(celda).casefold() for celda in encabezado]
        try:
            col_ci = titulos.index(COLUMNA_CI.casefold())
            col_asunto = titulos.index(COLUMNA_ASUNTO.casefold())
        except ValueError:
            raise ErrorPlantilla(
                [f"Faltan las columnas «{COLUMNA_CI}» y «{COLUMNA_ASUNTO}» en la hoja Datos."]
            ) from None

        casos: list[tuple[str, str]] = []
        errores: list[str] = []
        for numero_fila, celdas in enumerate(filas, start=2):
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
        return casos
    finally:
        libro.close()
