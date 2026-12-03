import base64
import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

from backend.api import database
from backend.api.repository import SQLiteRepository
from backend.api.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    is_password_hash,
    verify_password,
)


class PasswordSecurityTests(unittest.TestCase):
    def test_hash_verifies_password_without_storing_plaintext(self):
        stored = hash_password("correct horse battery staple")

        self.assertTrue(is_password_hash(stored))
        self.assertNotEqual(stored, "correct horse battery staple")
        self.assertTrue(verify_password("correct horse battery staple", stored))
        self.assertFalse(verify_password("wrong password", stored))
        self.assertFalse(verify_password("password", "pbkdf2_sha256$bad$hex"))

    def test_legacy_plaintext_password_is_upgraded_on_successful_login(self):
        original_path = database.DB_PATH
        with tempfile.TemporaryDirectory() as temp_directory:
            database.DB_PATH = Path(temp_directory) / "test.db"
            try:
                repository = SQLiteRepository()
                repository.initialize()
                with database.connect() as connection:
                    connection.execute(
                        "INSERT INTO usuario (nombre, email, rol, clave) VALUES (?, ?, ?, ?)",
                        ("Legacy User", "legacy@example.test", "ANALISTA", "legacy-password"),
                    )
                    connection.commit()

                self.assertIsNotNone(repository.authenticate("legacy@example.test", "legacy-password"))
                with database.connect() as connection:
                    stored = connection.execute(
                        "SELECT clave FROM usuario WHERE email = ?", ("legacy@example.test",)
                    ).fetchone()["clave"]
                self.assertTrue(is_password_hash(stored))
                self.assertTrue(verify_password("legacy-password", stored))
            finally:
                database.DB_PATH = original_path


class JwtSecurityTests(unittest.TestCase):
    secret = "test-secret-key-with-at-least-32-bytes"
    user = {"email": "psicologo@example.test", "nombre": "Psicóloga", "rol": "PSICOLOGO"}

    def test_emite_y_valida_jwt_hs256_con_rol_y_vencimiento(self):
        token = create_access_token(self.user, self.secret, now=1_000, lifetime=300)

        claims = decode_access_token(token, self.secret, now=1_100)

        self.assertEqual(claims["sub"], self.user["email"])
        self.assertEqual(claims["role"], "PSICOLOGO")
        self.assertEqual(claims["exp"], 1_300)

    def test_rechaza_token_vencido(self):
        token = create_access_token(self.user, self.secret, now=1_000, lifetime=10)

        with self.assertRaisesRegex(ValueError, "vencido"):
            decode_access_token(token, self.secret, now=1_010)

    def test_rechaza_firma_alterada_o_secreto_incorrecto(self):
        token = create_access_token(self.user, self.secret, now=1_000)
        parts = token.split(".")
        parts[1] = parts[1][:-1] + ("A" if parts[1][-1] != "A" else "B")

        with self.assertRaises(ValueError):
            decode_access_token(".".join(parts), self.secret, now=1_001)
        with self.assertRaisesRegex(ValueError, "Firma"):
            decode_access_token(token, "another-secret-with-at-least-32-bytes", now=1_001)

    def test_rechaza_claves_cortas_y_roles_desconocidos(self):
        with self.assertRaisesRegex(ValueError, "32 bytes"):
            create_access_token(self.user, "short")
        with self.assertRaisesRegex(ValueError, "rol"):
            create_access_token({**self.user, "rol": "INVITADO"}, self.secret)
        with self.assertRaisesRegex(ValueError, "32 bytes"):
            decode_access_token("a.b.c", "short")

    def test_rechaza_token_mal_formado(self):
        with self.assertRaisesRegex(ValueError, "mal formado"):
            decode_access_token("no-es-un-jwt", self.secret)

    def test_rechaza_algoritmo_y_claims_no_permitidos(self):
        def signed_token(header, payload):
            def encode(value):
                raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
                return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

            first, second = encode(header), encode(payload)
            signing_input = f"{first}.{second}"
            signature = hmac.new(self.secret.encode(), signing_input.encode("ascii"), hashlib.sha256).digest()
            third = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
            return f"{signing_input}.{third}"

        payload = {"sub": self.user["email"], "role": "PSICOLOGO", "exp": 2_000}
        with self.assertRaisesRegex(ValueError, "Algoritmo"):
            decode_access_token(signed_token({"alg": "none", "typ": "JWT"}, payload), self.secret, now=1_000)
        with self.assertRaisesRegex(ValueError, "Claims"):
            decode_access_token(signed_token({"alg": "HS256", "typ": "JWT"}, {**payload, "role": "INVITADO"}), self.secret, now=1_000)


if __name__ == "__main__":
    unittest.main()
