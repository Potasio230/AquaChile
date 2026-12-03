export const evaluationStates = [
  ['POSTULADO', 'Postulado'], ['EN_REVISION', 'En revisión'], ['CITADO', 'Citado'],
  ['EVALUADO', 'Evaluado'], ['APTO', 'Apto'], ['NO_APTO', 'No apto'], ['CANCELADO', 'Cancelado'],
]

export const nextEvaluationStates = {
  POSTULADO: ['EN_REVISION', 'CANCELADO'],
  EN_REVISION: ['CITADO', 'CANCELADO'],
  CITADO: ['EVALUADO', 'CANCELADO'],
  EVALUADO: ['APTO', 'NO_APTO', 'CANCELADO'],
  APTO: [],
  NO_APTO: [],
  CANCELADO: [],
}

export const evidenceRequiredStates = ['CITADO', 'EVALUADO', 'APTO', 'NO_APTO']

export const statusLabels = Object.fromEntries(evaluationStates)

