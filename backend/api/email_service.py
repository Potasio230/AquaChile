import base64
import json
import logging
import os
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage
from html import escape
from pathlib import Path


logger = logging.getLogger(__name__)
TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
RESEND_API_URL = "https://api.resend.com/emails"
# Cloudflare rechaza el User-Agent por defecto de urllib ("Python-urllib/...") con 1010.
RESEND_USER_AGENT = "AquaChile/1.0"


def _smtp_config():
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    if not host or not user or not password:
        return None
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        port = 587
    sender = os.getenv("SMTP_FROM", user).strip() or user
    security = os.getenv("SMTP_SECURITY", "starttls").strip().lower()
    try:
        timeout = float(os.getenv("SMTP_TIMEOUT_SECONDS", "10"))
    except ValueError:
        timeout = 10.0
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "sender": sender,
        "security": security,
        "timeout": timeout,
    }


def _config():
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("RESEND_FROM", "AquaChile <onboarding@resend.dev>").strip()
    if api_key and sender:
        return api_key, sender
    smtp_cfg = _smtp_config()
    if smtp_cfg:
        return "smtp", smtp_cfg
    return None


def _render_template(filename, values):
    content = (TEMPLATES_DIR / filename).read_text(encoding="utf-8")
    for key, value in values.items():
        content = content.replace("{{" + key + "}}", escape(str(value or ""), quote=True))
    return content


def _send_via_smtp(smtp_cfg, recipient, subject, html_body, text_body, attachment=None):
    """Envía un correo HTML (con adjunto opcional) mediante SMTP."""
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = smtp_cfg["sender"]
    message["To"] = recipient
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    if attachment:
        filename, content_type, content = attachment
        mime = (content_type or "application/octet-stream").split("/", 1)
        maintype = mime[0] if len(mime) == 2 else "application"
        subtype = mime[1] if len(mime) == 2 else "octet-stream"
        message.add_attachment(
            content,
            maintype=maintype,
            subtype=subtype,
            filename=Path(filename).name,
        )

    if smtp_cfg["security"] == "ssl":
        with smtplib.SMTP_SSL(smtp_cfg["host"], smtp_cfg["port"], timeout=smtp_cfg["timeout"]) as server:
            server.login(smtp_cfg["user"], smtp_cfg["password"])
            server.send_message(message)
    else:
        with smtplib.SMTP(smtp_cfg["host"], smtp_cfg["port"], timeout=smtp_cfg["timeout"]) as server:
            if smtp_cfg["security"] == "starttls":
                server.starttls()
            server.login(smtp_cfg["user"], smtp_cfg["password"])
            server.send_message(message)


def _send_email(config, recipient, subject, html_body, text_body, attachment=None):
    """Envía un correo usando Resend API o SMTP (con fallback automático si Resend devuelve 403)."""
    if config[0] == "smtp":
        _send_via_smtp(config[1], recipient, subject, html_body, text_body, attachment)
        return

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
        if error.code == 403:
            smtp_cfg = _smtp_config()
            if smtp_cfg:
                logger.info("Resend devolvió 403 para %s; usando respaldo SMTP.", recipient)
                _send_via_smtp(smtp_cfg, recipient, subject, html_body, text_body, attachment)
                return
        raise OSError(f"Resend {error.code}: {detail}") from error


def send_test_notification():
    """Envía el correo de prueba del botón del home con la config del servidor."""
    config = _config()
    if not config:
        return {"estado": "no_configurado", "detalle": "Configura RESEND_API_KEY/RESEND_FROM o SMTP en .env"}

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
    analyst_email = (record.get("correo_analista") or os.getenv("ANALYST_NOTIFICATION_EMAIL", "")).strip()
    analyst_name = (record.get("analista") or "Equipo de Selección AquaChile").strip()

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
        "analista": analyst_name,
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
    if analyst_email:
        notifications.append(
            (
                "analista",
                analyst_email,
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
