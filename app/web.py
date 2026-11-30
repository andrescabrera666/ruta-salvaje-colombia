"""Vistas HTML de la guía. Comparten repositorios y reglas con los endpoints JSON."""
from collections import Counter
from pathlib import Path
from unicodedata import normalize

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.media import eliminar_imagen, guardar_imagen
from app.web_forms import (
    ENTIDADES, ETIQUETAS, RELACIONES, campos_formulario, cop, costo_destino,
    errores_validados, titulo_registro, valor_html,
)

templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")
templates.env.filters.update(cop=cop, costo_destino=costo_destino, valor_html=valor_html)
templates.env.globals.update(entidades=ENTIDADES, titulo_registro=titulo_registro)


def pagina(request, nombre, *, status=200, **contexto):
    return templates.TemplateResponse(request=request, name=nombre, context=contexto, status_code=status)


def error_html(request, mensaje, status=404, entidad=None):
    return pagina(request, "error.html", mensaje=mensaje, status=status, codigo=status, entidad=entidad)


def inicio_html(request, destinos):
    registros = destinos.list()
    return pagina(request, "inicio.html", destinos=registros[:3], total=len(registros))


def texto_buscable(valor):
    return "".join(c for c in normalize("NFD", valor.casefold()) if not 0x300 <= ord(c) <= 0x36f)


