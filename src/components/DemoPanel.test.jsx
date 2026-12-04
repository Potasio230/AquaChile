import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import DemoPanel from './DemoPanel'

describe('DemoPanel', () => {
  it('no se muestra cuando está cerrado', () => {
    const { container } = render(<DemoPanel isOpen={false} />)
    expect(container.firstChild).toBeNull()
  })

  it('ejecuta una acción de prueba y muestra confirmación', async () => {
    const onAction = vi.fn().mockResolvedValue(undefined)
    render(<DemoPanel isOpen onAction={onAction} onClose={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: /Cargar 4 postulaciones de prueba/ }))
    expect(await screen.findByText('✓ 4 postulaciones cargadas')).toBeVisible()
    expect(onAction).toHaveBeenCalledWith('seed')
  })

  it('muestra el error de una acción y permite cerrar desde tarjeta y fondo', async () => {
    const onAction = vi.fn().mockRejectedValue(new Error('API no disponible'))
    const onClose = vi.fn()
    const { container } = render(<DemoPanel isOpen onAction={onAction} onClose={onClose} />)
    const card = container.querySelector('.demo-panel-card')
    fireEvent.click(card)
    expect(onClose).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: /Simular postulación en vivo/ }))
    expect(await screen.findByText('Error: API no disponible')).toBeVisible()
    fireEvent.click(container.querySelector('.demo-panel-overlay'))
    expect(onClose).toHaveBeenCalledOnce()
  })
})
