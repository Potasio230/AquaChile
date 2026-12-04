import { describe, expect, it, vi } from 'vitest'
import { agendarCita } from './googleCalendarService'
import { request } from './api'

vi.mock('./api', () => ({ request: vi.fn().mockResolvedValue({ calendar: { event_id: 'event-1' } }) }))

describe('agendarCita', () => {
  it('envía la fecha y convierte la duración a número', async () => {
    const result = await agendarCita('postulación/1', '2026-12-10T12:00:00.000Z', '45')
    expect(request).toHaveBeenCalledWith('/postulaciones/postulaci%C3%B3n%2F1/entrevista', {
      method: 'POST',
      body: JSON.stringify({ inicio: '2026-12-10T12:00:00.000Z', duracion_minutos: 45 }),
    })
    expect(result.calendar.event_id).toBe('event-1')
  })
})
