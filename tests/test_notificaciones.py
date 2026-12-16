import unittest
from unittest import mock

import notificaciones


class NotificacionTextoTests(unittest.TestCase):
    def test_resumen_exitoso(self):
        titulo, mensaje = notificaciones.texto_resumen_notificacion(
            True,
            {"total": 3, "completados": 3, "fallidos": 0, "pendientes": 0},
        )
        self.assertIn("Lote completado", titulo)
        self.assertIn("3 de 3", mensaje)

    def test_resumen_con_novedades_y_cancelacion(self):
        titulo, mensaje = notificaciones.texto_resumen_notificacion(
            False,
            {
                "total": 5,
                "completados": 2,
                "fallidos": 1,
                "pendientes": 1,
                "cancelados": 1,
                "cancelada_por_usuario": True,
            },
        )
        self.assertIn("novedades", titulo)
        self.assertIn("Completados: 2 de 5", mensaje)
        self.assertIn("Fallidos: 1", mensaje)
        self.assertIn("Pendientes: 1", mensaje)
        self.assertIn("Cancelado por el usuario", mensaje)

    def test_resumen_sin_datos(self):
        titulo, mensaje = notificaciones.texto_resumen_notificacion(False, None)
        self.assertIn("novedades", titulo)
        self.assertIn("Completados: 0 de 0", mensaje)

    def test_no_intenta_notificar_fuera_de_windows(self):
        with mock.patch.object(notificaciones.os, "name", "posix"):
            self.assertFalse(
                notificaciones.mostrar_notificacion(object(), "T", "M")
            )


if __name__ == "__main__":
    unittest.main()
