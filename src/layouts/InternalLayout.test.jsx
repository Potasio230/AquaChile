import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import InternalLayout from './InternalLayout'

vi.mock('../components/Navbar', () => ({ default: () => <header>Navbar interna</header> }))
vi.mock('../components/Footer', () => ({ default: () => <footer>Pie compartido</footer> }))

describe('InternalLayout', () => {
  it('mantiene navegación y pie mientras muestra la pantalla interna', () => {
    render(
      <MemoryRouter initialEntries={['/acceso-interno']}>
        <Routes>
          <Route element={<InternalLayout />}>
            <Route path="/acceso-interno" element={<h1>Acceso privado</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    )

    expect(screen.getByText('Navbar interna')).toBeVisible()
    expect(screen.getByRole('heading', { name: 'Acceso privado' })).toBeVisible()
    expect(screen.getByText('Pie compartido')).toBeVisible()
  })
})
