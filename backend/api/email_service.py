import base64
import json
import logging
import os
import urllib.error
import urllib.request
from html import escape
from pathlib import Path


logger = logging.getLogger(__name__)
TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
RESEND_API_URL = "https://api.resend.com/emails"
# Cloudflare rechaza el User-Agent por defecto de urllib ("Python-urllib/...") con 1010.
RESEND_USER_AGENT = "AquaChile/1.0"


def _config():
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("RESEND_FROM", "AquaChile <onboarding@resend.dev>").strip()
    if not api_key or not sender:
        return None
    return api_key, sender


def _render_template(filename, values):
    content = (TEMPLATES_DIR / filename).read_text(encoding="utf-8")
    for key, value in values.items():
        content = content.replace("{{" + key + "}}", escape(str(value or ""), quote=True))
    return content


def _send_email(config, recipient, subject, html_body, text_body, attachment=None):
    """Envía un correo usando la API REST de Resend."""
    api_key, sender = config
    payload = {
        "from": sender,
        "to": [recipient],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    if attachment:
        filename, content_type, content = attachment
        payload["attachments"] = [{
            "filename": Path(filename).name,
            "content": base64.b64encode(content).decode("ascii"),
            "content_type": content_type or "application/octet-stream",
        }]

    request = urllib.request.Request(
        RESEND_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": RESEND_USER_AGENT,
        },
        method="POST",
    )
    timeout = float(os.getenv("RESEND_TIMEOUT_SECONDS", "10"))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300]
        raise OSError(f"Resend {error.code}: {detail}") from error


def send_test_notification():
    """Envía el correo de prueba del botón del home con la config del servidor."""
    config = _config()
    if not config:
        return {"estado": "no_configurado", "detalle": "Configura RESEND_API_KEY y RESEND_FROM en .env"}

    recipient = os.getenv("CORREO_PRUEBA", "").strip()
    if not recipient:
        return {"estado": "sin_destinatario", "detalle": "Configura CORREO_PRUEBA en .env"}

    html = _render_template("email_prueba.html", {
        "nombre": "Carlos Mendoza Silva",
        "correo": "carlos.mendoza@correo.demo",
        "cargo": "Operario de Centro de Cultivo",
    })
    try:
        _send_email(
            config,
            recipient,
            "Confirmación de postulación - AquaChile",
            html,
            "Correo de prueba de AquaChile",
        )
    except (OSError, ValueError) as error:
        logger.warning("No se pudo enviar el correo de prueba: %s", error)
        return {"estado": "fallido", "detalle": str(error)}
    return {"estado": "enviado", "destinatario": recipient}


def send_application_notifications(record, cv_content, cv_content_type=None):
    """Send candidate confirmation and analyst notification independently."""
    config = _config()
    if not config:
        return {"estado": "no_configurado", "candidato": False, "analista": False}

    portal_url = os.getenv("PUBLIC_APP_URL", "http://localhost:5173").rstrip("/")
    dashboard_url = os.getenv("INTERNAL_APP_URL", "http://localhost:5173").rstrip("/")
    candidate_values = {
        "nombre": record["nombre_completo"],
        "codigo_solicitud": record["codigo"],
        "cargo": record["cargo"],
        "centro_trabajo": record["centro_trabajo"],
        "localidad": record["localidad"],
        "turno": record["turno"],
        "url_portal": portal_url,
    }
    analyst_values = {
        "analista": record["analista"],
        "nombre": record["nombre_completo"],
        "identificador": record["rut"],
        "cargo": record["cargo"],
        "area": record["area"],
        "familiaCargo": record["familia_cargo"],
        "centroTrabajo": record["centro_trabajo"],
        "localidad": record["localidad"],
        "turno": record["turno"],
        "fechaInforme": record["fecha_informe"],
        "url_dashboard": f"{dashboard_url}/gestion",
    }

    notifications = [
        (
            "candidato",
            record["email"],
            f"Postulación recibida · {record['codigo']}",
            "email_candidato.html",
            candidate_values,
            f"Hola {record['nombre_completo']}, recibimos tu postulación. Código: {record['codigo']}.",
            None,
        ),
    ]
    if record.get("correo_analista"):
        notifications.append(
            (
                "analista",
                record["correo_analista"],
                f"Nueva postulación · {record['codigo']}",
                "email_analista.html",
                analyst_values,
                f"Se recibió una postulación de {record['nombre_completo']}. Código: {record['codigo']}.",
                (record["cv_nombre"], cv_content_type or "application/octet-stream", cv_content),
            )
        )

    sent = {}
    expected = [notification[0] for notification in notifications]
    for key, recipient, subject, template, values, text_body, attachment in notifications:
        try:
            _send_email(
                config,
                recipient,
                subject,
                _render_template(template, values),
                text_body,
                attachment,
            )
            sent[key] = True
        except (OSError, ValueError) as error:
            logger.warning("No se pudo enviar la notificación de %s: %s", key, error)

    if not sent:
        status = "fallido"
    elif all(sent.get(name) for name in expected):
        status = "enviado"
    else:
        status = "parcial"
    return {
        "estado": status,
        "candidato": sent.get("candidato", False),
        "analista": sent.get("analista", False),
    }
