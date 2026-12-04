"""Validated job offers and persistence for both supported databases."""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .database import connect


class OfferRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    cargo: str = Field(min_length=3, max_length=150)
    familia_cargo: str = Field(min_length=2, max_length=100)
    ubicacion: str = Field(min_length=2, max_length=150)
    centro_trabajo: str = Field(min_length=2, max_length=150)
    modalidad: Literal['Presencial', 'Híbrida', 'Remota']
    cupos: int = Field(ge=1, le=10000)
    descripcion: str = Field(min_length=10, max_length=10000)
    funciones: str = Field(min_length=10, max_length=10000)
    requisitos: str = Field(min_length=10, max_length=10000)
    beneficios: str = Field(min_length=3, max_length=5000)
    sueldo: str = Field(min_length=3, max_length=150)
    area: str = Field(min_length=2, max_length=100)
    turno: str = Field(min_length=2, max_length=100)


class PublicationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    publicada: bool


def new_offer(values, email):
    now = datetime.now(timezone.utc).isoformat()
    return {**values, 'id': uuid.uuid4().hex, 'publicada': False,
            'fecha_publicacion': None, 'fecha_creacion': now,
            'fecha_actualizacion': now, 'creada_por': email}


def public_offer(offer):
    fields = set(OfferRequest.model_fields) | {'id', 'fecha_publicacion'}
    return {key: value for key, value in offer.items() if key in fields}


DEMO_OFFERS = [
    {
        'cargo': 'Operario de Centro de Cultivo',
        'familia_cargo': 'Operativo',
        'ubicacion': 'Melinka',
        'centro_trabajo': 'Centro Melinka 04',
        'modalidad': 'Presencial',
        'cupos': 4,
        'descripcion': 'Apoyar faenas diarias de alimentación, control ambiental y mantención básica en pontón marítimo.',
        'funciones': 'Alimentación de biomasa, registro de parámetros diarios, apoyo en redes y protocolos de bioseguridad.',
        'requisitos': 'Enseñanza media completa, disponibilidad para sistema de turnos 14x14 y salud compatible con trabajo marítimo.',
        'beneficios': 'Traslado, alojamiento y alimentación en centro, seguro complementario y bono de producción.',
        'sueldo': '$950.000 - $1.150.000 líquido',
        'area': 'Centro de cultivo',
        'turno': '14x14',
    },
    {
        'cargo': 'Jefe de Centro de Cultivo',
        'familia_cargo': 'Supervisión o jefatura',
        'ubicacion': 'Chiloé',
        'centro_trabajo': 'Centro de Cultivo Puqueldón',
        'modalidad': 'Presencial',
        'cupos': 1,
        'descripcion': 'Liderar la operación productiva, sanitaria y de seguridad de un centro de engorda de salmones.',
        'funciones': 'Planificación de alimentación, liderazgo de cuadrillas, cumplimiento Sernapesca y control presupuestario.',
        'requisitos': 'Ingeniería en Acuicultura o carrera afín, mínimo 4 años liderando centros de cultivo marinos.',
        'beneficios': 'Bono anual por desempeño, seguro de salud familiar, traslado y capacitación continua.',
        'sueldo': '$2.400.000 - $2.900.000 líquido',
        'area': 'Centro de cultivo',
        'turno': '14x14',
    },
    {
        'cargo': 'Técnico en Mantención Industrial',
        'familia_cargo': 'Técnico',
        'ubicacion': 'Puerto Montt',
        'centro_trabajo': 'Planta de Proceso Puerto Montt',
        'modalidad': 'Presencial',
        'cupos': 2,
        'descripcion': 'Ejecutar mantención preventiva y correctiva de líneas de proceso, refrigeración y sistemas eléctricos.',
        'funciones': 'Diagnóstico de fallas electromecánicas, calibración de equipos de planta y registro en plan de mantención.',
        'requisitos': 'Título técnico en Electromecánica o Mantenimiento Industrial, 2 años de experiencia en plantas de alimentos.',
        'beneficios': 'Casino corporativo, bus de acercamiento, aguinaldos y seguro complementario.',
        'sueldo': '$1.250.000 - $1.450.000 líquido',
        'area': 'Mantención',
        'turno': 'Sistema de turnos',
    },
    {
        'cargo': 'Analista de Calidad y Bioseguridad',
        'familia_cargo': 'Profesional',
        'ubicacion': 'Calbuco',
        'centro_trabajo': 'Piscicultura Calbuco',
        'modalidad': 'Híbrida',
        'cupos': 2,
        'descripcion': 'Supervisar estándares HACCP, trazabilidad sanitaria y auditorías de calidad en piscicultura.',
        'funciones': 'Toma de muestras, análisis de indicadores sanitarios, emisión de reportes y capacitación de protocolos.',
        'requisitos': 'Ingeniería en Alimentos, Medicina Veterinaria o afín, dominio de normativa HACCP y BRC.',
        'beneficios': 'Modalidad híbrida semanal, seguro complementario, bono de vacaciones y desarrollo de carrera.',
        'sueldo': '$1.500.000 - $1.800.000 líquido',
        'area': 'Calidad',
        'turno': 'Jornada ordinaria',
    },
    {
        'cargo': 'Analista de Gestión de Personas',
        'familia_cargo': 'Administrativo',
        'ubicacion': 'Puerto Montt',
        'centro_trabajo': 'Oficina Corporativa Puerto Montt',
        'modalidad': 'Remota',
        'cupos': 1,
        'descripcion': 'Coordinar procesos de reclutamiento, evaluaciones psicolaborales e indicadores de dotación.',
        'funciones': 'Publicación de vacantes, coordinación con psicólogos evaluadores, reportería KPI y soporte a jefaturas.',
        'requisitos': 'Psicología, Ingeniería en RRHH o Administración, experiencia en selección masiva y herramientas digitales.',
        'beneficios': 'Teletrabajo, flexibilidad horaria, día libre de cumpleaños y seguro de salud.',
        'sueldo': '$1.300.000 - $1.550.000 líquido',
        'area': 'Administración',
        'turno': 'Jornada ordinaria',
    },
]


