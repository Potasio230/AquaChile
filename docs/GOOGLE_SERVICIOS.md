# Drive y Calendar: configuración y verificación

## Alcance

Con `CV_STORAGE=drive`, los nuevos CV se guardan en Drive, en una carpeta privada por envío con nombre del
postulante y código único. No se modifica ningún permiso ni se publica un enlace.
MongoDB guarda `cv_drive` (archivo, carpeta y MIME); SQLite almacena el mismo objeto
como JSON en `cv_ruta`. El endpoint autenticado de descarga entrega el contenido.
Los documentos históricos de GridFS/archivos locales siguen siendo descargables.
No se migran ni eliminan los CV anteriores.

Calendar se utiliza desde la ficha interna de una postulación. Se guarda una cita
por postulación y se reprograma con PATCH. El correo registrado del postulante se
incluye como asistente y `sendUpdates=all` solicita a Google enviar la invitación
y los cambios de horario. No se incluyen CV adjuntos ni notas de evaluación.
El botón muestra el destinatario antes del envío. La entrega y la incorporación
al calendario dependen de Google y de la aceptación/configuración del destinatario.
El título usa el código, no datos psicolaborales. La zona de presentación es Chile;
el formulario recibe la hora del dispositivo y transmite un instante ISO con zona.
El ID de evento es determinista para evitar duplicados en reintentos.

La plataforma también incluye ofertas laborales administradas por ADMIN, sesiones
JWT por rol y herramientas Gemini descritas en el README principal y en
`backend/README.md`. Cada postulación a una oferta publicada conserva su ID y una
copia de los datos principales de esa oferta.

## Autorizar la cuenta del proyecto (una vez por entorno)

1. En Google Cloud, elegir/crear un proyecto y habilitar Google Drive API y Google
   Calendar API. Configurar la pantalla OAuth y añadir la cuenta de demostración
   como usuario de prueba si la aplicación está en modo Testing.
2. Crear un cliente OAuth de **aplicación de escritorio**, descargar su JSON y
   guardarlo localmente como `.secrets/google-client.json`. No usar la contraseña de Gmail.
3. Desde la raíz del proyecto, instalar las dependencias del backend en su entorno:
   `python -m pip install -r backend/requirements.txt`.
4. Ejecutar `python backend/scripts/authorize_google.py --client .secrets/google-client.json`.
   El dueño de la cuenta debe verificar el correo y autorizar los permisos en Google.
   No continuar con una cuenta personal equivocada ni eludir avisos de seguridad.
5. Configurar en el `.env` privado (conservar MongoDB y Resend existentes):

```dotenv
CV_STORAGE=drive
GOOGLE_TOKEN_FILE=.secrets/google-token.json
GOOGLE_CALENDAR_ID=primary
VITE_API_PROXY_TARGET=http://127.0.0.1:8001
```

6. Reiniciar backend (`python -m uvicorn api.app:app --app-dir backend --port 8001`)
   y frontend (`npm run dev`). La carpeta `.secrets` debe existir en el servidor
   del backend, nunca en `public`, `src` ni en el paquete del frontend.

Permisos solicitados: `drive.file` (archivos de esta app) y `calendar.events`.
El token se renueva en servidor mediante OAuth; si la autorización se revoca/caduca
hay que autorizar nuevamente. Los refresh tokens de apps en modo Testing pueden
tener duración limitada. No compartir tokens ni JSON de credenciales por GitHub.
El script se niega a sobrescribir un token: usar otro `--output` y actualizar
GOOGLE_TOKEN_FILE si hace falta una autorización nueva.

## Verificación sin servicios externos

```sh
python -m pip install -r backend/requirements-test.txt
python -m unittest discover -s backend/tests -v
npm test
npm run build
```

Las pruebas usan SQLite temporal y dobles de Google: NO prueban permisos reales,
cuotas, entrega de correos ni la cuenta conectada. No alteran Atlas ni Drive.

Las suites automatizadas simulan Google: verifican el invitado y las notificaciones
de Calendar, los permisos internos, la persistencia de la cita, la carga y descarga
de Drive, la lectura de GridFS histórico y el comportamiento sin autorización. No
demuestran que OAuth o la entrega de invitaciones funcionen con una cuenta real;
esa prueba requiere autorizar Google en el entorno de ejecución.

## Verificación real (solo datos ficticios)

Enviar un CV de prueba válido; comprobar carpeta y archivo privados en la cuenta
autorizada, referencia en MongoDB y descarga con sesión. Comprobar rechazo sin sesión.
Abrir ficha interna, seleccionar fecha futura y guardar la entrevista. Verificar
en Calendar, recargar la ficha y reprogramar: debe existir una sola cita.
Usar un correo de prueba autorizado y comprobar que recibe la invitación, puede
aceptarla y recibe la actualización al reprogramar. No confundir confirmación de
la API con recepción del correo. Esta comprobación real queda pendiente hasta autorizar Google.

