import { useState } from 'react'

function DemoPanel({ isOpen, onClose, onAction }) {
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')

  if (!isOpen) return null

  const handleAction = async (actionFn, successText) => {
    try {
      setLoading(true)
      setMessage('')
      await actionFn()
      setMessage(successText)
      setTimeout(() => setMessage(''), 3000)
    } catch (error) {
      setMessage(`Error: ${error.message}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="demo-panel-overlay" onClick={onClose}>
      <div className="demo-panel-card" onClick={(e) => e.stopPropagation()}>
        <div className="demo-panel-header">
          <div>
            <div className="demo-panel-badge">Atajo [Q]</div>
            <h3>Simulación de Presentación</h3>
          </div>
          <button className="demo-panel-close" onClick={onClose} aria-label="Cerrar panel">
            ✕
          </button>
        </div>

        <p className="demo-panel-desc">
          Herramienta para simular actividad y postulaciones en la pantalla de gestión durante la disertación.
        </p>

        <div className="demo-panel-actions">
          <button
            className="demo-btn demo-btn-primary"
            disabled={loading}
            onClick={() => handleAction(() => onAction('seed'), '✓ 4 postulaciones cargadas')}
          >
            <strong>Cargar 4 postulaciones de prueba</strong>
            <small>Puebla la bandeja con estados variado (Pendiente, En revisión, Apto)</small>
          </button>

          <button
            className="demo-btn demo-btn-secondary"
            disabled={loading}
            onClick={() => handleAction(() => onAction('simulate'), '✓ Postulación en vivo recibida')}
          >
            <strong>Simular postulación en vivo (+1)</strong>
            <small>Genera la llegada instantánea de un nuevo candidato</small>
          </button>

          <button
            className="demo-btn demo-btn-danger"
            disabled={loading}
            onClick={() => handleAction(() => onAction('clear'), '✓ Bandeja restablecida a 0')}
          >
            <strong>Limpiar bandeja (0)</strong>
            <small>Vacía las solicitudes para mostrar la lista limpia</small>
          </button>
        </div>

        {message && <div className="demo-panel-status">{message}</div>}

        <div className="demo-panel-footer">
          <span>Presiona <strong>Q</strong> o <strong>Esc</strong> para cerrar</span>
        </div>
      </div>
    </div>
  )
}

export default DemoPanel
