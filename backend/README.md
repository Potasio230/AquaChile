# Backend de integración con MongoDB

Este servicio usa FastAPI y admite MongoDB Atlas para que la aplicación pueda
desplegarse. Conserva SQLite únicamente como respaldo local sin Internet.

## Inicio en Windows (PowerShell)

```powershell
Copy-Item .env.example .env
# En .env, usa AQUACHILE_DB_MODE=sqlite para iniciar sin MongoDB Atlas.
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt
backend/.venv/Scripts/python -m uvicorn api.app:app --app-dir backend --reload --port 8001
```

Documentación de la API: `http://127.0.0.1:8001/docs`

El frontend de desarrollo (Vite) redirige `/api` a este puerto. Si cambiás el
puerto del backend, actualizá `VITE_API_PROXY_TARGET` en `.env`.

Ejecuta estos comandos desde la carpeta raíz del repositorio. El archivo `.env`
se lee desde esa carpeta.

Configura `JWT_SECRET_KEY` en `.env` con una clave aleatoria propia de al menos 32 bytes. Puedes generarla con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. No uses la clave de ejemplo ni la publiques.

### Inicio en macOS / Linux

```bash
cp .env.example .env
# En .env, usa AQUACHILE_DB_MODE=sqlite para iniciar sin MongoDB Atlas.
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
python -m uvicorn api.app:app --app-dir backend --reload --port 8001
```

## Configuración MongoDB Atlas

1. Crea un cluster gratuito en MongoDB Atlas.
2. Crea un usuario técnico de base de datos.
3. Autoriza la dirección IP del backend desplegado.
4. Copia `.env.example` como `.env` en la raíz del repositorio.
5. Reemplaza `MONGODB_URI` con la cadena entregada por Atlas y configura `AQUACHILE_DB_MODE=mongodb`.
6. No publiques `.env` en repositorios públicos: contiene credenciales. Usa una contraseña de aplicación exclusiva y revócala si se filtra.

Al iniciar la API se crean automáticamente las colecciones `usuarios`,
`postulaciones`, `auditorias`, `solicitudes_evaluacion`, `curriculums.files` y
`curriculums.chunks`, junto con sus índices. Los currículums se guardan usando GridFS. Las contraseñas se
almacenan con PBKDF2; las credenciales previas en texto plano se migran al hash
correcto cuando el usuario inicia sesión correctamente.

El inicio de sesión entrega un JWT HS256 válido por una hora. La API verifica
firma, vencimiento y rol en cada solicitud privada. Los roles tienen permisos
distintos:

| Rol | Permisos |
| --- | --- |
| ADMIN | Consulta postulaciones, fichas, CV y resumen; no puede cambiar fases ni editar evaluaciones. |
| ANALISTA | Rol disponible para cuentas particulares: consulta fichas en modo lectura. |
| PSICOLOGO | Consulta postulaciones y CV, y registra evaluaciones siguiendo la secuencia de fases. La cuenta demo compartida del equipo usa este rol. |

El flujo válido es `POSTULADO → EN_REVISION → CITADO → EVALUADO → APTO/NO_APTO`.
Se puede cancelar un proceso activo. Para pasar a `CITADO`, `EVALUADO`, `APTO` o
`NO_APTO`, se deben guardar un resultado y observaciones; la API impide saltar
fases, retroceder o reabrir un estado final.

El cierre de sesión elimina el token y los datos del usuario del almacenamiento
de la pestaña. Los tokens vencen automáticamente después de una hora.

Accesos de demostración (cambia estas claves antes de publicar el sistema):

- Administración: `rrhh@aquachile.demo` / `123456`.
- Equipo de Reclutamiento y Psicología: `equipo@aquachile.demo` / `123456`.

Ambas cuentas usan el mismo formulario `/acceso-interno`; al iniciar sesión se
abre el panel correspondiente al rol. `/administracion/acceso` es un alias que
muestra ese mismo formulario.

Al iniciar, la API desactiva las dos cuentas demo anteriores del equipo para dejar
un único acceso compartido. Las cuentas administrativas no se ven afectadas.

