import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook

import actualizaciones
import preferencias
import ventanas
from actualizaciones import (
    Actualizacion,
    ErrorActualizacion,
    descargar_actualizacion,
    hay_version_nueva,
    obtener_ultima_actualizacion,
    parsear_version,
)
from excel_io import exportar_resultados
from ui_components import calcular_scroll_para_fila


class VentanasTests(unittest.TestCase):
    def test_geometria_mitad_izquierda_y_derecha(self):
        area = (0, 0, 1920, 1040)
        self.assertEqual(ventanas.geometria_mitad("izquierda", area), (0, 0, 960, 1040))
        self.assertEqual(ventanas.geometria_mitad("derecha", area), (960, 0, 960, 1040))

    def test_geometria_respeta_origen_y_ancho_impar(self):
        area = (100, 50, 1801, 900)
        self.assertEqual(ventanas.geometria_mitad("izquierda", area), (100, 50, 850, 850))
        self.assertEqual(ventanas.geometria_mitad("derecha", area), (950, 50, 851, 850))

    def test_lado_invalido(self):
        with self.assertRaises(ValueError):
            ventanas.geometria_mitad("arriba", (0, 0, 1920, 1040))

    def test_argumentos_chrome_sin_area_no_rompen(self):
        with mock.patch.object(ventanas, "area_de_trabajo", return_value=None):
            self.assertEqual(ventanas.argumentos_ventana_chrome("izquierda"), [])

    def test_ubicar_driver_en_zona_respeta_minimizado(self):
        driver = mock.Mock()
        driver.execute_script.return_value = "visible"
        with mock.patch.object(
            ventanas, "geometria_mitad", return_value=(0, 0, 960, 1040)
        ):
            self.assertTrue(ventanas.ubicar_driver_en_zona(driver, "izquierda"))
        driver.set_window_rect.assert_called_once_with(x=0, y=0, width=960, height=1040)

        driver2 = mock.Mock()
        driver2.execute_script.return_value = "hidden"
        with mock.patch.object(
            ventanas, "geometria_mitad", return_value=(0, 0, 960, 1040)
        ):
            self.assertFalse(ventanas.ubicar_driver_en_zona(driver2, "izquierda"))
        driver2.set_window_rect.assert_not_called()

    def test_ubicar_driver_en_zona_maneja_error_del_driver(self):
        driver = mock.Mock()
        driver.execute_script.return_value = "visible"
        driver.set_window_rect.side_effect = RuntimeError("sin ventana")
        with mock.patch.object(
            ventanas, "geometria_mitad", return_value=(0, 0, 960, 1040)
        ):
            self.assertFalse(ventanas.ubicar_driver_en_zona(driver, "izquierda"))


