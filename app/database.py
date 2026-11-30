"""Sesiones SQLModel y operaciones atómicas sobre registros activos e históricos."""
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import event, text
from sqlmodel import SQLModel, Session, create_engine, select

from app.tablas import DestinoDB, ItinerarioDB, SolicitudDB, VueloDB
from models import Destino, Itinerario, SolicitudViaje, Vuelo


def crear_motor():
    archivo_local = Path(__file__).resolve().parents[1] / "ruta_salvaje.db"
    url = os.getenv("DATABASE_URL", "").strip()
    if os.getenv("ENVIRONMENT", "").lower() == "production" and not url.startswith(
        ("postgres://", "postgresql://", "postgresql+psycopg://")
    ):
        raise RuntimeError("En producción, configura DATABASE_URL con la conexión a PostgreSQL.")
    url = url or f"sqlite:///{archivo_local}"
    # Algunos proveedores entregan una URL genérica. La aplicación usa psycopg 3.
    if url.startswith(("postgres://", "postgresql://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    if url.startswith("sqlite:"):
        motor = create_engine(url, connect_args={"check_same_thread": False, "timeout": 15})

        @event.listens_for(motor, "connect")
        def activar_claves_foraneas(conexion, _):
            conexion.execute("PRAGMA foreign_keys=ON")
        return motor
    return create_engine(url, pool_pre_ping=True)


engine = crear_motor()


def crear_tablas():
    with engine.begin() as conexion:
        if engine.dialect.name == "postgresql":
            # Serializa el arranque de varios procesos que comparten la misma BD.
            conexion.execute(text("SELECT pg_advisory_xact_lock(71234021)"))
        SQLModel.metadata.create_all(conexion)


@contextmanager
def escritura():
    with Session(engine) as sesion, sesion.begin():
        if engine.dialect.name == "sqlite":
            # SQLite no dispone de SELECT FOR UPDATE. Reserva la escritura antes de validar.
            sesion.execute(text("BEGIN IMMEDIATE"))
        yield sesion


# Orden estable de bloqueo para altas concurrentes de itinerarios y bajas de padres.
RELACIONES = (
    (SolicitudDB, "solicitud_id", "la solicitud"),
    (DestinoDB, "destino_id", "el destino"),
    (VueloDB, "vuelo_id", "el vuelo"),
)


def validar_relaciones(sesion, itinerario):
    for tabla, campo, etiqueta in RELACIONES:
        identificador = getattr(itinerario, campo)
        if identificador is not None:
            consulta = select(tabla).where(tabla.id == identificador).with_for_update()
            padre = sesion.exec(consulta).first()
            if padre is None or padre.fecha_eliminacion is not None:
                raise HTTPException(400, f"No se puede guardar el itinerario: {etiqueta} debe estar activo.")


class SQLRepository:
    def __init__(self, tabla, modelo):
        self.tabla = tabla
        self.modelo = modelo

    def _respuesta(self, fila):
        return self.modelo.model_validate(fila, from_attributes=True)

    def _por_estado(self, eliminados=False):
        fecha = self.tabla.fecha_eliminacion
        return select(self.tabla).where(fecha.is_not(None) if eliminados else fecha.is_(None))

    def _bloquear(self, sesion, record_id, eliminados=False):
        consulta = self._por_estado(eliminados).where(self.tabla.id == record_id).with_for_update()
        return sesion.exec(consulta).first()

    def list(self):
        with Session(engine) as sesion:
            filas = sesion.exec(self._por_estado().order_by(self.tabla.id)).all()
            return [self._respuesta(fila) for fila in filas]

    def get(self, record_id):
        with Session(engine) as sesion:
            fila = sesion.exec(self._por_estado().where(self.tabla.id == record_id)).first()
            return self._respuesta(fila) if fila else None

    def create(self, data):
        with escritura() as sesion:
            fila = self.tabla.model_validate(data)
            if self.tabla is ItinerarioDB:
                validar_relaciones(sesion, fila)
            sesion.add(fila)
            sesion.flush()
            return self._respuesta(fila)

    def update(self, record_id, data):
        with escritura() as sesion:
            fila = self._bloquear(sesion, record_id)
            if fila is None:
                return None
            fila.sqlmodel_update(data)
            if self.tabla is ItinerarioDB:
                validar_relaciones(sesion, fila)
            return self._respuesta(fila)

    def delete(self, record_id):
        with escritura() as sesion:
            fila = self._bloquear(sesion, record_id)
            if fila is None:
                return None
            for tabla, campo, _ in RELACIONES:
                if self.tabla is tabla:
                    asociados = select(ItinerarioDB.id).where(
                        getattr(ItinerarioDB, campo) == record_id,
                        ItinerarioDB.fecha_eliminacion.is_(None),
                    ).limit(1)
                    if sesion.exec(asociados).first() is not None:
                        raise HTTPException(409, "Hay itinerarios activos que usan este registro.")
            fila.fecha_eliminacion = datetime.now(timezone.utc).replace(tzinfo=None)
            return self._respuesta(fila)

    def list_deleted(self):
        with Session(engine) as sesion:
            filas = sesion.exec(self._por_estado(eliminados=True).order_by(self.tabla.id)).all()
            return [{**self._respuesta(fila).model_dump(), "fecha_eliminacion": fila.fecha_eliminacion}
                    for fila in filas]

    def restore(self, record_id):
        with escritura() as sesion:
            fila = self._bloquear(sesion, record_id, eliminados=True)
            if fila is None:
                return None
            if self.tabla is ItinerarioDB:
                validar_relaciones(sesion, fila)
            fila.fecha_eliminacion = None
            return self._respuesta(fila)


destinos = SQLRepository(DestinoDB, Destino)
solicitudes = SQLRepository(SolicitudDB, SolicitudViaje)
vuelos = SQLRepository(VueloDB, Vuelo)
itinerarios = SQLRepository(ItinerarioDB, Itinerario)
