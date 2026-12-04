import io
import json
import os
import urllib.error
import unittest
import zipfile
from unittest.mock import MagicMock, patch

from backend.api import ai_service as ai


class GeminiServiceTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "GEMINI_API_KEY": "fake-test-key",
            "GEMINI_MODEL": "primary-test-model",
            "GEMINI_FALLBACK_MODEL": "",
            "GEMINI_TIMEOUT_SECONDS": "5",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    @staticmethod
    def response(payload):
        context = MagicMock()
        context.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        return context

    @staticmethod
    def candidate(text):
        return {"candidates": [{"content": {"parts": [{"text": text}]}}]}

    def test_configura_valores_predeterminados_y_timeout_invalido(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(ai._gemini_config(), ("", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", 22.0))
        with patch.dict(os.environ, {"GEMINI_TIMEOUT_SECONDS": "invalido"}):
            self.assertEqual(ai._gemini_config()[3], 22.0)

    def test_quita_bloques_markdown_json(self):
        self.assertEqual(ai._strip_json_fences('```json\n{"ok": true}\n```'), '{"ok": true}')
        self.assertEqual(ai._strip_json_fences('  texto plano  '), 'texto plano')

    def test_llamada_gemini_exitosa_con_tipo_mime_y_temperatura(self):
        response = self.response(self.candidate("respuesta"))
        with patch.object(ai.urllib.request, "urlopen", return_value=response) as open_url:
            result = ai._call_gemini([{"role": "user", "parts": [{"text": "hola"}]}], "sistema", "application/json", 0.2)

        self.assertEqual(result, ("respuesta", "primary-test-model"))
        request = open_url.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(body["generationConfig"]["temperature"], 0.2)
        self.assertIn("fake-test-key", request.full_url)

    def test_sin_clave_no_intenta_conectarse(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), patch.object(ai.urllib.request, "urlopen") as open_url:
            with self.assertRaises(ai.AIServiceError) as error:
                ai._call_gemini([], "sistema")
        self.assertEqual(error.exception.status_code, 503)
        open_url.assert_not_called()

    def test_reintenta_modelo_alternativo_ante_error_temporal(self):
        with patch.dict(os.environ, {"GEMINI_FALLBACK_MODEL": "fallback-test-model"}):
            temporary = urllib.error.HTTPError("https://example.test", 503, "ocupado", {}, io.BytesIO(b"sin detalle privado"))
            success = self.response(self.candidate("respuesta alternativa"))
            with patch.object(ai.urllib.request, "urlopen", side_effect=[temporary, success]) as open_url:
                result = ai._call_gemini([], "sistema")
        self.assertEqual(result, ("respuesta alternativa", "fallback-test-model"))
        self.assertEqual(open_url.call_count, 2)
        self.assertIn("fallback-test-model", open_url.call_args.args[0].full_url)

    def test_error_http_no_reintentable_se_convierte_en_error_controlado(self):
        failure = urllib.error.HTTPError("https://example.test", 400, "bad request", {}, io.BytesIO(b"privado"))
        with patch.object(ai.urllib.request, "urlopen", side_effect=failure):
            with self.assertRaises(ai.AIServiceError) as error:
                ai._call_gemini([], "sistema")
        self.assertEqual(error.exception.status_code, 502)
        self.assertIn("400", str(error.exception))
        self.assertNotIn("privado", str(error.exception))

    def test_reintenta_tras_error_de_red_y_rechaza_respuesta_vacia(self):
        with patch.dict(os.environ, {"GEMINI_FALLBACK_MODEL": "fallback-test-model"}):
            with patch.object(ai.urllib.request, "urlopen", side_effect=OSError("offline")):
                with self.assertRaises(ai.AIServiceError) as error:
                    ai._call_gemini([], "sistema")
        self.assertEqual(error.exception.status_code, 503)
        with patch.object(ai.urllib.request, "urlopen", return_value=self.response({"candidates": []})):
            with self.assertRaises(ai.AIServiceError) as empty:
                ai._call_gemini([], "sistema")
        self.assertEqual(empty.exception.status_code, 502)

    def test_rechaza_candidato_sin_texto(self):
        with patch.object(ai.urllib.request, "urlopen", return_value=self.response({"candidates": [{"content": {"parts": []}}]})):
            with self.assertRaisesRegex(ai.AIServiceError, "respuesta vacía"):
                ai._call_gemini([], "sistema")

    def test_cv_pdf_texto_docx_y_archivos_ilegibles(self):
        pdf = ai._build_cv_part(("cv.pdf", "application/pdf", b"%PDF-1.4 fake"))
        self.assertEqual(pdf["inline_data"]["mime_type"], "application/pdf")
        self.assertIsNone(ai._build_cv_part(None).get("inline_data"))
        self.assertIn("experiencia", ai._build_cv_part(("cv.txt", "text/plain", b" experiencia "))["text"])
        self.assertIn("sin texto legible", ai._build_cv_part(("vacio.bin", "", b""))["text"])

        document = io.BytesIO()
        with zipfile.ZipFile(document, "w") as archive:
            archive.writestr("word/document.xml", '<w:document xmlns:w="urn:test"><w:body><w:p><w:r><w:t>Texto CV</w:t></w:r></w:p></w:body></w:document>')
        extracted = ai._build_cv_part(("cv.docx", "application/docx", b"PK" + document.getvalue()[2:]))
        self.assertIn("Texto CV", extracted["text"])
        invalid_docx = ai._build_cv_part(("roto.docx", "application/docx", b"PK no es zip"))
        self.assertIn("roto.docx", invalid_docx["text"])

    def test_chat_filtra_historial_y_limita_contexto(self):
        history = [{"sender": "user", "text": f"pregunta {i}"} for i in range(8)]
        history += [{"sender": "otro", "text": "ignorar"}, {"sender": "bot", "text": "  "}]
        with patch.object(ai, "_call_gemini", return_value=("orientación", "test-model")) as call:
            result = ai.chat_salmon(" consulta ", history)
        contents = call.call_args.kwargs["contents"]
        self.assertEqual(result["respuesta"], "orientación")
        self.assertEqual(len(contents), 5)
        self.assertEqual(contents[0]["parts"][0]["text"], "pregunta 4")
        self.assertEqual(contents[-1]["parts"][0]["text"], "consulta")

    def test_analisis_cv_parsea_json_y_rechaza_respuesta_invalida(self):
        record = {"codigo": "AQ-DEMO", "nombre_completo": "Persona Ficticia", "cargo": "Operador"}
        with patch.object(ai, "_call_gemini", return_value=('```json\n{"nivel_ajuste":"MEDIO"}\n```', "test-model")):
            result = ai.analizar_candidato_cv(record, None)
        self.assertEqual(result["nivel_ajuste"], "MEDIO")
        self.assertEqual(result["modelo_usado"], "test-model")
        with patch.object(ai, "_call_gemini", return_value=("no es json", "test-model")):
            with self.assertRaises(ai.AIServiceError) as error:
                ai.analizar_candidato_cv(record, None)
        self.assertEqual(error.exception.status_code, 502)

    def test_informe_star_parsea_json_y_rechaza_respuesta_invalida(self):
        record = {"nombre_completo": "Persona Ficticia", "cargo": "Operador"}
        with patch.object(ai, "_call_gemini", return_value=('{"estado_sugerido":"EVALUADO"}', "test-model")):
            result = ai.redactar_informe_star(record, "Resolvió una falla con su equipo.")
        self.assertEqual(result["estado_sugerido"], "EVALUADO")
        self.assertEqual(result["modelo_usado"], "test-model")
        with patch.object(ai, "_call_gemini", return_value=("respuesta inválida", "test-model")):
            with self.assertRaises(ai.AIServiceError) as error:
                ai.redactar_informe_star(record, "Notas de entrevista suficientes.")
        self.assertEqual(error.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
