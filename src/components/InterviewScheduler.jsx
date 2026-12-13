import { useState } from 'react'
import FormField from './FormField'
import FormStatus from './FormStatus'
import { agendarCita, consultarCita } from '../services/googleCalendarService'

const DURATION_PRESETS = ['30', '45', '60', '90']

function toLocalInputValue(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function getQuickSlots() {
  const tomorrow10 = new Date()
  tomorrow10.setDate(tomorrow10.getDate() + 1)
  tomorrow10.setHours(10, 0, 0, 0)

  const tomorrow15 = new Date(tomorrow10)
  tomorrow15.setHours(15, 0, 0, 0)

  const plusTwo11 = new Date()
  plusTwo11.setDate(plusTwo11.getDate() + 2)
  plusTwo11.setHours(11, 0, 0, 0)

  return [
    { label: 'Mañana 10:00', value: toLocalInputValue(tomorrow10) },
    { label: 'Mañana 15:00', value: toLocalInputValue(tomorrow15) },
    { label: 'En 2 días 11:00', value: toLocalInputValue(plusTwo11) },
  ]
}

function buildCalendarUrl(saved, candidateEmail) {
  if (saved?.modo !== 'local' && saved?.calendar_id !== 'local') return saved?.google_calendar_url?.includes('action=TEMPLATE') ? '' : (saved?.google_calendar_url || '')
  if (saved?.google_calendar_url) return saved.google_calendar_url
  if (!saved?.inicio) return ''
  const start = new Date(saved.inicio)
  const end = saved.fin ? new Date(saved.fin) : new Date(start.getTime() + 60 * 60_000)
  const fmt = (d) => d.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z')
  const params = new URLSearchParams({
    action: 'TEMPLATE',
    text: 'Entrevista Psicolaboral AquaChile',
    dates: `${fmt(start)}/${fmt(end)}`,
    details: 'Entrevista del proceso de evaluación psicolaboral AquaChile.',
    add: candidateEmail || saved.invitado || '',
    ctz: 'America/Santiago',
  })
  return `https://calendar.google.com/calendar/render?${params.toString()}`
}

function downloadIcs(saved, candidateEmail) {
  if (!saved?.inicio) return
  const start = new Date(saved.inicio)
  const end = saved.fin ? new Date(saved.fin) : new Date(start.getTime() + 60 * 60_000)
  const fmt = (d) => d.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z')
  const ics = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//AquaChile//Evaluaciones//ES',
    'BEGIN:VEVENT',
    `UID:${saved.event_id || Date.now()}@aquachile`,
    `DTSTART:${fmt(start)}`,
    `DTEND:${fmt(end)}`,
    'SUMMARY:Entrevista Psicolaboral AquaChile',
    'DESCRIPTION:Entrevista del proceso de evaluación psicolaboral. No incluye CV ni notas.',
    candidateEmail ? `ATTENDEE:mailto:${candidateEmail}` : '',
    'END:VEVENT',
    'END:VCALENDAR',
  ].filter(Boolean).join('\r\n')
  const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'entrevista-aquachile.ics'
  link.click()
  URL.revokeObjectURL(url)
}