class PreferenciasTests(unittest.TestCase):
    def test_carga_valores_por_defecto_si_no_hay_archivo(self):
        with tempfile.TemporaryDirectory() as carpeta:
            with mock.patch.object(
                preferencias,
                "ruta_datos",
                side_effect=lambda nombre: Path(carpeta) / nombre,
            ):
                datos = preferencias.cargar_preferencias()
        self.assertEqual(datos, preferencias.PREFERENCIAS_POR_DEFECTO)

    def test_guarda_y_recupera_preferencias(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = lambda nombre: Path(carpeta) / nombre
            with mock.patch.object(preferencias, "ruta_datos", side_effect=ruta):
                self.assertTrue(
                    preferencias.guardar_preferencias(
                        {"tipo": "Incidente", "ultima_carpeta": carpeta}
                    )
                )
                datos = preferencias.cargar_preferencias()
        self.assertEqual(datos["tipo"], "Incidente")
        self.assertEqual(datos["ultima_carpeta"], carpeta)

    def test_ignora_tipo_invalido_y_archivo_corrupto(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = lambda nombre: Path(carpeta) / nombre
            with mock.patch.object(preferencias, "ruta_datos", side_effect=ruta):
                self.assertTrue(
                    preferencias.guardar_preferencias({"tipo": "Otro"})
                )
                self.assertEqual(
                    preferencias.cargar_preferencias()["tipo"], "Requerimiento"
                )
                (Path(carpeta) / "preferencias.json").write_text(
                    "{no es json", encoding="utf-8"
                )
                self.assertEqual(
                    preferencias.cargar_preferencias()["tipo"], "Requerimiento"
                )

    def test_carpeta_inicial_solo_si_existe(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = lambda nombre: Path(carpeta) / nombre
            with mock.patch.object(preferencias, "ruta_datos", side_effect=ruta):
                self.assertEqual(preferencias.carpeta_inicial(), "")
                preferencias.guardar_preferencias({"ultima_carpeta": carpeta})
                self.assertEqual(preferencias.carpeta_inicial(), carpeta)
                preferencias.guardar_preferencias(
                    {"ultima_carpeta": str(Path(carpeta) / "no-existe")}
                )
                self.assertEqual(preferencias.carpeta_inicial(), "")


class RespuestaFalsa:
    def __init__(self, contenido: bytes):
        self._stream = io.BytesIO(contenido)
        self.headers = {"Content-Length": str(len(contenido))}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, cantidad=-1):
        return self._stream.read(cantidad)


class ActualizacionesTests(unittest.TestCase):
    def test_parseo_y_comparacion_de_versiones(self):
        self.assertEqual(parsear_version("v1.3.0"), (1, 3, 0))
        self.assertEqual(parsear_version("1.3"), (1, 3))
        self.assertTrue(hay_version_nueva("1.2.0", "v1.3.0"))
        self.assertTrue(hay_version_nueva("1.2.0", "1.2.1"))
        self.assertFalse(hay_version_nueva("1.2.0", "1.2.0"))
        self.assertFalse(hay_version_nueva("1.3.0", "1.2.9"))
        self.assertFalse(hay_version_nueva("1.2.0", "sin-version"))

    def test_consulta_release_con_instalador_nuevo(self):
        datos = {
            "tag_name": "v1.3.0",
            "html_url": "https://github.com/ejemplo/release",
            "body": "Novedades",
            "assets": [
                {"name": "AutoCase-linux-x86_64", "browser_download_url": "https://x/linux"},
                {
                    "name": "AutoCase-Setup-1.3.0.exe",
                    "browser_download_url": "https://x/setup.exe",
                },
            ],
        }
        with mock.patch.object(actualizaciones, "VERSION", "1.2.0"), mock.patch.object(
            actualizaciones.urllib.request,
            "urlopen",
            return_value=RespuestaFalsa(json.dumps(datos).encode("utf-8")),
        ):
            info = obtener_ultima_actualizacion("https://api/ejemplo")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.3.0")
        self.assertEqual(info.url_instalador, "https://x/setup.exe")

    def test_consulta_devuelve_none_si_ya_esta_actualizado(self):
        datos = {
            "tag_name": "v1.2.0",
            "assets": [
                {
                    "name": "AutoCase-Setup-1.2.0.exe",
                    "browser_download_url": "https://x/setup.exe",
                }
            ],
        }
        with mock.patch.object(actualizaciones, "VERSION", "1.2.0"), mock.patch.object(
            actualizaciones.urllib.request,
            "urlopen",
            return_value=RespuestaFalsa(json.dumps(datos).encode("utf-8")),
        ):
            self.assertIsNone(obtener_ultima_actualizacion("https://api/ejemplo"))

    def test_consulta_sin_instalador_windows_devuelve_none(self):
        datos = {
            "tag_name": "v9.0.0",
            "assets": [
                {"name": "AutoCase-linux.tar.gz", "browser_download_url": "https://x/linux"}
            ],
        }
        with mock.patch.object(actualizaciones, "VERSION", "1.2.0"), mock.patch.object(
            actualizaciones.urllib.request,
            "urlopen",
            return_value=RespuestaFalsa(json.dumps(datos).encode("utf-8")),
        ):
            self.assertIsNone(obtener_ultima_actualizacion("https://api/ejemplo"))

    def test_consulta_reporta_error_de_red(self):
        with mock.patch.object(
            actualizaciones.urllib.request,
            "urlopen",
            side_effect=OSError("sin conexión"),
        ):
            with self.assertRaises(ErrorActualizacion):
                obtener_ultima_actualizacion("https://api/ejemplo")

    def test_descarga_instalador_a_temporal(self):
        info = Actualizacion(
            version="1.3.0",
            url_instalador="https://x/setup.exe",
            url_release="",
        )
        progreso = []
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / "setup.exe"
            with mock.patch.object(
                actualizaciones.urllib.request,
                "urlopen",
                return_value=RespuestaFalsa(b"contenido"),
            ):
                ruta = descargar_actualizacion(
                    info,
                    progreso=lambda d, t: progreso.append((d, t)),
                    destino=destino,
                )
            self.assertEqual(ruta, destino)
            self.assertEqual(destino.read_bytes(), b"contenido")
        self.assertEqual(progreso[-1], (9, 9))


class ExportarResultadosTests(unittest.TestCase):
    def test_exporta_xlsx_con_estados_legibles(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / "resultados.xlsx"
            exportar_resultados(
                destino,
                "Requerimiento",
                "12345",
                [
                    ("74022", "Asunto uno", "completado"),
                    ("74023", "Asunto dos", "fallido"),
                ],
            )
            self.assertTrue(destino.exists())
            libro = load_workbook(destino)
            hoja = libro["Resultados"]
            self.assertEqual(hoja["B3"].value, "Requerimiento")
            self.assertEqual(hoja["B4"].value, "12345")
            self.assertEqual(hoja["A8"].value, 1)
            self.assertEqual(hoja["B8"].value, "74022")
            self.assertEqual(hoja["D8"].value, "Completado")
            self.assertEqual(hoja["D9"].value, "Fallido")
            self.assertEqual(hoja.auto_filter.ref, "A7:D9")


class ScrollTests(unittest.TestCase):
    def test_no_desplaza_si_la_fila_ya_esta_visible(self):
        self.assertIsNone(
            calcular_scroll_para_fila(
                y_fila=100,
                alto_fila=40,
                scroll_actual=50,
                alto_visible=300,
                alto_contenido=1000,
            )
        )

    def test_desplaza_hacia_fila_inferior_oculta(self):
        fraccion = calcular_scroll_para_fila(
            y_fila=700,
            alto_fila=40,
            scroll_actual=0,
            alto_visible=300,
            alto_contenido=1000,
        )
        self.assertIsNotNone(fraccion)
        self.assertGreater(fraccion, 0)
        self.assertLessEqual(fraccion, 0.7)

    def test_desplaza_hacia_fila_superior_oculta(self):
        fraccion = calcular_scroll_para_fila(
            y_fila=0,
            alto_fila=40,
            scroll_actual=500,
            alto_visible=300,
            alto_contenido=1000,
        )
        self.assertEqual(fraccion, 0.0)

    def test_no_desplaza_si_todo_cabe(self):
        self.assertIsNone(
            calcular_scroll_para_fila(
                y_fila=100,
                alto_fila=40,
                scroll_actual=0,
                alto_visible=500,
                alto_contenido=400,
            )
        )


if __name__ == "__main__":
    unittest.main()
