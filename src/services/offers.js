import { request } from './api'

export const offersApi = {
  list: () => request('/ofertas'),
  get: (id) => request(`/ofertas/${encodeURIComponent(id)}`),
  adminList: () => request('/admin/ofertas'),
  save: (id, values) => request(id ? `/admin/ofertas/${encodeURIComponent(id)}` : '/admin/ofertas', {
    method: id ? 'PUT' : 'POST', body: JSON.stringify(values),
  }),
  publish: (id, publicada) => request(`/admin/ofertas/${encodeURIComponent(id)}/publicacion`, {
    method: 'PATCH', body: JSON.stringify({ publicada }),
  }),
}