Sin credenciales, Drive devuelve un error y no cambia silenciosamente a GridFS.
Por compatibilidad, el valor predeterminado y la plantilla usan `CV_STORAGE=legacy`;
ese modo guarda cada CV en una carpeta local privada por postulación,
`backend/uploads/{nombre}-{codigo}/cv.pdf` (o `.docx`), sin usar Google Drive.

## Fallos y límites

- Si falla subir el archivo después de crear su carpeta, se intenta mover esa nueva
  carpeta a papelera (recuperable). Si Google no responde, revisar carpetas vacías.
- Si falla confirmar el guardado en BD, se conserva el CV privado para recuperación:
  un timeout podría haber guardado el registro. Revisar el código antes de reenviar.
- Guardado en Google y BD no es una transacción distribuida; para producción faltan
  reconciliación automática y límites/antibot en el formulario público.
- La validación comprueba extensión, tamaño y firma básica; no es un antivirus.
- El login interno emite JWT y la API comprueba firma, vencimiento y rol. Las cuentas
  y claves de demostración documentadas son solo para el prototipo; no deben
  publicarse como credenciales de un sistema con datos reales.
- No se marca CITADO automáticamente: la respuesta de la API no demuestra que el
  candidato haya recibido o aceptado la invitación. El personal controla el estado.

Referencias: https://developers.google.com/workspace/drive/api/guides/manage-uploads
https://developers.google.com/workspace/calendar/api/v3/reference/events/insert
https://developers.google.com/identity/protocols/oauth2/native-app

## Calendar y Meet para EFT (13 de diciembre de 2026)

La ficha solicita correo del evaluador y fecha/duración. El backend invita al candidato y
al evaluador, pide una conferencia Meet propia del evento (`conferenceDataVersion=1`)
y persiste `event_id`, `calendar_id`, fechas, participantes, `estado`, `meet_url` y
`meet_estado`. La reprogramación modifica el evento existente y conserva su Meet.
Si Google aún está generando el enlace, usar **Actualizar reserva**: consulta Google
y actualiza la base sin reenviar invitaciones. **Abrir en Google Calendar** usa el
`htmlLink` del evento; no una plantilla que crearía otro evento.

Configurar `CALENDAR_MODE=google` y completar OAuth antes de la demostración.
El modo `local` sigue disponible para desarrollo, pero no crea Meet ni envía invitaciones,
y no acredita la integración de la EFT. Las reservas locales se pueden pasar a Google
al guardarlas con el modo google activo. Un evento ya creado debe mantenerse en modo
Google para que las reprogramaciones se comuniquen a sus invitados.

Prueba real pendiente: autorizar la cuenta demo, agendar con dos correos de prueba
consentidos, comprobar evento y Meet, recepción de ambas invitaciones, recargar la
ficha, cambiar horario y comprobar que se conserva el identificador y el enlace Meet.
Las pruebas automatizadas usan dobles: no demuestran entrega de correos ni OAuth real.
Referencia: https://developers.google.com/workspace/calendar/api/v3/reference/events/insert

## Presentación desde Windows

1. Instalar Python 3.10+ y Node.js 22.12+; cerrar y abrir la terminal tras instalarlos.
2. Clonar esta versión del repositorio y ejecutar `PREPARAR_WINDOWS.cmd` con doble clic.
3. La primera vez, el asistente pide el JSON del cliente OAuth de escritorio. El responsable
   lo facilita por un medio privado; nunca se obtiene de GitHub. Arrastrarlo a la ventana
   y pulsar Enter. Google abre el permiso de Calendar y Drive: comprobar la cuenta antes de aceptar.
4. Ejecutar `INICIAR_WINDOWS.cmd`. Mantener abiertas ambas ventanas y abrir
   http://localhost:5173 cuando frontend y backend indiquen que iniciaron.
5. Entrar con la cuenta del equipo (rol PSICOLOGO). Agendar una entrevista ficticia,
   verificar Meet y la invitación, recargar y reprogramar antes de la presentación.

El asistente conserva MongoDB y correo existentes, genera JWT_SECRET_KEY si falta o
es el ejemplo, y activa CALENDAR_MODE=google. En una instalación nueva usa SQLite:
si necesitan las mismas postulaciones de Atlas, el responsable debe configurar MongoDB
privadamente en `.env`. Compartir MongoDB no comparte el permiso de Google.
No reemplaza un token existente; para renovar uno revocado se usa el script OAuth
con otro `--output` y se actualiza GOOGLE_TOKEN_FILE. Testing puede requerir reautorizar.
Requiere Internet. Si los puertos 8001 o 5173 están ocupados, cerrar la instancia anterior.
El diagnóstico real de envío requiere una prueba en el PC de presentación; instalar
las dependencias o tener un token no garantiza la recepción de las invitaciones.
