from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from main import app


cliente = TestClient(app)


def test_inicio_negocia_html_y_json():
    html = cliente.get("/", headers={"Accept": "text/html,application/json;q=0.5"})
    assert html.headers["content-type"].startswith("text/html")
    assert html.headers["vary"] == "Accept"
    assert "Colombia," in html.text

    json = cliente.get("/", headers={"Accept": "text/html;q=0,*/*;q=0.5"})
    assert json.json()["documentacion"] == "/docs"
    assert json.headers["vary"] == "Accept"
    assert cliente.get("/", headers={"Accept": "image/png"}).status_code == 406


def test_formulario_busqueda_y_historial_de_destinos(monkeypatch, tmp_path):
    monkeypatch.setenv("MEDIA_BACKEND", "local")
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path))
    datos = {
        "nombre": "Caño Cristales", "departamento": "Meta",
        "descripcion": "Río de colores de la Serranía de la Macarena.",
        "tipo_turismo": "Ecoturismo", "dias_recomendados": "3",
        "costo_transporte_local": "120000", "costo_alojamiento": "300000",
        "costo_alimentacion": "150000", "costo_actividades": "250000",
    }

    error = cliente.post("/web/destinos/nuevo", data={**datos, "dias_recomendados": "0"})
    assert error.status_code == 422
    assert "Caño Cristales" in error.text and 'aria-invalid="true"' in error.text
    assert cliente.get("/destinos").json() == []

    foto = BytesIO()
    Image.new("RGB", (40, 30), "green").save(foto, format="PNG")
    alta = cliente.post("/web/destinos/nuevo", data=datos, follow_redirects=False,
                        files={"imagen": ("foto.png", foto.getvalue(), "image/png")})
    assert alta.status_code == 303
    detalle = alta.headers["location"]
    listado = cliente.get("/web/destinos", params={"q": "cano"})
    assert "Caño Cristales" in listado.text
    registro = cliente.get(detalle.removeprefix("/web")).json()
    imagen = cliente.get(registro["imagen_url"])
    assert imagen.headers["content-type"] == "image/jpeg"
    assert registro["imagen_url"] in cliente.get(detalle).text

    assert cliente.post(f"{detalle}/eliminar", follow_redirects=False).status_code == 303
    assert cliente.get(detalle).status_code == 404
    assert "Caño Cristales" in cliente.get("/web/destinos/historial").text
    assert cliente.post(f"{detalle}/restaurar", follow_redirects=False).status_code == 303
    assert cliente.get(detalle).status_code == 200
