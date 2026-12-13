import os
import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from gridfs import GridFS
from pymongo import ASCENDING, DESCENDING, MongoClient

from .database import BASE_DIR, connect, init_database
from .demo_users import DEMO_USERS, LEGACY_DEMO_EMAILS
from .security import hash_password, is_password_hash, verify_password
from .workflow import transition_error
from .offers import SQLiteOffers, MongoOffers


_INVALID_FOLDER_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def cv_folder_name(name, code):
    """Carpeta legible y segura: nombre del postulante más el código único."""
    safe_name = _INVALID_FOLDER_CHARS.sub(" ", (name or "").strip())
    safe_name = re.sub(r"\s+", " ", safe_name).strip(" ._")[:60].strip(" ._")
    return f"{safe_name}-{code}" if safe_name else code


class SQLiteRepository(SQLiteOffers):
    name = "sqlite-local"

    def initialize(self):
        init_database()

    def ping(self):
        with connect() as db:
            db.execute("SELECT 1").fetchone()

    def authenticate(self, email, password):
        with connect() as db:
            user = db.execute(
                "SELECT id_usuario, nombre, email, rol, clave FROM usuario WHERE lower(email) = lower(?) AND activo = 1",
                (email.strip(),),
            ).fetchone()
            if not user or not verify_password(password, user["clave"]):
                return None
            if not is_password_hash(user["clave"]):
                db.execute(
                    "UPDATE usuario SET clave = ? WHERE id_usuario = ?",
                    (hash_password(password), user["id_usuario"]),
                )
                db.commit()
            return {key: user[key] for key in ("id_usuario", "nombre", "email", "rol")}

    def save_cv(self, code, filename, content_type, content, candidate_name=None):
        extension = Path(filename).suffix.lower()
        upload_dir = BASE_DIR / "uploads" / cv_folder_name(candidate_name, code)
        upload_dir.mkdir(parents=True, exist_ok=True)
        destination = upload_dir / f"cv{extension}"
        destination.write_bytes(content)
        return str(destination)

    def create_application(self, record):
        with connect() as db:
            cursor = db.execute(
                """
                INSERT INTO postulacion (
                    codigo, rut, nombre_completo, email, telefono, cargo, familia_cargo,
                    centro_trabajo, localidad, area, turno, analista, correo_analista,
                    fecha_informe, observaciones, cv_nombre, cv_ruta, oferta_id, oferta_snapshot
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["codigo"], record["rut"], record["nombre_completo"], record["email"],
                    record["telefono"], record["cargo"], record["familia_cargo"],
                    record["centro_trabajo"], record["localidad"], record["area"], record["turno"],
                    record["analista"], record["correo_analista"], record["fecha_informe"],
                    record["observaciones"], record["cv_nombre"], json.dumps(record["cv_referencia"]) if isinstance(record["cv_referencia"], dict) else record["cv_referencia"],
                    record.get('oferta_id'), json.dumps(record['oferta_snapshot']) if record.get('oferta_snapshot') else None,
                ),
            )
            application_id = cursor.lastrowid
            db.execute(
                "INSERT INTO auditoria (id_postulacion, estado_nuevo, usuario) VALUES (?, 'POSTULADO', 'FORMULARIO_PUBLICO')",
                (application_id,),
            )
            db.commit()
        return str(application_id)

    def create_analyst_request(self, record):
        with connect() as db:
            cursor = db.execute(
                """
                INSERT INTO solicitudes_evaluacion (
                    familia_cargo, area, turno, fecha_informe, analista, correo_analista
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record["familia_cargo"], record["area"], record["turno"],
                    record["fecha_informe"], record["analista"], record["correo_analista"],
                ),
            )
            request_id = cursor.lastrowid
            db.commit()
        return str(request_id)

    def list_applications(self):
        with connect() as db:
            rows = db.execute(
                """
                SELECT id_postulacion AS id, codigo, nombre_completo, rut, email, telefono,
                       cargo, centro_trabajo, localidad, turno, estado, resultado,
                       fecha_informe, fecha_registro, oferta_id
                FROM postulacion ORDER BY id_postulacion DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_application(self, application_id):
        try:
            numeric_id = int(application_id)
        except ValueError:
            return None
        with connect() as db:
            row = db.execute("SELECT * FROM postulacion WHERE id_postulacion = ?", (numeric_id,)).fetchone()
            calendar = db.execute('SELECT datos FROM calendario WHERE id_postulacion = ?', (numeric_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        if result.get('oferta_snapshot'):
            result['oferta_snapshot'] = json.loads(result['oferta_snapshot'])
        if (result.get('cv_ruta') or '').startswith('{'):
            result['cv_drive'] = json.loads(result['cv_ruta'])
        if calendar:
            result['calendar'] = json.loads(calendar['datos'])
        return result

    def save_calendar(self, application_id, event, user_email):
        with connect() as db:
            db.execute('INSERT INTO calendario (id_postulacion, datos) VALUES (?, ?) ON CONFLICT(id_postulacion) DO UPDATE SET datos=excluded.datos',
                       (int(application_id), json.dumps({**event, 'usuario': user_email})))
        return True

    def update_evaluation(self, application_id, status, result, notes, user_email):
        try:
            numeric_id = int(application_id)
        except ValueError:
            return False
        with connect() as db:
            current = db.execute("SELECT estado FROM postulacion WHERE id_postulacion = ?", (numeric_id,)).fetchone()
            if not current:
                return False
            if transition_error(current["estado"], status, result, notes):
                return False
            db.execute(
                """UPDATE postulacion SET estado = ?, resultado = ?, nota_evaluacion = ?,
                   fecha_actualizacion = CURRENT_TIMESTAMP WHERE id_postulacion = ?""",
                (status, result, notes, numeric_id),
            )
            db.execute(
                "INSERT INTO auditoria (id_postulacion, estado_anterior, estado_nuevo, usuario) VALUES (?, ?, ?, ?)",
                (numeric_id, current["estado"], status, user_email),
            )
            db.commit()
        return True

    def summary(self):
        with connect() as db:
            total = db.execute("SELECT COUNT(*) FROM postulacion").fetchone()[0]
            pending = db.execute("SELECT COUNT(*) FROM postulacion WHERE estado IN ('POSTULADO', 'EN_REVISION', 'CITADO')").fetchone()[0]
            evaluated = db.execute("SELECT COUNT(*) FROM postulacion WHERE estado IN ('EVALUADO', 'APTO', 'NO_APTO')").fetchone()[0]
        return {"total": total, "pendientes": pending, "evaluados": evaluated}

    def clear_applications(self):
        with connect() as db:
            db.execute("DELETE FROM auditoria")
            db.execute("DELETE FROM postulacion")
            db.commit()
        return True

    def seed_applications(self):
        self.clear_applications()
        candidates = [
            {
                "codigo": "AQ-20261105-C01",
                "rut": "18.456.789-K",
                "nombre_completo": "Carlos Mendoza Silva",
                "email": "carlos.mendoza@correo.demo",
                "telefono": "+56 9 8765 4321",
                "cargo": "Operario de Centro de Cultivo",
                "familia_cargo": "Operativo",
                "centro_trabajo": "Centro Melinka 04",
                "localidad": "Melinka",
                "area": "Centro de cultivo",
                "turno": "14x14",
                "analista": "Benjamín Reclutador",
                "correo_analista": "aquachileduoc@gmail.com",
                "fecha_informe": "2026-11-15",
                "observaciones": "Experiencia previa de 3 años en pontón marítimo y alimentación de salmones.",
                "cv_nombre": "CV_Carlos_Mendoza_Operario.pdf",
                "cv_ruta": str(BASE_DIR.parent / "cvs_ejemplo" / "CV_Carlos_Mendoza_Operario.pdf"),
                "estado": "POSTULADO",
                "resultado": None,
                "nota_evaluacion": None,
            },
            {
                "codigo": "AQ-20261105-C02",
                "rut": "16.782.341-6",
                "nombre_completo": "Camila Soto Navarrete",
                "email": "camila.soto@correo.demo",
                "telefono": "+56 9 7654 3210",
                "cargo": "Jefe de Centro de Cultivo",
                "familia_cargo": "Supervisión o jefatura",
                "centro_trabajo": "Piscicultura Calbuco",
                "localidad": "Calbuco",
                "area": "Piscicultura",
                "turno": "14x14",
                "analista": "Benjamín Reclutador",
                "correo_analista": "aquachileduoc@gmail.com",
                "fecha_informe": "2026-11-18",
                "observaciones": "Ingeniera en Acuicultura, 5 años liderando faenas de biomasa y estándares sanitarios.",
                "cv_nombre": "CV_Camila_Soto_Jefa_Centro.pdf",
                "cv_ruta": str(BASE_DIR.parent / "cvs_ejemplo" / "CV_Camila_Soto_Jefa_Centro.pdf"),
                "estado": "EN_REVISION",
                "resultado": None,
                "nota_evaluacion": "Entrevista preliminar positiva; antecedentes verificados con jefatura anterior.",
            },
            {
                "codigo": "AQ-20261105-C03",
                "rut": "15.321.654-8",
                "nombre_completo": "Diego Valenzuela Castro",
                "email": "diego.valenzuela@correo.demo",
                "telefono": "+56 9 6543 2109",
                "cargo": "Técnico de Mantenimiento",
                "familia_cargo": "Técnico",
                "centro_trabajo": "Planta Quellón",
                "localidad": "Quellón",
                "area": "Planta de proceso",
                "turno": "5x2",
                "analista": "Benjamín Reclutador",
                "correo_analista": "aquachileduoc@gmail.com",
                "fecha_informe": "2026-11-10",
                "observaciones": "Técnico electromecánico con certificación de soldadura y motores marinos.",
                "cv_nombre": "CV_Diego_Valenzuela_Mantenimiento.pdf",
                "cv_ruta": str(BASE_DIR.parent / "cvs_ejemplo" / "CV_Diego_Valenzuela_Mantenimiento.pdf"),
                "estado": "APTO",
                "resultado": "APTO",
                "nota_evaluacion": "Perfil psicolaboral altamente recomendado para turnos de alta exigencia operacional.",
            },
            {
                "codigo": "AQ-20261105-C04",
                "rut": "19.876.543-2",
                "nombre_completo": "Valentina Ríos Morales",
                "email": "valentina.rios@correo.demo",
                "telefono": "+56 9 5432 1098",
                "cargo": "Asistente de Biomasa",
                "familia_cargo": "Técnico",
                "centro_trabajo": "Centro Chiloé Sur",
                "localidad": "Castro",
                "area": "Centro de cultivo",
                "turno": "14x14",
                "analista": "Benjamín Reclutador",
                "correo_analista": "aquachileduoc@gmail.com",
                "fecha_informe": "2026-11-12",
                "observaciones": "Bióloga Marina con manejo de muestreo de peso y fotoperíodo.",
                "cv_nombre": "CV_Valentina_Rios.pdf",
                "cv_ruta": str(BASE_DIR.parent / "cvs_ejemplo" / "CV_Camila_Soto_Jefa_Centro.pdf"),
                "estado": "EVALUADO",
                "resultado": "RESERVA",
                "nota_evaluacion": "Excelente perfil técnico. Queda en lista de reserva para rotación de diciembre.",
            },
        ]
        with connect() as db:
            for c in candidates:
                cursor = db.execute(
                    """
                    INSERT INTO postulacion (
                        codigo, rut, nombre_completo, email, telefono, cargo, familia_cargo,
                        centro_trabajo, localidad, area, turno, analista, correo_analista,
                        fecha_informe, observaciones, cv_nombre, cv_ruta, estado, resultado, nota_evaluacion
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c["codigo"], c["rut"], c["nombre_completo"], c["email"], c["telefono"],
                        c["cargo"], c["familia_cargo"], c["centro_trabajo"], c["localidad"],
                        c["area"], c["turno"], c["analista"], c["correo_analista"], c["fecha_informe"],
                        c["observaciones"], c["cv_nombre"], c["cv_ruta"], c["estado"], c["resultado"], c["nota_evaluacion"],
                    ),
                )
                db.execute(
                    "INSERT INTO auditoria (id_postulacion, estado_nuevo, usuario) VALUES (?, ?, 'SIMULACION_DEMO')",
                    (cursor.lastrowid, c["estado"]),
                )
            db.commit()
        return True

    def simulate_one(self):
        code = f"AQ-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(2).upper()}"
        record = {
            "codigo": code,
            "rut": "17.654.321-5",
            "nombre_completo": "Rodrigo Lagos Pineda",
            "email": "rodrigo.lagos@correo.demo",
            "telefono": "+56 9 9123 4567",
            "cargo": "Operario de Centro de Cultivo",
            "familia_cargo": "Operativo",
            "centro_trabajo": "Centro Melinka 04",
            "localidad": "Melinka",
            "area": "Centro de cultivo",
            "turno": "14x14",
            "analista": "Benjamín Reclutador",
            "correo_analista": "aquachileduoc@gmail.com",
            "fecha_informe": "2026-11-20",
            "observaciones": "Postulación recibida en tiempo real durante la simulación de evaluación.",
            "cv_nombre": "CV_Rodrigo_Lagos.pdf",
            "cv_referencia": str(BASE_DIR.parent / "cvs_ejemplo" / "CV_Carlos_Mendoza_Operario.pdf"),
        }
        return self.create_application(record)

    def get_cv(self, application_id):
        record = self.get_application(application_id)
        if record and record.get('cv_drive'):
            from .google_services import download_cv
            return record['cv_nombre'], record['cv_drive']['mime'], download_cv(record['cv_drive'])
        if not record or not record.get("cv_ruta"):
            return None
        path = Path(record["cv_ruta"])
        if not path.exists():
            return None
        return record["cv_nombre"], "application/octet-stream", path.read_bytes()


