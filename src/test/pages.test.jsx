import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import HomePage from '../pages/HomePage'
import PostulacionPage from '../pages/PostulacionPage'
import LoginPage from '../pages/LoginPage'
import ProtectedRoute from '../components/ProtectedRoute'
import { api } from '../services/api'

vi.mock('../services/api', () => ({
  api: {
    login: vi.fn(),
    createApplication: vi.fn(),
    createAnalystRequest: vi.fn(),
  },
}))

describe('páginas y navegación', () => {
  it('muestra el portal y un enlace hacia el formulario externo', () => {
    render(<MemoryRouter><HomePage /></MemoryRouter>)
    expect(screen.getByRole('heading', { name: /decisiones más humanas/i })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Iniciar una solicitud' })).toHaveAttribute('href', '/postulacion')
  })

  it('protege el área interna y redirige al acceso cuando no existe sesión', () => {
    render(
      <MemoryRouter initialEntries={['/gestion']}>
        <Routes>
          <Route element={<ProtectedRoute />}><Route path="/gestion" element={<h1>Bandeja privada</h1>} /></Route>
          <Route path="/acceso-interno" element={<h1>Acceso interno</h1>} />
        </Routes>
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { name: 'Acceso interno' })).toBeVisible()
    expect(screen.queryByText('Bandeja privada')).not.toBeInTheDocument()
  })

  it('rechaza una sesión que no tiene el rol requerido para una pantalla', () => {
    sessionStorage.setItem('aquachile-token', 'jwt-de-prueba')
    sessionStorage.setItem('aquachile-user', JSON.stringify({ rol: 'ANALISTA' }))
    render(
      <MemoryRouter initialEntries={['/evaluacion']}>
        <Routes>
          <Route element={<ProtectedRoute allowedRoles={['ADMIN', 'PSICOLOGO']} />}>
            <Route path="/evaluacion" element={<h1>Ficha de evaluación</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    )

    expect(screen.getByRole('alert')).toHaveTextContent(/no tiene permisos/i)
    expect(screen.queryByRole('heading', { name: 'Ficha de evaluación' })).not.toBeInTheDocument()
  })

  it('deja pasar a un usuario con el rol autorizado y maneja sesión corrupta', () => {
    sessionStorage.setItem('aquachile-token', 'jwt-de-prueba')
    sessionStorage.setItem('aquachile-user', JSON.stringify({ rol: 'PSICOLOGO' }))
    const view = render(
      <MemoryRouter initialEntries={['/evaluacion']}>
        <Routes>
          <Route element={<ProtectedRoute allowedRoles={['ADMIN', 'PSICOLOGO']} />}>
            <Route path="/evaluacion" element={<h1>Ficha de evaluación</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { name: 'Ficha de evaluación' })).toBeVisible()
    view.unmount()

    sessionStorage.setItem('aquachile-user', '{sesión dañada')
    render(
      <MemoryRouter initialEntries={['/evaluacion']}>
        <Routes>
          <Route element={<ProtectedRoute allowedRoles={['ADMIN']} />}>
            <Route path="/evaluacion" element={<h1>Ficha de evaluación</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    )
    expect(screen.getByRole('alert')).toBeVisible()
  })

  it('envía una postulación ficticia mediante una API simulada', async () => {
    api.createApplication.mockResolvedValue({ codigo: 'AQ-TEST-001' })
    const user = userEvent.setup()
    const { container } = render(<MemoryRouter><PostulacionPage /></MemoryRouter>)
    await user.click(screen.getByRole('button', { name: /Candidato 1/ }))
    fireEvent.submit(container.querySelector('form'))
    await waitFor(() => expect(api.createApplication).toHaveBeenCalledOnce())
    expect(await screen.findByText(/AQ-TEST-001/)).toBeVisible()
  })

  it('inicia sesión con la API simulada y navega a la gestión interna', async () => {
    api.login.mockResolvedValue({ token: 'token-prueba', usuario: { nombre: 'Paula', rol: 'PSICOLOGO' } })
    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/acceso-interno']}>
        <Routes>
          <Route path="/acceso-interno" element={<LoginPage />} />
          <Route path="/gestion" element={<h1>Bandeja de postulantes</h1>} />
        </Routes>
      </MemoryRouter>,
    )
    await user.click(screen.getByRole('button', { name: 'Ingresar al sistema' }))
    expect(await screen.findByRole('heading', { name: 'Bandeja de postulantes' })).toBeVisible()
    expect(sessionStorage.getItem('aquachile-token')).toBe('token-prueba')
  })

  it('muestra el error cuando el backend rechaza el inicio de sesión', async () => {
    api.login.mockRejectedValue(new Error('Credenciales incorrectas'))
    const user = userEvent.setup()
    render(<MemoryRouter><LoginPage /></MemoryRouter>)

    await user.click(screen.getByRole('button', { name: 'Ingresar al sistema' }))

    expect(await screen.findByText('Credenciales incorrectas')).toBeVisible()
  })

  it('valida los datos del postulante antes de llamar al backend', () => {
    const { container } = render(<MemoryRouter><PostulacionPage /></MemoryRouter>)
    fireEvent.submit(screen.getByRole('form', { name: 'Datos del postulante' }))

    expect(screen.getByText('Ingresa un RUT chileno válido.')).toBeVisible()
    expect(api.createApplication).not.toHaveBeenCalled()
    expect(container.querySelectorAll('form')).toHaveLength(2)
  })

  it('muestra error de teléfono cuando el RUT ingresado es válido', () => {
    render(<MemoryRouter><PostulacionPage /></MemoryRouter>)
    fireEvent.change(screen.getByLabelText(/RUT o identificador/), { target: { value: '18.456.789-K' } })
    fireEvent.change(screen.getByLabelText(/Teléfono/), { target: { value: '123' } })
    fireEvent.submit(screen.getByRole('form', { name: 'Datos del postulante' }))

    expect(screen.getByText(/teléfono válido/i)).toBeVisible()
  })

  it('muestra el resultado exitoso al completar la solicitud', async () => {
    api.createApplication.mockResolvedValue({ codigo: 'AQ-OK', notificacion_email: 'enviado' })
    const user = userEvent.setup()
    render(<MemoryRouter><PostulacionPage /></MemoryRouter>)
    await user.click(screen.getByRole('button', { name: /Candidato 1/ }))
    fireEvent.submit(screen.getByRole('form', { name: 'Datos del postulante' }))

    expect(await screen.findByText(/se enviaron los correos de confirmación/i)).toBeVisible()
  })

  it('muestra el error cuando falla el envío de la solicitud', async () => {
    api.createApplication.mockRejectedValue(new Error('Servidor desconectado'))
    const user = userEvent.setup()
    render(<MemoryRouter><PostulacionPage /></MemoryRouter>)
    await user.click(screen.getByRole('button', { name: /Candidato 1/ }))
    fireEvent.submit(screen.getByRole('form', { name: 'Datos del postulante' }))

    expect(await screen.findByText(/Servidor desconectado/)).toBeVisible()
  })

  it('valida y registra los datos internos del analista', async () => {
    api.createAnalystRequest.mockResolvedValue({ mensaje: 'Datos internos guardados' })
    const user = userEvent.setup()
    render(<MemoryRouter><PostulacionPage /></MemoryRouter>)

    fireEvent.submit(screen.getByRole('form', { name: 'Datos de la solicitud y del analista' }))
    expect(screen.getByText('Ingresa el nombre y el correo del analista.')).toBeVisible()

    await user.click(screen.getByRole('button', { name: /Candidato 1/ }))
    fireEvent.submit(screen.getByRole('form', { name: 'Datos de la solicitud y del analista' }))
    expect(await screen.findByText('Datos internos guardados')).toBeVisible()
    expect(api.createAnalystRequest).toHaveBeenCalledOnce()
  })
})

