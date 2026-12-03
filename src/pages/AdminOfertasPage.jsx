import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { offersApi } from '../services/offers'
import FormField from '../components/FormField'
import FormStatus from '../components/FormStatus'
import '../styles/offers.css'

const empty = { cargo: '', familia_cargo: '', ubicacion: '', centro_trabajo: '', modalidad: 'Presencial',
  cupos: 1, descripcion: '', funciones: '', requisitos: '', beneficios: '', sueldo: '', area: '', turno: '' }
const shortFields = [['cargo', 'Cargo', 3, 150], ['familia_cargo', 'Familia de cargo', 2, 100], ['ubicacion', 'Ubicación / región', 2, 150],
  ['centro_trabajo', 'Instalación, planta o centro', 2, 150], ['area', 'Área', 2, 100], ['turno', 'Turno', 2, 100], ['sueldo', 'Sueldo o rango salarial', 3, 150]]

export default function AdminOfertasPage() {
  const [offers, setOffers] = useState([])
  const [form, setForm] = useState(empty)
  const [editing, setEditing] = useState(null)
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando ofertas…' })
  const busy = status.type === 'loading'
  useEffect(() => {
    let active = true
    offersApi.adminList().then((items) => { if (active) { setOffers(items); setStatus({ type: 'idle', message: '' }) } })
      .catch((error) => { if (active) setStatus({ type: 'error', message: error.message }) })
    return () => { active = false }
  }, [])
  const update = ({ target }) => setForm((current) => ({ ...current, [target.name]: target.value }))
  function replaceOffer(item) { setOffers((current) => [item, ...current.filter((offer) => offer.id !== item.id)]) }
  function edit(item) {
    setEditing(item.id)
    setForm(Object.fromEntries(Object.keys(empty).map((key) => [key, item[key]])))
    setStatus({ type: 'idle', message: '' })
    document.getElementById('offer-editor')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  async function save(event) {
    event.preventDefault()
    setStatus({ type: 'loading', message: 'Guardando oferta…' })
    try {
      const item = await offersApi.save(editing, { ...form, cupos: Number(form.cupos) })
      replaceOffer(item)
      setEditing(null); setForm(empty)
      setStatus({ type: 'success', message: item.publicada ? 'Oferta publicada actualizada.' : 'Oferta guardada como borrador. Puedes publicarla desde el listado.' })
    } catch (error) { setStatus({ type: 'error', message: error.message }) }
  }
  async function toggle(item) {
    setStatus({ type: 'loading', message: item.publicada ? 'Retirando oferta del portal…' : 'Publicando oferta…' })
    try {
      const result = await offersApi.publish(item.id, !item.publicada)
      replaceOffer(result)
      setStatus({ type: 'success', message: result.publicada ? 'Oferta disponible en el portal público.' : 'Oferta despublicada. Sus postulaciones se conservan.' })
    } catch (error) { setStatus({ type: 'error', message: error.message }) }
  }
  return <section className="internal-page management-page"><div className="management-shell">
    <div className="management-heading"><div><span className="section-kicker">Administración</span><h1>Ofertas laborales</h1><p>Publica oportunidades y conserva el seguimiento de sus postulaciones.</p></div><Link className="primary-button" to="/administracion">Volver al panel</Link></div>
    <FormStatus status={status} />
    <div className="offer-card offer-list"><h2>Ofertas registradas</h2>
      {!offers.length && !busy && <p>Aún no hay ofertas. Crea la primera con el formulario.</p>}
      {offers.map((item) => <article className="admin-offer-row" key={item.id}><div><h3>{item.cargo}</h3><p>{item.ubicacion} · {item.publicada ? 'Publicada' : 'Borrador / no publicada'}</p></div>
        <div className="offer-actions"><button type="button" className="table-action" disabled={busy} onClick={() => edit(item)}>Editar {item.cargo}</button><button type="button" className="demo-button" disabled={busy} onClick={() => toggle(item)}>{item.publicada ? 'Despublicar' : 'Publicar'} {item.cargo}</button>{item.publicada && <Link className="table-action" to={`/ofertas/${item.id}`}>Ver en portal</Link>}</div>
      </article>)}
    </div>
    <form id="offer-editor" className="offer-card offer-editor" onSubmit={save} aria-label="Editor de oferta">
      <h2>{editing ? 'Editar oferta' : 'Nueva oferta'}</h2><p>Las nuevas ofertas se guardan como borrador. Todos los campos son obligatorios.</p>
      <fieldset disabled={busy}><legend className="visually-hidden">Datos de la oferta</legend><div className="form-grid">
        {shortFields.map(([name, label, minLength, maxLength]) => <FormField key={name} label={label} name={name} minLength={minLength} maxLength={maxLength} value={form[name]} onChange={update} required />)}
        <FormField label="Modalidad" required><select name="modalidad" value={form.modalidad} onChange={update}>{['Presencial', 'Híbrida', 'Remota'].map((item) => <option key={item}>{item}</option>)}</select></FormField>
        <FormField label="Cupos" name="cupos" type="number" min="1" max="10000" step="1" value={form.cupos} onChange={update} required />
        {[['descripcion', 'Descripción'], ['funciones', 'Funciones principales'], ['requisitos', 'Requisitos'], ['beneficios', 'Beneficios']].map(([name, label]) => <FormField key={name} label={label} required><textarea name={name} value={form[name]} onChange={update} rows="4" minLength={name === 'beneficios' ? 3 : 10} maxLength={name === 'beneficios' ? 5000 : 10000} required /></FormField>)}
      </div></fieldset>
      <div className="offer-actions"><button className="submit-button" disabled={busy}>{editing ? 'Guardar cambios' : 'Guardar borrador'}</button>{editing && <button type="button" className="demo-button" disabled={busy} onClick={() => { setEditing(null); setForm(empty) }}>Cancelar edición</button>}</div>
    </form>
  </div></section>
}
