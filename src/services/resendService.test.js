import { afterEach, describe, expect, it, vi } from 'vitest'
import { enviarPostulacion } from './resendService'

describe('servicio de correo de prueba', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('devuelve los datos cuando el correo de prueba se envía', async () => {
    const response = { ok: true, json: vi.fn().mockResolvedValue({ estado: 'enviado', id: 'email-1' }) }
    const fetchMock = vi.fn().mockResolvedValue(response)
    vi.stubGlobal('fetch', fetchMock)

    await expect(enviarPostulacion()).resolves.toEqual({ data: { estado: 'enviado', id: 'email-1' } })
    expect(fetchMock).toHaveBeenCalledWith('/api/correo-prueba', { method: 'POST' })
  })

  it('devuelve el detalle de error enviado por el servidor', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      json: vi.fn().mockResolvedValue({ detail: 'Resend no configurado' }),
    }))

    await expect(enviarPostulacion()).resolves.toEqual({ error: { message: 'Resend no configurado' } })
  })

  it('convierte fallos de red en un error legible', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('Sin conexión')))

    await expect(enviarPostulacion()).resolves.toEqual({ error: { message: 'Sin conexión' } })
  })
})
