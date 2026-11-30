"""Etiquetas HTML y restricciones de formulario compartidas con los modelos Pydantic."""
from datetime import datetime

from models import DestinoCreate, ItinerarioCreate, SolicitudViajeCreate, VueloCreate

ENTIDADES = {
    "destinos": ("Destinos", "destino", DestinoCreate),
    "solicitudes": ("Solicitudes", "solicitud", SolicitudViajeCreate),
    "vuelos": ("Vuelos", "vuelo", VueloCreate),
    "itinerarios": ("Itinerarios", "itinerario", ItinerarioCreate),
}

ETIQUETAS = {
    "nombre": "Nombre del destino",
    "departamento": "Departamento",
    "descripcion": "Descripción",
    "tipo_turismo": "Tipo de turismo",
    "dias_recomendados": "Días recomendados",
    "costo_transporte_local": "Transporte local (COP)",
    "costo_alojamiento": "Alojamiento (COP)",
    "costo_alimentacion": "Alimentación (COP)",
    "costo_actividades": "Actividades (COP)",
    "ciudad_origen": "Ciudad de origen",
    "presupuesto": "Presupuesto total del grupo (COP)",
    "dias_disponibles": "Días disponibles",
    "preferencia_turistica": "Preferencia turística",
    "numero_personas": "Número de viajeros",
    "ciudad_destino": "Ciudad de destino",
    "precio": "Precio del tiquete (COP)",
    "proveedor": "Proveedor",
    "url_compra": "Página del proveedor",
    "fecha_consulta": "Fecha y hora de consulta",
    "estado_precio": "Estado del precio",
    "solicitud_id": "Solicitud de viaje",
    "destino_id": "Destino",
    "vuelo_id": "Vuelo",
    "dias": "Duración en días",
    "costo_vuelo": "Vuelo (COP)",
    "recomendacion": "Recomendación para el viaje",
    "costo_total": "Costo total (COP)",
}
RELACIONES = {"solicitud_id": "solicitudes", "destino_id": "destinos", "vuelo_id": "vuelos"}

MENSAJES = {
    "missing": "Completa este campo.",
    "int_parsing": "Escribe un número entero.",
    "int_from_float": "Escribe un número entero.",
    "float_parsing": "Escribe un número válido.",
    "finite_number": "Escribe un número finito.",
    "string_too_short": "Escribe al menos {min_length} caracteres.",
    "string_too_long": "Usa hasta {max_length} caracteres.",
    "greater_than": "El valor debe ser mayor que {gt}.",
    "greater_than_equal": "El valor mínimo es {ge}.",
    "less_than_equal": "El valor máximo es {le}.",
    "literal_error": "Selecciona una de las opciones disponibles.",
    "datetime_from_date_parsing": "Selecciona una fecha y hora válidas.",
    "url_parsing": "Introduce un enlace completo que empiece por https:// o http://.",
}


def titulo_registro(entidad, registro):
    if entidad == "destinos":
        return registro.nombre
    if entidad == "vuelos":
        return f"{registro.ciudad_origen} → {registro.ciudad_destino}"
    if entidad == "solicitudes":
        return f"Solicitud {registro.id} · {registro.ciudad_origen}"
    return f"Itinerario {registro.id}"


def cop(valor):
    return f"$ {float(valor):,.0f}".replace(",", ".")


def costo_destino(destino):
    return (destino.costo_transporte_local + destino.costo_alojamiento
            + destino.costo_alimentacion + destino.costo_actividades)


def campos_formulario(entidad, repos):
    modelo = ENTIDADES[entidad][2]
    esquema = modelo.model_json_schema()
    campos = []
    for nombre, propiedad in esquema["properties"].items():
        base = next((op for op in propiedad.get("anyOf", []) if op.get("type") != "null"), propiedad)
        tipo = {"integer": "number", "number": "number"}.get(base.get("type"), "text")
        opciones = []
        if nombre in RELACIONES:
            destino = RELACIONES[nombre]
            tipo = "select"
            opciones = [(str(r.id), titulo_registro(destino, r)) for r in repos[destino].list()]
        elif "enum" in base:
            tipo = "select"
            opciones = [(valor, valor.capitalize()) for valor in base["enum"]]
        elif nombre in ("descripcion", "recomendacion"):
            tipo = "textarea"
        elif nombre == "url_compra":
            tipo = "url"
        elif base.get("format") == "date-time":
            tipo = "datetime-local"
        atributos = {}
        for json_key, html_key in (("minLength", "minlength"), ("maxLength", "maxlength"),
                                   ("minimum", "min"), ("maximum", "max")):
            if json_key in base:
                atributos[html_key] = base[json_key]
        if tipo == "number":
            paso = 1 if base.get("type") == "integer" else 0.01
            atributos["step"] = paso
            if "exclusiveMinimum" in base:
                atributos["min"] = base["exclusiveMinimum"] + paso
        campos.append({"nombre": nombre, "etiqueta": ETIQUETAS[nombre], "tipo": tipo,
                       "obligatorio": nombre in esquema.get("required", []),
                       "default": propiedad.get("default"), "opciones": opciones, "attrs": atributos})
    return campos


def valor_html(valor):
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%dT%H:%M")
    return str(valor)


def errores_validados(exc):
    errores = {}
    for error in exc.errors():
        nombre = str(error["loc"][0]) if error["loc"] else "general"
        mensaje = MENSAJES.get(error["type"], "Revisa este valor.")
        errores[nombre] = mensaje.format(**error.get("ctx", {}))
    return errores
