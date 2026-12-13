import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { offersApi } from '../services/offers'
import { api } from '../services/api'
import { validateApplication } from '../utils/validation'
import FormField from '../components/FormField'
import FormStatus from '../components/FormStatus'
import DataPrivacyNotice from '../components/DataPrivacyNotice'
import '../styles/offers.css'

const empty = { nombre: '', identificador: '', email: '', telefono: '', observaciones: '', cv: null }

function OfferApplication({ offer }) {
  const [form, setForm] = useState(empty)
  const [status, setStatus] = useState({ type: 'idle', message: '' })
  const [code, setCode] = useState('')
  const busy = status.type === 'loading'
  const update = ({ target }) => setForm((current) => ({ ...current, [target.name]: target.type === 'file' ? target.files?.[0] || null : target.value }))
  async function submit(event) {
    event.preventDefault()
    const error = validateApplication(form)
    if (error) { setStatus({ type: 'error', message: error }); return }
    setStatus({ type: 'loading', message: 'Registrando postulación…' })
    const data = new FormData()
    Object.entries({ oferta_id: offer.id, nombre: form.nombre, rut: form.identificador, email: form.email,
      telefono: form.telefono, observaciones: form.observaciones, cargo: offer.cargo,
      familia_cargo: offer.familia_cargo, centro_trabajo: offer.centro_trabajo, localidad: offer.ubicacion,
      area: offer.area, turno: offer.turno, fecha_informe: '',
    }).forEach(([key, value]) => data.append(key, value))
    data.append('cv', form.cv)
    try {
      const result = await api.createApplication(data)
      setCode(result.codigo)
      setStatus({ type: 'success', message: result.notificacion_email === 'enviado'
        ? 'Postulación registrada. Se solicitó el envío del correo de confirmación.'
        : 'Postulación registrada. El correo no se confirmó; conserva tu código.' })
    } catch (error) { setStatus({ type: 'error', message: error.message }) }
  }
  if (code) return <div className="offer-card"><h2>Recibimos tu postulación</h2><p>Código: <strong>{code}</strong></p><FormStatus status={status} /><Link className="primary-button" to="/ofertas">Volver a las ofertas</Link></div>
  return <form className="offer-card offer-application" onSubmit={submit} aria-label="Postular a la oferta">
    <h2>Postular a {offer.cargo}</h2><p>La postulación quedará asociada a esta oferta. Para esta demostración utiliza datos y CV ficticios.</p>
    <fieldset disabled={busy}><legend className="visually-hidden">Datos del postulante</legend><div className="form-grid">
      <FormField label="Nombre completo" name="nombre" maxLength="150" value={form.nombre} onChange={update} required />
      <FormField label="RUT" name="identificador" value={form.identificador} onChange={update} required />
      <FormField label="Correo electrónico" name="email" type="email" value={form.email} onChange={update} required />
      <FormField label="Teléfono" name="telefono" type="tel" value={form.telefono} onChange={update} required />
      <FormField label="Observaciones"><textarea name="observaciones" maxLength="5000" rows="4" value={form.observaciones} onChange={update} /></FormField>
      <FormField label="Currículum" name="cv" type="file" accept=".pdf,.doc,.docx" onChange={update} required hint="PDF o Word, máximo 10 MB. No incluyas datos sensibles reales." />
    </div></fieldset>
    <FormStatus status={status} /><button className="submit-button" disabled={busy}>{busy ? 'Enviando…' : 'Enviar postulación'}</button>
    <DataPrivacyNotice />
  </form>
}

export default function OfertaPage({ apply = false }) {
  const { id } = useParams()
  const [offer, setOffer] = useState(null)
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando oferta…' })
  useEffect(() => {
    let active = true
    setOffer(null)
    setStatus({ type: 'loading', message: 'Cargando oferta…' })
    offersApi.get(id).then((item) => { if (active) { setOffer(item); setStatus({ type: 'idle', message: '' }) } })
      .catch((error) => { if (active) setStatus({ type: 'error', message: error.message }) })
    return () => { active = false }
  }, [id, apply])
  return <section className="offers-page"><div className="offers-shell offers-detail">
    <Link className="table-action" to="/ofertas">Volver a las ofertas</Link><FormStatus status={status} />
    {offer && <>
      <header className="offers-heading"><span className="section-kicker">{offer.familia_cargo}</span><h1>{offer.cargo}</h1><p>{offer.ubicacion} · {offer.modalidad}</p></header>
      {apply ? <OfferApplication key={id} offer={offer} /> : <article className="offer-card">
        <dl className="offer-facts">{[['Instalación', offer.centro_trabajo], ['Área', offer.area], ['Turno', offer.turno], ['Vacantes', offer.cupos], ['Sueldo o rango salarial', offer.sueldo], ['Publicación', offer.fecha_publicacion ? new Date(offer.fecha_publicacion).toLocaleDateString('es-CL') : '—']].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
        {[['Descripción', 'descripcion'], ['Funciones principales', 'funciones'], ['Requisitos', 'requisitos'], ['Beneficios', 'beneficios']].map(([label, key]) => <section className="offer-description" key={key}><h2>{label}</h2><p>{offer[key]}</p></section>)}
        <Link className="submit-button" to={`/ofertas/${id}/postular`}>Postular a esta oferta</Link>
        <DataPrivacyNotice />
      </article>}
    </>}
  </div></section>
}
