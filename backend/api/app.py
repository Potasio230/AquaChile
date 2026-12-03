import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from typing import Annotated

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .repository import create_repository
from .email_service import send_application_notifications, send_test_notification
from . import google_services
from .security import create_access_token, decode_access_token, JWT_LIFETIME_SECONDS
from .workflow import transition_error
from .offers import OfferRequest, PublicationRequest, public_offer


load_dotenv(Path(__file__).resolve().parents[2] / ".env")
repository = create_repository()

app = FastAPI(title="AquaChile - API de Evaluaciones", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174"
    ).split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

INTERNAL_ROLES = {"ADMIN", "ANALISTA", "PSICOLOGO"}
EVALUATION_ROLES = {"PSICOLOGO"}
ESTADOS = {"POSTULADO", "EN_REVISION", "CITADO", "EVALUADO", "APTO", "NO_APTO", "CANCELADO"}
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}
MAX_CV_SIZE = 10 * 1024 * 1024


class LoginRequest(BaseModel):
    email: str
    clave: str


class EvaluacionRequest(BaseModel):
    estado: str
    resultado: str | None = None
    nota_evaluacion: str | None = None


class CitaRequest(BaseModel):
    inicio: datetime
    duracion_minutos: int = Field(default=60, ge=15, le=180)


class AnalistaRequest(BaseModel):
    familia_cargo: str
    area: str
    turno: str
    fecha_informe: str
    analista: str
    correo_analista: str


def get_jwt_secret():
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32 or secret.startswith("CAMBIAR_"):
        raise RuntimeError("Configura JWT_SECRET_KEY con al menos 32 bytes en .env")
    return secret


