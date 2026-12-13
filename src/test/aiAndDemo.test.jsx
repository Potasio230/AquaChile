import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import AiCopilotPanel from '../components/AiCopilotPanel'
import DemoPanel from '../components/DemoPanel'
import { llm } from '../services/llm'

describe('Servicio LLM y Copiloto IA', () => {
  beforeEach(() => {
    sessionStorage.setItem('aquachile-token', 'tok-test')
    sessionStorage.setItem('aquachile-user', JSON.stringify({ email: 'equipo@aquachile.demo', rol: 'PSICOLOGO' }))
  })

  afterEach(() => {
    sessionStorage.clear()
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('envía peticiones autenticadas desde llm.jsx y propaga errores', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: vi.fn().mockResolvedValue({ respuesta: 'ok' }) })
      .mockResolvedValueOnce({ ok: false, json: vi.fn().mockResolvedValue({ detail: 'Cuota excedida' }) })
    vi.stubGlobal('fetch', fetchMock)

    const ok = await llm.analizarCandidatoCV('app-1')
    expect(ok.respuesta).toBe('ok')
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe('Bearer tok-test')

    await expect(llm.redactarInformeSTAR('app-1', 'Notas largas')).rejects.toThrow('Cuota excedida')
  })

  it('permite analizar CV, redactar borrador STAR con modismos y aplicarlo a la ficha', async () => {
    const user = userEvent.setup()
    const onApplyDraft = vi.fn()
    vi.spyOn(llm, 'analizarCandidatoCV').mockResolvedValue({
      modelo: 'gemini-test',
      cv_leido: true,
      resumen_perfil: 'Operario con experiencia en pontón.',
      fortalezas: ['Trabajo en equipo'],
      alertas: ['Validar certificación'],
      preguntas_star: [{ competencia: 'Seguridad', pregunta: 'Cuéntame una emergencia', que_observar: 'Protocolo' }],
    })
    vi.spyOn(llm, 'redactarInformeSTAR').mockResolvedValue({
      modelo: 'gemini-test',
      recomendacion_sugerida: 'APTO',
      resultado_texto: 'Recomendable',
      justificacion_recomendacion: 'Cumple criterios de seguridad.',
      modismos_detectados: [{ original: 'al tiro', interpretacion_tecnica: 'de inmediato' }],
      analisis_star: { situacion: 'Temporal', tarea: 'Proteger centro', accion: 'Activó protocolo', resultado: 'Sin incidentes' },
      informe_borrador: 'Candidato demuestra alta resiliencia.',
    })

    render(<AiCopilotPanel application={{ id: '42', cargo: 'Operario' }} onApplyDraft={onApplyDraft} />)

    await user.click(screen.getByRole('button', { name: /Analizar CV/i }))
    expect(await screen.findByText('Operario con experiencia en pontón.')).toBeVisible()

    await user.click(screen.getByRole('tab', { name: /Notas.*STAR/i }))
    await user.click(screen.getByRole('button', { name: /Cargar nota demo/i }))
    await user.click(screen.getByRole('button', { name: /Analizar STAR y redactar/i }))

    expect(await screen.findByText('Candidato demuestra alta resiliencia.')).toBeVisible()
    await user.click(screen.getByRole('button', { name: /Aplicar borrador/i }))
    expect(onApplyDraft).toHaveBeenCalledWith(expect.objectContaining({ nota_evaluacion: 'Candidato demuestra alta resiliencia.' }))
  })

  it('usa id_postulacion cuando el backend SQLite no devuelve id', async () => {
    const user = userEvent.setup()
    const analyze = vi.spyOn(llm, 'analizarCandidatoCV').mockResolvedValue({
      resumen_perfil: 'Perfil de prueba',
      fortalezas: [],
      alertas: [],
      preguntas_star: [],
    })

    render(
      <AiCopilotPanel
        application={{ id_postulacion: '42', cargo: 'Operario', cv_nombre: 'cv.pdf', turno: '14x14' }}
      />,
    )

    await user.click(screen.getByRole('button', { name: /Analizar CV/i }))
    await waitFor(() => expect(analyze).toHaveBeenCalledWith('42'))
    expect(await screen.findByText('Perfil de prueba')).toBeVisible()
  })
})

describe('DemoPanel global (Alt+Q)', () => {
  afterEach(() => {
    sessionStorage.clear()
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('se abre con Alt+Q, ejecuta login JWT y acciones de ofertas', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: vi.fn().mockResolvedValue({ token: 'jwt-123', usuario: { email: 'rrhh@aquachile.demo', rol: 'ADMIN' }, creadas: 5 }),
    })
    vi.stubGlobal('fetch', fetchMock)

    render(
      <MemoryRouter initialEntries={['/ofertas']}>
        <DemoPanel />
      </MemoryRouter>,
    )

    fireEvent.keyDown(window, { key: 'q', altKey: true })
    expect(screen.getByText('Control de Presentación')).toBeVisible()

    await user.click(screen.getByRole('button', { name: /Cargar 5 ofertas demo/i }))
    await waitFor(() => expect(screen.getByText(/5 ofertas demo publicadas/i)).toBeVisible())

    await user.click(screen.getByRole('button', { name: /Admin \(RRHH\)/i }))
    await waitFor(() => expect(sessionStorage.getItem('aquachile-token')).toBe('jwt-123'))

    fireEvent.keyDown(window, { key: 'q', altKey: true })
    await user.click(screen.getByRole('button', { name: /Cerrar sesión/i }))
    expect(sessionStorage.getItem('aquachile-token')).toBeNull()
  })
})
