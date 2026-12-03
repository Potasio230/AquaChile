import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.api import app as api, database
from backend.api.repository import SQLiteRepository


VALUES = dict(cargo='Operario de planta', familia_cargo='Operaciones', ubicacion='Los Lagos',
              centro_trabajo='Planta de prueba', modalidad='Presencial', cupos=2,
              descripcion='Oferta ficticia para demostración.', funciones='Apoyar operaciones de planta.',
              requisitos='Disponibilidad para trabajar en turnos.', beneficios='Alimentación',
              sueldo='$700.000 - $850.000 CLP', area='Producción', turno='5x2')
SECRET = 'test-offers-secret-at-least-32-bytes-long'


class OfferFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env = patch.dict(os.environ, {'JWT_SECRET_KEY': SECRET, 'CV_STORAGE': 'legacy'})
        self.env.start(); self.addCleanup(self.env.stop)
        self.db = patch.object(database, 'DB_PATH', Path(self.temp.name) / 'test.sqlite')
        self.db.start(); self.addCleanup(self.db.stop)
        self.repo = SQLiteRepository()
        self.repo.initialize()
        self.repo_patch = patch.object(api, 'repository', self.repo)
        self.repo_patch.start(); self.addCleanup(self.repo_patch.stop)
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)
        user = {'email': 'admin@example.test', 'nombre': 'Admin', 'rol': 'ADMIN'}
        self.headers = {'Authorization': 'Bearer ' + api.create_access_token(user, SECRET)}

    def create(self):
        response = self.client.post('/api/admin/ofertas', json=VALUES, headers=self.headers)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()['id']

    def test_draft_publish_edit_filter_and_unpublish_preserve_application(self):
        ident = self.create()
        self.assertEqual(self.client.get('/api/ofertas').json(), [])
        self.assertEqual(self.client.get('/api/ofertas/'+ident).status_code, 404)
        self.assertEqual(len(self.client.get('/api/admin/ofertas', headers=self.headers).json()), 1)
        publish = '/api/admin/ofertas/'+ident+'/publicacion'
        self.assertEqual(self.client.patch(publish, json={'publicada': True}, headers=self.headers).status_code, 200)
        result = self.client.get('/api/ofertas', params={'q': 'planta', 'familia': 'Operaciones'}).json()
        self.assertEqual(result[0]['id'], ident)
        self.assertNotIn('creada_por', result[0])
        self.assertTrue(result[0]['fecha_publicacion'])
        self.assertEqual(self.client.get('/api/ofertas?q=inexistente').json(), [])
        data = dict(nombre='Persona ficticia', rut='11.111.111-1', email='candidate@example.test',
                    cargo='Cargo manipulado', familia_cargo='', centro_trabajo='', localidad='',
                    area='', turno='', fecha_informe='', oferta_id=ident)
        with patch.object(self.repo, 'save_cv', return_value='test.pdf'), patch.object(api, 'send_application_notifications', return_value={'estado': 'no_configurado'}):
            response = self.client.post('/api/postulaciones', data=data, files={'cv': ('cv.pdf', b'%PDF-1.4\nFicticio', 'application/pdf')})
        self.assertEqual(response.status_code, 201, response.text)
        application_id = response.json()['id']
        self.client.put('/api/admin/ofertas/'+ident, headers=self.headers, json={**VALUES, 'cargo': 'Otro cargo'})
        self.client.patch(publish, json={'publicada': False}, headers=self.headers)
        self.assertEqual(self.client.get('/api/ofertas').json(), [])
        record = self.client.get('/api/postulaciones/'+application_id, headers=self.headers).json()
        self.assertEqual(record['oferta_id'], ident)
        self.assertEqual(record['cargo'], VALUES['cargo'])
        self.assertEqual(record['oferta_snapshot']['cargo'], VALUES['cargo'])
        with patch.object(self.repo, 'save_cv') as save:
            response = self.client.post('/api/postulaciones', data=data, files={'cv': ('cv.pdf', b'%PDF-1.4', 'application/pdf')})
        self.assertEqual(response.status_code, 409)
        save.assert_not_called()
        self.repo.initialize()  # Migration is safe to run again; application survives.
        self.assertEqual(self.repo.get_application(application_id)['oferta_id'], ident)

    def test_only_admin_can_manage_offers_and_fields_are_validated(self):
        self.assertEqual(self.client.get('/api/admin/ofertas').status_code, 401)
        token = api.create_access_token({'email': 'team@example.test', 'nombre': 'Equipo', 'rol': 'PSICOLOGO'}, SECRET)
        denied = self.client.post('/api/admin/ofertas', headers={'Authorization': 'Bearer '+token}, json=VALUES)
        self.assertEqual(denied.status_code, 403)
        for values in [{**VALUES, 'cupos': 0}, {**VALUES, 'cargo': '   '}, {**VALUES, 'publicada': True}]:
            self.assertEqual(self.client.post('/api/admin/ofertas', json=values, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.put('/api/admin/ofertas/missing', json=VALUES, headers=self.headers).status_code, 404)
        self.assertEqual(self.client.patch('/api/admin/ofertas/missing/publicacion', json={'publicada': True}, headers=self.headers).status_code, 404)
