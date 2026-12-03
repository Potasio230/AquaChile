from collections import deque
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from .repository import create_repository
from .email_service import send_application_notifications
from .ai_service import (
    AIServiceError,
    analizar_candidato_cv,
    chat_salmon,
    redactar_informe_star,
)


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

TOKENS = {}
ESTADOS = {"POSTULADO", "EN_REVISION", "CITADO", "EVALUADO", "APTO", "NO_APTO", "CANCELADO"}
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}
MAX_CV_SIZE = 10 * 1024 * 1024
MAX_CHAT_MESSAGE_LEN = 500
MAX_NOTES_LEN = 8000
CHAT_RATE_LIMIT_MAX = 15
CHAT_RATE_LIMIT_WINDOW_SEC = 60
_CHAT_RATE_BUCKETS: dict[str, deque] = {}


def enforce_chat_rate_limit(client_key: str):
    now = time.monotonic()
    bucket = _CHAT_RATE_BUCKETS.setdefault(client_key, deque())
    while bucket and (now - bucket[0]) > CHAT_RATE_LIMIT_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= CHAT_RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=429,
            detail="Has enviado demasiadas consultas seguidas. Espera un minuto antes de volver a intentar.",
        )
    bucket.append(now)


class LoginRequest(BaseModel):
    email: str
    clave: str


class EvaluacionRequest(BaseModel):
    estado: str
    resultado: str | None = None
    nota_evaluacion: str | None = None


class ChatRequest(BaseModel):
    mensaje: str
    historial: list[dict] | None = None


class InformeStarRequest(BaseModel):
    notas_entrevista: str


def require_user(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Debes iniciar sesión")
    user = TOKENS.get(authorization.removeprefix("Bearer "))
    if not user:
        raise HTTPException(status_code=401, detail="La sesión expiró")
    return user


@app.on_event("startup")
def startup():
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
    token = secrets.token_urlsafe(32)
    TOKENS[token] = user
    return {"token": token, "usuario": user}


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
    analista: str = Form(...),
    correo_analista: str = Form(...),
    fecha_informe: str = Form(...),
    observaciones: str = Form(""),
    cv: UploadFile = File(...),
):
    extension = Path(cv.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="El CV debe estar en formato PDF o Word")
    content = cv.file.read(MAX_CV_SIZE + 1)
    if len(content) > MAX_CV_SIZE:
        raise HTTPException(status_code=400, detail="El CV supera el máximo de 10 MB")

    code = f"AQ-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3).upper()}"
    cv_reference = repository.save_cv(code, cv.filename, cv.content_type, content)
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
        "cv_nombre": cv.filename,
        "cv_referencia": cv_reference,
    }
    application_id = repository.create_application(record)
    email_status = send_application_notifications(record, content, cv.content_type)
    return {
        "id": application_id,
        "codigo": code,
        "mensaje": "Postulación registrada correctamente",
        "notificacion_email": email_status["estado"],
    }


@app.get("/api/postulaciones")
def list_applications(authorization: str | None = Header(default=None)):
    require_user(authorization)
    return repository.list_applications()


@app.get("/api/postulaciones/{application_id}")
def get_application(application_id: str, authorization: str | None = Header(default=None)):
    require_user(authorization)
    record = repository.get_application(application_id)
    if not record:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    return record


@app.get("/api/postulaciones/{application_id}/cv")
def download_cv(application_id: str, authorization: str | None = Header(default=None)):
    require_user(authorization)
    stored_file = repository.get_cv(application_id)
    if not stored_file:
        raise HTTPException(status_code=404, detail="Currículum no encontrado")
    filename, content_type, content = stored_file
    return Response(
        content=content,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.patch("/api/postulaciones/{application_id}/evaluacion")
def update_evaluation(
    application_id: str,
    payload: EvaluacionRequest,
    authorization: str | None = Header(default=None),
):
    user = require_user(authorization)
    new_status = payload.estado.upper()
    if new_status not in ESTADOS:
        raise HTTPException(status_code=400, detail="Estado de evaluación inválido")
    updated = repository.update_evaluation(
        application_id, new_status, payload.resultado, payload.nota_evaluacion, user["email"]
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    return {"mensaje": "Evaluación actualizada", "estado": new_status}


@app.get("/api/dashboard/resumen")
def dashboard_summary(authorization: str | None = Header(default=None)):
    require_user(authorization)
    return repository.summary()


@app.post("/api/demo/seed")
def demo_seed(authorization: str | None = Header(default=None)):
    require_user(authorization)
    repository.seed_applications()
    return {"mensaje": "Postulaciones de prueba cargadas correctamente"}


@app.post("/api/demo/clear")
def demo_clear(authorization: str | None = Header(default=None)):
    require_user(authorization)
    repository.clear_applications()
    return {"mensaje": "Bandeja limpiada correctamente"}


@app.post("/api/demo/simulate-one")
def demo_simulate_one(authorization: str | None = Header(default=None)):
    require_user(authorization)
    app_id = repository.simulate_one()
    return {"mensaje": "Nueva postulación simulada", "id": app_id}


@app.post("/api/ia/chat")
def ia_chat_salmon(payload: ChatRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    enforce_chat_rate_limit(client_ip)
    mensaje = (payload.mensaje or "").strip()
    if not mensaje:
        raise HTTPException(status_code=400, detail="El mensaje no puede estar vacío")
    if len(mensaje) > MAX_CHAT_MESSAGE_LEN:
        raise HTTPException(
            status_code=400,
            detail=f"El mensaje supera el máximo permitido de {MAX_CHAT_MESSAGE_LEN} caracteres",
        )
    try:
        return chat_salmon(mensaje, payload.historial)
    except AIServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@app.post("/api/ia/candidatos/{application_id}/analizar-cv")
def ia_analizar_candidato(application_id: str, authorization: str | None = Header(default=None)):
    require_user(authorization)
    record = repository.get_application(application_id)
    if not record:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    cv_file = repository.get_cv(application_id)
    try:
        return analizar_candidato_cv(record, cv_file)
    except AIServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@app.post("/api/ia/candidatos/{application_id}/redactar-informe")
def ia_redactar_informe(
    application_id: str,
    payload: InformeStarRequest,
    authorization: str | None = Header(default=None),
):
    require_user(authorization)
    notas = (payload.notas_entrevista or "").strip()
    if len(notas) < 10:
        raise HTTPException(
            status_code=400,
            detail="Ingresa al menos una nota breve de la entrevista para analizar bajo método STAR",
        )
    if len(notas) > MAX_NOTES_LEN:
        raise HTTPException(
            status_code=400,
            detail=f"Las notas superan el máximo permitido de {MAX_NOTES_LEN} caracteres",
        )
    record = repository.get_application(application_id)
    if not record:
        raise HTTPException(status_code=404, detail="Postulación no encontrada")
    try:
        return redactar_informe_star(record, notas)
    except AIServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error



