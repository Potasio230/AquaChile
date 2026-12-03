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
