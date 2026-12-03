import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import GestionPage from '../pages/GestionPage'
import EvaluacionPage from '../pages/EvaluacionPage'
import { api } from '../services/api'

vi.mock('../services/api', () => ({
  api: {
    listApplications: vi.fn(), getSummary: vi.fn(), getApplication: vi.fn(),
    updateEvaluation: vi.fn(), downloadCv: vi.fn(),
  },
}))

const application = {
  id: '7', codigo: 'AQ-TEST-007', nombre_completo: 'Camila Soto', rut: '18.456.789-K',
  email: 'camila@example.test', telefono: '+56912345678', cargo: 'Jefa de centro',
  centro_trabajo: 'Centro 1', localidad: 'Melinka', turno: '14x14', analista: 'Paula',
  correo_analista: 'paula@example.test', fecha_informe: '2026-12-10', cv_nombre: 'camila.pdf',
  estado: 'EN_REVISION', resultado: '', nota_evaluacion: '', observaciones: 'Entrevista coordinada',
}

function renderGestion() {
  return render(
    <MemoryRouter initialEntries={['/gestion']}>
      <Routes>
        <Route path="/gestion" element={<GestionPage />} />
        <Route path="/acceso-interno" element={<h1>Acceso interno</h1>} />
        <Route path="/gestion/evaluacion/:id" element={<h1>Ficha seleccionada</h1>} />
      </Routes>
    </MemoryRouter>,
  )
}

