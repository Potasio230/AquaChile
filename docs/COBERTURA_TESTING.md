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

Los 69 casos en 15 archivos cubren validaciones de RUT, teléfono y CV; envío
exitoso y fallido de formularios; autenticación y permisos de rutas; filtros y
cierre de sesión; edición de evaluaciones y descarga de CV; mensajes de correo;
comunicación HTTP; componentes compartidos; navegación, chatbot y scroll.

## Backend

La cobertura abarca `backend/api/`: autenticación JWT y roles, rutas HTTP,
validación de postulación, correo, seguridad, conexión SQLite y los repositorios
SQLite y MongoDB. Las rutas se prueban con FastAPI `TestClient`. SQLite usa una
base temporal de prueba; MongoDB y el envío de correo se simulan, por lo que las
pruebas no acceden a Atlas ni envían correos reales.

## Resultados verificados

| Capa | Pruebas | Cobertura | Mínimo aplicado |
| --- | ---: | ---: | ---: |
| Frontend | 69 en 15 archivos | 96,72% de líneas | 85% |
| Backend | 50 en 6 archivos | 99% (cobertura con ramas) | 85% |

El mínimo se aplica mediante la configuración de cada herramienta. El frontend
usa V8 en `vite.config.js`; el backend usa `backend/.coveragerc`, que incluye
ramas y hace fallar el comando si la cobertura baja de 85%.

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
