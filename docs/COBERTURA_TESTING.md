# Pruebas y cobertura

## Objetivo

Verificar el comportamiento del frontend y del backend por separado. La suite
frontend usa Vitest, React Testing Library y `user-event`; la suite backend usa
`unittest`, FastAPI `TestClient` y `coverage.py`.

## Frontend

La cobertura instrumenta los módulos JavaScript y JSX de `src/`, incluidos los
formularios, navegación, permisos de pantalla, bandeja, evaluación, asistente,
servicios, utilidades, layouts y hook de desplazamiento. Excluye los archivos de
prueba y el punto de arranque `src/main.jsx`.

Los 90 casos en 22 archivos cubren validaciones de RUT, teléfono y CV; envío
exitoso y fallido de formularios; autenticación y permisos de rutas; filtros;
edición de evaluaciones y descarga de CV; ofertas; clientes HTTP y Gemini;
componentes compartidos; navegación, chatbot, panel de demostración y scroll.

## Backend

La cobertura abarca `backend/api/`: autenticación JWT y roles, rutas HTTP,
validación de postulación, correo, ofertas, Google, Gemini, conexión SQLite y los
repositorios SQLite y MongoDB. Las rutas se prueban con FastAPI `TestClient` y los
servicios externos se simulan; las pruebas no acceden a Atlas, Google, Gemini ni
Resend reales.

## Resultados verificados

| Capa | Pruebas | Cobertura | Mínimo aplicado |
| --- | ---: | ---: | ---: |
| Frontend | 90 en 22 archivos | 87,27% de líneas | 85% |
| Backend | 78 en 9 archivos | 89,80% de líneas | 85% |

Resultados ejecutados el 13 de diciembre de 2026. El frontend usa V8 y exige 85%
de líneas en `vite.config.js`. El backend mide líneas y ramas con
`backend/.coveragerc`; registra 89,80% de líneas (89% al combinar ramas) y la
herramienta falla si la cobertura configurada baja del mínimo.

## Comandos

Frontend, desde la raíz:

```bash
npm test
npm run test:coverage
```

Backend, desde la raíz, en PowerShell:

```powershell
backend/.venv/Scripts/python -m unittest discover -s backend/tests -v
backend/.venv/Scripts/python -m coverage run --rcfile=backend/.coveragerc -m unittest discover -s backend/tests
backend/.venv/Scripts/python -m coverage report --rcfile=backend/.coveragerc
backend/.venv/Scripts/python -m coverage html --rcfile=backend/.coveragerc
```

Los reportes HTML se generan en `coverage/index.html` para el frontend y
`backend/htmlcov/index.html` para el backend. Ambos directorios se excluyen de
Git porque son resultados generados.
