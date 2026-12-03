import base64
import json
import os
import unittest
from unittest.mock import patch

from backend.api import email_service


RECORD = {
    "codigo": "AQ-20261123-ABC123",
    "nombre_completo": "Carlos Mendoza Silva",
    "email": "carlos.mendoza@correo.demo",
    "rut": "18.456.789-K",
    "cargo": "Operario de Centro de Cultivo",
    "familia_cargo": "Operativo",
    "centro_trabajo": "Centro Melinka 04",
    "localidad": "Melinka",
    "area": "Centro de cultivo",
    "turno": "14x14",
    "fecha_informe": "2026-11-30",
    "analista": "Benjamín Reclutador",
    "correo_analista": "aquachileduoc@gmail.com",
    "cv_nombre": "CV_Carlos.pdf",
}

CONFIG = ("re_test", "AquaChile <onboarding@resend.dev>")


class ResendNotificationTests(unittest.TestCase):
    def test_sin_api_key_no_intenta_enviar(self):
        with patch.dict(os.environ, {"RESEND_API_KEY": "", "RESEND_FROM": ""}):
            with patch.object(email_service, "_send_email") as send:
                result = email_service.send_application_notifications(RECORD, b"cv")

        self.assertEqual(result["estado"], "no_configurado")
        send.assert_not_called()

    def test_envia_candidato_y_analista_con_adjunto(self):
        with patch.dict(os.environ, {"RESEND_API_KEY": "re_test", "RESEND_FROM": CONFIG[1]}):
            with patch.object(email_service, "_send_email") as send:
                result = email_service.send_application_notifications(RECORD, b"contenido cv", "application/pdf")

        self.assertEqual(result["estado"], "enviado")
        self.assertTrue(result["candidato"])
        self.assertTrue(result["analista"])
        self.assertEqual(send.call_count, 2)

        candidate = send.call_args_list[0].args
        analyst = send.call_args_list[1].args
        self.assertEqual(candidate[1], RECORD["email"])
        self.assertIsNone(candidate[5])
        self.assertIn(RECORD["nombre_completo"], candidate[3])
        self.assertEqual(analyst[1], RECORD["correo_analista"])
        self.assertEqual(analyst[5], ("CV_Carlos.pdf", "application/pdf", b"contenido cv"))

    def test_fallo_de_envio_no_se_reporta_como_enviado(self):
        with patch.dict(os.environ, {"RESEND_API_KEY": "re_test", "RESEND_FROM": CONFIG[1]}):
            with patch.object(email_service, "_send_email", side_effect=OSError("403 Forbidden")):
                result = email_service.send_application_notifications(RECORD, b"cv")

        self.assertEqual(result["estado"], "fallido")
        self.assertFalse(result["candidato"])
        self.assertFalse(result["analista"])

    def test_un_envio_fallido_se_reporta_como_parcial(self):
        with patch.dict(os.environ, {"RESEND_API_KEY": "re_test", "RESEND_FROM": CONFIG[1]}):
            with patch.object(email_service, "_send_email", side_effect=[OSError("403"), None]):
                result = email_service.send_application_notifications(RECORD, b"cv")

        self.assertEqual(result["estado"], "parcial")
        self.assertFalse(result["candidato"])
        self.assertTrue(result["analista"])

    def test_sin_correo_de_analista_solo_envia_al_candidato(self):
        record = {**RECORD, "correo_analista": ""}
        with patch.dict(os.environ, {"RESEND_API_KEY": "re_test", "RESEND_FROM": CONFIG[1]}):
            with patch.object(email_service, "_send_email") as send:
                result = email_service.send_application_notifications(record, b"cv")

        self.assertEqual(result["estado"], "enviado")
        self.assertTrue(result["candidato"])
        self.assertFalse(result["analista"])
        send.assert_called_once()

    def test_payload_resend_incluye_adjunto_en_base64(self):
        with patch.dict(os.environ, {"RESEND_TIMEOUT_SECONDS": "10"}):
            with patch.object(email_service.urllib.request, "urlopen") as urlopen:
                email_service._send_email(
                    CONFIG,
                    "destino@demo.com",
                    "Asunto de prueba",
                    "<p>Hola</p>",
                    "Hola",
                    ("CV.pdf", "application/pdf", b"contenido cv"),
                )

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.get_header("Authorization"), "Bearer re_test")
        self.assertEqual(request.get_header("User-agent"), email_service.RESEND_USER_AGENT)
        self.assertEqual(payload["from"], CONFIG[1])
        self.assertEqual(payload["to"], ["destino@demo.com"])
        self.assertEqual(payload["subject"], "Asunto de prueba")
        self.assertEqual(payload["attachments"][0]["filename"], "CV.pdf")
        self.assertEqual(payload["attachments"][0]["content_type"], "application/pdf")
        self.assertEqual(
            payload["attachments"][0]["content"],
            base64.b64encode(b"contenido cv").decode("ascii"),
        )

    def test_http_error_de_resend_se_convierte_en_error_con_detalle(self):
        error = email_service.urllib.error.HTTPError(
            email_service.RESEND_API_URL, 403, "Forbidden", {}, None
        )
        error.read = lambda: b'{"message":"dominio no verificado"}'
        with patch.dict(os.environ, {"RESEND_TIMEOUT_SECONDS": "10"}):
            with patch.object(email_service.urllib.request, "urlopen", side_effect=error):
                with self.assertRaisesRegex(OSError, "403.*dominio no verificado"):
                    email_service._send_email(CONFIG, "a@example.test", "Prueba", "<p>ok</p>", "ok")


