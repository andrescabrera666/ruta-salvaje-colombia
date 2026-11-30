"""Validación y almacenamiento de las fotografías asociadas a cada destino."""
import logging
import os
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlsplit
from uuid import uuid4

import httpx
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from models import Destino

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELES = 16_000_000
LADO_MAXIMO = 1600
TIPOS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
NOMBRE_IMAGEN = re.compile(r"[0-9a-f]{32}\.jpg")
logger = logging.getLogger(__name__)


def _carpeta_local():
    return Path(os.getenv("MEDIA_DIR", Path(__file__).resolve().parents[1] / "media"))


def _supabase():
    """En producción, una configuración incompleta nunca guarda archivos locales."""
    servidor = os.getenv("SUPABASE_URL", "").rstrip("/")
    clave = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "")
    produccion = os.getenv("ENVIRONMENT", "").lower() == "production" or bool(os.getenv("RENDER"))
    remoto = produccion or any((servidor, clave, bucket))
    servicio = os.getenv("MEDIA_BACKEND", "supabase" if remoto else "local").lower()
    if servicio == "local" and not produccion:
        return None
    if servicio != "supabase" or not all((servidor, clave, bucket)):
        raise HTTPException(503, "La configuración del servicio de imágenes está incompleta.")
    if urlsplit(servidor).scheme != "https" or not urlsplit(servidor).hostname:
        raise HTTPException(503, "La dirección del servicio de imágenes es inválida.")
    return f"{servidor}/storage/v1/object", quote(bucket, safe=""), {
        "apikey": clave, "Authorization": f"Bearer {clave}",
    }


def _normalizar(contenido: bytes, tipo_declarado: str | None) -> bytes:
    try:
        with Image.open(BytesIO(contenido)) as original:
            if original.format not in TIPOS:
                raise HTTPException(415, "Selecciona una foto JPEG, PNG o WebP.")
            if tipo_declarado not in (None, "", "application/octet-stream", TIPOS[original.format]):
                raise HTTPException(415, "El tipo declarado no coincide con el contenido de la imagen.")
            if original.width * original.height > MAX_PIXELES:
                raise HTTPException(413, "La imagen supera el máximo de 16 megapíxeles.")
            if getattr(original, "is_animated", False):
                raise HTTPException(422, "Selecciona una fotografía estática.")
            original.verify()
        # Pillow exige reabrir la imagen verificada para decodificar los píxeles.
        with Image.open(BytesIO(contenido)) as origen:
            foto = ImageOps.exif_transpose(origen)
            foto.thumbnail((LADO_MAXIMO, LADO_MAXIMO), Image.Resampling.LANCZOS)
            rgba = foto.convert("RGBA")
            lienzo = Image.new("RGB", foto.size, "white")
            lienzo.paste(rgba, mask=rgba.getchannel("A"))
            salida = BytesIO()
            lienzo.save(salida, format="JPEG", quality=85, optimize=True)
            return salida.getvalue()
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "La imagen supera el máximo de 16 megapíxeles.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(422, "El archivo está dañado o no contiene una imagen válida.") from exc


def _escribir_local(nombre, contenido):
    carpeta = _carpeta_local()
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / nombre
    with ruta.open("xb") as foto:
        try:
            foto.write(contenido)
            foto.flush()
        except OSError:
            ruta.unlink(missing_ok=True)
            raise


async def guardar_imagen(archivo: UploadFile) -> str:
    datos = await archivo.read(MAX_BYTES + 1)
    if not datos:
        raise HTTPException(422, "El archivo está vacío.")
    if len(datos) > MAX_BYTES:
        raise HTTPException(413, "La imagen supera el límite de 5 MiB.")
    contenido = await run_in_threadpool(_normalizar, datos, archivo.content_type)
    nombre = f"{uuid4().hex}.jpg"
    remoto = _supabase()
    if remoto is None:
        try:
            await run_in_threadpool(_escribir_local, nombre, contenido)
        except OSError as exc:
            raise HTTPException(503, "No se pudo guardar la imagen. Intenta de nuevo.") from exc
        return f"/media/{nombre}"

    base, bucket, headers = remoto
    ruta = f"{bucket}/destinos/{nombre}"
    try:
        async with httpx.AsyncClient(timeout=15) as cliente:
            respuesta = await cliente.post(f"{base}/{ruta}", content=contenido,
                                           headers={**headers, "Content-Type": "image/jpeg"})
            respuesta.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "El servicio de imágenes no pudo guardar la foto. Intenta de nuevo.") from exc
    return f"{base}/public/{ruta}"


async def eliminar_imagen(url: str | None):
    """Limpieza de archivos propios cuando una foto se sustituye o el registro falla."""
    if not url:
        return
    try:
        remoto = _supabase()
        if remoto is None:
            prefijo = "/media/"
            nombre = url.removeprefix(prefijo)
            if url.startswith(prefijo) and NOMBRE_IMAGEN.fullmatch(nombre):
                await run_in_threadpool((_carpeta_local() / nombre).unlink, missing_ok=True)
            return
        base, bucket, headers = remoto
        prefijo = f"{base}/public/{bucket}/destinos/"
        nombre = url.removeprefix(prefijo)
        if url.startswith(prefijo) and NOMBRE_IMAGEN.fullmatch(nombre):
            async with httpx.AsyncClient(timeout=15) as cliente:
                respuesta = await cliente.request("DELETE", f"{base}/{bucket}", headers=headers,
                                                  json={"prefixes": [f"destinos/{nombre}"]})
                respuesta.raise_for_status()
    except (OSError, httpx.HTTPError, HTTPException):
        logger.warning("No se pudo limpiar una foto de destino del almacenamiento.")


def router_multimedia(destinos):
    router = APIRouter(tags=["Destinos"])

    @router.post("/destinos/{destino_id}/imagen", response_model=Destino,
                 summary="Subir o reemplazar la foto de un destino",
                 description="Envía el archivo en el campo archivo. Consulta su imagen_url en GET /destinos/{id}.")
    async def subir_imagen(destino_id: int, archivo: UploadFile = File(...)):
        previo = destinos.get(destino_id)
        if previo is None:
            raise HTTPException(404, "Destino no encontrado.")
        url = await guardar_imagen(archivo)
        try:
            actualizado = destinos.update(destino_id, {"imagen_url": url})
            if actualizado is None:
                raise HTTPException(404, "El destino ya no está activo.")
        except Exception:
            await eliminar_imagen(url)
            raise
        await eliminar_imagen(previo.imagen_url)
        return actualizado

    @router.get("/media/{nombre}", include_in_schema=False)
    def ver_imagen_local(nombre: str):
        if _supabase() is not None or not NOMBRE_IMAGEN.fullmatch(nombre):
            raise HTTPException(404, "Imagen no encontrada.")
        ruta = _carpeta_local() / nombre
        if not ruta.is_file():
            raise HTTPException(404, "Imagen no encontrada.")
        return FileResponse(ruta, media_type="image/jpeg")

    return router
