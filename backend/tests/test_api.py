import os
import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient
from starlette.datastructures import Headers

from backend.api import app as api


JWT_SECRET = "unit-test-secret-with-at-least-32-bytes"


class RepositoryStub:
    name = "test"

    def __init__(self):
        self.user = {"id_usuario": 4, "nombre": "Alicia", "email": "a@example.test", "rol": "ADMIN"}
        self.applications = [{"id": "7", "nombre_completo": "Alicia"}]
        self.application = {"id": "7", "cv_nombre": "cv.pdf", "estado": "POSTULADO"}

    def initialize(self):
        return None

    def ping(self):
        return None

    def authenticate(self, email, password):
        return self.user if (email, password) == ("a@example.test", "correcta") else None

    def save_cv(self, *args):
        return "cv-reference"

    def create_application(self, record):
        self.application = {"id": "7", **record, "estado": "POSTULADO"}
        return "7"

    def create_analyst_request(self, record):
        self.analyst_request = record
        return "9"

    def list_applications(self):
        return self.applications

    def get_application(self, application_id):
        return self.application if application_id == "7" else None

    def get_cv(self, application_id):
        return ("cv.pdf", "application/pdf", b"pdf") if application_id == "7" else None

    def update_evaluation(self, application_id, status, result, notes, user_email):
        if application_id != "7":
            return False
        self.last_update = (status, result, notes, user_email)
        self.application.update({"estado": status, "resultado": result, "nota_evaluacion": notes})
        return True

    def summary(self):
        return {"total": 1, "pendientes": 1, "evaluados": 0}


class ApiAuthAndWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.repository = RepositoryStub()
        self.repo_patch = patch.object(api, "repository", self.repository)
        self.env_patch = patch.dict(os.environ, {"JWT_SECRET_KEY": JWT_SECRET})
        self.repo_patch.start()
        self.env_patch.start()
        self.addCleanup(self.repo_patch.stop)
        self.addCleanup(self.env_patch.stop)
        self.client = TestClient(api.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def token(self, role="ADMIN", now=None, lifetime=3600):
        user = {**self.repository.user, "rol": role}
        return api.create_access_token(user, JWT_SECRET, now=now, lifetime=lifetime)

    def test_login_entrega_jwt_y_datos_publicos_del_usuario(self):
        result = api.login(api.LoginRequest(email="a@example.test", clave="correcta"))

        self.assertEqual(result["token_type"], "bearer")
        self.assertEqual(result["expires_in"], 3600)
        self.assertEqual(api.require_user(f"Bearer {result['token']}")["rol"], "ADMIN")
        self.assertNotIn("clave", result["usuario"])

    def test_login_rechaza_credenciales_incorrectas(self):
        with self.assertRaises(HTTPException) as error:
            api.login(api.LoginRequest(email="a@example.test", clave="incorrecta"))
        self.assertEqual(error.exception.status_code, 401)

    def test_login_informa_error_si_no_puede_firmar_el_token(self):
        with patch.object(api, "get_jwt_secret", side_effect=RuntimeError("Clave JWT ausente")):
            with self.assertRaises(HTTPException) as error:
                api.login(api.LoginRequest(email="a@example.test", clave="correcta"))
        self.assertEqual(error.exception.status_code, 503)

    def test_api_http_autentica_jwt_aplica_roles_y_rechaza_tokens_vencidos(self):
        login = self.client.post("/api/auth/login", json={"email": "a@example.test", "clave": "correcta"})
        self.assertEqual(login.status_code, 200)
        admin_token = login.json()["token"]
        self.assertEqual(self.client.get("/api/dashboard/resumen", headers={"Authorization": f"Bearer {admin_token}"}).status_code, 200)

        analyst_token = self.token("ANALISTA")
        psychologist_token = self.token("PSICOLOGO")
        payload = {"estado": "APTO", "resultado": "Recomendado", "nota_evaluacion": "Entrevista"}
        admin_denied = self.client.patch("/api/postulaciones/7/evaluacion", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
        denied = self.client.patch("/api/postulaciones/7/evaluacion", json=payload, headers={"Authorization": f"Bearer {analyst_token}"})
        skipped = self.client.patch("/api/postulaciones/7/evaluacion", json=payload, headers={"Authorization": f"Bearer {psychologist_token}"})
        allowed = self.client.patch("/api/postulaciones/7/evaluacion", json={"estado": "EN_REVISION"}, headers={"Authorization": f"Bearer {psychologist_token}"})
        self.assertEqual(admin_denied.status_code, 403)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(skipped.status_code, 409)
        self.assertEqual(allowed.status_code, 200)

        expired = self.token("ADMIN", now=1, lifetime=1)
        expired_response = self.client.get("/api/postulaciones", headers={"Authorization": f"Bearer {expired}"})
        missing_response = self.client.get("/api/postulaciones")
        self.assertEqual(expired_response.status_code, 401)
        self.assertEqual(missing_response.status_code, 401)

    def test_sesion_rechaza_header_ausente_token_invalido_y_clave_no_configurada(self):
        with self.assertRaises(HTTPException) as missing:
            api.require_user(None)
        self.assertEqual(missing.exception.status_code, 401)

        with self.assertRaises(HTTPException) as invalid:
            api.require_user("Bearer token-invalido")
        self.assertEqual(invalid.exception.status_code, 401)

        with patch.dict(os.environ, {"JWT_SECRET_KEY": ""}):
            with self.assertRaises(HTTPException) as unconfigured:
                api.require_user(f"Bearer {self.token()}")
        self.assertEqual(unconfigured.exception.status_code, 401)

    def test_bloquea_analista_al_modificar_evaluacion_y_permite_psicologo(self):
        payload = api.EvaluacionRequest(estado="APTO", resultado="Recomendado", nota_evaluacion="Entrevista realizada")

        with self.assertRaises(HTTPException) as forbidden:
            api.update_evaluation("7", payload, f"Bearer {self.token('ANALISTA')}")
        self.assertEqual(forbidden.exception.status_code, 403)

        with self.assertRaises(HTTPException) as admin_forbidden:
            api.update_evaluation("7", payload, f"Bearer {self.token('ADMIN')}")
        self.assertEqual(admin_forbidden.exception.status_code, 403)

        psychologist_auth = f"Bearer {self.token('PSICOLOGO')}"
        with self.assertRaises(HTTPException) as skipped:
            api.update_evaluation("7", payload, psychologist_auth)
        self.assertEqual(skipped.exception.status_code, 409)
        result = api.update_evaluation("7", api.EvaluacionRequest(estado="EN_REVISION"), psychologist_auth)
        self.assertEqual(result["estado"], "EN_REVISION")
        result = api.update_evaluation("7", api.EvaluacionRequest(estado="CITADO", resultado="Revisión favorable", nota_evaluacion="Cumple requisitos"), psychologist_auth)
        self.assertEqual(result["estado"], "CITADO")
        result = api.update_evaluation("7", api.EvaluacionRequest(estado="EVALUADO", resultado="Recomendado", nota_evaluacion="Entrevista realizada"), psychologist_auth)
        self.assertEqual(result["estado"], "EVALUADO")
        result = api.update_evaluation("7", payload, psychologist_auth)
        self.assertEqual(result["estado"], "APTO")
        self.assertEqual(self.repository.last_update[3], "a@example.test")

    def test_api_exige_evidencia_para_citado_y_evaluado(self):
        auth = f"Bearer {self.token('PSICOLOGO')}"
        api.update_evaluation("7", api.EvaluacionRequest(estado="EN_REVISION"), auth)
        with self.assertRaises(HTTPException) as missing_evidence:
            api.update_evaluation("7", api.EvaluacionRequest(estado="CITADO"), auth)
        self.assertEqual(missing_evidence.exception.status_code, 409)

        api.update_evaluation("7", api.EvaluacionRequest(estado="CITADO", resultado="Revisión favorable", nota_evaluacion="Cumple requisitos"), auth)
        with self.assertRaises(HTTPException) as missing_report:
            api.update_evaluation("7", api.EvaluacionRequest(estado="EVALUADO"), auth)
        self.assertEqual(missing_report.exception.status_code, 409)

    def test_analista_y_psicologo_pueden_consultar_bandeja_y_resumen(self):
        self.assertEqual(api.list_applications(f"Bearer {self.token('ANALISTA')}"), self.repository.applications)
        self.assertEqual(api.dashboard_summary(f"Bearer {self.token('ADMIN')}")["total"], 1)

    def test_consulta_de_postulacion_cv_y_respuesta_404(self):
        auth = f"Bearer {self.token()}"
        self.assertEqual(api.get_application("7", auth)["id"], "7")
        self.assertEqual(api.download_cv("7", auth).body, b"pdf")
        with self.assertRaises(HTTPException) as missing:
            api.get_application("999", auth)
        self.assertEqual(missing.exception.status_code, 404)
        with self.assertRaises(HTTPException) as missing_cv:
            api.download_cv("999", auth)
        self.assertEqual(missing_cv.exception.status_code, 404)

    def test_actualizacion_rechaza_estado_invalido_y_postulacion_ausente(self):
        auth = f"Bearer {self.token('PSICOLOGO')}"
        with self.assertRaises(HTTPException) as invalid:
            api.update_evaluation("7", api.EvaluacionRequest(estado="DESCONOCIDO"), auth)
        self.assertEqual(invalid.exception.status_code, 400)

        with self.assertRaises(HTTPException) as missing:
            api.update_evaluation("999", api.EvaluacionRequest(estado="APTO"), auth)
        self.assertEqual(missing.exception.status_code, 404)

    def test_crea_solicitud_publica_y_rechaza_cv_invalido_o_demasiado_grande(self):
        cv = UploadFile(filename="cv.pdf", file=BytesIO(b"%PDF-1.4\nfixture"), headers=Headers({"content-type": "application/pdf"}))
        with patch.object(api, "send_application_notifications", return_value={"estado": "enviado"}):
            result = api.create_application(
                nombre="Alicia", rut="18.456.789-K", email="a@example.test", telefono="+56912345678",
                cargo="Operario", familia_cargo="Operativo", centro_trabajo="Centro 1", localidad="Puerto Montt",
                area="Cultivo", turno="14x14", analista="Paula", correo_analista="p@example.test",
                fecha_informe="2026-12-10", observaciones="", cv=cv,
            )
        self.assertEqual(result["codigo"][:3], "AQ-")
        self.assertEqual(result["notificacion_email"], "enviado")

        invalid_cv = UploadFile(filename="cv.exe", file=BytesIO(b"no"))
        with self.assertRaises(HTTPException) as invalid:
            api.create_application(
                nombre="A", rut="1", email="a", telefono="", cargo="x", familia_cargo="x",
                centro_trabajo="x", localidad="x", area="x", turno="x", analista="", correo_analista="",
                fecha_informe="2026-12-10", observaciones="", cv=invalid_cv,
            )
        self.assertEqual(invalid.exception.status_code, 400)

        large_cv = UploadFile(filename="cv.pdf", file=BytesIO(b"x" * (api.MAX_CV_SIZE + 1)))
        with self.assertRaises(HTTPException) as too_large:
            api.create_application(
                nombre="A", rut="1", email="a", telefono="", cargo="x", familia_cargo="x",
                centro_trabajo="x", localidad="x", area="x", turno="x", analista="", correo_analista="",
                fecha_informe="2026-12-10", observaciones="", cv=large_cv,
            )
        self.assertEqual(too_large.exception.status_code, 400)

    def test_estado_de_salud_y_registro_de_solicitud_interna(self):
        self.assertEqual(api.health()["estado"], "ok")
        result = api.create_analyst_request(api.AnalistaRequest(
            familia_cargo="Operativo", area="Cultivo", turno="14x14", fecha_informe="2026-12-10",
            analista=" Paula ", correo_analista=" p@example.test ",
        ))
        self.assertEqual(result["id"], "9")
        self.assertEqual(self.repository.analyst_request["analista"], "Paula")

    def test_endpoint_de_correo_de_prueba_reporta_error_de_configuracion(self):
        with patch.object(api, "send_test_notification", return_value={"estado": "no_configurado", "detalle": "Configura Resend"}):
            response = self.client.post("/api/correo-prueba")
        self.assertEqual(response.status_code, 400)

        with patch.object(api, "send_test_notification", return_value={"estado": "enviado"}):
            response = self.client.post("/api/correo-prueba")
        self.assertEqual(response.status_code, 200)

    def test_api_http_acepta_postulacion_y_rechaza_extension_de_cv_invalida(self):
        fields = {
            "nombre": "Alicia", "rut": "18.456.789-K", "email": "a@example.test", "telefono": "+56912345678",
            "cargo": "Operario", "familia_cargo": "Operativo", "centro_trabajo": "Centro 1", "localidad": "Melinka",
            "area": "Cultivo", "turno": "14x14", "analista": "Paula", "correo_analista": "p@example.test",
            "fecha_informe": "2026-12-10", "observaciones": "",
        }
        with patch.object(api, "send_application_notifications", return_value={"estado": "enviado"}):
            accepted = self.client.post("/api/postulaciones", data=fields, files={"cv": ("cv.pdf", b"%PDF-1.4\nfixture", "application/pdf")})
            rejected = self.client.post("/api/postulaciones", data=fields, files={"cv": ("cv.exe", b"exe", "application/octet-stream")})
        self.assertEqual(accepted.status_code, 201)
        self.assertEqual(accepted.json()["notificacion_email"], "enviado")
        self.assertEqual(rejected.status_code, 400)


if __name__ == "__main__":
    unittest.main()
