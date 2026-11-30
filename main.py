from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.routers import crud_router
from app.database import crear_tablas, destinos, engine, itinerarios, solicitudes, vuelos
from app.media import router_multimedia
from app.negociacion import representacion_inicio
from app.web import construir_router, inicio_html
from models import (
    Destino, DestinoCreate, Itinerario, ItinerarioCreate,
    SolicitudViaje, SolicitudViajeCreate, Vuelo, VueloCreate,
)

tags_metadata = [
    {"name": "Inicio", "description": "Bienvenida a la API"},
    {"name": "Destinos", "description": "Destinos naturales: CRUD, búsqueda, filtros e historial"},
    {"name": "Solicitudes", "description": "Solicitudes de viaje de los usuarios"},
    {"name": "Vuelos", "description": "Vuelos registrados"},
    {"name": "Itinerarios", "description": "Itinerarios que combinan solicitud, destino y vuelo"},
    {"name": "Recomendaciones", "description": "Destinos sugeridos según presupuesto y días"},
]

@asynccontextmanager
async def lifespan(app: FastAPI):
    crear_tablas()
    yield


app = FastAPI(
    title="Ruta Salvaje Colombia",
    description="API académica para recomendar destinos naturales según presupuesto y días disponibles.",
    version="3.0.0",
    lifespan=lifespan,
    openapi_tags=tags_metadata,
)


@app.get("/", tags=["Inicio"], summary="Inicio",
         responses={200: {"content": {"text/html": {"schema": {"type": "string"}}}},
                    406: {"description": "Formato solicitado no disponible"}})
def inicio(request: Request, response: Response):
    if representacion_inicio(request.headers.get("accept", "")) == "text/html":
        pagina: HTMLResponse = inicio_html(request, destinos)
        pagina.headers["Vary"] = "Accept"
        return pagina
    response.headers["Vary"] = "Accept"
    return {"mensaje": "Bienvenido a Ruta Salvaje Colombia", "documentacion": "/docs"}


@app.get("/salud", tags=["Inicio"], summary="Comprobar la conexión a la base de datos")
def salud():
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        raise HTTPException(503, "Base de datos temporalmente no disponible.") from error
    return {"estado": "disponible"}


# ---------------- DESTINOS ----------------
def extras_destinos(router):
    @router.get("/buscar", response_model=list[Destino], summary="Buscar destinos por nombre")
    def buscar(nombre: str = Query(min_length=1)):
        return [d for d in destinos.list() if nombre.casefold() in d.nombre.casefold()]

    @router.get("/filtrar", response_model=list[Destino], summary="Filtrar destinos por atributos")
    def filtrar(departamento: str | None = None, tipo_turismo: str | None = None,
                max_dias: int | None = Query(None, ge=1), max_costo: float | None = Query(None, ge=0)):
        res = destinos.list()
        if departamento:
            res = [d for d in res if departamento.casefold() in d.departamento.casefold()]
        if tipo_turismo:
            res = [d for d in res if tipo_turismo.casefold() in d.tipo_turismo.casefold()]
        if max_dias is not None:
            res = [d for d in res if d.dias_recomendados <= max_dias]
        if max_costo is not None:
            res = [d for d in res if d.costo_transporte_local + d.costo_alojamiento
                   + d.costo_alimentacion + d.costo_actividades <= max_costo]
        return res


app.include_router(crud_router(prefix="/destinos", tag="Destinos", repo=destinos, Model=Destino,
                               Create=DestinoCreate, singular="destino", extra=extras_destinos))

# ---------------- SOLICITUDES ----------------
app.include_router(crud_router(prefix="/solicitudes", tag="Solicitudes", repo=solicitudes,
                               Model=SolicitudViaje, Create=SolicitudViajeCreate,
                               singular="solicitud", femenino=True))

# ---------------- VUELOS ----------------
app.include_router(crud_router(prefix="/vuelos", tag="Vuelos", repo=vuelos, Model=Vuelo,
                               Create=VueloCreate, singular="vuelo"))


# ---------------- ITINERARIOS ----------------
def preparar_itinerario(datos: ItinerarioCreate) -> dict:
    if solicitudes.get(datos.solicitud_id) is None:
        raise HTTPException(400, "La solicitud asociada no existe")
    if destinos.get(datos.destino_id) is None:
        raise HTTPException(400, "El destino asociado no existe")
    if datos.vuelo_id is not None and vuelos.get(datos.vuelo_id) is None:
        raise HTTPException(400, "El vuelo asociado no existe")
    total = (datos.costo_vuelo + datos.costo_transporte_local + datos.costo_alojamiento
             + datos.costo_alimentacion + datos.costo_actividades)
    return {**datos.model_dump(), "costo_total": total}


app.include_router(crud_router(prefix="/itinerarios", tag="Itinerarios", repo=itinerarios,
                               Model=Itinerario, Create=ItinerarioCreate, singular="itinerario",
                               before_save=preparar_itinerario))


# ---------------- RECOMENDACIONES ----------------
@app.post("/recomendaciones/{solicitud_id}", tags=["Recomendaciones"],
          summary="Recomendar destinos para una solicitud")
def recomendar_destinos(solicitud_id: int):
    solicitud = solicitudes.get(solicitud_id)
    if solicitud is None:
        raise HTTPException(404, "Solicitud no encontrada")
    pref = solicitud.preferencia_turistica.casefold().strip()
    presupuesto_grupo = Decimal(str(solicitud.presupuesto))
    opciones = []
    for d in destinos.list():
        costos = (d.costo_transporte_local, d.costo_alojamiento, d.costo_alimentacion, d.costo_actividades)
        costo_persona = sum(Decimal(str(costo)) for costo in costos)
        costo_grupo = costo_persona * solicitud.numero_personas
        if costo_grupo <= presupuesto_grupo and d.dias_recomendados <= solicitud.dias_disponibles:
            tipo = d.tipo_turismo.casefold()
            opciones.append({"destino": d, "costo_base_estimado_por_persona": float(costo_persona),
                             "costo_base_estimado_grupo": float(costo_grupo),
                             "coincide_preferencia": pref in tipo or tipo in pref})
    opciones.sort(key=lambda x: (not x["coincide_preferencia"], x["costo_base_estimado_por_persona"]))
    return {"solicitud_id": solicitud.id, "cantidad_opciones": len(opciones),
            "nota": "Los costos por persona y por grupo incluyen los gastos en el destino. "
                    "La tarifa aérea se cotiza por separado. "
                    "Verifica precios y logística antes de reservar.",
            "opciones": opciones}


app.include_router(router_multimedia(destinos))
app.include_router(construir_router(
    destinos, solicitudes, vuelos, itinerarios, preparar_itinerario, recomendar_destinos,
))
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