class SQLiteOffers:
    def create_offer(self, values, email):
        offer = new_offer(values, email)
        with connect() as db:
            db.execute('INSERT INTO oferta (id, datos, publicada) VALUES (?, ?, 0)',
                       (offer['id'], json.dumps(offer)))
        return offer

    def list_offers(self, published_only=False):
        with connect() as db:
            rows = db.execute('SELECT datos FROM oferta' + (' WHERE publicada = 1' if published_only else '') + ' ORDER BY rowid DESC').fetchall()
        return [json.loads(row['datos']) for row in rows]

    def get_offer(self, offer_id):
        with connect() as db:
            row = db.execute('SELECT datos FROM oferta WHERE id = ?', (offer_id,)).fetchone()
        return json.loads(row['datos']) if row else None

    def update_offer(self, offer_id, values):
        with connect() as db:
            row = db.execute('SELECT datos FROM oferta WHERE id = ?', (offer_id,)).fetchone()
            if not row:
                return None
            offer = {**json.loads(row['datos']), **values, 'fecha_actualizacion': datetime.now(timezone.utc).isoformat()}
            if values.get('publicada') and not offer.get('fecha_publicacion'):
                offer['fecha_publicacion'] = offer['fecha_actualizacion']
            db.execute('UPDATE oferta SET datos = ?, publicada = ? WHERE id = ?',
                       (json.dumps(offer), int(offer['publicada']), offer_id))
        return offer

    def seed_demo_offers(self, email='rrhh@aquachile.demo'):
        existing = {item['cargo'] for item in self.list_offers()}
        created = []
        for template in DEMO_OFFERS:
            if template['cargo'] in existing:
                continue
            offer = self.create_offer(template, email)
            created.append(self.update_offer(offer['id'], {'publicada': True}))
        return created

    def clear_offers(self):
        with connect() as db:
            db.execute('DELETE FROM oferta')


class MongoOffers:
    def create_offer(self, values, email):
        offer = new_offer(values, email)
        self.db.ofertas.insert_one({'_id': offer['id'], **offer})
        return offer

    def list_offers(self, published_only=False):
        return list(self.db.ofertas.find({'publicada': True} if published_only else {}, {'_id': 0}).sort('fecha_creacion', -1))

    def get_offer(self, offer_id):
        return self.db.ofertas.find_one({'_id': offer_id}, {'_id': 0})

    def update_offer(self, offer_id, values):
        from pymongo import ReturnDocument
        now = datetime.now(timezone.utc).isoformat()
        # Publication metadata is generated on the server, never supplied by React.
        changes = {**values, 'fecha_actualizacion': now}
        if values.get('publicada'):
            current = self.get_offer(offer_id)
            if not current:
                return None
            if not current.get('fecha_publicacion'):
                changes['fecha_publicacion'] = now
        return self.db.ofertas.find_one_and_update(
            {'_id': offer_id}, {'$set': changes}, projection={'_id': 0},
            return_document=ReturnDocument.AFTER)

    def seed_demo_offers(self, email='rrhh@aquachile.demo'):
        existing = {item['cargo'] for item in self.list_offers()}
        created = []
        for template in DEMO_OFFERS:
            if template['cargo'] in existing:
                continue
            offer = self.create_offer(template, email)
            created.append(self.update_offer(offer['id'], {'publicada': True}))
        return created

    def clear_offers(self):
        self.db.ofertas.delete_many({})
