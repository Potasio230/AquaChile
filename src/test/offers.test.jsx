import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import OfertasPage from '../pages/OfertasPage'
import OfertaPage from '../pages/OfertaPage'
import AdminOfertasPage from '../pages/AdminOfertasPage'
import { offersApi } from '../services/offers'
import { api } from '../services/api'

vi.mock('../services/offers', () => ({ offersApi: { list: vi.fn(), get: vi.fn(), adminList: vi.fn(), save: vi.fn(), publish: vi.fn() } }))
vi.mock('../services/api', () => ({ api: { createApplication: vi.fn() } }))
const offer = { id: 'offer1', cargo: 'Operario de planta', familia_cargo: 'Operaciones', ubicacion: 'Los Lagos',
  centro_trabajo: 'Planta ficticia', modalidad: 'Presencial', cupos: 2, turno: '5x2', sueldo: '$700.000 CLP', area: 'Producción',
  descripcion: 'Oferta ficticia de operaciones.', funciones: 'Apoyar operaciones.', requisitos: 'Disponibilidad de turnos.', beneficios: 'Alimentación', fecha_publicacion: '2026-12-03T12:00:00Z' }
beforeEach(() => { vi.resetAllMocks() })

describe('ofertas y postulación vinculada', () => {
  it('filtra el portal y enlaza al detalle', async () => {
    offersApi.list.mockResolvedValue([offer, { ...offer, id: 'offer2', cargo: 'Analista', familia_cargo: 'Administración', ubicacion: 'Santiago' }])
    render(<MemoryRouter><OfertasPage /></MemoryRouter>)
    const user = userEvent.setup()
    expect(await screen.findByText('Operario de planta')).toBeVisible()
    expect(screen.getByRole('complementary', { name: /protección de datos/i })).toBeVisible()
    await user.selectOptions(screen.getByLabelText('Familia de cargo'), 'Operaciones')
    expect(screen.queryByRole('heading', { name: 'Analista' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver oferta y postular' })).toHaveAttribute('href', '/ofertas/offer1')
    await user.selectOptions(screen.getByLabelText('Ubicación'), 'Los Lagos')
    await user.type(screen.getByLabelText('Buscar cargo'), 'inexistente')
    expect(screen.getByText(/No hay ofertas que coincidan/)).toBeVisible()
  })
  it('muestra el aviso de protección de datos en el detalle de la oferta', async () => {
    offersApi.get.mockResolvedValue(offer)
    render(<MemoryRouter initialEntries={['/ofertas/offer1']}><Routes><Route path="/ofertas/:id" element={<OfertaPage />} /></Routes></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: 'Operario de planta' })).toBeVisible()
    expect(screen.getByRole('complementary', { name: /protección de datos/i })).toBeVisible()
  })
  it('envía el CV y la referencia de la oferta sin solicitar cuenta', async () => {
    offersApi.get.mockResolvedValue(offer)
    api.createApplication.mockResolvedValue({ codigo: 'AQ-TEST', notificacion_email: 'no_configurado' })
    render(<MemoryRouter initialEntries={['/ofertas/offer1/postular']}><Routes><Route path="/ofertas/:id/postular" element={<OfertaPage apply />} /></Routes></MemoryRouter>)
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: 'Postular a Operario de planta' })
    expect(screen.getByRole('complementary', { name: /protección de datos/i })).toBeVisible()
    await user.type(screen.getByLabelText(/Nombre completo/), 'Persona ficticia')
    await user.type(screen.getByLabelText(/RUT/), '11.111.111-1')
    await user.type(screen.getByLabelText(/Correo electrónico/), 'test@example.test')
    await user.type(screen.getByLabelText(/Teléfono/), '912345678')
    const file = new File(['%PDF-1.4'], 'cv.pdf', { type: 'application/pdf' })
    await user.upload(screen.getByLabelText(/Currículum/), file)
    expect(screen.getByLabelText(/Currículum/).files[0]).toBe(file)
    // jsdom's native required-file validity does not recognize user-event's FileList.
    fireEvent.submit(screen.getByRole('form'))
    expect(await screen.findByText('AQ-TEST')).toBeVisible()
    const submitted = api.createApplication.mock.calls[0][0]
    expect(submitted.get('oferta_id')).toBe('offer1')
    expect(submitted.get('cv')).toBe(file)
  })
  it('publica un borrador y refleja el nuevo estado', async () => {
    offersApi.adminList.mockResolvedValue([{ ...offer, publicada: false }])
    offersApi.publish.mockResolvedValue({ ...offer, publicada: true })
    render(<MemoryRouter><AdminOfertasPage /></MemoryRouter>)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Publicar Operario de planta' }))
    expect(await screen.findByRole('button', { name: 'Despublicar Operario de planta' })).toBeEnabled()
    expect(offersApi.publish).toHaveBeenCalledWith('offer1', true)
  })
})
