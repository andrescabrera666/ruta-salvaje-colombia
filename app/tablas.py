"""Tablas del dominio. Los modelos Pydantic en models.py describen la API."""
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


class Registro(SQLModel):
    id: int | None = Field(default=None, primary_key=True)
    fecha_eliminacion: datetime | None = Field(default=None, index=True, sa_type=DateTime)


class DestinoDB(Registro, table=True):
    __tablename__ = "destinos"

    nombre: str
    departamento: str
    descripcion: str
    tipo_turismo: str
    dias_recomendados: int
    costo_transporte_local: float
    costo_alojamiento: float
    costo_alimentacion: float
    costo_actividades: float
    imagen_url: str | None = None


class SolicitudDB(Registro, table=True):
    __tablename__ = "solicitudes"

    ciudad_origen: str
    presupuesto: float
    dias_disponibles: int
    preferencia_turistica: str
    numero_personas: int


class VueloDB(Registro, table=True):
    __tablename__ = "vuelos"

    ciudad_origen: str
    ciudad_destino: str
    precio: float
    proveedor: str
    url_compra: str
    fecha_consulta: datetime | None = Field(default=None, sa_type=DateTime)
    estado_precio: str


class ItinerarioDB(Registro, table=True):
    __tablename__ = "itinerarios"

    solicitud_id: int = Field(foreign_key="solicitudes.id", index=True)
    destino_id: int = Field(foreign_key="destinos.id", index=True)
    vuelo_id: int | None = Field(default=None, foreign_key="vuelos.id", index=True)
    dias: int
    costo_vuelo: float
    costo_transporte_local: float
    costo_alojamiento: float
    costo_alimentacion: float
    costo_actividades: float
    recomendacion: str
    costo_total: float


class ImportacionCSV(SQLModel, table=True):
    __tablename__ = "importaciones_csv"

    huella: str = Field(primary_key=True)
