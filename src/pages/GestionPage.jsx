import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../services/api'
import SummaryCard from '../components/SummaryCard'
import ApplicationTable from '../components/ApplicationTable'
import FormStatus from '../components/FormStatus'

function GestionPage() {
  const [applications, setApplications] = useState([])
  const [summary, setSummary] = useState({ total: 0, pendientes: 0, evaluados: 0 })
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando postulaciones…' })

  const refreshData = useCallback(() => {
    return Promise.all([api.listApplications(), api.getSummary()]).then(([records, totals]) => {
      setApplications(records)
      setSummary(totals)
      setStatus({ type: 'idle', message: '' })
    })
  }, [])

  useEffect(() => {
    refreshData().catch((error) => setStatus({ type: 'error', message: error.message }))
    const onRefresh = () => refreshData().catch((error) => setStatus({ type: 'error', message: error.message }))
    window.addEventListener('aquachile:refresh-applications', onRefresh)
    return () => window.removeEventListener('aquachile:refresh-applications', onRefresh)
  }, [refreshData])

  const filtered = useMemo(() => {
    const search = query.trim().toLowerCase()
    if (!search) return applications
    return applications.filter((item) => [item.nombre_completo, item.rut, item.cargo, item.localidad, item.codigo]
      .some((value) => value?.toLowerCase().includes(search)))
  }, [applications, query])

  return (
    <section className="internal-page management-page">
      <div className="management-shell">
        <div className="management-heading">
          <div>
            <span className="section-kicker">Gestión interna</span>
            <h1>Evaluaciones psicolaborales</h1>
          </div>
          <button
            type="button"
            className="secondary-button"
            onClick={() => window.dispatchEvent(new Event('aquachile:open-demo'))}
            style={{ fontSize: '0.85rem', padding: '0 16px', background: '#F0FDFA', color: '#0F766E', borderColor: '#99F6E4' }}
            title="Presiona Alt + Q para abrir"
          >
            Simular [Alt+Q]
          </button>
        </div>

        <div className="summary-grid">
          <SummaryCard label="Total de solicitudes" value={summary.total} />
          <SummaryCard label="Pendientes" value={summary.pendientes} />
          <SummaryCard label="Evaluadas" value={summary.evaluados} />
        </div>

        <div className="records-card">
          <div className="records-toolbar">
            <div>
              <h2>Bandeja de postulantes</h2>
              <p>Información registrada desde el formulario externo.</p>
            </div>
            <input aria-label="Buscar postulante" placeholder="Buscar por nombre, RUT, cargo…" value={query} onChange={(event) => setQuery(event.target.value)} />
          </div>
          <FormStatus status={status} />
          {!status.message && filtered.length === 0 && <div className="empty-state">Aún no hay postulaciones para mostrar.</div>}
          {filtered.length > 0 && <ApplicationTable applications={filtered} />}
        </div>
      </div>
    </section>
  )
}

export default GestionPage

