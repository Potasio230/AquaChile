import { BrowserRouter, Routes, Route } from 'react-router-dom'
import PublicLayout from './layouts/PublicLayout'
import InternalLayout from './layouts/InternalLayout'
import HomePage from './pages/HomePage'
import NotFoundPage from './pages/NotFoundPage'
import PostulacionPage from './pages/PostulacionPage'
import LoginPage from './pages/LoginPage'
import GestionPage from './pages/GestionPage'
import EvaluacionPage from './pages/EvaluacionPage'
import ProtectedRoute from './components/ProtectedRoute'
import AdminDashboardPage from './pages/AdminDashboardPage'
import OfertasPage from './pages/OfertasPage'
import OfertaPage from './pages/OfertaPage'
import AdminOfertasPage from './pages/AdminOfertasPage'
import DemoPanel from './components/DemoPanel'

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/postulacion" element={<PostulacionPage />} />
          <Route path="/ofertas" element={<OfertasPage />} />
          <Route path="/ofertas/:id" element={<OfertaPage />} />
          <Route path="/ofertas/:id/postular" element={<OfertaPage apply />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
        <Route element={<InternalLayout />}>
          <Route path="/acceso-interno" element={<LoginPage />} />
          <Route path="/administracion/acceso" element={<LoginPage />} />
          <Route element={<ProtectedRoute allowedRoles={['ADMIN']} loginPath="/acceso-interno" />}>
            <Route path="/administracion" element={<AdminDashboardPage />} />
            <Route path="/administracion/ofertas" element={<AdminOfertasPage />} />
          </Route>
          <Route element={<ProtectedRoute allowedRoles={['ANALISTA', 'PSICOLOGO']} />}>
            <Route path="/gestion" element={<GestionPage />} />
          </Route>
          <Route element={<ProtectedRoute allowedRoles={['ANALISTA', 'PSICOLOGO']} />}>
            <Route path="/gestion/evaluacion/:id" element={<EvaluacionPage />} />
          </Route>
          <Route element={<ProtectedRoute allowedRoles={['ADMIN']} />}>
            <Route path="/administracion/postulaciones/:id" element={<EvaluacionPage />} />
          </Route>
        </Route>
      </Routes>
      <DemoPanel />
    </BrowserRouter>
  )
}

export default App
