import base64
import hashlib
import hmac
import json
import secrets
import time


PASSWORD_HASH_PREFIX = "pbkdf2_sha256"
PASSWORD_HASH_ITERATIONS = 310_000
JWT_ALGORITHM = "HS256"
JWT_LIFETIME_SECONDS = 60 * 60


def _encode_segment(value):
    encoded = base64.urlsafe_b64encode(value).decode("ascii")
    return encoded.rstrip("=")


def _decode_segment(value):
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_access_token(user, secret, now=None, lifetime=JWT_LIFETIME_SECONDS):
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
        raise ValueError("JWT_SECRET_KEY debe tener al menos 32 bytes")
    issued_at = int(time.time() if now is None else now)
    payload = {
        "sub": str(user.get("email", "")),
        "email": str(user.get("email", "")),
        "nombre": str(user.get("nombre", "")),
        "role": str(user.get("rol", "")).upper(),
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    if not payload["sub"] or payload["role"] not in {"ADMIN", "ANALISTA", "PSICOLOGO"}:
        raise ValueError("Usuario o rol no válido para emitir un token")

    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    encoded_header = _encode_segment(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    encoded_payload = _encode_segment(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{encoded_header}.{encoded_payload}"
    signature = hmac.new(secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_encode_segment(signature)}"


def decode_access_token(token, secret, now=None):
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
        raise ValueError("JWT_SECRET_KEY debe tener al menos 32 bytes")
    try:
        encoded_header, encoded_payload, encoded_signature = token.split(".")
        header = json.loads(_decode_segment(encoded_header))
        payload = json.loads(_decode_segment(encoded_payload))
        signature = _decode_segment(encoded_signature)
    except (AttributeError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise ValueError("Token JWT mal formado") from error

    if header != {"alg": JWT_ALGORITHM, "typ": "JWT"}:
        raise ValueError("Algoritmo JWT no permitido")
    signing_input = f"{encoded_header}.{encoded_payload}"
    expected = hmac.new(secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise ValueError("Firma JWT inválida")

    current_time = int(time.time() if now is None else now)
    if not isinstance(payload.get("exp"), int) or current_time >= payload["exp"]:
        raise ValueError("Token JWT vencido")
    if not payload.get("sub") or payload.get("role") not in {"ADMIN", "ANALISTA", "PSICOLOGO"}:
        raise ValueError("Claims JWT inválidos")
    return payload


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return f"{PASSWORD_HASH_PREFIX}${PASSWORD_HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def is_password_hash(value):
    return isinstance(value, str) and value.startswith(f"{PASSWORD_HASH_PREFIX}$")


def verify_password(password, stored_value):
    if not is_password_hash(stored_value):
        return hmac.compare_digest(password, stored_value or "")

    try:
        _, iterations, salt_hex, digest_hex = stored_value.split("$", 3)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)