class MongoRepository(MongoOffers):
    name = "mongodb"

    def __init__(self, uri, database_name):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.db = self.client[database_name]
        self.files = GridFS(self.db, collection="curriculums")

    def initialize(self):
        self.ping()
        self.db.usuarios.create_index([("email", ASCENDING)], unique=True)
        self.db.postulaciones.create_index([("codigo", ASCENDING)], unique=True)
        self.db.postulaciones.create_index([("fecha_registro", DESCENDING)])
        self.db.auditorias.create_index([("id_postulacion", ASCENDING), ("fecha_evento", DESCENDING)])
        for user in DEMO_USERS:
            initial_user = {"email": user["email"]}
            self.db.usuarios.update_one(
                {"email": user["email"]},
                {"$set": {
                    "nombre": user["nombre"], "rol": user["rol"],
                    "clave": user["clave"], "activo": user["activo"],
                }, "$setOnInsert": initial_user},
                upsert=True,
            )
        self.db.usuarios.update_many(
            {"email": {"$in": list(LEGACY_DEMO_EMAILS)}}, {"$set": {"activo": False}}
        )

    def ping(self):
        self.client.admin.command("ping")

    @staticmethod
    def _serialize(document):
        if not document:
            return None
        result = dict(document)
        result["id"] = str(result.pop("_id"))
        for key, value in tuple(result.items()):
            if isinstance(value, datetime):
                result[key] = value.isoformat()
            elif isinstance(value, ObjectId):
                result[key] = str(value)
        return result

    def authenticate(self, email, password):
        user = self.db.usuarios.find_one({"email": {"$regex": f"^{re.escape(email.strip())}$", "$options": "i"}, "activo": True})
        if not user or not verify_password(password, user.get("clave")):
            return None
        if not is_password_hash(user.get("clave")):
            user["clave"] = hash_password(password)
            self.db.usuarios.update_one({"_id": user["_id"]}, {"$set": {"clave": user["clave"]}})
        public_user = self._serialize(user)
        public_user.pop("clave", None)
        return public_user

    def save_cv(self, code, filename, content_type, content, candidate_name=None):
        file_id = self.files.put(content, filename=filename, content_type=content_type, codigo=code)
        return str(file_id)

    def create_application(self, record):
        now = datetime.now(timezone.utc)
        record = dict(record)
        cv_reference = record.pop("cv_referencia")
        document = {
            **record,
            **({'cv_drive': cv_reference} if isinstance(cv_reference, dict) else {'cv_file_id': ObjectId(cv_reference)}),
            "estado": "POSTULADO",
            "resultado": None,
            "nota_evaluacion": None,
            "fecha_registro": now,
            "fecha_actualizacion": now,
        }
        result = self.db.postulaciones.insert_one(document)
        self.db.auditorias.insert_one({
            "id_postulacion": result.inserted_id,
            "estado_anterior": None,
            "estado_nuevo": "POSTULADO",
            "usuario": "FORMULARIO_PUBLICO",
            "fecha_evento": now,
        })
        return str(result.inserted_id)

    def create_analyst_request(self, record):
        document = {**record, "fecha_registro": datetime.now(timezone.utc)}
        result = self.db.solicitudes_evaluacion.insert_one(document)
        return str(result.inserted_id)

    def list_applications(self):
        projection = {"cv_file_id": 0, "observaciones": 0, "nota_evaluacion": 0}
        return [self._serialize(item) for item in self.db.postulaciones.find({}, projection).sort("fecha_registro", DESCENDING)]

    def get_application(self, application_id):
        if not ObjectId.is_valid(application_id):
            return None
        return self._serialize(self.db.postulaciones.find_one({"_id": ObjectId(application_id)}, {"cv_file_id": 0}))

    def update_evaluation(self, application_id, status, result, notes, user_email):
        if not ObjectId.is_valid(application_id):
            return False
        object_id = ObjectId(application_id)
        current = self.db.postulaciones.find_one({"_id": object_id}, {"estado": 1})
        if not current:
            return False
        if transition_error(current.get("estado"), status, result, notes):
            return False
        now = datetime.now(timezone.utc)
        self.db.postulaciones.update_one(
            {"_id": object_id},
            {"$set": {"estado": status, "resultado": result, "nota_evaluacion": notes, "fecha_actualizacion": now}},
        )
        self.db.auditorias.insert_one({
            "id_postulacion": object_id,
            "estado_anterior": current["estado"],
            "estado_nuevo": status,
            "usuario": user_email,
            "fecha_evento": now,
        })
        return True

    def summary(self):
        return {
            "total": self.db.postulaciones.count_documents({}),
            "pendientes": self.db.postulaciones.count_documents({"estado": {"$in": ["POSTULADO", "EN_REVISION", "CITADO"]}}),
            "evaluados": self.db.postulaciones.count_documents({"estado": {"$in": ["EVALUADO", "APTO", "NO_APTO"]}}),
        }

    def get_cv(self, application_id):
        if not ObjectId.is_valid(application_id):
            return None
        record = self.db.postulaciones.find_one({"_id": ObjectId(application_id)}, {"cv_file_id": 1, "cv_nombre": 1, "cv_drive": 1})
        if record and record.get('cv_drive'):
            from .google_services import download_cv
            return record['cv_nombre'], record['cv_drive']['mime'], download_cv(record['cv_drive'])
        if not record or not record.get("cv_file_id"):
            return None
        stored = self.files.get(record["cv_file_id"])
        return record["cv_nombre"], stored.content_type or "application/octet-stream", stored.read()


    def save_calendar(self, application_id, event, user_email):
        return self.db.postulaciones.update_one(
            {'_id': ObjectId(application_id)},
            {'$set': {'calendar': {**event, 'usuario': user_email}, 'fecha_actualizacion': datetime.now(timezone.utc)}}
        ).matched_count == 1


def create_repository():
    mode = os.getenv("AQUACHILE_DB_MODE", "sqlite").lower()
    if mode == "mongodb":
        uri = os.getenv("MONGODB_URI")
        if not uri:
            raise RuntimeError("MONGODB_URI es obligatorio cuando AQUACHILE_DB_MODE=mongodb")
        return MongoRepository(uri, os.getenv("MONGODB_DATABASE", "aquachile"))
    return SQLiteRepository()

