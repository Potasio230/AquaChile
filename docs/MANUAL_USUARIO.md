# Manual de usuario — AquaChile

## Propósito

AquaChile recibe postulaciones asociadas a ofertas laborales y permite que el
equipo haga seguimiento de la evaluación. El proyecto es un prototipo académico;
usa exclusivamente datos y documentos ficticios durante las demostraciones.

## Portal público

### Revisar ofertas

1. Abre `/ofertas` desde la navegación principal.
2. Busca por cargo o filtra por familia de cargo.
3. Entra a una oferta para revisar ubicación, modalidad, requisitos, funciones y
   beneficios.
4. Selecciona **Postular a esta oferta** para abrir el formulario vinculado a ella.

Solo aparecen ofertas que Administración haya publicado. Si el portal no muestra
ninguna, revisa el panel de Administración y publica una oferta de demostración.

### Enviar una postulación

1. Desde una oferta, selecciona **Postular**; también se puede abrir `/postulacion`
   para una solicitud general.
2. Completa los antecedentes personales, cargo, centro, localidad, área y turno.
3. Adjunta un CV PDF o Word de hasta 10 MB y envía el formulario.
4. La API registra la solicitud y devuelve un código. El envío de correos depende
   de que Resend esté configurado; la solicitud puede guardarse aunque el correo
   no se envíe.

Para probar el flujo se deben usar datos y CV ficticios. La captura del formulario
muestra los campos disponibles y el selector de currículum.

![Portal público AquaChile](screenshots/01_portal_inicio.png)

![Ofertas laborales](screenshots/OportunidadesLaborales.png)

![Formulario de postulación](screenshots/EvPsicolaboral.png)

![Asistente Salmón](screenshots/Chatbot.png)

## Acceso interno

Abre `/acceso-interno`. El backend debe estar iniciado y `JWT_SECRET_KEY` debe
estar configurada en el `.env`.

| Perfil de demostración | Correo | Clave |
| --- | --- | --- |
| Administración | `rrhh@aquachile.demo` | `123456` |
| Equipo de Reclutamiento y Psicología | `equipo@aquachile.demo` | `123456` |

Estas credenciales son solo para el prototipo local; deben cambiarse antes de
publicar un sistema accesible por Internet.

### Administración

- Revisa las métricas del dashboard.
- En **Gestionar ofertas**, crea un borrador, edítalo y publícalo o retíralo.
- Abre una postulación para revisar antecedentes, CV y estado del proceso.
- La ficha muestra el copiloto Gemini para generar sugerencias. Administración no
  puede aplicar el borrador al formulario ni guardar cambios de evaluación.

El dashboard resume las postulaciones y su estado. Desde **Gestionar ofertas** se
pueden crear ofertas como borrador y luego publicarlas.

![Acceso interno](screenshots/Login.png)

![Panel administrativo](screenshots/Panel%20admin.png)

![Gestión de ofertas](screenshots/Gestion%20de%20ofertas.png)

![Ficha y registro de evaluación](screenshots/Gestion%20de%20postulantes.png)

### Equipo evaluador

- Abre la bandeja de postulaciones y selecciona una ficha.
- Descarga el CV desde la ficha.
- Avanza una etapa a la vez. Para pasar a citación o registrar el resultado final,
  completa resultado y observaciones.
- La sección **Agendar entrevista** permite solicitar una invitación en Google
  Calendar cuando la autorización OAuth está configurada.
- El copiloto Gemini puede preparar preguntas STAR e informes preliminares. Revisa
  todo el contenido antes de usarlo; la IA no debe decidir la aptitud del candidato.

![Agenda y asistente de evaluación](screenshots/Gestion%20de%20postulantes2.png)

El análisis de CV transmite el documento y los antecedentes asociados al servicio
Gemini configurado. No uses CV reales ni información sensible en el prototipo.

## Configuración de servicios

- **Base de datos:** SQLite para la demostración local o MongoDB Atlas configurado
  mediante variables privadas del backend.
- **Correo:** requiere `RESEND_API_KEY` y un remitente permitido por Resend.
- **Gemini:** requiere `GEMINI_API_KEY`; sin ella, el chat y el copiloto no pueden
  consultar el modelo.
- **Google Drive y Calendar:** requieren credenciales OAuth del backend. Consulta
  [Drive y Calendar](GOOGLE_SERVICIOS.md).

El `.env` no debe subirse al repositorio. `.env.example` contiene nombres y valores
de ejemplo para iniciar la configuración local.

## Confirmación por correo

La siguiente imagen muestra la plantilla HTML prevista para confirmar al candidato
que su postulación fue recibida.

![Plantilla de correo de confirmación](screenshots/04_email_candidato.png)