function renderEvaluation() {
  return render(
    <MemoryRouter initialEntries={['/gestion/evaluacion/7']}>
      <Routes>
        <Route path="/gestion" element={<h1>Bandeja</h1>} />
        <Route path="/gestion/evaluacion/:id" element={<EvaluacionPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

function renderAdminEvaluation() {
  return render(
    <MemoryRouter initialEntries={['/administracion/postulaciones/7']}>
      <Routes>
        <Route path="/administracion" element={<h1>Postulaciones</h1>} />
        <Route path="/administracion/postulaciones/:id" element={<EvaluacionPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('pantallas de gestión y evaluación', () => {
  afterEach(() => vi.unstubAllGlobals())

  beforeEach(() => {
    api.listApplications.mockResolvedValue([application])
    api.getSummary.mockResolvedValue({ total: 1, pendientes: 1, evaluados: 0 })
    api.getApplication.mockResolvedValue(application)
    api.updateEvaluation.mockResolvedValue({ estado: 'APTO' })
    api.downloadCv.mockResolvedValue(new Blob(['cv']))
    sessionStorage.setItem('aquachile-user', JSON.stringify({ nombre: 'Paula', rol: 'ADMIN' }))
  })

  it('muestra la bandeja, filtra postulantes y permite abrir una ficha', async () => {
    const user = userEvent.setup()
    renderGestion()

    expect(await screen.findByText('Camila Soto')).toBeVisible()
    expect(screen.getByText('Total de solicitudes')).toBeVisible()
    await user.type(screen.getByRole('textbox', { name: 'Buscar postulante' }), 'inexistente')
    expect(screen.getByText(/Aún no hay postulaciones/)).toBeVisible()

    await user.clear(screen.getByRole('textbox', { name: 'Buscar postulante' }))
    expect(screen.getByText('Camila Soto')).toBeVisible()
    await user.click(screen.getByRole('link', { name: 'Revisar' }))
    expect(screen.getByRole('heading', { name: 'Ficha seleccionada' })).toBeVisible()
  })

  it('muestra los errores al cargar la bandeja', async () => {
    api.listApplications.mockRejectedValue(new Error('API fuera de servicio'))
    renderGestion()

    expect(await screen.findByText('API fuera de servicio')).toBeVisible()
  })

  it('no muestra el botón de cierre de sesión ni el saludo personalizado', async () => {
    renderGestion()
    await screen.findByText('Camila Soto')

    expect(screen.queryByRole('button', { name: 'Cerrar sesión' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Hola, Equipo de Reclutamiento y Psicología/)).not.toBeInTheDocument()
    expect(screen.queryByText('Aquí puedes revisar y gestionar las solicitudes recibidas.')).not.toBeInTheDocument()
  })

  it('carga y guarda los datos de evaluación', async () => {
    sessionStorage.setItem('aquachile-user', JSON.stringify({ nombre: 'Camila', rol: 'PSICOLOGO' }))
    const user = userEvent.setup()
    renderEvaluation()

    expect(await screen.findByRole('heading', { name: 'Camila Soto' })).toBeVisible()
    expect(screen.getByText('Entrevista coordinada')).toBeVisible()
    const state = screen.getByLabelText('Estado del proceso')
    expect(state.querySelector('option[value="APTO"]')).toBeNull()
    await user.selectOptions(state, 'CITADO')
    await user.type(screen.getByLabelText(/Resultado o recomendación/), 'Revisión curricular favorable')
    await user.type(screen.getByLabelText(/Informe /), 'Cumple requisitos iniciales')
    await user.click(screen.getByRole('button', { name: 'Guardar evaluación' }))
    expect(await screen.findByText('Evaluación guardada correctamente.')).toBeVisible()

    await user.selectOptions(state, 'EVALUADO')
    await user.click(screen.getByRole('button', { name: 'Guardar evaluación' }))
    await user.selectOptions(state, 'APTO')
    await user.click(screen.getByRole('button', { name: 'Guardar evaluación' }))

    expect(api.updateEvaluation).toHaveBeenCalledWith('7', {
      estado: 'APTO', resultado: 'Revisión curricular favorable', nota_evaluacion: 'Cumple requisitos iniciales',
    })
  })

  it('permite al analista consultar la ficha en modo lectura', async () => {
    sessionStorage.setItem('aquachile-user', JSON.stringify({ nombre: 'Paula', rol: 'ANALISTA' }))
    renderEvaluation()

    expect(await screen.findByRole('heading', { name: 'Resultado de la evaluación' })).toBeVisible()
    expect(screen.getByText('Tu rol permite consultar esta ficha, pero no modificar la evaluación.')).toBeVisible()
    expect(screen.getByText('Pendiente')).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Guardar evaluación' })).not.toBeInTheDocument()
  })

  it('muestra al administrador el detalle en solo lectura y lo devuelve a postulaciones', async () => {
    sessionStorage.setItem('aquachile-user', JSON.stringify({ nombre: 'Administrador AquaChile', rol: 'ADMIN' }))
    renderAdminEvaluation()

    expect(await screen.findByRole('heading', { name: 'Camila Soto' })).toBeVisible()
    expect(screen.getByText('Vista administrativa · Solo lectura')).toBeVisible()
    expect(screen.getByRole('list', { name: 'Etapas del proceso de evaluación' })).toBeVisible()
    expect(screen.getByRole('link', { name: /Volver a postulaciones/ })).toHaveAttribute('href', '/administracion')
    expect(screen.queryByRole('button', { name: 'Guardar evaluación' })).not.toBeInTheDocument()
  })

  it('muestra errores al cargar o guardar la evaluación', async () => {
    api.getApplication.mockRejectedValueOnce(new Error('Ficha no disponible'))
    const { unmount } = renderEvaluation()
    expect(await screen.findByText('Ficha no disponible')).toBeVisible()
    unmount()

    api.getApplication.mockResolvedValueOnce(application)
    api.updateEvaluation.mockRejectedValueOnce(new Error('No se pudo guardar'))
    sessionStorage.setItem('aquachile-user', JSON.stringify({ nombre: 'Camila', rol: 'PSICOLOGO' }))
    renderEvaluation()
    await screen.findByRole('heading', { name: 'Camila Soto' })
    await userEvent.setup().click(screen.getByRole('button', { name: 'Guardar evaluación' }))
    expect(await screen.findByText('No se pudo guardar')).toBeVisible()
  })

  it('descarga el CV y reporta fallos de descarga', async () => {
    sessionStorage.setItem('aquachile-user', JSON.stringify({ nombre: 'Camila', rol: 'PSICOLOGO' }))
    const createObjectURL = vi.fn(() => 'blob:cv-test')
    const revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL })
    renderEvaluation()
    await screen.findByRole('heading', { name: 'Camila Soto' })
    fireEvent.click(screen.getByRole('button', { name: 'Descargar camila.pdf' }))
    await waitFor(() => expect(api.downloadCv).toHaveBeenCalledWith('7'))
    expect(createObjectURL).toHaveBeenCalledOnce()
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:cv-test')
    click.mockRestore()

    api.downloadCv.mockRejectedValueOnce(new Error('CV inaccesible'))
    fireEvent.click(screen.getByRole('button', { name: 'Descargar camila.pdf' }))
    expect(await screen.findByText('CV inaccesible')).toBeVisible()
  })
})
