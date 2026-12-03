import { useCallback, useEffect, useState } from 'react'
import { api } from '../services/api'
import SummaryCard from '../components/SummaryCard'
import FormStatus from '../components/FormStatus'
import ApplicationTable from '../components/ApplicationTable'
import { Link } from 'react-router-dom'

function AdminDashboardPage() {
  const [summary, setSummary] = useState({ total: 0, pendientes: 0, evaluados: 0 })
  const [applications, setApplications] = useState([])
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando métricas…' })
  const [updatedAt, setUpdatedAt] = useState('')

  const refresh = useCallback(async () => {
    try {
      const [totals, records] = await Promise.all([api.getSummary(), api.listApplications()])
      setSummary(totals)
      setApplications(records)
      setUpdatedAt(new Date().toLocaleTimeString('es-CL'))
      setStatus({ type: 'idle', message: '' })
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    }
  }, [])

  useEffect(() => {
    refresh()
    const interval = window.setInterval(refresh, 30000)
    return () => window.clearInterval(interval)
  }, [refresh])

  return (
    <section className="internal-page management-page">
      <div className="management-shell">
        <div className="management-heading">
          <div>
            <span className="section-kicker">Administración</span>
            <h1>Panel de control</h1>
            <p>Resumen general de las postulaciones y actividad registrada.</p>
            <Link className="primary-button" to="/administracion/ofertas">Gestionar ofertas laborales</Link>
          </div>
        </div>
        <FormStatus status={status} />
        <div className="summary-grid">
          <SummaryCard label="Total de solicitudes" value={summary.total} />
          <SummaryCard label="Pendientes" value={summary.pendientes} />
          <SummaryCard label="Evaluadas" value={summary.evaluados} />
        </div>
        <div className="records-card">
          <div className="records-toolbar">
            <div>
              <h2>Postulaciones recibidas</h2>
              <p>Vista de solo lectura. La información se actualiza cada 30 segundos.</p>
              {updatedAt && <small>Última actualización: {updatedAt}</small>}
            </div>
          </div>
          {!status.message && applications.length === 0 && <div className="empty-state">Aún no hay postulaciones para mostrar.</div>}
          {applications.length > 0 && <ApplicationTable applications={applications} readOnly />}
        </div>
      </div>
    </section>
  )
}

export default AdminDashboardPage
