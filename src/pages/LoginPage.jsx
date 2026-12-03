import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api } from '../services/api'
import FormField from '../components/FormField'
import FormStatus from '../components/FormStatus'

function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [credentials, setCredentials] = useState({ email: 'equipo@aquachile.demo', clave: '123456' })
  const [status, setStatus] = useState({ type: 'idle', message: '' })

  const submit = async (event) => {
    event.preventDefault()
    setStatus({ type: 'loading', message: 'Ingresando…' })
    try {
      const data = await api.login(credentials)
      if (!['ADMIN', 'ANALISTA', 'PSICOLOGO'].includes(data.usuario?.rol)) {
        sessionStorage.removeItem('aquachile-token')
        sessionStorage.removeItem('aquachile-user')
        setStatus({ type: 'error', message: 'Esta cuenta no tiene permisos para acceder al sistema interno.' })
        return
      }
      sessionStorage.setItem('aquachile-token', data.token)
      sessionStorage.setItem('aquachile-user', JSON.stringify(data.usuario))
      const isAdmin = data.usuario.rol === 'ADMIN'
      const homePath = isAdmin ? '/administracion' : '/gestion'
      const requestedPath = location.state?.from
      const canReturnToRequestedPath = requestedPath?.startsWith(isAdmin ? '/administracion' : '/gestion')
      navigate(canReturnToRequestedPath ? requestedPath : homePath, { replace: true })
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    }
  }

  return (
    <section className="internal-page login-page">
      <div className="login-card">
        <span className="section-kicker">Acceso interno</span>
        <h1>Ingreso a AquaChile</h1>
        <p>Acceso para administración y para el equipo de Reclutamiento y Psicología.</p>
        <form onSubmit={submit}>
          <FormField label="Correo corporativo" type="email" value={credentials.email} onChange={(event) => setCredentials({ ...credentials, email: event.target.value })} required />
          <FormField label="Contraseña" type="password" value={credentials.clave} onChange={(event) => setCredentials({ ...credentials, clave: event.target.value })} required />
          <FormStatus status={status} />
          <button className="submit-button full-button" disabled={status.type === 'loading'}>
            {status.type === 'loading' ? 'Ingresando…' : 'Ingresar al sistema'}
          </button>
        </form>
        <small>Administración: rrhh@aquachile.demo · Equipo: equipo@aquachile.demo · Clave demo: 123456</small>
      </div>
    </section>
  )
}

export default LoginPage

