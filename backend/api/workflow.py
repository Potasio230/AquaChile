STATUS_TRANSITIONS = {
    "POSTULADO": {"EN_REVISION"},
    "EN_REVISION": {"CITADO"},
    "CITADO": {"EVALUADO"},
    "EVALUADO": {"APTO", "NO_APTO"},
    "APTO": set(),
    "NO_APTO": set(),
    "CANCELADO": set(),
}

FINAL_STATES = {"APTO", "NO_APTO", "CANCELADO"}
STATES_REQUIRING_EVIDENCE = {"CITADO", "EVALUADO", "APTO", "NO_APTO"}


def transition_error(current, target, result, notes):
    current = (current or "POSTULADO").upper()
    target = (target or "").upper()

    if target not in STATUS_TRANSITIONS:
        return "Estado de evaluación inválido."

    if target == current:
        pass
    elif target == "CANCELADO" and current not in FINAL_STATES:
        pass
    elif target not in STATUS_TRANSITIONS.get(current, set()):
        return f"No se puede avanzar de {current} a {target}; sigue las fases del proceso en orden."

    if target in STATES_REQUIRING_EVIDENCE:
        if not (result or "").strip() or not (notes or "").strip():
            return "Para avanzar, registra el resultado y las observaciones que respaldan la evaluación."

    return None
