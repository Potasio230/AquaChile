import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import LoginPage from '../pages/LoginPage'
import AdminDashboardPage from '../pages/AdminDashboardPage'
import ProtectedRoute from '../components/ProtectedRoute'
import { api } from '../services/api'

vi.mock('../services/api', () => ({ api: { login: vi.fn(), getSummary: vi.fn(), listApplications: vi.fn() } }))

describe('acceso y panel de administración', () => {
  beforeEach(() => {
    sessionStorage.clear()
    api.login.mockReset()
    api.getSummary.mockReset()
    api.listApplications.mockReset()
  })

  it('permite entrar al panel con una cuenta ADMIN', async () => {
    api.login.mockResolvedValue({ token: 'admin-token', usuario: { nombre: 'Administrador AquaChile', rol: 'ADMIN' } })
    api.getSummary.mockResolvedValue({ total: 12, pendientes: 5, evaluados: 7 })
    api.listApplications.mockResolvedValue([{ id: '8', codigo: 'AQ-8', nombre_completo: 'Ana Demo', rut: '11-1', cargo: 'Operaria', localidad: 'Melinka', estado: 'POSTULADO' }])
    const user = userEvent.setup()
    render(<MemoryRouter initialEntries={['/acceso-interno']}><Routes>
      <Route path="/acceso-interno" element={<LoginPage />} />
      <Route element={<ProtectedRoute allowedRoles={['ADMIN']} loginPath="/acceso-interno" />}>
        <Route path="/administracion" element={<AdminDashboardPage />} />
      </Route>
    </Routes></MemoryRouter>)

    await user.click(screen.getByRole('button', { name: 'Ingresar al sistema' }))
    expect(await screen.findByRole('heading', { name: 'Panel de control' })).toBeVisible()
    expect(await screen.findByText('12')).toBeVisible()
    expect(await screen.findByText('Ana Demo')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Ver' })).toHaveAttribute('href', '/administracion/postulaciones/8')
    expect(screen.queryByRole('link', { name: 'Bandeja de postulantes' })).not.toBeInTheDocument()
    expect(screen.getByText('Vista de solo lectura. La información se actualiza cada 30 segundos.')).toBeVisible()
    expect(sessionStorage.getItem('aquachile-token')).toBe('admin-token')
  })

  it('rechaza otro rol y no conserva una sesión anterior', async () => {
    sessionStorage.setItem('aquachile-token', 'token-anterior')
    api.login.mockResolvedValue({ token: 'invalid-role-token', usuario: { rol: 'INVITADO' } })
    const user = userEvent.setup()
    render(<MemoryRouter><LoginPage /></MemoryRouter>)

    await user.click(screen.getByRole('button', { name: 'Ingresar al sistema' }))
    expect(await screen.findByText('Esta cuenta no tiene permisos para acceder al sistema interno.')).toBeVisible()
    expect(sessionStorage.getItem('aquachile-token')).toBeNull()
  })

  it('devuelve al administrador a su panel si intenta entrar a la pantalla del equipo', async () => {
    sessionStorage.setItem('aquachile-token', 'admin-token')
    sessionStorage.setItem('aquachile-user', JSON.stringify({ rol: 'ADMIN' }))
    render(<MemoryRouter initialEntries={['/gestion']}><Routes>
      <Route element={<ProtectedRoute allowedRoles={['ANALISTA', 'PSICOLOGO']} />}>
        <Route path="/gestion" element={<h1>Pantalla del equipo</h1>} />
      </Route>
      <Route element={<ProtectedRoute allowedRoles={['ADMIN']} />}>
        <Route path="/administracion" element={<h1>Panel administrativo</h1>} />
      </Route>
    </Routes></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'Panel administrativo' })).toBeVisible()
    expect(screen.queryByRole('heading', { name: 'Pantalla del equipo' })).not.toBeInTheDocument()
  })
})
