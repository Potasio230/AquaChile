import unittest

from backend.api.workflow import transition_error


class EvaluationWorkflowTests(unittest.TestCase):
    def test_permite_avanzar_una_fase_a_la_vez(self):
        self.assertIsNone(transition_error("POSTULADO", "EN_REVISION", "", ""))
        self.assertIsNone(transition_error("EN_REVISION", "CITADO", "Revisión favorable", "Cumple los requisitos"))
        self.assertIsNone(transition_error("CITADO", "EVALUADO", "Recomendado", "Entrevista realizada"))
        self.assertIsNone(transition_error("EVALUADO", "APTO", "Recomendado", "Entrevista realizada"))

    def test_rechaza_saltar_o_retroceder_fases(self):
        self.assertIn("fases del proceso", transition_error("POSTULADO", "APTO", "Apto", "Notas"))
        self.assertIn("fases del proceso", transition_error("CITADO", "EN_REVISION", "", ""))
        self.assertIn("fases del proceso", transition_error("APTO", "NO_APTO", "", ""))

    def test_exige_resultado_y_observaciones_en_fases_de_evaluacion(self):
        previous = {"CITADO": "EN_REVISION", "EVALUADO": "CITADO", "APTO": "EVALUADO", "NO_APTO": "EVALUADO"}
        for target, current in previous.items():
            with self.subTest(target=target):
                self.assertIn("resultado y las observaciones", transition_error(current, target, "", ""))

    def test_permita_cancelar_un_proceso_activo_pero_no_reabrirlo(self):
        self.assertIsNone(transition_error("POSTULADO", "CANCELADO", "", ""))
        self.assertIn("fases del proceso", transition_error("CANCELADO", "EN_REVISION", "", ""))

    def test_permite_guardar_en_la_fase_actual_y_rechaza_estado_desconocido(self):
        self.assertIsNone(transition_error("EN_REVISION", "EN_REVISION", "", ""))
        self.assertEqual(transition_error("POSTULADO", "DESCONOCIDO", "", ""), "Estado de evaluación inválido.")


if __name__ == "__main__":
    unittest.main()
