"""Importa los CSV de una entrega como una sola operación y mantiene sus IDs."""
import argparse
import csv
import hashlib
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app import database as db
from app.tablas import ImportacionCSV, ItinerarioDB

REPOSITORIOS = (db.destinos, db.solicitudes, db.vuelos, db.itinerarios)
CARPETA_ORIGINAL = Path(__file__).resolve().parents[1] / "data"


def _archivos(carpeta):
    for repo in REPOSITORIOS:
        for estado in ("activos", "eliminados"):
            yield repo, estado, carpeta / estado / f"{repo.tabla.__tablename__}.csv"


def _importar_archivo(sesion, repo, estado, ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo)
        obligatorios = {k for k, v in repo.modelo.model_fields.items() if v.is_required()}
        # Los itinerarios de la primera entrega pueden omitir el total derivado.
        if repo.tabla is ItinerarioDB:
            obligatorios.discard("costo_total")
        if estado == "eliminados":
            obligatorios.add("fecha_eliminacion")
        faltantes = obligatorios.difference(lector.fieldnames or [])
        if faltantes:
            raise ValueError(f"{ruta}: faltan columnas {', '.join(sorted(faltantes))}.")
        cantidad = 0
        for numero, fila in enumerate(lector, 2):
            try:
                datos = {k: v for k, v in fila.items() if v != ""}
                fecha = datetime.fromisoformat(datos.pop("fecha_eliminacion")) if estado == "eliminados" else None
                modelo = repo.modelo.model_validate(datos)
                registro = repo.tabla.model_validate({**modelo.model_dump(), "fecha_eliminacion": fecha})
                if repo.tabla is ItinerarioDB and fecha is None:
                    db.validar_relaciones(sesion, registro)
                sesion.add(registro)
                sesion.flush()
            except (ValueError, KeyError, IntegrityError, HTTPException) as error:
                if isinstance(error, IntegrityError):
                    motivo = "ID duplicado o referencia a un registro inexistente"
                elif isinstance(error, ValidationError):
                    motivo = ", ".join(".".join(map(str, e["loc"])) for e in error.errors())
                    motivo = f"revisa los campos {motivo}"
                else:
                    motivo = getattr(error, "detail", str(error))
                raise ValueError(f"{ruta}, fila {numero}: {motivo}") from error
            cantidad += 1
    return cantidad


def importar(carpeta=CARPETA_ORIGINAL, si_vacia=False):
    carpeta = Path(carpeta)
    archivos = list(_archivos(carpeta))
    huella = hashlib.sha256()
    for _, _, ruta in archivos:
        huella.update(ruta.relative_to(carpeta).as_posix().encode() + b"\0")
        huella.update(hashlib.sha256(ruta.read_bytes()).digest())
    firma = huella.hexdigest()
    db.crear_tablas()
    with db.escritura() as sesion:
        if db.engine.dialect.name == "postgresql":
            # Excluye escrituras concurrentes de la API mientras se asignan los IDs originales.
            sesion.execute(text("LOCK TABLE destinos, solicitudes, vuelos, itinerarios, importaciones_csv "
                                "IN SHARE ROW EXCLUSIVE MODE"))
        if sesion.get(ImportacionCSV, firma):
            return 0
        ocupada = any(sesion.exec(select(repo.tabla.id).limit(1)).first() is not None for repo in REPOSITORIOS)
        if ocupada:
            if si_vacia:
                return 0
            raise ValueError("La base ya contiene registros. Para conservar sus IDs, usa una base vacía.")
        cantidad = sum(_importar_archivo(sesion, repo, estado, ruta) for repo, estado, ruta in archivos)
        if db.engine.dialect.name == "postgresql":
            # PostgreSQL no avanza las secuencias cuando el INSERT trae un ID explícito.
            for repo in REPOSITORIOS:
                max_id = sesion.exec(select(func.max(repo.tabla.id))).one()
                if max_id is not None:
                    sesion.execute(text("SELECT setval(pg_get_serial_sequence(:tabla, 'id'), :max_id)"),
                                   {"tabla": repo.tabla.__tablename__, "max_id": max_id})
        sesion.add(ImportacionCSV(huella=firma))
        return cantidad


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta", nargs="?", type=Path, default=CARPETA_ORIGINAL,
                        help="Carpeta que contiene activos/ y eliminados/ (por defecto, data/).")
    parser.add_argument("--si-vacia", action="store_true",
                        help="Omite la carga si la base ya contiene datos.")
    args = parser.parse_args()
    try:
        total = importar(args.carpeta, args.si_vacia)
    except (OSError, ValueError) as error:
        parser.exit(1, f"No se pudo importar: {error}\n")
    print(f"Registros importados: {total}")
