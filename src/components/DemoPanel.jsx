import { useEffect, useState } from 'react'
import { useInRouterContext, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../services/api'

const QUICK_ACCOUNTS = [
  { label: 'Admin (RRHH)', email: 'rrhh@aquachile.demo', clave: '123456', home: '/administracion' },
  { label: 'Psicólogo / Equipo', email: 'equipo@aquachile.demo', clave: '123456', home: '/gestion' },
]

function DemoPanelInner({ isOpen: controlledOpen, onClose: controlledClose, onAction, path, navigate }) {
  const [internalOpen, setInternalOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')

  const isControlled = typeof controlledOpen === 'boolean'
  const isOpen = isControlled ? controlledOpen : internalOpen
  const close = isControlled ? controlledClose : () => setInternalOpen(false)

  useEffect(() => {
    if (isControlled) return undefined
    const onKeyDown = (event) => {
      if (event.altKey && event.key.toLowerCase() === 'q') {
        event.preventDefault()
        setInternalOpen((prev) => !prev)
      } else if (event.key === 'Escape') {
        setInternalOpen(false)
      }
    }
    const onOpenEvent = () => setInternalOpen(true)
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('aquachile:open-demo', onOpenEvent)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('aquachile:open-demo', onOpenEvent)
    }
  }, [isControlled])

  if (!isOpen) return null

  const currentUser = (() => {
    try { return JSON.parse(sessionStorage.getItem('aquachile-user') || 'null') } catch { return null }
  })()

  const runAction = async (actionFn, successText) => {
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

  const quickLogin = (account) => runAction(async () => {
    const data = await api.login({ email: account.email, clave: account.clave })
    sessionStorage.setItem('aquachile-token', data.token)
    sessionStorage.setItem('aquachile-user', JSON.stringify(data.usuario))
    navigate(account.home)
    close()
  }, `Sesión iniciada como ${account.label}`)

  const quickLogout = () => {
    sessionStorage.removeItem('aquachile-token')
    sessionStorage.removeItem('aquachile-user')
    setMessage('Sesión cerrada (modo público)')
    navigate('/ofertas')
    close()
  }

  const ensureAuthAndRun = async (fn, refreshEvent) => {
    const loginDemo = async () => {
      const data = await api.login({ email: QUICK_ACCOUNTS[0].email, clave: QUICK_ACCOUNTS[0].clave })
      sessionStorage.setItem('aquachile-token', data.token)
      sessionStorage.setItem('aquachile-user', JSON.stringify(data.usuario))
    }
    if (!sessionStorage.getItem('aquachile-token')) {
      await loginDemo()
    }
    try {
      await fn()
    } catch (error) {
      if (/sesi[oó]n|iniciar/i.test(error.message)) {
        await loginDemo()
        await fn()
      } else {
        throw error
      }
    }
    if (refreshEvent) window.dispatchEvent(new Event(refreshEvent))
  }

  const isOffersView = path.startsWith('/ofertas') || path.startsWith('/administracion/ofertas')
  const isGestionView = path.startsWith('/gestion')

  return (
    <div className="demo-panel-overlay" onClick={close}>
      <div className="demo-panel-card" onClick={(e) => e.stopPropagation()}>
        <div className="demo-panel-header">
          <div>
            <div className="demo-panel-badge">Panel Demo · Atajo [Alt + Q]</div>
            <h3>Control de Presentación</h3>
          </div>
          <button type="button" className="demo-panel-close" onClick={close} aria-label="Cerrar panel">
            ✕
          </button>
        </div>

        <p className="demo-panel-desc">
          Pantalla actual: <code>{path}</code> · Sesión: <strong>{currentUser ? `${currentUser.rol} (${currentUser.email})` : 'Público'}</strong>
        </p>

        {message && <div className="demo-panel-toast">{message}</div>}

        <div className="demo-panel-actions">
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {QUICK_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                className="demo-btn"
                style={{ flex: 1, minWidth: '140px' }}
                disabled={loading}
                onClick={() => quickLogin(acc)}
              >
                <span className="demo-btn-icon">🔐</span>
                <div>
                  <strong>{acc.label}</strong>
                  <span>Login JWT rápido</span>
                </div>
              </button>
            ))}
            {currentUser && (
              <button type="button" className="demo-btn demo-btn-danger" disabled={loading} onClick={quickLogout}>
                <span className="demo-btn-icon">🚪</span>
                <div>
                  <strong>Cerrar sesión</strong>
                  <span>Volver a modo público</span>
                </div>
              </button>
            )}
          </div>

          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
            <button type="button" className="secondary-button" onClick={() => { navigate('/ofertas'); close() }}>Ofertas</button>
            <button type="button" className="secondary-button" onClick={() => { navigate('/administracion/ofertas'); close() }}>Admin Ofertas</button>
            <button type="button" className="secondary-button" onClick={() => { navigate('/gestion'); close() }}>Bandeja</button>
            <a className="secondary-button" href="http://127.0.0.1:8001/docs" target="_blank" rel="noreferrer">Swagger /docs</a>
          </div>

          {isOffersView && (
            <>
              <button
                type="button"
                className="demo-btn demo-btn-primary"
                disabled={loading}
                onClick={() => runAction(
                  () => ensureAuthAndRun(() => api.seedOffers(), 'aquachile:refresh-offers'),
                  '5 ofertas demo publicadas en base de datos.',
                )}
              >
                <span className="demo-btn-icon">💼</span>
                <div>
                  <strong>Cargar 5 ofertas demo</strong>
                  <span>Publica vacantes AquaChile (Presencial, Híbrida y Remota).</span>
                </div>
              </button>
              <button
                type="button"
                className="demo-btn demo-btn-danger"
                disabled={loading}
                onClick={() => runAction(
                  () => ensureAuthAndRun(() => api.clearOffers(), 'aquachile:refresh-offers'),
                  'Ofertas limpiadas.',
                )}
              >
                <span className="demo-btn-icon">🗑️</span>
                <div>
                  <strong>Limpiar ofertas</strong>
                  <span>Deja el portal vacío para demostrar creación desde cero.</span>
                </div>
              </button>
            </>
          )}

          {(isGestionView || onAction) && (
            <>
              <button
                type="button"
                className="demo-btn demo-btn-primary"
                disabled={loading}
                onClick={() => runAction(
                  () => (onAction ? onAction('seed') : ensureAuthAndRun(() => api.seedDemo(), 'aquachile:refresh-applications')),
                  '✓ 4 postulaciones cargadas',
                )}
              >
                <span className="demo-btn-icon">📥</span>
                <div>
                  <strong>Cargar 4 postulaciones de prueba</strong>
                  <span>Puebla la bandeja con postulantes AquaChile.</span>
                </div>
              </button>
              <button
                type="button"
                className="demo-btn demo-btn-success"
                disabled={loading}
                onClick={() => runAction(
                  () => (onAction ? onAction('simulate') : ensureAuthAndRun(() => api.simulateOne(), 'aquachile:refresh-applications')),
                  '¡Nuevo postulante recibido!',
                )}
              >
                <span className="demo-btn-icon">⚡</span>
                <div>
                  <strong>Simular postulación en vivo</strong>
                  <span>Inyecta un postulante nuevo al instante.</span>
                </div>
              </button>
              <button
                type="button"
                className="demo-btn demo-btn-danger"
                disabled={loading}
                onClick={() => runAction(
                  () => (onAction ? onAction('clear') : ensureAuthAndRun(() => api.clearDemo(), 'aquachile:refresh-applications')),
                  'Bandeja limpiada.',
                )}
              >
                <span className="demo-btn-icon">🧹</span>
                <div>
                  <strong>Limpiar bandeja</strong>
                  <span>Vacía las postulaciones para empezar de cero.</span>
                </div>
              </button>
            </>
          )}
        </div>

        <div className="demo-panel-footer">
          <small>Presiona <strong>Alt + Q</strong> en cualquier pantalla para abrir o cerrar · <strong>Esc</strong> para salir</small>
        </div>
      </div>
    </div>
  )
}

function DemoPanelWithRouter(props) {
  const location = useLocation()
  const navigate = useNavigate()
  return <DemoPanelInner {...props} path={location.pathname} navigate={navigate} />
}

function DemoPanel(props) {
  const inRouter = useInRouterContext()
  if (inRouter) return <DemoPanelWithRouter {...props} />
  return <DemoPanelInner {...props} path={window.location.pathname} navigate={() => {}} />
}

export default DemoPanel
