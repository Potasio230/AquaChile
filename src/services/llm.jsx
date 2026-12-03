// Servicio cliente para el Agente IA (Gemini API vía backend /api/ia/...).
const API_URL = import.meta.env.DEV
  ? '/api'
  : (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001/api')

async function aiRequest(path, body, { authenticated = false } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (authenticated) {
    const token = sessionStorage.getItem('aquachile-token')
    if (token) headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_URL}${path}`, {
    method: 'POST',
    headers,
    body: JSON.stringify(body ?? {}),
  })

  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(data.detail || 'No fue posible obtener respuesta del asistente de IA')
  }
  return data
}

export function chatSalmon(mensaje, historial = []) {
  return aiRequest('/ia/chat', { mensaje, historial })
}

export function analizarCandidatoCV(applicationId) {
  return aiRequest(`/ia/candidatos/${applicationId}/analizar-cv`, {}, { authenticated: true })
}

export function redactarInformeSTAR(applicationId, notasEntrevista) {
  return aiRequest(
    `/ia/candidatos/${applicationId}/redactar-informe`,
    { notas_entrevista: notasEntrevista },
    { authenticated: true },
  )
}

export const llm = {
  chatSalmon,
  analizarCandidatoCV,
  redactarInformeSTAR,
}

export default llm
