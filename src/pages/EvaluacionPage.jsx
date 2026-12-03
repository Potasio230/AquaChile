import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../services/api'
import FormField from '../components/FormField'
import FormStatus from '../components/FormStatus'
import AiCopilotPanel from '../components/AiCopilotPanel'
import InterviewScheduler from '../components/InterviewScheduler'
import { descargarCurriculum } from '../services/googleDriveService'
import StatusBadge from '../components/StatusBadge'
import { evaluationStates, evidenceRequiredStates, nextEvaluationStates, statusLabels } from '../data/evaluationOptions'

const reviewStages = [
  ['POSTULADO', 'Postulado'],
  ['EN_REVISION', 'En revisión'],
  ['CITADO', 'Citado'],
  ['EVALUADO', 'Evaluado'],
]

function WorkflowProgress({ status }) {
  const hasFinalResult = ['APTO', 'NO_APTO'].includes(status)
  const isCanceled = status === 'CANCELADO'
  const displayedStages = hasFinalResult
    ? [...reviewStages, [status, statusLabels[status]]]
    : reviewStages
  const activeStageIndex = hasFinalResult
    ? displayedStages.length - 1
    : Math.max(0, displayedStages.findIndex(([value]) => value === status))

  if (isCanceled) {
    return (
      <div className="admin-canceled-state">
        <span aria-hidden="true">×</span>
        <div><strong>Proceso cancelado</strong><p>Esta postulación no continuará a las siguientes etapas.</p></div>
      </div>
    )
  }

  return (
    <ol className={`admin-stage-list${hasFinalResult ? ' has-final-outcome' : ''}`} aria-label="Etapas del proceso de evaluación">
      {displayedStages.map(([value, label], index) => {
        const complete = index < activeStageIndex
        const current = index === activeStageIndex
        const className = complete ? 'is-complete' : current ? 'is-current' : ''
        return (
          <li className={className} key={value} aria-current={current ? 'step' : undefined}>
            <span className="admin-stage-marker">{complete ? '✓' : index + 1}</span>
            <span className="admin-stage-label">{label}</span>
          </li>
        )
      })}
    </ol>
  )
}