def require_user(authorization: str | None, allowed_roles=None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Debes iniciar sesión")
    try:
        user = decode_access_token(authorization.removeprefix("Bearer "), get_jwt_secret())
    except (RuntimeError, ValueError) as error:
        raise HTTPException(status_code=401, detail="La sesión expiró o no es válida") from error
    if allowed_roles and user["role"] not in allowed_roles:
        raise HTTPException(status_code=403, detail="Tu rol no tiene permiso para esta función")
    return {"email": user["email"], "nombre": user["nombre"], "rol": user["role"]}


@app.on_event("startup")
def startup():
    get_jwt_secret()
    repository.initialize()


@app.get("/api/salud")
def health():
    repository.ping()
    return {"estado": "ok", "persistencia": repository.name}


@app.post("/api/auth/login")
def login(payload: LoginRequest):
    user = repository.authenticate(payload.email, payload.clave)
    if not user:
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")
    try:
        token = create_access_token(user, get_jwt_secret())
    except (RuntimeError, ValueError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"token": token, "token_type": "bearer", "expires_in": JWT_LIFETIME_SECONDS, "usuario": user}


@app.post("/api/postulaciones", status_code=201)
def create_application(
    nombre: str = Form(...),
    rut: str = Form(...),
    email: str = Form(...),
    telefono: str = Form(""),
    cargo: str = Form(...),
    familia_cargo: str = Form(...),
    centro_trabajo: str = Form(...),
    localidad: str = Form(...),
    area: str = Form(...),
    turno: str = Form(...),
    analista: str = Form(""),
    correo_analista: str = Form(""),
    fecha_informe: str = Form(...),
    observaciones: str = Form(""),
    cv: UploadFile = File(...),
    oferta_id: Annotated[str, Form()] = '',
):
    offer = None
    if oferta_id:
        offer = repository.get_offer(oferta_id)
        if not offer or not offer.get('publicada'):
            raise HTTPException(409, 'Esta oferta ya no está disponible para postular.')
        cargo = offer['cargo']
        familia_cargo = offer['familia_cargo']
        centro_trabajo = offer['centro_trabajo']
        localidad = offer['ubicacion']
        area = offer['area']
        turno = offer['turno']
    extension = Path(cv.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="El CV debe estar en formato PDF o Word")
    content = cv.file.read(MAX_CV_SIZE + 1)
    if len(content) > MAX_CV_SIZE:
        raise HTTPException(status_code=400, detail="El CV supera el máximo de 10 MB")

    if not nombre.strip() or len(nombre.strip()) > 150 or not content:
        raise HTTPException(422, 'Indica un nombre válido y un CV no vacío')
    mime = {'.pdf': 'application/pdf', '.doc': 'application/msword',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}[extension]
    valid_file = content.startswith(b'%PDF-') if extension == '.pdf' else content.startswith(bytes.fromhex('D0CF11E0A1B11AE1'))
    if extension == '.docx':
        try:
            with ZipFile(BytesIO(content)) as archive:
                valid_file = 'word/document.xml' in archive.namelist() and '[Content_Types].xml' in archive.namelist()
        except BadZipFile:
            valid_file = False
    if not valid_file:
        raise HTTPException(400, 'El contenido del archivo no corresponde a PDF o Word')
    filename = Path(cv.filename.replace('\\', '/')).name
    filename = ''.join(c for c in filename if ord(c) >= 32)[:180]
    code = f"AQ-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(8).upper()}"
    storage = os.getenv('CV_STORAGE', 'legacy').lower()
    if storage not in {'drive', 'legacy'}:
        raise HTTPException(503, 'CV_STORAGE debe ser drive o legacy')
    cv_reference = (google_services.upload_cv(code, nombre.strip(), filename, mime, content)
                    if storage == 'drive' else repository.save_cv(code, filename, mime, content))
    record = {
        "codigo": code,
        "rut": rut.strip(),
        "nombre_completo": nombre.strip(),
        "email": email.strip(),
        "telefono": telefono.strip(),
        "cargo": cargo,
        "familia_cargo": familia_cargo,
        "centro_trabajo": centro_trabajo,
        "localidad": localidad,
        "area": area,
        "turno": turno,
        "analista": analista,
        "correo_analista": correo_analista,
        "fecha_informe": fecha_informe,
        "observaciones": observaciones,
        "cv_nombre": filename,
        "cv_referencia": cv_reference,
    }
    if offer:
        record.update({'oferta_id': oferta_id, 'oferta_snapshot': public_offer(offer)})
    try:
        application_id = repository.create_application(record)
    except Exception:
        # A DB timeout may have committed the record: preserve the private CV for recovery.
        raise HTTPException(503, f'No se pudo confirmar el registro. Solicita revisión con el código {code} antes de reenviar.') from None
    email_status = send_application_notifications(record, content, cv.content_type)
    return {
        "id": application_id,
        "codigo": code,
        "mensaje": "Postulación registrada correctamente",
        "notificacion_email": email_status["estado"],
    }


@app.post("/api/correo-prueba")
def enviar_correo_prueba():
    resultado = send_test_notification()
    if resultado["estado"] in {"sin_destinatario", "no_configurado"}:
        raise HTTPException(status_code=400, detail=resultado["detalle"])
    return resultado


@app.post("/api/analistas", status_code=201)
def create_analyst_request(payload: AnalistaRequest):
    request_id = repository.create_analyst_request({
        "familia_cargo": payload.familia_cargo.strip(),
        "area": payload.area.strip(),
        "turno": payload.turno.strip(),
        "fecha_informe": payload.fecha_informe.strip(),
        "analista": payload.analista.strip(),
        "correo_analista": payload.correo_analista.strip(),
    })
    return {
        "id": request_id,
        "mensaje": "Datos del analista registrados correctamente",
    }


@app.get("/api/postulaciones")
def list_applications(authorization: str | None = Header(default=None)):
    require_user(authorization, INTERNAL_ROLES)
    return repository.list_applications()


@app.get("/api/postulaciones/{application_id}")
def get_application(application_id: str, authorization: str | None = Header(default=None)):
    require_user(authorization, INTERNAL_ROLES)
    record = repository.get_application(application_id)
    if not record:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    return record


@app.get("/api/postulaciones/{application_id}/cv")
def download_cv(application_id: str, authorization: str | None = Header(default=None)):
    require_user(authorization, INTERNAL_ROLES)
    stored_file = repository.get_cv(application_id)
    if not stored_file:
        raise HTTPException(status_code=404, detail="Currículum no encontrado")
    filename, content_type, content = stored_file
    return Response(
        content=content,
        media_type=content_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}"},
    )


