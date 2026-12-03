import { Navigate, Outlet, useLocation } from 'react-router-dom'

function ProtectedRoute({ allowedRoles, loginPath = '/acceso-interno' }) {
  const location = useLocation()
  const authenticated = Boolean(sessionStorage.getItem('aquachile-token'))
  let user = null
  try {
    user = JSON.parse(sessionStorage.getItem('aquachile-user') || 'null')
  } catch {
    user = null
  }

  if (!authenticated) {
    return <Navigate to={loginPath} replace state={{ from: location.pathname }} />
  }

  if (allowedRoles?.length && !allowedRoles.includes(user?.rol)) {
    if (user?.rol === 'ADMIN') return <Navigate to="/administracion" replace />
    return <section role="alert" className="internal-page"><p>Tu cuenta no tiene permisos para esta función.</p></section>
  }

  return <Outlet />
}

export default ProtectedRoute

