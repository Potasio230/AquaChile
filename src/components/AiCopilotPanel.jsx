import { useState } from 'react'
import { llm } from '../services/llm'

const NOTA_DEMO_MODISMOS =
  'En el último temporal fuerte en el pontón se cortó la línea de alimentación y quedó la escoba con los generadores. ' +
  'El candidato relata que no se puso a darle color: pescó la radio al tiro, avisó al jefe de centro, le metió mano ' +
  'al protocolo de corte junto a los cabros de la cuadrilla y aperraron hasta estabilizar la faena sin afectar la bioseguridad.'

export default function AiCopilotPanel({ application, onApplyDraft }) {
  const applicationId = application?.id ?? application?.id_postulacion
  const [activeTab, setActiveTab] = useState('cv')
  const [cvLoading, setCvLoading] = useState(false)
  const [cvError, setCvError] = useState('')
  const [cvResult, setCvResult] = useState(null)
  const [copiedStar, setCopiedStar] = useState(false)

  const [notas, setNotas] = useState('')
  const [starLoading, setStarLoading] = useState(false)
  const [starError, setStarError] = useState('')
  const [starResult, setStarResult] = useState(null)
  const [draftApplied, setDraftApplied] = useState(false)

  const handleAnalyzeCv = async () => {
    setCvLoading(true)
    setCvError('')
    try {
      const data = await llm.analizarCandidatoCV(applicationId)
      setCvResult(data)
    } catch (err) {
      setCvError(err.message)
    } finally {
      setCvLoading(false)
    }
  }

  const handleCopyStar = async () => {
    if (!cvResult?.preguntas_star?.length) return
    const text = cvResult.preguntas_star
      .map((item, idx) => `${idx + 1}. [${item.competencia}] ${item.pregunta}\n   Observar: ${item.que_observar}`)
      .join('\n\n')
    try {
      await navigator.clipboard.writeText(text)
      setCopiedStar(true)
      setTimeout(() => setCopiedStar(false), 2000)
    } catch {
      setCopiedStar(false)
    }
  }

  const handleDraftReport = async () => {
    if (notas.trim().length < 10) {
      setStarError('Escribe al menos una nota breve de la entrevista antes de analizar.')
      return
    }
    setStarLoading(true)
    setStarError('')
    setDraftApplied(false)
    try {
      const data = await llm.redactarInformeSTAR(applicationId, notas)
      setStarResult(data)
    } catch (err) {
      setStarError(err.message)
    } finally {
      setStarLoading(false)
    }
  }

  const handleApply = () => {
    if (!starResult || !onApplyDraft) return
    onApplyDraft({
      estado: starResult.estado_sugerido || 'EVALUADO',
      resultado: starResult.resultado_texto || '',
      nota_evaluacion: starResult.informe_borrador || '',
    })
    setDraftApplied(true)
  }

  const fitClass =
    cvResult?.nivel_ajuste === 'ALTO'
      ? 'ai-fit-badge high'
      : cvResult?.nivel_ajuste === 'BAJO'
        ? 'ai-fit-badge low'
        : 'ai-fit-badge medium'

  return (
    <section className="ai-copilot-card" aria-label="Copiloto IA Psicolaboral">
      <div className="ai-copilot-header">
        <div>
          <span className="section-kicker">Copiloto Psicolaboral · Gemini IA</span>
          <h2>Asistente de Evaluación STAR</h2>
        </div>
        <span className="ai-hitl-badge">Supervisión humana activa</span>
      </div>

      <div className="ai-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'cv'}
          className={`ai-tab-btn ${activeTab === 'cv' ? 'active' : ''}`}
          onClick={() => setActiveTab('cv')}
        >
          1. Pre-análisis CV y Pauta STAR
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'star'}
          className={`ai-tab-btn ${activeTab === 'star' ? 'active' : ''}`}
          onClick={() => setActiveTab('star')}
        >
          2. Notas + Modismos → Informe STAR
        </button>
      </div>

      {activeTab === 'cv' && (
        <div className="ai-tab-body">
          <div className="ai-action-row">
            <p className="ai-helper-text">
              Gemini lee el CV adjunto (<strong>{application.cv_nombre}</strong>) junto al cargo{' '}
              <strong>{application.cargo}</strong> ({application.turno}) para generar preguntas STAR personalizadas.
            </p>
            <button
              type="button"
              className="ai-primary-btn"
              onClick={handleAnalyzeCv}
              disabled={cvLoading}
            >
              {cvLoading ? 'Analizando CV con Gemini…' : cvResult ? 'Re-analizar CV' : 'Analizar CV y generar pauta STAR'}
            </button>
          </div>

          {cvError && <div className="ai-error-box">{cvError}</div>}

          {cvResult && (
            <div className="ai-result-grid">
              <div className="ai-summary-strip">
                <div>
                  <strong>Resumen del perfil</strong>
                  <p>{cvResult.resumen_perfil}</p>
                </div>
                <div className={fitClass}>
                  <span>Ajuste {cvResult.nivel_ajuste}</span>
                  <strong>{cvResult.puntaje_ajuste ?? '—'}%</strong>
                </div>
              </div>

              <div className="ai-two-cols">
                <div className="ai-subbox">
                  <h3>Fortalezas detectadas</h3>
                  <ul>
                    {(cvResult.fortalezas || []).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div className="ai-subbox warning">
                  <h3>Puntos a verificar en entrevista</h3>
                  <ul>
                    {(cvResult.alertas_verificar || []).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="ai-subbox">
                <div className="ai-subbox-head">
                  <h3>Pauta de preguntas STAR sugeridas</h3>
                  <button type="button" className="ai-ghost-btn" onClick={handleCopyStar}>
                    {copiedStar ? 'Pauta copiada ✓' : 'Copiar pauta'}
                  </button>
                </div>
                <ol className="ai-star-list">
                  {(cvResult.preguntas_star || []).map((item, idx) => (
                    <li key={idx}>
                      <span className="ai-comp-tag">{item.competencia}</span>
                      <p className="ai-star-q">{item.pregunta}</p>
                      <small>Qué observar: {item.que_observar}</small>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'star' && (
        <div className="ai-tab-body">
          <div className="ai-notes-header">
            <label htmlFor="ai-notas-entrevista">
              Notas rápidas o extractos de la entrevista (puede incluir modismos chilenos)
            </label>
            <button
              type="button"
              className="ai-ghost-btn"
              onClick={() => setNotas(NOTA_DEMO_MODISMOS)}
            >
              Cargar nota demo con modismos
            </button>
          </div>
          <textarea
            id="ai-notas-entrevista"
            className="ai-textarea"
            rows="4"
            value={notas}
            onChange={(e) => setNotas(e.target.value)}
            placeholder="Ej.: El candidato contó que en el pontón hubo una pana con el generador, le metió mano al tiro con los cabros y evitaron perder la alimentación…"
          />
          <div className="ai-action-row">
            <span className="ai-helper-text">
              El psicólogo siempre revisa y aprueba antes de guardar en la ficha oficial.
            </span>
            <button
              type="button"
              className="ai-primary-btn"
              onClick={handleDraftReport}
              disabled={starLoading}
            >
              {starLoading ? 'Analizando STAR con Gemini…' : 'Analizar STAR y redactar informe'}
            </button>
          </div>

          {starError && <div className="ai-error-box">{starError}</div>}

          {starResult && (
            <div className="ai-result-grid">
              {starResult.modismos_normalizados?.length > 0 && (
                <div className="ai-subbox">
                  <h3>Modismos chilenos normalizados</h3>
                  <div className="ai-idiom-chips">
                    {starResult.modismos_normalizados.map((m, idx) => (
                      <span key={idx} className="ai-idiom-chip">
                        <strong>“{m.expresion}”</strong> → {m.interpretacion_profesional}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {starResult.analisis_star && (
                <div className="ai-subbox">
                  <div className="ai-subbox-head">
                    <h3>Desglose Metodología STAR</h3>
                    {starResult.analisis_star.es_falso_star && (
                      <span className="ai-fit-badge low">Alerta: posible Falso STAR</span>
                    )}
                  </div>
                  <div className="ai-star-grid">
                    <div><strong>S · Situación:</strong> {starResult.analisis_star.situacion}</div>
                    <div><strong>T · Tarea:</strong> {starResult.analisis_star.tarea}</div>
                    <div><strong>A · Acción:</strong> {starResult.analisis_star.accion}</div>
                    <div><strong>R · Resultado:</strong> {starResult.analisis_star.resultado}</div>
                  </div>
                  {starResult.analisis_star.alerta_metodologica && (
                    <p className="ai-alert-note">{starResult.analisis_star.alerta_metodologica}</p>
                  )}
                </div>
              )}

              <div className="ai-subbox">
                <div className="ai-subbox-head">
                  <h3>Borrador de Informe ({starResult.resultado_texto})</h3>
                  <button type="button" className="ai-apply-btn" onClick={handleApply}>
                    {draftApplied ? 'Aplicado al formulario ✓' : 'Aplicar borrador al formulario'}
                  </button>
                </div>
                <pre className="ai-draft-preview">{starResult.informe_borrador}</pre>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