function EvaluacionPage() {
  const { id } = useParams()
  let currentUser = null
  try {
    currentUser = JSON.parse(sessionStorage.getItem('aquachile-user') || 'null')
  } catch {
    currentUser = null
  }
  const isAdmin = currentUser?.rol === 'ADMIN'
  const canEditEvaluation = currentUser?.rol === 'PSICOLOGO'
  const [application, setApplication] = useState(null)
  const [form, setForm] = useState({ estado: 'EN_REVISION', resultado: '', nota_evaluacion: '' })
  const [status, setStatus] = useState({ type: 'loading', message: 'Cargando ficha…' })

  useEffect(() => {
    api.getApplication(id)
      .then((record) => {
        setApplication(record)
        setForm({ estado: record.estado, resultado: record.resultado || '', nota_evaluacion: record.nota_evaluacion || '' })
        setStatus({ type: 'idle', message: '' })
      })
      .catch((error) => setStatus({ type: 'error', message: error.message }))
  }, [id])

  const submit = async (event) => {
    event.preventDefault()
    setStatus({ type: 'loading', message: 'Guardando evaluación…' })
    try {
      await api.updateEvaluation(id, form)
      setApplication({ ...application, ...form })
      setStatus({ type: 'success', message: 'Evaluación guardada correctamente.' })
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    }
  }

  const downloadCv = async () => {
    setStatus({ type: 'loading', message: 'Preparando currículum…' })
    try {
      const file = await descargarCurriculum(id)
      const url = URL.createObjectURL(file)
      const link = document.createElement('a')
      link.href = url
      link.download = application.cv_nombre || 'curriculum'
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      setStatus({ type: 'idle', message: '' })
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    }
  }

  const availableStates = application
    ? [application.estado, ...(nextEvaluationStates[application.estado] || [])]
    : []
  const requiresEvidence = evidenceRequiredStates.includes(form.estado)

  return (
    <section className="internal-page evaluation-page">
      <div className="management-shell narrow-shell">
        <Link className="back-link" to={isAdmin ? '/administracion' : '/gestion'}>Volver a {isAdmin ? 'postulaciones' : 'la bandeja'}</Link>
        {status.type === 'error' && !application && <FormStatus status={status} />}
        {application && (
          <>
            <div className="management-heading compact-heading">
              <div><h1>{application.nombre_completo}</h1><p>{application.cargo} · {application.centro_trabajo}</p></div>
            </div>
            <div className="detail-grid">
              <article className="candidate-card">
                <h2>Antecedentes del candidato</h2>
                <dl>
                  <div><dt>Oferta de origen</dt><dd>{application.oferta_snapshot ? <>{application.oferta_snapshot.cargo}<br />{application.oferta_snapshot.ubicacion} · {application.oferta_snapshot.modalidad}<br />{application.oferta_snapshot.sueldo}<small>Referencia: {application.oferta_id}</small></> : 'Solicitud sin oferta asociada'}</dd></div>
                  <div><dt>RUT</dt><dd>{application.rut}</dd></div>
                  <div><dt>Contacto</dt><dd>{application.email}<br />{application.telefono || 'Sin teléfono'}</dd></div>
                  <div><dt>Localidad y turno</dt><dd>{application.localidad} · {application.turno}</dd></div>
                  <div><dt>Analista</dt><dd>{application.analista}<br />{application.correo_analista}</dd></div>
                  <div><dt>Fecha requerida</dt><dd>{application.fecha_informe}</dd></div>
                  <div>
                    <dt>Currículum</dt>
                    <dd>
                      <p>{application.cv_drive ? 'Almacenado en Google Drive (privado)' : 'Archivo anterior: almacenamiento original'}</p>
                      <button className="cv-download-button" type="button" onClick={downloadCv} disabled={status.type === 'loading'}>
                        Descargar {application.cv_nombre}
                      </button>
                    </dd>
                  </div>
                </dl>
                {application.observaciones && <div className="candidate-notes"><strong>Observaciones de la solicitud</strong><p>{application.observaciones}</p></div>}
              </article>
              {canEditEvaluation ? (
                <form className="evaluation-card team-evaluation-card" onSubmit={submit}>
                  <header className="admin-evaluation-header team-evaluation-header">
                    <div>
                      <span className="admin-evaluation-eyebrow">Evaluación del equipo</span>
                      <h2>Registrar evaluación</h2>
                    </div>
                    <StatusBadge status={form.estado} />
                  </header>

                  <WorkflowProgress status={form.estado} />

                  <section className="evaluation-form-group">
                    <div className="evaluation-form-group-heading">
                      <span className="admin-evaluation-eyebrow">Etapa del proceso</span>
                      <p>Solo puedes seleccionar la etapa actual, la siguiente o cancelar el proceso.</p>
                    </div>
                    <FormField label="Estado del proceso"><select value={form.estado} onChange={(e) => setForm({ ...form, estado: e.target.value })}>{evaluationStates.filter(([value]) => availableStates.includes(value)).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></FormField>
                  </section>

                  <section className="evaluation-form-group">
                    <div className="evaluation-form-group-heading">
                      <span className="admin-evaluation-eyebrow">Respaldo de la evaluación</span>
                      <p>El resultado y las observaciones justifican el avance de fase.</p>
                    </div>
                    <FormField label="Resultado o recomendación" required={requiresEvidence} value={form.resultado} onChange={(e) => setForm({ ...form, resultado: e.target.value })} placeholder="Ej.: Recomendado con observaciones" />
                    <FormField label="Informe / observaciones de evaluación" required={requiresEvidence}><textarea rows="7" required={requiresEvidence} value={form.nota_evaluacion} onChange={(e) => setForm({ ...form, nota_evaluacion: e.target.value })} placeholder="Registra los criterios que respaldan el avance de fase…" /></FormField>
                  </section>
                  <FormStatus status={status} />
                  <button className="submit-button" disabled={status.type === 'loading'}>{status.type === 'loading' ? 'Guardando…' : 'Guardar evaluación'}</button>
                </form>
              ) : (
                isAdmin ? (
                  <article className="evaluation-card admin-evaluation-summary">
                    <header className="admin-evaluation-header">
                      <div>
                        <span className="admin-evaluation-eyebrow">Seguimiento</span>
                        <h2>Resultado de la evaluación</h2>
                      </div>
                      <StatusBadge status={application.estado} />
                    </header>

                    <WorkflowProgress status={application.estado} />

                    <section className={`admin-result-panel admin-result-${(application.estado || '').toLowerCase()}`}>
                      <span className="admin-result-caption">Resultado registrado</span>
                      <strong>{application.resultado || 'Pendiente de evaluación'}</strong>
                    </section>

                    <section className="admin-report-panel">
                      <h3>Observaciones del equipo</h3>
                      <p>{application.nota_evaluacion || 'Aún no se han registrado observaciones para esta postulación.'}</p>
                    </section>

                    <p className="admin-readonly-note">Vista administrativa · Solo lectura</p>
                  </article>
                ) : (
                  <article className="evaluation-card read-only-evaluation">
                    <h2>Resultado de la evaluación</h2>
                    <dl>
                      <div><dt>Estado</dt><dd>{statusLabels[application.estado] || application.estado}</dd></div>
                      <div><dt>Resultado</dt><dd>{application.resultado || 'Pendiente'}</dd></div>
                      <div><dt>Informe</dt><dd>{application.nota_evaluacion || 'Aún no hay un informe registrado.'}</dd></div>
                    </dl>
                    <p>Tu rol permite consultar esta ficha, pero no modificar la evaluación.</p>
                  </article>
                )
              )}
            </div>
            {canEditEvaluation && <InterviewScheduler key={id} applicationId={id} calendar={application.calendar} candidateEmail={application.email} />}
            <AiCopilotPanel
              application={application}
              onApplyDraft={canEditEvaluation ? (draft) => {
                setForm((prev) => ({
                  ...prev,
                  estado: draft.estado || prev.estado,
                  resultado: draft.resultado || prev.resultado,
                  nota_evaluacion: draft.nota_evaluacion || prev.nota_evaluacion,
                }))
                setStatus({
                  type: 'success',
                  message: 'Borrador IA cargado en el formulario. Revísalo y pulsa "Guardar evaluación" para confirmar.',
                })
              } : undefined}
            />
          </>
        )}
      </div>
    </section>
  )
}

export default EvaluacionPage

