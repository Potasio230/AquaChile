import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

function jsonResponse(data, ok = true, status = ok ? 200 : 400) {
  return { ok, status, json: vi.fn().mockResolvedValue(data), blob: vi.fn().mockResolvedValue(new Blob(['cv'])) }
}

describe('servicio de API', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('envía credenciales de login y devuelve la respuesta JSON', async () => {
    const response = jsonResponse({ token: 'jwt', usuario: { rol: 'ADMIN' } })
    const fetchMock = vi.fn().mockResolvedValue(response)
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.login({ email: 'admin@example.test', clave: 'secreta' })).resolves.toEqual({
      token: 'jwt', usuario: { rol: 'ADMIN' },
    })
    expect(fetchMock).toHaveBeenCalledWith('/api/auth/login', expect.objectContaining({ method: 'POST' }))
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ email: 'admin@example.test', clave: 'secreta' })
  })

  it('adjunta el JWT a las rutas internas y no fuerza JSON en archivos', async () => {
    sessionStorage.setItem('aquachile-token', 'jwt-seguro')
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ mensaje: 'ok' }))
    vi.stubGlobal('fetch', fetchMock)
    const formData = new FormData()

    await api.createApplication(formData)

    expect(fetchMock.mock.calls[0][0]).toBe('/api/postulaciones')
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe('Bearer jwt-seguro')
    expect(fetchMock.mock.calls[0][1].headers['Content-Type']).toBeUndefined()
  })

  it('envía cambios de evaluación como JSON autenticado', async () => {
    sessionStorage.setItem('aquachile-token', 'jwt-seguro')
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ estado: 'APTO' }))
    vi.stubGlobal('fetch', fetchMock)

    await api.updateEvaluation('7', { estado: 'APTO' })

    const [, options] = fetchMock.mock.calls[0]
    expect(options.headers).toMatchObject({ Authorization: 'Bearer jwt-seguro', 'Content-Type': 'application/json' })
    expect(JSON.parse(options.body)).toEqual({ estado: 'APTO' })
  })

  it('registra datos internos y recupera los datos de una postulación', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ mensaje: 'Registrado' }))
      .mockResolvedValueOnce(jsonResponse({ id: '7', nombre_completo: 'Camila' }))
    vi.stubGlobal('fetch', fetchMock)

    await api.createAnalystRequest({ analista: 'Paula' })
    await api.getApplication('7')

    expect(fetchMock.mock.calls[0][0]).toBe('/api/analistas')
    expect(fetchMock.mock.calls[1][0]).toBe('/api/postulaciones/7')
  })

  it('propaga errores JSON de la API', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ detail: 'Sin permisos' }, false, 403)))

    await expect(api.getSummary()).rejects.toThrow('Sin permisos')
  })

  it('usa un mensaje genérico si la respuesta de error no contiene JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, json: vi.fn().mockRejectedValue(new Error('no json')) }))

    await expect(api.listApplications()).rejects.toThrow('No fue posible completar la operación')
  })

  it('descarga un CV con el JWT de la sesión', async () => {
    sessionStorage.setItem('aquachile-token', 'jwt-seguro')
    const response = jsonResponse({}, true)
    const fetchMock = vi.fn().mockResolvedValue(response)
    vi.stubGlobal('fetch', fetchMock)

    await api.downloadCv('7')

    expect(fetchMock).toHaveBeenCalledWith('/api/postulaciones/7/cv', {
      headers: { Authorization: 'Bearer jwt-seguro' },
    })
    expect(response.blob).toHaveBeenCalledOnce()
  })

  it('propaga errores al descargar un CV', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ detail: 'CV no encontrado' }, false, 404)))

    await expect(api.downloadCv('999')).rejects.toThrow('CV no encontrado')
  })
})
