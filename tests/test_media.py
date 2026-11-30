from io import BytesIO

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import media
from main import app, destinos

cliente = TestClient(app)
DATOS = {
    "nombre": "Laguna de la Cocha", "departamento": "Nariño",
    "descripcion": "Humedal andino junto a la población de El Encano.",
    "tipo_turismo": "Naturaleza", "dias_recomendados": 2,
    "costo_transporte_local": 80000, "costo_alojamiento": 100000,
    "costo_alimentacion": 60000, "costo_actividades": 50000,
}


@pytest.fixture(autouse=True)
def almacenamiento_local(tmp_path, monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("MEDIA_BACKEND", "local")
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    return tmp_path / "media"


def png():
    salida = BytesIO()
    Image.new("RGBA", (1800, 900), (5, 100, 150, 180)).save(salida, "PNG")
    return salida.getvalue()


def subir(destino_id, datos, mime="image/png"):
    return cliente.post(f"/destinos/{destino_id}/imagen",
                        files={"archivo": ("paisaje.png", datos, mime)})


def test_carga_visualizacion_reemplazo_y_edicion():
    destino_id = cliente.post("/destinos", json=DATOS).json()["id"]
    primera = subir(destino_id, png())
    assert primera.status_code == 200
    url = primera.json()["imagen_url"]
    assert cliente.get(f"/destinos/{destino_id}").json()["imagen_url"] == url
    foto = cliente.get(url)
    assert foto.headers["content-type"] == "image/jpeg"
    with Image.open(BytesIO(foto.content)) as almacenada:
        assert almacenada.format == "JPEG" and almacenada.size == (1600, 800)
    assert cliente.put(f"/destinos/{destino_id}", json=DATOS).json()["imagen_url"] == url
    segunda = subir(destino_id, png())
    assert segunda.status_code == 200 and segunda.json()["imagen_url"] != url
    assert cliente.get(url).status_code == 404


@pytest.mark.parametrize("datos,tipo,estado", [
    (b"texto", "image/png", 422),
    (b"", "image/png", 422),
    (b"x" * (media.MAX_BYTES + 1), "image/png", 413),
], ids=["corrupto", "vacio", "excede-tamano"])
def test_rechaza_archivos_invalidos(datos, tipo, estado, almacenamiento_local):
    destino_id = cliente.post("/destinos", json=DATOS).json()["id"]
    assert subir(destino_id, datos, tipo).status_code == estado
    assert not almacenamiento_local.exists()


def test_detecta_mime_falso_y_limite_de_pixeles(monkeypatch):
    destino_id = cliente.post("/destinos", json=DATOS).json()["id"]
    assert subir(destino_id, png(), "image/jpeg").status_code == 415
    monkeypatch.setattr(media, "MAX_PIXELES", 1600)
    assert subir(destino_id, png()).status_code == 413


def test_carga_remota_via_http(monkeypatch, almacenamiento_local):
    monkeypatch.setenv("MEDIA_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://storage.example.org")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "clave-en-prueba")
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "fotos")
    registros = []

    def responder(request):
        registros.append(request)
        return httpx.Response(200)

    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(responder), **kw))
    destino_id = cliente.post("/destinos", json=DATOS).json()["id"]
    respuesta = subir(destino_id, png())
    assert respuesta.status_code == 200
    url_publica = respuesta.json()["imagen_url"]
    peticion, = registros
    assert peticion.method == "POST"
    assert str(peticion.url).startswith("https://storage.example.org/storage/v1/object/fotos/destinos/")
    assert peticion.headers["authorization"] == "Bearer clave-en-prueba"
    assert peticion.headers["content-type"] == "image/jpeg"
    assert url_publica == str(peticion.url).replace("/object/", "/object/public/")
    assert cliente.get(f"/destinos/{destino_id}").json()["imagen_url"] == url_publica
    assert not almacenamiento_local.exists()


def test_produccion_exige_servicio_configurado(monkeypatch, almacenamiento_local):
    monkeypatch.setenv("ENVIRONMENT", "production")
    destino_id = cliente.post("/destinos", json=DATOS).json()["id"]
    respuesta = subir(destino_id, png())
    assert respuesta.status_code == 503
    assert not almacenamiento_local.exists()


def test_limpia_foto_si_destino_desaparece(monkeypatch, almacenamiento_local):
    destino_id = cliente.post("/destinos", json=DATOS).json()["id"]
    monkeypatch.setattr(destinos, "update", lambda *args: None)
    assert subir(destino_id, png()).status_code == 404
    assert not list(almacenamiento_local.iterdir())