def construir_router(destinos, solicitudes, vuelos, itinerarios, preparar_itinerario, recomendar_destinos):
    router = APIRouter(prefix="/web", include_in_schema=False, default_response_class=HTMLResponse)
    repos = {"destinos": destinos, "solicitudes": solicitudes, "vuelos": vuelos, "itinerarios": itinerarios}

    def detalle_url(entidad, registro_id):
        return f"/web/{entidad}/{registro_id}"

    def mostrar_formulario(request, entidad, valores, registro_id=None, errores=None, status=200):
        return pagina(request, "formulario.html", entidad=entidad, valores=valores, registro_id=registro_id,
                      campos=campos_formulario(entidad, repos), errores=errores or {}, status=status)

    @router.get("/reportes")
    def reportes(request: Request):
        destinos_activos = destinos.list()
        solicitudes_activas = solicitudes.list()
        rutas = itinerarios.list()
        conteo = Counter(i.destino_id for i in rutas)
        ranking = sorted(((d.nombre, conteo[d.id]) for d in destinos_activos if conteo[d.id]),
                         key=lambda fila: (-fila[1], fila[0]))
        presupuesto = (sum(s.presupuesto for s in solicitudes_activas) / len(solicitudes_activas)
                       if solicitudes_activas else None)
        return pagina(request, "reportes.html", total_destinos=len(destinos_activos),
                      total_solicitudes=len(solicitudes_activas), total_itinerarios=len(rutas),
                      presupuesto=presupuesto, ranking=ranking, maximo=ranking[0][1] if ranking else 1)

    @router.get("/solicitudes/{registro_id}/recomendaciones")
    def recomendaciones(request: Request, registro_id: int):
        solicitud = solicitudes.get(registro_id)
        if solicitud is None:
            return error_html(request, "La solicitud no está entre los registros activos.", entidad="solicitudes")
        return pagina(request, "recomendaciones.html", entidad="solicitudes", solicitud=solicitud,
                      resultado=recomendar_destinos(registro_id))

    @router.get("/{entidad}")
    def listar(request: Request, entidad: str, q: str = ""):
        if entidad not in repos:
            return error_html(request, "No encontramos esta sección de la guía.")
        registros = repos[entidad].list()
        busqueda = texto_buscable(q.strip())
        if entidad == "destinos" and busqueda:
            registros = [d for d in registros if busqueda in texto_buscable(
                " ".join((d.nombre, d.departamento, d.tipo_turismo)))]
        return pagina(request, "lista.html", entidad=entidad, registros=registros, q=q)

    @router.get("/{entidad}/historial")
    def historial(request: Request, entidad: str):
        if entidad not in repos:
            return error_html(request, "No encontramos este historial.")
        return pagina(request, "historial.html", entidad=entidad, registros=repos[entidad].list_deleted())

    @router.get("/{entidad}/nuevo")
    def nuevo(request: Request, entidad: str):
        if entidad not in repos:
            return error_html(request, "No encontramos este formulario.")
        return mostrar_formulario(request, entidad, {})

    @router.get("/{entidad}/{registro_id}/editar")
    def editar(request: Request, entidad: str, registro_id: int):
        registro = repos[entidad].get(registro_id) if entidad in repos else None
        if registro is None:
            return error_html(request, "No encontramos el registro que deseas editar.", entidad=entidad)
        return mostrar_formulario(request, entidad, registro.model_dump(), registro_id)

    async def guardar(request, entidad, registro_id=None):
        if entidad not in repos:
            return error_html(request, "No encontramos esta sección.")
        repo = repos[entidad]
        actual = repo.get(registro_id) if registro_id is not None else None
        if registro_id is not None and actual is None:
            return error_html(request, "El registro ya no está disponible.", entidad=entidad)
        modelo = ENTIDADES[entidad][2]
        nueva_imagen = None
        async with request.form(max_files=1, max_fields=40) as formulario:
            valores = {k: v.strip() for k, v in formulario.items()
                       if k in modelo.model_fields and isinstance(v, str)}
            try:
                datos = modelo.model_validate({k: v for k, v in valores.items() if v != ""})
            except ValidationError as error:
                return mostrar_formulario(request, entidad, valores, registro_id, errores_validados(error), 422)
            try:
                contenido = preparar_itinerario(datos) if entidad == "itinerarios" else datos.model_dump()
                imagen = formulario.get("imagen")
                if entidad == "destinos" and getattr(imagen, "filename", ""):
                    try:
                        nueva_imagen = await guardar_imagen(imagen)
                    except HTTPException as error:
                        return mostrar_formulario(request, entidad, valores, registro_id,
                                                  {"imagen": error.detail}, error.status_code)
                    contenido["imagen_url"] = nueva_imagen
                if registro_id is None:
                    registro = repo.create(contenido)
                else:
                    registro = repo.update(registro_id, contenido)
                if registro is None:
                    raise HTTPException(404, "El registro ya no está disponible.")
            except HTTPException as error:
                if nueva_imagen:
                    await eliminar_imagen(nueva_imagen)
                return mostrar_formulario(request, entidad, valores, registro_id,
                                          {"general": error.detail}, error.status_code)
            except Exception:
                if nueva_imagen:
                    await eliminar_imagen(nueva_imagen)
                raise
        if nueva_imagen and actual and actual.imagen_url:
            await eliminar_imagen(actual.imagen_url)
        return RedirectResponse(detalle_url(entidad, registro.id), status_code=303)

    @router.post("/{entidad}/nuevo")
    async def crear(request: Request, entidad: str):
        return await guardar(request, entidad)

    @router.post("/{entidad}/{registro_id}/editar")
    async def actualizar(request: Request, entidad: str, registro_id: int):
        return await guardar(request, entidad, registro_id)

    @router.get("/{entidad}/{registro_id}/eliminar")
    def confirmar_borrado(request: Request, entidad: str, registro_id: int):
        registro = repos[entidad].get(registro_id) if entidad in repos else None
        if registro is None:
            return error_html(request, "No encontramos el registro que deseas eliminar.", entidad=entidad)
        return pagina(request, "eliminar.html", entidad=entidad, registro=registro)

    @router.post("/{entidad}/{registro_id}/eliminar")
    def eliminar(request: Request, entidad: str, registro_id: int):
        if entidad not in repos:
            return error_html(request, "No encontramos esta sección.")
        try:
            registro = repos[entidad].delete(registro_id)
        except HTTPException as error:
            return error_html(request, error.detail, error.status_code, entidad)
        if registro is None:
            return error_html(request, "El registro ya no está activo.", entidad=entidad)
        return RedirectResponse(f"/web/{entidad}/historial", status_code=303)

    @router.post("/{entidad}/{registro_id}/restaurar")
    def restaurar(request: Request, entidad: str, registro_id: int):
        if entidad not in repos:
            return error_html(request, "No encontramos esta sección.")
        try:
            registro = repos[entidad].restore(registro_id)
        except HTTPException as error:
            return error_html(request, error.detail, error.status_code, entidad)
        if registro is None:
            return error_html(request, "El registro ya no está en el historial.", entidad=entidad)
        return RedirectResponse(detalle_url(entidad, registro.id), status_code=303)

    @router.get("/{entidad}/{registro_id}")
    def detalle(request: Request, entidad: str, registro_id: int):
        registro = repos[entidad].get(registro_id) if entidad in repos else None
        if registro is None:
            return error_html(request, "No encontramos este registro activo.", entidad=entidad)
        valores = registro.model_dump()
        filas = []
        for campo, valor in valores.items():
            if campo in ("imagen_url", "id") or campo not in ETIQUETAS:
                continue
            enlace = None
            if campo in RELACIONES and valor is not None:
                relacionada = RELACIONES[campo]
                otro = repos[relacionada].get(valor)
                if otro:
                    enlace = detalle_url(relacionada, valor)
                    valor = titulo_registro(relacionada, otro)
            elif (campo.startswith("costo_") or campo in ("precio", "presupuesto")) and valor is not None:
                valor = cop(valor)
            elif campo == "fecha_consulta" and valor is not None:
                valor = valor.strftime("%d/%m/%Y, %H:%M")
            filas.append((ETIQUETAS[campo], valor, enlace))
        return pagina(request, "detalle.html", entidad=entidad, registro=registro, filas=filas)

    return router
