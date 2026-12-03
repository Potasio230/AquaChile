import os
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from bson import ObjectId

from backend.api import repository as repository_module
from backend.api.repository import MongoRepository


class MongoRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.repository = MongoRepository.__new__(MongoRepository)
        self.repository.client = Mock()
        self.repository.db = Mock()
        self.repository.files = Mock()

    def test_constructor_configura_cliente_base_y_gridfs(self):
        with patch("backend.api.repository.MongoClient") as mongo_client, patch("backend.api.repository.GridFS") as grid_fs:
            mongo_client.return_value.__getitem__.return_value = "database"
            grid_fs.return_value = "files"
            repository = MongoRepository("mongodb://example.test", "aquachile")

        mongo_client.assert_called_once_with("mongodb://example.test", serverSelectionTimeoutMS=5000)
        grid_fs.assert_called_once_with("database", collection="curriculums")
        self.assertEqual(repository.db, "database")
        self.assertEqual(repository.files, "files")

    def test_initialize_ping_y_indices_de_usuario_postulacion_y_auditoria(self):
        self.repository.initialize()

        self.repository.client.admin.command.assert_called_once_with("ping")
        self.repository.db.usuarios.create_index.assert_called_once()
        self.assertEqual(self.repository.db.postulaciones.create_index.call_count, 2)
        self.repository.db.auditorias.create_index.assert_called_once()
        self.assertEqual(self.repository.db.usuarios.update_one.call_count, 2)
        self.repository.db.usuarios.update_many.assert_called_once()

    def test_serialize_convierte_objectid_fechas_y_documento_vacio(self):
        object_id = ObjectId()
        timestamp = datetime(2026, 12, 1, tzinfo=timezone.utc)

        result = MongoRepository._serialize({"_id": object_id, "owner": object_id, "created": timestamp})

        self.assertEqual(result["id"], str(object_id))
        self.assertEqual(result["owner"], str(object_id))
        self.assertEqual(result["created"], timestamp.isoformat())
        self.assertIsNone(MongoRepository._serialize(None))

    def test_autentica_usuario_hash_migracion_y_credenciales_invalidas(self):
        user_id = ObjectId()
        self.repository.db.usuarios.find_one.return_value = {
            "_id": user_id, "nombre": "Alicia", "email": "a@example.test", "rol": "ANALISTA",
            "activo": True, "clave": "clave-antigua",
        }

        user = self.repository.authenticate("a@example.test", "clave-antigua")

        self.assertEqual(user["rol"], "ANALISTA")
        self.assertNotIn("clave", user)
        self.repository.db.usuarios.update_one.assert_called_once()

        self.repository.db.usuarios.find_one.return_value = None
        self.assertIsNone(self.repository.authenticate("no@example.test", "incorrecta"))

        from backend.api.security import hash_password
        self.repository.db.usuarios.find_one.return_value = {
            "_id": user_id, "nombre": "Alicia", "email": "a@example.test", "rol": "ANALISTA",
            "activo": True, "clave": hash_password("correcta"),
        }
        self.assertEqual(self.repository.authenticate("a@example.test", "correcta")["rol"], "ANALISTA")
        self.repository.db.usuarios.update_one.assert_called_once()

    def test_persiste_cv_postulacion_y_solicitud_de_analista(self):
        cv_id = ObjectId()
        application_id = ObjectId()
        self.repository.files.put.return_value = cv_id
        self.repository.db.postulaciones.insert_one.return_value.inserted_id = application_id
        self.repository.db.solicitudes_evaluacion.insert_one.return_value.inserted_id = ObjectId()

        self.assertEqual(self.repository.save_cv("AQ-1", "cv.pdf", "application/pdf", b"pdf"), str(cv_id))
        record = {
            "codigo": "AQ-1", "nombre_completo": "Alicia", "cv_referencia": str(cv_id),
            "cv_nombre": "cv.pdf", "email": "a@example.test",
        }
        self.assertEqual(self.repository.create_application(record), str(application_id))
        self.assertEqual(self.repository.create_analyst_request({"analista": "Paula"}), self.repository.db.solicitudes_evaluacion.insert_one.return_value.inserted_id.__str__())
        self.repository.db.auditorias.insert_one.assert_called_once()

    def test_lista_consulta_y_actualiza_postulaciones_con_auditoria(self):
        application_id = ObjectId()
        application = {"_id": application_id, "nombre_completo": "Alicia", "estado": "EVALUADO"}
        cursor = Mock()
        cursor.sort.return_value = [application]
        self.repository.db.postulaciones.find.return_value = cursor
        self.repository.db.postulaciones.find_one.return_value = application

        self.assertEqual(self.repository.list_applications()[0]["nombre_completo"], "Alicia")
        self.assertEqual(self.repository.get_application(str(application_id))["id"], str(application_id))
        self.assertIsNone(self.repository.get_application("mal-id"))
        self.assertTrue(self.repository.update_evaluation(str(application_id), "APTO", "ok", "nota", "a@example.test"))
        self.repository.db.postulaciones.update_one.assert_called_once()
        self.repository.db.auditorias.insert_one.assert_called_once()

        self.repository.db.postulaciones.find_one.return_value = None
        self.assertFalse(self.repository.update_evaluation(str(application_id), "APTO", "", "", "a@example.test"))
        self.assertFalse(self.repository.update_evaluation("mal-id", "APTO", "", "", "a@example.test"))

    def test_resume_consulta_y_descarga_de_cv_de_gridfs(self):
        self.repository.db.postulaciones.count_documents.side_effect = [5, 3, 2]
        self.assertEqual(self.repository.summary(), {"total": 5, "pendientes": 3, "evaluados": 2})

        application_id = ObjectId()
        file_id = ObjectId()
        self.repository.db.postulaciones.find_one.return_value = None
        self.assertIsNone(self.repository.get_cv("mal-id"))
        self.assertIsNone(self.repository.get_cv(str(application_id)))

        self.repository.db.postulaciones.find_one.return_value = {"cv_file_id": file_id, "cv_nombre": "cv.pdf"}
        stored = Mock(content_type="application/pdf")
        stored.read.return_value = b"pdf"
        self.repository.files.get.return_value = stored
        self.assertEqual(self.repository.get_cv(str(application_id)), ("cv.pdf", "application/pdf", b"pdf"))

        self.repository.db.postulaciones.find_one.return_value = {"cv_file_id": file_id, "cv_nombre": "cv.pdf"}
        stored.content_type = None
        self.assertEqual(self.repository.get_cv(str(application_id))[1], "application/octet-stream")

    def test_repository_factory_selecciona_sqlite_mongo_y_exige_uri(self):
        with patch.dict(os.environ, {"AQUACHILE_DB_MODE": "sqlite"}):
            self.assertEqual(repository_module.create_repository().name, "sqlite-local")

        with patch.dict(os.environ, {"AQUACHILE_DB_MODE": "mongodb", "MONGODB_URI": ""}):
            with self.assertRaisesRegex(RuntimeError, "MONGODB_URI"):
                repository_module.create_repository()

        with patch.dict(os.environ, {"AQUACHILE_DB_MODE": "mongodb", "MONGODB_URI": "mongodb://test"}):
            with patch.object(repository_module, "MongoRepository", return_value="mongo-repository") as factory:
                self.assertEqual(repository_module.create_repository(), "mongo-repository")
                factory.assert_called_once_with("mongodb://test", "aquachile")


if __name__ == "__main__":
    unittest.main()
