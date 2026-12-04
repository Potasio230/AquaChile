import io
import json
import os
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.api import ai_service, app as app_module, database
from backend.api.repository import SQLiteRepository
from backend.api.security import create_access_token


TEST_SECRET = "clave-super-secreta-para-tests-aquachile-32-bytes"


def _make_docx(text: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>',
        )
    return buf.getvalue()


def _mock_gemini_response(text: str):
    payload = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    resp = MagicMock()
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    return resp


class AIServiceUnitTests(unittest.TestCase):
    def test_strip_json_fences_and_extract_docx(self):
        self.assertEqual(ai_service._strip_json_fences('```json\n{"a": 1}\n```'), '{"a": 1}')
        self.assertEqual(ai_service._extract_docx_text(_make_docx("Experiencia en cultivo")), "Experiencia en cultivo")
        with self.assertRaises(zipfile.BadZipFile):
            ai_service._extract_docx_text(b"not-a-zip")

    def test_build_cv_part_variants(self):
        self.assertIn("Sin archivo", ai_service._build_cv_part(None)["text"])
        pdf_part = ai_service._build_cv_part(("cv.pdf", "application/pdf", b"%PDF-1.4 data"))
        self.assertEqual(pdf_part["inline_data"]["mime_type"], "application/pdf")
        docx_part = ai_service._build_cv_part(("cv.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", _make_docx("Perfil tecnico")))
        self.assertIn("Perfil tecnico", docx_part["text"])
        empty_docx = ai_service._build_cv_part(("vacio.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"bad"))
        self.assertIn("bad", empty_docx["text"])
        txt_part = ai_service._build_cv_part(("cv.txt", "text/plain", b"Operario 14x14"))
        self.assertIn("Operario 14x14", txt_part["text"])

    def test_call_gemini_requires_api_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(ai_service.AIServiceError) as ctx:
                ai_service._call_gemini([{"role": "user", "parts": [{"text": "hola"}]}], "sys")
            self.assertEqual(ctx.exception.status_code, 503)

    def test_call_gemini_success_and_fallback(self):
        err = urllib.error.HTTPError("https://api", 429, "Quota", {}, io.BytesIO(b"quota"))
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key", "GEMINI_MODEL": "m1", "GEMINI_FALLBACK_MODEL": "m2"}):
            with patch("urllib.request.urlopen", side_effect=[err, _mock_gemini_response("ok fallback")]):
                text, model = ai_service._call_gemini(
                    [{"role": "user", "parts": [{"text": "hi"}]}],
                    "sys",
                    response_mime_type="application/json",
                )
                self.assertEqual(text, "ok fallback")
                self.assertEqual(model, "m2")

    def test_call_gemini_all_fail_and_empty_response(self):
        net_err = urllib.error.URLError("offline")
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key", "GEMINI_MODEL": "m1", "GEMINI_FALLBACK_MODEL": "m1"}):
            with patch("urllib.request.urlopen", side_effect=net_err):
                with self.assertRaises(ai_service.AIServiceError):
                    ai_service._call_gemini([{"role": "user", "parts": [{"text": "hi"}]}], "sys")
            empty_resp = MagicMock()
            empty_resp.__enter__.return_value = empty_resp
            empty_resp.__exit__.return_value = False
            empty_resp.read.return_value = json.dumps({"candidates": []}).encode("utf-8")
            with patch("urllib.request.urlopen", return_value=empty_resp):
                with self.assertRaises(ai_service.AIServiceError):
                    ai_service._call_gemini([{"role": "user", "parts": [{"text": "hi"}]}], "sys")

    def test_chat_salmon_analizar_cv_y_redactar_informe(self):
        record = {
            "nombre_completo": "Carlos Mendoza",
            "cargo": "Operario",
            "familia_cargo": "Operativo",
            "area": "Centro de cultivo",
            "centro_trabajo": "Melinka 04",
            "localidad": "Melinka",
            "turno": "14x14",
            "observaciones": "3 años en pontón",
        }
        with patch.object(ai_service, "_call_gemini", return_value=("¡Hola! El turno 14x14 incluye traslado.", "gemini-test")):
            res = ai_service.chat_salmon("¿Cómo es el turno?", [{"sender": "user", "text": "Hola"}, {"sender": "bot", "text": "Hola!"}])
            self.assertIn("14x14", res["respuesta"])

        cv_json = json.dumps({"resumen_perfil": "Sólido", "fortalezas": ["Pontón"], "alertas": [], "preguntas_star": []})
        with patch.object(ai_service, "_call_gemini", return_value=(cv_json, "gemini-test")):
            res = ai_service.analizar_candidato_cv(record, ("cv.pdf", "application/pdf", b"%PDF-1.4"))
            self.assertEqual(res["resumen_perfil"], "Sólido")
            self.assertEqual(res["fortalezas"], ["Pontón"])

        with patch.object(ai_service, "_call_gemini", return_value=("no-json", "gemini-test")):
            with self.assertRaises(ai_service.AIServiceError):
                ai_service.analizar_candidato_cv(record, None)

        star_json = json.dumps({"modismos_detectados": [], "analisis_star": {}, "borrador_informe": "Apto", "recomendacion_sugerida": "APTO"})
        with patch.object(ai_service, "_call_gemini", return_value=(star_json, "gemini-test")):
            res = ai_service.redactar_informe_star(record, "El candidato aperro al tiro cuando quedo la escoba")
            self.assertEqual(res["recomendacion_sugerida"], "APTO")

        with patch.object(ai_service, "_call_gemini", return_value=("invalido", "gemini-test")):
            with self.assertRaises(ai_service.AIServiceError):
                ai_service.redactar_informe_star(record, "Notas de prueba con más de diez caracteres")


class AIAndDemoEndpointsTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.old_db = database.DB_PATH
        self.old_repo = app_module.repository
        database.DB_PATH = Path(self.tmpdir.name) / "test.db"
        self.repo = SQLiteRepository()
        self.repo.initialize()
        app_module.repository = self.repo
        app_module._CHAT_RATE_BUCKETS.clear()
        self.client = TestClient(app_module.app)
        self.env_patch = patch.dict(os.environ, {"JWT_SECRET_KEY": TEST_SECRET}, clear=False)
        self.env_patch.start()
        token = create_access_token({"email": "equipo@aquachile.demo", "nombre": "Equipo", "rol": "PSICOLOGO"}, TEST_SECRET)
        self.headers = {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        self.env_patch.stop()
        app_module.repository = self.old_repo
        database.DB_PATH = self.old_db
        self.tmpdir.cleanup()

    def test_chat_endpoint_validations_rate_limit_and_success(self):
        self.assertEqual(self.client.post("/api/ia/chat", json={"mensaje": "   "}).status_code, 400)
        self.assertEqual(self.client.post("/api/ia/chat", json={"mensaje": "x" * 501}).status_code, 400)

        with patch.object(app_module, "chat_salmon", return_value={"respuesta": "Hola!", "modelo": "test"}):
            res = self.client.post("/api/ia/chat", json={"mensaje": "Hola"})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["respuesta"], "Hola!")

        with patch.object(app_module, "chat_salmon", side_effect=ai_service.AIServiceError("error", 502)):
            self.assertEqual(self.client.post("/api/ia/chat", json={"mensaje": "Falla"}).status_code, 502)

        for _ in range(app_module.CHAT_RATE_LIMIT_MAX):
            app_module._CHAT_RATE_BUCKETS.setdefault("testclient", app_module.deque()).append(app_module.time.monotonic())
        self.assertEqual(self.client.post("/api/ia/chat", json={"mensaje": "Spam"}).status_code, 429)

    def test_demo_and_ia_candidate_endpoints(self):
        self.assertEqual(self.client.post("/api/demo/seed-ofertas").status_code, 401)
        res_seed_offers = self.client.post("/api/demo/seed-ofertas", headers=self.headers)
        self.assertEqual(res_seed_offers.status_code, 200)
        self.assertEqual(res_seed_offers.json()["creadas"], 5)
        self.assertEqual(self.client.post("/api/demo/seed-ofertas", headers=self.headers).json()["creadas"], 0)
        self.assertEqual(self.client.post("/api/demo/clear-ofertas", headers=self.headers).status_code, 200)

        self.assertEqual(self.client.post("/api/demo/seed", headers=self.headers).status_code, 200)
        sim = self.client.post("/api/demo/simulate-one", headers=self.headers)
        self.assertEqual(sim.status_code, 200)
        app_id = sim.json()["id"]

        self.assertEqual(self.client.post(f"/api/ia/candidatos/{app_id}/analizar-cv").status_code, 401)
        self.assertEqual(self.client.post("/api/ia/candidatos/inexistente/analizar-cv", headers=self.headers).status_code, 404)
        with patch.object(app_module, "analizar_candidato_cv", return_value={"resumen_perfil": "OK"}):
            self.assertEqual(self.client.post(f"/api/ia/candidatos/{app_id}/analizar-cv", headers=self.headers).status_code, 200)

        self.assertEqual(self.client.post(f"/api/ia/candidatos/{app_id}/redactar-informe", json={"notas_entrevista": "corto"}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post(f"/api/ia/candidatos/{app_id}/redactar-informe", json={"notas_entrevista": "x" * 8001}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post("/api/ia/candidatos/inexistente/redactar-informe", json={"notas_entrevista": "Notas válidas largas"}, headers=self.headers).status_code, 404)
        with patch.object(app_module, "redactar_informe_star", return_value={"borrador_informe": "OK"}):
            self.assertEqual(self.client.post(f"/api/ia/candidatos/{app_id}/redactar-informe", json={"notas_entrevista": "Notas válidas largas"}, headers=self.headers).status_code, 200)

        self.assertEqual(self.client.post("/api/demo/clear", headers=self.headers).status_code, 200)
