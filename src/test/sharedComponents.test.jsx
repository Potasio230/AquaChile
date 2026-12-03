import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import ApplicationTable from '../components/ApplicationTable'
import SummaryCard from '../components/SummaryCard'
import Footer from '../components/Footer'

vi.mock('../../assets/logo.png', () => ({ default: '/logo.png' }))

describe('componentes compartidos de gestión', () => {
  it('muestra candidatos, estados y enlaces de revisión en la tabla', () => {
    render(
      <MemoryRouter>
        <ApplicationTable applications={[{
          id: '7', codigo: 'AQ-007', nombre_completo: 'Camila Soto', rut: '18.456.789-K',
          cargo: 'Jefa de centro', centro_trabajo: 'Centro 1', localidad: 'Melinka', estado: 'APTO',
        }]} />
      </MemoryRouter>,
    )

    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByText('AQ-007')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Revisar' })).toHaveAttribute('href', '/gestion/evaluacion/7')
    expect(screen.getByText('Apto')).toBeVisible()
  })

  it('muestra el total de una tarjeta resumen', () => {
    render(<SummaryCard label="Pendientes" value={4} />)
    expect(screen.getByText('Pendientes')).toBeVisible()
    expect(screen.getByText('4')).toBeVisible()
  })

  it('muestra marca y texto del pie de página', () => {
    render(<Footer />)
    expect(screen.getByRole('img', { name: 'AquaChile' })).toHaveAttribute('src', '/logo.png')
    expect(screen.getByText(/Proyecto académico de automatización psicolaboral/)).toBeVisible()
  })
})