@app.patch("/api/postulaciones/{application_id}/evaluacion")
def update_evaluation(
    application_id: str,
    payload: EvaluacionRequest,
    authorization: str | None = Header(default=None),
):
    user = require_user(authorization, EVALUATION_ROLES)
    new_status = payload.estado.upper()
    if new_status not in ESTADOS:
        raise HTTPException(status_code=400, detail="Estado de evaluación inválido")
    application = repository.get_application(application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    workflow_error = transition_error(
        application.get("estado"), new_status, payload.resultado, payload.nota_evaluacion
    )
    if workflow_error:
        raise HTTPException(status_code=409, detail=workflow_error)
    updated = repository.update_evaluation(
        application_id, new_status, payload.resultado, payload.nota_evaluacion, user["email"]
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    return {"mensaje": "Evaluación actualizada", "estado": new_status}


@app.get("/api/dashboard/resumen")
def dashboard_summary(authorization: str | None = Header(default=None)):
    require_user(authorization, INTERNAL_ROLES)
    return repository.summary()


@app.get('/api/integraciones/google')
def google_configuration(authorization: str | None = Header(default=None)):
    require_user(authorization)
    return {'credenciales_presentes': google_services.credentials_path().is_file(),
            'almacenamiento_nuevos_cv': os.getenv('CV_STORAGE', 'legacy')}


@app.post('/api/postulaciones/{application_id}/entrevista')
def schedule_interview(application_id: str, payload: CitaRequest, authorization: str | None = Header(default=None)):
    user = require_user(authorization, EVALUATION_ROLES)
    record = repository.get_application(application_id)
    if not record:
        raise HTTPException(404, 'Postulación no encontrada')
    event = google_services.calendar_event(record, payload.inicio, payload.duracion_minutos)
    try:
        if not repository.save_calendar(application_id, event, user['email']):
            raise ValueError('Postulación no disponible')
    except Exception:
        raise HTTPException(503, 'Google guardó la cita pero no se confirmó en la base. Reintenta con la misma fecha; no se duplicará el evento.') from None
    return {'mensaje': 'Entrevista guardada en Google Calendar', 'calendar': event}


@app.get('/api/ofertas', tags=['Ofertas'])
def public_offers(q: str = '', familia: str = ''):
    offers = repository.list_offers(published_only=True)
    query = q.strip().casefold()
    return [public_offer(item) for item in offers
            if (not familia or item['familia_cargo'] == familia)
            and (not query or query in ' '.join(str(item.get(key, '')) for key in ('cargo', 'ubicacion', 'descripcion')).casefold())]


@app.get('/api/ofertas/{offer_id}', tags=['Ofertas'])
def public_offer_detail(offer_id: str):
    offer = repository.get_offer(offer_id)
    if not offer or not offer['publicada']:
        raise HTTPException(404, 'Oferta no disponible')
    return public_offer(offer)


@app.get('/api/admin/ofertas', tags=['Ofertas'])
def admin_offers(authorization: str | None = Header(default=None)):
    require_user(authorization, {'ADMIN'})
    return repository.list_offers()


@app.post('/api/admin/ofertas', status_code=201, tags=['Ofertas'])
def create_offer(payload: OfferRequest, authorization: str | None = Header(default=None)):
    user = require_user(authorization, {'ADMIN'})
    return repository.create_offer(payload.model_dump(), user['email'])


@app.put('/api/admin/ofertas/{offer_id}', tags=['Ofertas'])
def edit_offer(offer_id: str, payload: OfferRequest, authorization: str | None = Header(default=None)):
    require_user(authorization, {'ADMIN'})
    offer = repository.update_offer(offer_id, payload.model_dump())
    if not offer:
        raise HTTPException(404, 'Oferta no encontrada')
    return offer


@app.patch('/api/admin/ofertas/{offer_id}/publicacion', tags=['Ofertas'])
def publish_offer(offer_id: str, payload: PublicationRequest, authorization: str | None = Header(default=None)):
    require_user(authorization, {'ADMIN'})
    offer = repository.update_offer(offer_id, payload.model_dump())
    if not offer:
        raise HTTPException(404, 'Oferta no encontrada')
    return offer

