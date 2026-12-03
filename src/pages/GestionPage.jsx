import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../services/api'
import SummaryCard from '../components/SummaryCard'
import ApplicationTable from '../components/ApplicationTable'
import FormStatus from '../components/FormStatus'
import DemoPanel from '../components/DemoPanel'

function GestionPage() {
  const navigate = useNavigate()
  const [applications, setApplications] = useState([])
  const [summary, setSummary] = useState({ total: 0, pendientes: 0, evaluados: 0 })
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando postulaciones…' })
  const [isDemoOpen, setIsDemoOpen] = useState(false)
  const user = JSON.parse(sessionStorage.getItem('aquachile-user') || '{}')

  const refreshData = () => {
    return Promise.all([api.listApplications(), api.getSummary()]).then(([records, totals]) => {
      setApplications(records)
      setSummary(totals)
      setStatus({ type: 'idle', message: '' })
    })
  }

  useEffect(() => {
    refreshData().catch((error) => setStatus({ type: 'error', message: error.message }))
  }, [])

  useEffect(() => {
    const handleKeyDown = (event) => {
      const activeTag = document.activeElement?.tagName
      const isInput = activeTag === 'INPUT' || activeTag === 'TEXTAREA' || activeTag === 'SELECT'
      if (isInput) return

      if (event.key === 'q' || event.key === 'Q') {
        event.preventDefault()
        setIsDemoOpen((prev) => !prev)
      } else if (event.key === 'Escape') {
        setIsDemoOpen(false)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  const handleDemoAction = async (actionType) => {
    if (actionType === 'seed') {
      await api.seedDemo()
    } else if (actionType === 'clear') {
      await api.clearDemo()
    } else if (actionType === 'simulate') {
      await api.simulateOne()
    }
    await refreshData()
  }

  const filtered = useMemo(() => {
    const search = query.trim().toLowerCase()
    if (!search) return applications
    return applications.filter((item) => [item.nombre_completo, item.rut, item.cargo, item.localidad, item.codigo]
      .some((value) => value?.toLowerCase().includes(search)))
  }, [applications, query])

  const logout = () => {
    sessionStorage.removeItem('aquachile-token')
    sessionStorage.removeItem('aquachile-user')
    navigate('/acceso-interno')
  }

  return (
    <section className="internal-page management-page">
      <div className="management-shell">
        <div className="management-heading">
          <div>
            <span className="section-kicker">Gestión interna</span>
            <h1>Evaluaciones psicolaborales</h1>
            <p>Hola, {user.nombre || 'equipo de selección'}. Aquí puedes revisar y gestionar las solicitudes recibidas.</p>
          </div>
          <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
            <button
              type="button"
              className="secondary-button"
              onClick={() => setIsDemoOpen(true)}
              style={{ fontSize: '0.85rem', padding: '0 16px', background: '#F0FDFA', color: '#0F766E', borderColor: '#99F6E4' }}
              title="Presiona Q para abrir"
            >
              Simular [Q]
            </button>
            <button className="secondary-button" onClick={logout}>Cerrar sesión</button>
          </div>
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
      <DemoPanel isOpen={isDemoOpen} onClose={() => setIsDemoOpen(false)} onAction={handleDemoAction} />
    </section>
  )
}

export default GestionPage

