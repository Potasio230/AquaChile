import { request } from './api'

export async function agendarCita(postulacionId, inicio, duracionMinutos, evaluadorEmail) {
  return request(`/postulaciones/${encodeURIComponent(postulacionId)}/entrevista`, {
    method: 'POST',
    body: JSON.stringify({ inicio, duracion_minutos: Number(duracionMinutos), ...(evaluadorEmail ? { evaluador_email: evaluadorEmail } : {}) }),
  })
}

export function consultarCita(id) {
  return request(`/postulaciones/${encodeURIComponent(id)}/entrevista`)
}