## Ofertas laborales y API

FastAPI publica la documentación interactiva en `/docs` (Swagger UI) y el esquema
OpenAPI en `/openapi.json`. Las operaciones principales de ofertas son:

| Operación | Ruta | Acceso |
| --- | --- | --- |
| Listar ofertas publicadas y filtrar | `GET /api/ofertas` | Público |
| Consultar una oferta publicada | `GET /api/ofertas/{id}` | Público |
| Listar, crear o editar ofertas | `GET/POST /api/admin/ofertas`, `PUT /api/admin/ofertas/{id}` | ADMIN |
| Publicar o retirar una oferta | `PATCH /api/admin/ofertas/{id}/publicacion` | ADMIN |
| Postular a una oferta publicada | `POST /api/postulaciones` con `oferta_id` y CV | Público |

La postulación conserva una referencia y una copia de los datos principales de la
oferta para mantener su contexto aunque después se edite o retire del portal.

## Inteligencia artificial (Gemini)

Configura estas variables en el `.env` de la raíz para activar el Asistente Salmón
y el copiloto de evaluación:

```dotenv
GEMINI_API_KEY=tu-api-key-de-gemini
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite
GEMINI_TIMEOUT_SECONDS=22
```

La API ofrece `POST /api/ia/chat` para orientación pública, y endpoints internos
para analizar un CV y redactar un borrador de informe STAR. Swagger muestra los
parámetros y respuestas. El análisis del CV transmite su contenido y antecedentes
de postulación al servicio Gemini configurado; usa únicamente datos ficticios en
la demostración. La IA entrega sugerencias y borradores, nunca decide por sí sola
si una persona es apta. El equipo debe revisar y confirmar cada resultado.

Las pruebas sustituyen las llamadas a Gemini, así que no consumen cuota ni envían
documentos al proveedor.

En modo SQLite los datos se crean en `backend/data/aquachile.db` y cada CV en una
carpeta por postulación: `backend/uploads/{nombre-postulante}-{codigo}/cv.pdf`
(o `.docx`). Estos archivos están excluidos de Git.

## Envío de correos

El backend envía una confirmación al correo del candidato y una notificación al
correo del analista indicado en el formulario. La notificación del analista lleva
el currículum adjunto. Los mensajes se envían mediante la API REST de Resend.
Configura estas variables en `.env`:

```dotenv
RESEND_API_KEY=re_TU_CLAVE_AQUI
RESEND_FROM=AquaChile <onboarding@resend.dev>
RESEND_TIMEOUT_SECONDS=10
CORREO_PRUEBA=aquachileduoc@gmail.com
PUBLIC_APP_URL=http://localhost:5173
INTERNAL_APP_URL=http://localhost:5173
```

El botón "Probar envío con Resend" del home llama a `POST /api/correo-prueba`.
La clave y el remitente se usan solo en el backend: no se exponen en el navegador.

En modo prueba, `onboarding@resend.dev` solo puede enviar a los correos
verificados en tu cuenta de Resend. Para usar tu propio dominio, verifícalo en
Resend y cambia `RESEND_FROM`. No publiques `RESEND_API_KEY` en un repositorio
público: revócala si se filtra. Si Resend no está configurado o falla, la
postulación se conserva en la base de datos y el formulario informa que el correo
no se envió.

## Pruebas del backend

Desde la raíz del repositorio:

```powershell
backend/.venv/Scripts/python -m unittest discover -s backend/tests -v
backend/.venv/Scripts/python -m coverage run --rcfile=backend/.coveragerc -m unittest discover -s backend/tests
backend/.venv/Scripts/python -m coverage report --rcfile=backend/.coveragerc
backend/.venv/Scripts/python -m coverage html --rcfile=backend/.coveragerc
```

El reporte incluye la API, seguridad, correo, persistencia y repositorios; el
comando falla si la cobertura de líneas queda bajo el 85%. El reporte HTML se
genera en `backend/htmlcov/index.html`.

