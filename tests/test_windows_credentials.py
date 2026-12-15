import unittest

try:
    import windows_credentials as wc
except (AttributeError, OSError):  # pragma: no cover - solo aplica fuera de Windows
    wc = None


@unittest.skipIf(wc is None, "Requiere las APIs nativas de Windows")
class CredencialesWindowsTests(unittest.TestCase):
    def test_normaliza_formatos_de_usuario(self):
        for valor in ("ndboteroa", "CINFO\\ndboteroa", "ndboteroa@eafit.edu.co"):
            self.assertEqual(wc.normalizar_usuario(valor), "ndboteroa")
        self.assertEqual(wc.normalizar_usuario("  CINFO/ndboteroa  "), "ndboteroa")
        self.assertEqual(wc.normalizar_usuario(""), "")

    def test_clasifica_codigos_de_error_relevantes(self):
        self.assertEqual(wc._clasificar_error(wc._ERROR_LOGON_FAILURE), wc.ResultadoValidacion.RECHAZADAS)
        self.assertEqual(
            wc._clasificar_error(wc._ERROR_NO_LOGON_SERVERS),
            wc.ResultadoValidacion.DOMINIO_NO_DISPONIBLE,
        )
        self.assertEqual(
            wc._clasificar_error(wc._ERROR_ACCOUNT_LOCKED_OUT),
            wc.ResultadoValidacion.CUENTA_BLOQUEADA,
        )
        self.assertEqual(
            wc._clasificar_error(wc._ERROR_PASSWORD_EXPIRED),
            wc.ResultadoValidacion.PASSWORD_EXPIRADA,
        )
        self.assertEqual(wc._clasificar_error(999999), wc.ResultadoValidacion.ERROR_DEL_SISTEMA)

    def test_validacion_rechaza_campos_vacios_sin_llamar_al_dominio(self):
        self.assertEqual(
            wc.validar_credenciales("", "clave"),
            wc.ResultadoValidacion.RECHAZADAS,
        )
        self.assertEqual(
            wc.validar_credenciales("usuario", ""),
            wc.ResultadoValidacion.RECHAZADAS,
        )

    def test_todos_los_resultados_de_error_tienen_mensaje(self):
        for resultado in wc.ResultadoValidacion:
            if resultado is wc.ResultadoValidacion.VALIDAS:
                continue
            self.assertIn(resultado, wc.MENSAJES)
            self.assertTrue(wc.MENSAJES[resultado].strip())


if __name__ == "__main__":
    unittest.main()
