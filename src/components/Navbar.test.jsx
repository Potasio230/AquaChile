import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import Navbar from './Navbar'

function renderNavbar(initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Navbar />
      <Routes>
        <Route path="/" element={<h1>Inicio AquaChile</h1>} />
        <Route path="/postulacion" element={<h1>Formulario de postulación</h1>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Navbar', () => {
  it('renderiza los enlaces con las rutas de inicio y postulación', () => {
    renderNavbar()

    expect(screen.getByRole('navigation', { name: 'Navegación principal' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Inicio' })).toHaveAttribute('href', '/')
    expect(screen.getByRole('link', { name: 'Nueva evaluación' })).toHaveAttribute('href', '/postulacion')
    expect(screen.getByRole('link', { name: '¿Cómo funciona?' })).toHaveAttribute('href', '#proceso')
  })

  it('marca como activa la ruta actual', () => {
    renderNavbar('/postulacion')

    expect(screen.getByRole('link', { name: 'Nueva evaluación' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Inicio' })).not.toHaveAttribute('aria-current')
  })

  it('navega al formulario al seleccionar Nueva evaluación', async () => {
    const user = userEvent.setup()
    renderNavbar()

    await user.click(screen.getByRole('link', { name: 'Nueva evaluación' }))

    expect(screen.getByRole('heading', { name: 'Formulario de postulación' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Nueva evaluación' })).toHaveAttribute('aria-current', 'page')
  })

  it('no muestra un enlace a la bandeja interna desde la pantalla de acceso', () => {
    render(
      <MemoryRouter initialEntries={['/acceso-interno']}>
        <Navbar variant="internal" />
      </MemoryRouter>,
    )

    expect(screen.queryByRole('link', { name: 'Bandeja de postulantes' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Volver al portal' })).toHaveAttribute('href', '/')
  })

  it('no ofrece al administrador un enlace hacia las pantallas del equipo', () => {
    render(
      <MemoryRouter initialEntries={['/administracion']}>
        <Navbar variant="internal" />
      </MemoryRouter>,
    )
    expect(screen.getByRole('link', { name: 'Panel administrativo' })).toHaveAttribute('href', '/administracion')
    expect(screen.queryByRole('link', { name: 'Bandeja de postulantes' })).not.toBeInTheDocument()
  })

  it('no muestra el botón Bandeja de postulantes en la navegación del equipo', () => {
    render(
      <MemoryRouter initialEntries={['/gestion']}>
        <Navbar variant="internal" />
      </MemoryRouter>,
    )
    expect(screen.queryByRole('link', { name: 'Bandeja de postulantes' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Panel administrativo' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Volver al portal' })).toHaveAttribute('href', '/')
  })

  it('abre y cierra el menú móvil al navegar', async () => {
    const user = userEvent.setup()
    renderNavbar()
    const menu = screen.getByRole('button', { name: 'Abrir menú' })
    await user.click(menu)
    expect(menu).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('navigation', { name: 'Navegación principal' })).toHaveClass('open')
    await user.click(screen.getByRole('link', { name: 'Nueva evaluación' }))
    expect(menu).toHaveAttribute('aria-expanded', 'false')
  })

  it('oculta el navbar al bajar y lo vuelve a mostrar al subir', () => {
    renderNavbar()
    const header = document.querySelector('.site-header')
    Object.defineProperty(window, 'pageYOffset', { configurable: true, value: 180 })
    act(() => window.dispatchEvent(new Event('scroll')))
    expect(header).toHaveClass('hidden')
    Object.defineProperty(window, 'pageYOffset', { configurable: true, value: 20 })
    act(() => window.dispatchEvent(new Event('scroll')))
    expect(header).not.toHaveClass('hidden')
  })
})
