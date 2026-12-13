import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.api import database
from backend.api import repository as repository_module
from backend.api.repository import SQLiteRepository


class SQLiteRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_directory.name)
        self.db_path_patch = patch.object(database, "DB_PATH", self.root / "data" / "test.db")
        self.base_path_patch = patch.object(repository_module, "BASE_DIR", self.root)
        self.db_path_patch.start()
        self.base_path_patch.start()
        self.addCleanup(self.temp_directory.cleanup)
        self.addCleanup(self.db_path_patch.stop)
        self.addCleanup(self.base_path_patch.stop)
        self.repository = SQLiteRepository()
        self.repository.initialize()

    def application_record(self):
        return {
            "codigo": "AQ-TEST-001", "rut": "18.456.789-K", "nombre_completo": "Camila Soto",
            "email": "camila@example.test", "telefono": "+56912345678", "cargo": "Jefa de centro",
            "familia_cargo": "Operativo", "centro_trabajo": "Centro 1", "localidad": "Melinka",
            "area": "Cultivo", "turno": "14x14", "analista": "Paula", "correo_analista": "p@example.test",
            "fecha_informe": "2026-12-10", "observaciones": "", "cv_nombre": "camila.pdf",
            "cv_referencia": str(self.root / "uploads" / "AQ-TEST-001.pdf"),
        }

    def test_autentica_usuario_y_rechaza_clave_incorrecta(self):
        admin = self.repository.authenticate("RRHH@AQUACHILE.DEMO", "123456")
        self.assertEqual(admin["rol"], "ADMIN")
        self.assertEqual(admin["nombre"], "Administrador AquaChile")
        self.assertEqual(self.repository.authenticate("equipo@aquachile.demo", "123456")["rol"], "PSICOLOGO")
        self.assertIsNone(self.repository.authenticate("reclutamiento@aquachile.demo", "123456"))
        self.assertIsNone(self.repository.authenticate("psicologo@aquachile.demo", "123456"))
        self.assertIsNone(self.repository.authenticate("rrhh@aquachile.demo", "incorrecta"))
        self.assertIsNone(self.repository.authenticate("missing@example.test", "password"))

    def test_guarda_cv_postulacion_historial_y_actualiza_resumen(self):
        saved_path = self.repository.save_cv("AQ-TEST-001", "CV.PDF", "application/pdf", b"pdf contents", "Camila Soto")
        self.assertEqual(Path(saved_path), self.root / "uploads" / "Camila Soto-AQ-TEST-001" / "cv.pdf")
        record = self.application_record()
        record["cv_referencia"] = saved_path
        application_id = self.repository.create_application(record)

        self.assertEqual(application_id, "1")
        self.assertEqual(self.repository.get_cv(application_id), ("camila.pdf", "application/octet-stream", b"pdf contents"))
        self.assertEqual(len(self.repository.list_applications()), 1)
        self.assertEqual(self.repository.get_application(application_id)["nombre_completo"], "Camila Soto")
        self.assertEqual(self.repository.summary(), {"total": 1, "pendientes": 1, "evaluados": 0})

        self.assertFalse(self.repository.update_evaluation(application_id, "APTO", "Recomendada", "Entrevista", "p@example.test"))
        self.assertTrue(self.repository.update_evaluation(application_id, "EN_REVISION", "", "", "p@example.test"))
        self.assertTrue(self.repository.update_evaluation(application_id, "CITADO", "Revisión favorable", "Cumple requisitos iniciales", "p@example.test"))
        self.assertTrue(self.repository.update_evaluation(application_id, "EVALUADO", "Recomendado", "Entrevista completada", "p@example.test"))
        self.assertTrue(self.repository.update_evaluation(application_id, "APTO", "Recomendado", "Entrevista completada", "p@example.test"))
        self.assertEqual(self.repository.summary(), {"total": 1, "pendientes": 0, "evaluados": 1})
        with database.connect() as connection:
            audit = connection.execute("SELECT estado_anterior, estado_nuevo, usuario FROM auditoria").fetchall()
        self.assertEqual([(row["estado_anterior"], row["estado_nuevo"]) for row in audit], [
            (None, "POSTULADO"), ("POSTULADO", "EN_REVISION"), ("EN_REVISION", "CITADO"),
            ("CITADO", "EVALUADO"), ("EVALUADO", "APTO"),
        ])

    def test_carpeta_cv_sanea_el_nombre_y_usa_el_codigo_si_falta(self):
        saved = self.repository.save_cv("AQ-TEST-002", "cv.docx", "application/msword", b"docx", "  Ana / María: <Río>  ")
        self.assertEqual(Path(saved), self.root / "uploads" / "Ana María Río-AQ-TEST-002" / "cv.docx")
        fallback = self.repository.save_cv("AQ-TEST-003", "cv.pdf", "application/pdf", b"pdf")
        self.assertEqual(Path(fallback), self.root / "uploads" / "AQ-TEST-003" / "cv.pdf")

    def test_maneja_identificadores_ausentes_archivos_y_solicitudes_internas(self):
        self.assertIsNone(self.repository.get_application("no-numerico"))
        self.assertIsNone(self.repository.get_application("404"))
        self.assertFalse(self.repository.update_evaluation("no-numerico", "APTO", "", "", "a@example.test"))
        self.assertFalse(self.repository.update_evaluation("404", "APTO", "", "", "a@example.test"))
        self.assertIsNone(self.repository.get_cv("404"))

        record = self.application_record()
        record["cv_referencia"] = str(self.root / "uploads" / "no-existe.pdf")
        missing_file_id = self.repository.create_application(record)
        self.assertIsNone(self.repository.get_cv(missing_file_id))

        request_id = self.repository.create_analyst_request({
            "familia_cargo": "Operativo", "area": "Cultivo", "turno": "14x14",
            "fecha_informe": "2026-12-10", "analista": "Paula", "correo_analista": "p@example.test",
        })
        self.assertEqual(request_id, "1")

    def test_ping_confirma_conexion_sqlite(self):
        self.repository.ping()


if __name__ == "__main__":
    unittest.main()
