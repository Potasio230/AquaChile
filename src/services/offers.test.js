import { afterEach, describe, expect, it, vi } from 'vitest'
import { offersApi } from './offers'
import { request } from './api'

vi.mock('./api', () => ({ request: vi.fn() }))

describe('offersApi', () => {
  afterEach(() => vi.clearAllMocks())

  it('lista y consulta ofertas codificando el identificador', async () => {
    request.mockResolvedValue([])
    await offersApi.list()
    await offersApi.get('oferta/1')
    expect(request).toHaveBeenNthCalledWith(1, '/ofertas')
    expect(request).toHaveBeenNthCalledWith(2, '/ofertas/oferta%2F1')
  })

  it('lista ofertas administrativas y crea o edita una oferta', async () => {
    request.mockResolvedValue({ id: '1' })
    const values = { cargo: 'Operario ficticio' }
    await offersApi.adminList()
    await offersApi.save(null, values)
    await offersApi.save('1', values)
    expect(request).toHaveBeenNthCalledWith(1, '/admin/ofertas')
    expect(request).toHaveBeenNthCalledWith(2, '/admin/ofertas', { method: 'POST', body: JSON.stringify(values) })
    expect(request).toHaveBeenNthCalledWith(3, '/admin/ofertas/1', { method: 'PUT', body: JSON.stringify(values) })
  })

  it('cambia la publicación de una oferta', async () => {
    request.mockResolvedValue({ publicada: true })
    await offersApi.publish('1', true)
    expect(request).toHaveBeenCalledWith('/admin/ofertas/1/publicacion', {
      method: 'PATCH', body: JSON.stringify({ publicada: true }),
    })
  })
})
