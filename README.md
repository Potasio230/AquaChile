<div align="center">

<img src="assets/logo.png" width="240" alt="Logo de AquaChile">

# Plataforma de Gestión y Evaluación Psicolaboral — AquaChile

**Plataforma web para apoyar la recepción y gestión de solicitudes de evaluación psicolaboral.**

![Plataforma](https://img.shields.io/badge/Plataforma-Web-0A6E83?style=for-the-badge)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-Frontend-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![MongoDB](https://img.shields.io/badge/Base%20de%20datos-MongoDB%20%7C%20SQLite-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![Estado](https://img.shields.io/badge/Estado-Prototipo-yellow?style=for-the-badge)

</div>

---

## Descripción

**AquaChile** reúne en una interfaz web los antecedentes necesarios para iniciar una evaluación psicolaboral de postulantes operativos y técnicos en centros de cultivo, pisciculturas y plantas de proceso. El proyecto incluye una página de presentación, un formulario de solicitud y un asistente virtual con información sobre el proceso.

## Funcionalidades

- Página de inicio con navegación, video e información del proceso.
- Portal público de ofertas laborales, con búsqueda, filtros y detalle de cada vacante.
- Postulación asociada a una oferta publicada y registro de sus antecedentes.
- Panel administrativo con métricas y administración de ofertas.
- Acceso interno con JWT y permisos diferenciados para Administración y el equipo evaluador.
- Flujo de evaluación con etapas ordenadas, resultado y observaciones de respaldo.
- Formulario público para registrar los antecedentes del candidato, el cargo, el centro, la localidad y el turno.
- Validación del currículum en PDF o Word, con un tamaño máximo de 10 MB.
- Almacenamiento persistente de postulaciones y CV en SQLite o MongoDB; Drive es una opción adicional que requiere OAuth.
- Asistente Salmón conectado a Gemini y copiloto para análisis orientativo del CV y borradores STAR, siempre sujetos a revisión humana.
- Agenda de entrevistas con Google Calendar, si el backend tiene OAuth configurado.
- Datos ficticios precargables para probar visualmente el formulario.
- Plantillas HTML de notificación para candidato y analista.

El análisis de CV con Gemini transmite el documento al servicio externo de Google. Para la demostración deben usarse CV ficticios y la decisión final debe tomarla una persona.

## Vistas de la Plataforma

Las instrucciones de acceso y uso de las vistas públicas e internas están en el [Manual de usuario](docs/MANUAL_USUARIO.md).

### 1. Portal de Inicio y Marca AquaChile

Portal público institucional con video de fondo, navegación corporativa y presentación de las etapas de postulación.

![Portal de Inicio](docs/screenshots/01_portal_inicio.png)

---

### 2. Ofertas Laborales

Portal para consultar ofertas publicadas, buscar por cargo o ubicación y filtrar por familia de cargo.

![Ofertas laborales](docs/screenshots/OportunidadesLaborales.png)

### 3. Formulario de Postulación de Candidatos

Captura de antecedentes personales, cargo, instalación, localidad y selección de currículum en PDF/Word. Incluye datos ficticios de prueba para revisar el flujo.

![Formulario de postulación](docs/screenshots/EvPsicolaboral.png)

---

### 4. Acceso Interno

Pantalla compartida para las cuentas de Administración y del equipo de Reclutamiento y Psicología.

![Acceso interno](docs/screenshots/Login.png)

---

### 5. Panel Administrativo

Dashboard de solo lectura con métricas de postulaciones y acceso a la administración de ofertas.

![Panel administrativo](docs/screenshots/Panel%20admin.png)

### 6. Gestión de Ofertas

Formulario administrativo para crear y publicar ofertas laborales.

![Gestión de ofertas](docs/screenshots/Gestion%20de%20ofertas.png)

---

### 7. Ficha y Registro de Evaluación

El equipo revisa los antecedentes del candidato y registra el avance de la evaluación con su resultado y observaciones.

![Ficha y registro de evaluación](docs/screenshots/Gestion%20de%20postulantes.png)

### 8. Agenda y Asistente de Evaluación

La ficha del equipo también permite agendar entrevistas y preparar preguntas de apoyo con Gemini.

![Agenda y asistente de evaluación](docs/screenshots/Gestion%20de%20postulantes2.png)

---

### 9. Asistente Salmón (Chatbot Flotante)

Asistente virtual en la esquina inferior derecha, con avatar animado, efecto máquina de escribir (*typewriter*) y preguntas frecuentes sobre turnos 14x14, certificaciones y etapas del proceso. Si el servicio del chatbot no está disponible, entrega una respuesta alternativa.

![Asistente virtual Salmón](docs/screenshots/Chatbot.png)

---

### 10. Notificaciones por Correo Electrónico (HTML)

El repositorio incluye plantillas HTML para los mensajes previstos en el flujo:

- **Candidato:** comprobante de postulación recibida con código de seguimiento y resumen de etapas.
- **Analista de Selección:** notificación con la ficha técnica del nuevo postulante y fecha límite requerida.

![Comprobante por correo](docs/screenshots/04_email_candidato.png)


## Tecnologías y Arquitectura

- **Frontend:** React 19, Vite, CSS moderno responsivo, Google Fonts (`PT Sans`).
- **Diseño responsivo:** Bootstrap 5 y estilos propios con identidad AquaChile.
- **Backend incluido:** FastAPI / Python, con MongoDB Atlas o SQLite local.
- **Seguridad interna:** JWT firmado con HS256, vencimiento de una hora y permisos por rol validados en la API.
- **Notificaciones:** el backend envía confirmación HTML al candidato y aviso al analista con el CV adjunto mediante Resend.
- **Documentos:** carga y descarga autenticada de CVs en una carpeta por postulación (`backend/uploads/{nombre}-{codigo}/cv.pdf`) en modo local, GridFS en MongoDB o carpetas privadas de Google Drive al activar `CV_STORAGE=drive`.
- **Entrevistas:** Google Calendar desde la ficha interna, con invitación al correo del postulante y reprogramación. Requiere autorización OAuth del backend; consulta [configuración y prueba de Google](docs/GOOGLE_SERVICIOS.md).
- **IA:** API Gemini para orientar postulantes, generar preguntas STAR a partir del CV y preparar borradores de informes. Requiere `GEMINI_API_KEY`; no toma decisiones automáticamente.

### Organización del frontend

```text
src/
├── components/   # Componentes reutilizables que reciben props
├── data/         # Opciones y datos ficticios de la demostración
├── hooks/        # Comportamientos reutilizables de React
├── layouts/      # Estructuras pública e interna
├── pages/        # Pantallas asociadas a las rutas
├── services/     # Comunicación con la API
└── utils/        # Validaciones independientes del formulario
```

`PublicLayout` contiene el portal, las ofertas, la postulación y el asistente.
`InternalLayout` contiene el acceso interno, el panel administrativo y la gestión
de evaluaciones. Los componentes
`FormField`, `FormStatus`, `SummaryCard`, `StatusBadge` y `ApplicationTable`
demuestran reutilización mediante propiedades, mientras que las páginas manejan
los estados de carga, éxito, error y datos de formulario.

---

## Equipo

- Benjamín Agüero
- Luis Fermín
- Raúl Ferrini

---

## Puesta en marcha local

El proyecto se configura con un archivo `.env` en la raíz del repositorio. Si no existe, créalo a partir de la plantilla:

Windows (PowerShell):
```powershell
Copy-Item .env.example .env
```

macOS / Linux:
```bash
cp .env.example .env
```

Para la demostración local usa `AQUACHILE_DB_MODE=sqlite` (no requiere Internet ni Atlas). Para MongoDB Atlas, completa `MONGODB_URI` y cambia a `AQUACHILE_DB_MODE=mongodb`.

### Requisitos
- Node.js 22.12 o superior
- Python (v3.10+)

### 1. Iniciar el Frontend
```bash
npm install
npm run dev
```
La aplicación abre en `http://localhost:5173/`. El frontend llama a `/api` en su mismo origen y Vite redirige esas peticiones al backend en `http://127.0.0.1:8001` (ver `vite.config.js`), así que no hace falta configurar CORS en desarrollo. Si el backend corre en otro puerto, define `VITE_API_PROXY_TARGET` en `.env`.

Para el backend, configura en `.env` una `JWT_SECRET_KEY` propia de al menos 32 bytes aleatorios. No uses el valor de ejemplo ni publiques esta clave.

Para activar el asistente Gemini y el copiloto de evaluación, configura también `GEMINI_API_KEY` en `.env`. El servicio de IA puede analizar CV, por lo que la demostración debe usar datos ficticios. La IA entrega apoyo y borradores; el equipo debe revisar cualquier sugerencia.

En el sistema interno, `ADMIN` solo consulta las postulaciones y sus métricas; el equipo de Reclutamiento y Psicología comparte una cuenta para gestionar evaluaciones. Los cambios de fase se validan en orden y requieren resultado y observaciones para avanzar desde la citación. La API vuelve a comprobar permisos y requisitos en cada operación.

### 2. Iniciar el Backend & Servicios

Windows (PowerShell), desde la raíz del repositorio:
```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt
backend/.venv/Scripts/python -m uvicorn api.app:app --app-dir backend --reload --port 8001
```

macOS / Linux, desde la raíz del repositorio:
```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
python -m uvicorn api.app:app --app-dir backend --reload --port 8001
```

API y documentación Swagger en: `http://127.0.0.1:8001/docs`

La configuración recomendada utiliza MongoDB Atlas. El modo SQLite se conserva
para que la demostración local funcione sin Internet. Consulta `backend/README.md`
para configurar la base de datos y el envío de correos con Resend. Sin
`RESEND_API_KEY`, las postulaciones se guardan normalmente, pero no se envían correos.
El botón "Probar envío con Resend" del home usa `POST /api/correo-prueba`: la clave
y el remitente se manejan solo en el backend.

### 3. Probar el flujo completo

1. Abre `http://localhost:5173/postulacion`, completa el formulario y adjunta un CV.
2. Entra a `http://localhost:5173/acceso-interno`. La misma pantalla sirve para administración y para el equipo.
3. Para el equipo, usa `equipo@aquachile.demo` / `123456`; para administración, `rrhh@aquachile.demo` / `123456`.
4. Según la cuenta, se abre la bandeja del equipo o el panel administrativo, cuyas métricas se actualizan cada 30 segundos.

### 4. Ejecutar pruebas frontend

```bash
npm test
npm run test:coverage
```

La suite incluye pruebas del layout compartido, navegación, permisos de ruta, formularios, validaciones y comunicación HTTP simulada con Vitest, React Testing Library y `user-event`. `npm run test:coverage` genera el reporte y falla si la cobertura de líneas de los módulos configurados baja del 85%.

Pruebas y cobertura del backend, desde la raíz:

```powershell
backend/.venv/Scripts/python -m unittest discover -s backend/tests -v
backend/.venv/Scripts/python -m coverage run --rcfile=backend/.coveragerc -m unittest discover -s backend/tests
backend/.venv/Scripts/python -m coverage report --rcfile=backend/.coveragerc
backend/.venv/Scripts/python -m coverage html --rcfile=backend/.coveragerc
```

La medición del backend falla si la cobertura de líneas baja del 85%. El reporte HTML queda en `backend/htmlcov/index.html`. El alcance y los resultados verificados se documentan en `docs/COBERTURA_TESTING.md`.

La API incluida usa MongoDB o SQLite.

### Despliegue para la evaluación

El repositorio describe la ejecución local; no incluye una configuración de publicación pública. Si la evaluación se presenta localmente, inicia frontend y backend por separado, comprueba `/api/salud` y explica que publicar el backend requiere configurar un servidor, sus variables secretas y una base de datos accesible desde ese entorno. No uses credenciales de demostración ni datos reales en una publicación pública.