class ResendTestNotificationTests(unittest.TestCase):
    def test_sin_configuracion_no_intenta_enviar_correo_de_prueba(self):
        with patch.dict(os.environ, {"RESEND_API_KEY": "", "RESEND_FROM": "", "CORREO_PRUEBA": ""}):
            with patch.object(email_service, "_send_email") as send:
                result = email_service.send_test_notification()

        self.assertEqual(result["estado"], "no_configurado")
        send.assert_not_called()

    def test_envia_correo_de_prueba_al_destinatario_configurado(self):
        entorno = {
            "RESEND_API_KEY": "re_test",
            "RESEND_FROM": CONFIG[1],
            "CORREO_PRUEBA": "aquachileduoc@gmail.com",
        }
        with patch.dict(os.environ, entorno):
            with patch.object(email_service, "_send_email") as send:
                result = email_service.send_test_notification()

        self.assertEqual(result["estado"], "enviado")
        self.assertEqual(result["destinatario"], "aquachileduoc@gmail.com")
        self.assertEqual(send.call_args.args[1], "aquachileduoc@gmail.com")
        self.assertIn("Carlos Mendoza Silva", send.call_args.args[3])

    def test_sin_destinatario_no_intenta_enviar(self):
        entorno = {
            "RESEND_API_KEY": "re_test",
            "RESEND_FROM": CONFIG[1],
            "CORREO_PRUEBA": "",
        }
        with patch.dict(os.environ, entorno):
            with patch.object(email_service, "_send_email") as send:
                result = email_service.send_test_notification()

        self.assertEqual(result["estado"], "sin_destinatario")
        send.assert_not_called()

    def test_fallo_del_correo_de_prueba_devuelve_detalle(self):
        entorno = {
            "RESEND_API_KEY": "re_test",
            "RESEND_FROM": CONFIG[1],
            "CORREO_PRUEBA": "aquachileduoc@gmail.com",
        }
        with patch.dict(os.environ, entorno):
            with patch.object(email_service, "_send_email", side_effect=OSError("Resend 403:_from inválido")):
                result = email_service.send_test_notification()

        self.assertEqual(result["estado"], "fallido")
        self.assertIn("403", result["detalle"])


if __name__ == "__main__":
    unittest.main()
