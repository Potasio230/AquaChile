import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { offersApi } from '../services/offers'
import FormField from '../components/FormField'
import FormStatus from '../components/FormStatus'
import '../styles/offers.css'

export default function OfertasPage() {
  const [offers, setOffers] = useState([])
  const [search, setSearch] = useState('')
  const [family, setFamily] = useState('')
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando oportunidades…' })
  useEffect(() => {
    let active = true
    offersApi.list().then((items) => {
      if (active) { setOffers(items); setStatus({ type: 'idle', message: '' }) }
    }).catch((error) => { if (active) setStatus({ type: 'error', message: error.message }) })
    return () => { active = false }
  }, [])
  const visible = offers.filter((offer) => (!family || offer.familia_cargo === family)
    && `${offer.cargo} ${offer.ubicacion} ${offer.descripcion}`.toLocaleLowerCase('es').includes(search.trim().toLocaleLowerCase('es')))
  const families = [...new Set(offers.map((offer) => offer.familia_cargo))].sort()
  return (
    <section className="offers-page">
      <div className="offers-shell">
        <header className="offers-heading"><span className="section-kicker">Trabaja con nosotros</span><h1>Oportunidades laborales</h1><p>Conoce las ofertas disponibles y encuentra tu próximo desafío.</p></header>
        <div className="offers-filters">
          <FormField label="Buscar cargo o ubicación" type="search" value={search} onChange={(e) => setSearch(e.target.value)} />
          <FormField label="Familia de cargo"><select value={family} onChange={(e) => setFamily(e.target.value)}><option value="">Todas las familias</option>{families.map((item) => <option key={item}>{item}</option>)}</select></FormField>
        </div>
        <FormStatus status={status} />
        {status.type === 'idle' && <p className="offers-count" aria-live="polite">{visible.length} {visible.length === 1 ? 'oferta disponible' : 'ofertas disponibles'}</p>}
        {status.type === 'idle' && !visible.length && <div className="offer-card">No hay ofertas que coincidan con tu búsqueda. Puedes revisar nuevamente más adelante.</div>}
        <div className="offers-grid">
          {visible.map((offer) => <article className="offer-card" key={offer.id}>
            <span className="section-kicker">{offer.familia_cargo}</span><h2>{offer.cargo}</h2>
            <p>{offer.ubicacion} · {offer.modalidad}</p><p>{offer.cupos} {offer.cupos === 1 ? 'vacante' : 'vacantes'} · {offer.turno}</p>
            <p className="offer-excerpt">{offer.descripcion}</p><p><strong>{offer.sueldo}</strong></p>
            <Link className="primary-button" to={`/ofertas/${offer.id}`}>Ver oferta y postular</Link>
          </article>)}
        </div>
      </div>
    </section>
  )
}
