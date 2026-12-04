import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ChatWidget from './ChatWidget'

vi.mock('../../assets/salmon_cerrado.png', () => ({ default: '/salmon-cerrado.png' }))
vi.mock('../../assets/salmon_abierto.png', () => ({ default: '/salmon-abierto.png' }))

describe('ChatWidget', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('abre el chat, responde una pregunta frecuente y permite cerrarlo', () => {
    vi.useFakeTimers()
    render(<ChatWidget />)
    fireEvent.click(screen.getByRole('button', { name: 'Abrir asistente de preguntas' }))

    expect(screen.getByText('Asistente Salmón')).toBeVisible()
    expect(screen.getByText(/¿Cómo funciona el turno 14x14/)).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: '¿Cómo funciona el turno 14x14?' }))
    act(() => vi.advanceTimersByTime(8_000))
    expect(screen.getByText(/14 días continuos de trabajo/)).toBeVisible()

    fireEvent.click(screen.getByRole('button', { name: 'Cerrar chat' }))
    expect(screen.queryByText('Asistente Salmón')).not.toBeInTheDocument()
  })

  it('envía una consulta al servicio de chat y muestra su respuesta', async () => {
    vi.useFakeTimers()
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: vi.fn().mockResolvedValue({ respuesta: 'Respuesta del asistente' }) })
    vi.stubGlobal('fetch', fetchMock)
    render(<ChatWidget />)
    fireEvent.click(screen.getByRole('button', { name: 'Abrir asistente de preguntas' }))
    const input = screen.getByPlaceholderText('Escribe tu consulta aquí...')
    fireEvent.change(input, { target: { value: '¿Qué turnos tienen?' } })
    await act(async () => {
      fireEvent.submit(input.closest('form'))
      await Promise.resolve()
      await Promise.resolve()
    })
    await act(async () => vi.advanceTimersByTime(5_000))

    expect(fetchMock).toHaveBeenCalledWith('/api/ia/chat', expect.objectContaining({
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: expect.stringContaining('¿Qué turnos tienen?'),
    }))
    expect(screen.getByText('Respuesta del asistente')).toBeVisible()
  })

  it('muestra una orientación alternativa si el servicio de chat falla', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('API desconectada')))
    render(<ChatWidget />)
    fireEvent.click(screen.getByRole('button', { name: 'Abrir asistente de preguntas' }))
    const input = screen.getByPlaceholderText('Escribe tu consulta aquí...')
    fireEvent.change(input, { target: { value: 'Tengo una duda' } })
    await act(async () => {
      fireEvent.submit(input.closest('form'))
      await Promise.resolve()
      await Promise.resolve()
      vi.advanceTimersByTime(6_000)
    })

    expect(screen.getByText(/Gracias por tu consulta sobre "Tengo una duda"/)).toBeVisible()
  })
})
