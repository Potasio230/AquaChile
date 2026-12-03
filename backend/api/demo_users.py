from .security import hash_password


DEMO_USERS = [
    {
        "nombre": "Administrador AquaChile",
        "email": "rrhh@aquachile.demo",
        "rol": "ADMIN",
        "clave": hash_password("123456"),
        "activo": True,
    },
    {
        "nombre": "Equipo de Reclutamiento y Psicología",
        "email": "equipo@aquachile.demo",
        "rol": "PSICOLOGO",
        "clave": hash_password("123456"),
        "activo": True,
    },
]

LEGACY_DEMO_EMAILS = ("reclutamiento@aquachile.demo", "psicologo@aquachile.demo")
