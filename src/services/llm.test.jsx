import { afterEach, describe, expect, it, vi } from 'vitest'
import { llm } from './llm'

describe('cliente de Gemini', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    sessionStorage.clear()
  })

  it('envía consultas públicas al chat y devuelve la respuesta', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ respuesta: 'Orientación ficticia' }) })
    vi.stubGlobal('fetch', fetchMock)
    await expect(llm.chatSalmon('Duda', [])).resolves.toEqual({ respuesta: 'Orientación ficticia' })
    expect(fetchMock).toHaveBeenCalledWith('/api/ia/chat', expect.objectContaining({ method: 'POST' }))
  })

  it('adjunta el JWT al analizar un CV y al redactar informe STAR', async () => {
    sessionStorage.setItem('aquachile-token', 'jwt-de-prueba')
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ resultado: 'demo' }) })
    vi.stubGlobal('fetch', fetchMock)
    await llm.analizarCandidatoCV('id/1')
    await llm.redactarInformeSTAR('id/1', 'Notas ficticias de entrevista')
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/ia/candidatos/id/1/analizar-cv', expect.objectContaining({
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer jwt-de-prueba' },
    }))
    expect(fetchMock).toHaveBeenNthCalledWith(2, '/api/ia/candidatos/id/1/redactar-informe', expect.objectContaining({
      body: JSON.stringify({ notas_entrevista: 'Notas ficticias de entrevista' }),
    }))
  })

  it('muestra el detalle de error del servidor y usa un mensaje alternativo si no hay JSON', async () => {
    vi.stubGlobal('fetch', vi.fn()
      .mockResolvedValueOnce({ ok: false, json: async () => ({ detail: 'Servicio no configurado' }) })
      .mockResolvedValueOnce({ ok: false, json: async () => { throw new Error('not json') } }))
    await expect(llm.chatSalmon('Duda')).rejects.toThrow('Servicio no configurado')
    await expect(llm.chatSalmon('Duda')).rejects.toThrow('No fue posible obtener respuesta del asistente de IA')
  })
})