export default function InterviewScheduler({ applicationId, calendar, candidateEmail }) {
  const [evaluadorEmail, setEvaluadorEmail] = useState(calendar?.evaluador_email || '')
  const [inicio, setInicio] = useState('')
  const [duration, setDuration] = useState('60')
  const [saved, setSaved] = useState(calendar)
  const [status, setStatus] = useState({ type: 'idle', message: '' })
  const busy = status.type === 'loading'
  const quickSlots = getQuickSlots()

  async function submit(event) {
    event.preventDefault()
    const date = new Date(inicio)
    if (!inicio || Number.isNaN(date.getTime()) || date <= new Date()) {
      setStatus({ type: 'error', message: 'Selecciona una fecha y hora futuras.' })
      return
    }
    setStatus({ type: 'loading', message: 'Guardando cita en Google Calendar…' })
    try {
      const response = await agendarCita(applicationId, date.toISOString(), duration, evaluadorEmail.trim())
      setSaved(response.calendar)
      const isLocal = response.calendar?.modo === 'local'
      setStatus({
        type: 'success',
        message: isLocal
          ? 'Entrevista guardada en la ficha. Usa "Abrir en Google Calendar" o descarga el archivo .ics para enviarla.'
          : 'Entrevista guardada. Se solicitó a Google enviar la invitación a los participantes; deben aceptarla en su correo.',
      })
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    }
  }

  async function refresh() {
    setStatus({ type: 'loading', message: 'Consultando reserva…' })
    try {
      const response = await consultarCita(applicationId)
      setSaved(response.calendar)
      setStatus({ type: 'success', message: 'Reserva actualizada desde Google.' })
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    }
  }

  const calendarLink = buildCalendarUrl(saved, candidateEmail)

  return (
    <form className="evaluation-card interview-scheduler" onSubmit={submit}>
      <div className="scheduler-head">
        <div>
          <span className="section-kicker">Coordinación de entrevista</span>
          <h2>Agendar entrevista</h2>
        </div>
        <span className={`scheduler-pill ${saved ? 'scheduled' : ''}`}>
          {saved ? 'Entrevista agendada ✓' : 'Sin agendar'}
        </span>
      </div>

      <div className="scheduler-recipient">
        <span>Invitado:</span>
        <strong>{candidateEmail || 'Correo no disponible'}</strong>
      </div>

      {saved && (
        <div className="scheduler-summary" role="status">
          <div>
            <strong>Cita actual:</strong>{' '}
            {new Date(saved.inicio).toLocaleString('es-CL', { timeZone: 'America/Santiago' })} (Chile)
          </div>
          <p>{saved.modo === 'local' ? 'Modo local: no se enviaron invitaciones ni se creó Meet.' : `Estado: ${saved.estado || 'Registrada'}`}</p>
          {saved.modo !== 'local' && !saved.meet_url && <p>{saved.meet_estado === 'failure' ? 'Google no pudo crear Meet. Reprograma para reintentar.' : 'Meet pendiente. Actualiza la reserva para consultar el enlace.'}</p>}
          <div className="scheduler-summary-actions">
            {saved.meet_url && <a className="secondary-button" href={saved.meet_url} target="_blank" rel="noreferrer">Entrar a Google Meet</a>}
            {saved.modo !== 'local' && <button type="button" className="secondary-button" disabled={busy} onClick={refresh}>Actualizar reserva</button>}
            {calendarLink && (
              <a className="secondary-button" href={calendarLink} target="_blank" rel="noreferrer">
                Abrir en Google Calendar
              </a>
            )}
            <button type="button" className="secondary-button" onClick={() => downloadIcs(saved, candidateEmail)}>
              Descargar .ics
            </button>
          </div>
        </div>
      )}

      <FormField label="Correo del evaluador" type="email" required
        value={evaluadorEmail} onChange={(e) => setEvaluadorEmail(e.target.value)} disabled={busy}
        hint="Se enviará la invitación al candidato y a este evaluador. Usa cuentas de prueba autorizadas." />
      <div className="scheduler-presets">
        <span className="scheduler-presets-label">Horarios sugeridos:</span>
        <div className="scheduler-chip-row">
          {quickSlots.map((slot) => (
            <button
              key={slot.label}
              type="button"
              className={`scheduler-chip ${inicio === slot.value ? 'active' : ''}`}
              disabled={busy}
              onClick={() => setInicio(slot.value)}
            >
              {slot.label}
            </button>
          ))}
        </div>
      </div>

      <div className="scheduler-grid">
        <FormField
          label="Fecha y hora de entrevista"
          type="datetime-local"
          required
          value={inicio}
          onChange={(e) => setInicio(e.target.value)}
          disabled={busy}
          hint={`Zona horaria: ${Intl.DateTimeFormat().resolvedOptions().timeZone}`}
        />
        <div>
          <FormField
            label="Duración en minutos"
            type="number"
            min="15"
            max="180"
            required
            value={duration}
            onChange={(e) => setDuration(e.target.value)}
            disabled={busy}
          />
          <div className="scheduler-chip-row" style={{ marginTop: '8px' }}>
            {DURATION_PRESETS.map((mins) => (
              <button
                key={mins}
                type="button"
                className={`scheduler-chip ${duration === mins ? 'active' : ''}`}
                disabled={busy}
                onClick={() => setDuration(mins)}
              >
                {mins} min
              </button>
            ))}
          </div>
        </div>
      </div>

      <FormStatus status={status} />

      <div className="scheduler-footer">
        <button className="submit-button" disabled={busy || !candidateEmail}>
          {busy ? 'Guardando cita…' : saved ? 'Reprogramar y notificar' : 'Agendar y enviar invitación'}
        </button>
        <small className="scheduler-privacy">
          Una cita por postulación (al guardar de nuevo se reprograma). No se adjunta el CV ni la evaluación.
        </small>
      </div>
    </form>
  )
}
