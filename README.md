# Ruta Salvaje Colombia

Planificador académico de viajes de naturaleza en Colombia. Permite explorar destinos, registrar solicitudes y vuelos, consultar recomendaciones por presupuesto y días, y guardar itinerarios. Es la tercera entrega del proyecto integrador de Desarrollo de Software de la Universidad Católica de Colombia.

## Ejecutar en local

Con Python 3.12, crea un entorno virtual con `python -m venv .venv`. Actívalo con `.\.venv\Scripts\Activate.ps1` en PowerShell o con `source .venv/bin/activate` en macOS y Linux. Luego ejecuta desde la raíz del repositorio:

```sh
python -m pip install -r requirements.txt
python -m app.importar_csv data/demo --si-vacia
python -m uvicorn main:app --reload
```

Abre [la portada](http://127.0.0.1:8000/) en el navegador y [Swagger](http://127.0.0.1:8000/docs) para probar el API. En local se guardan los datos en SQLite y las fotos nuevas en `media/`. Para publicar, configura el servicio web en Render y los servicios remotos de PostgreSQL y Supabase Storage. [Guía de despliegue](docs/despliegue.md)

## Qué hace la aplicación

- La web usa plantillas Jinja2 con formularios para registrar, editar, eliminar y restaurar destinos, solicitudes, vuelos e itinerarios. El catálogo busca por nombre, departamento o tipo de turismo, incluso sin tildes.
- Las recomendaciones filtran por días y presupuesto total. Suman los gastos de estancia por persona, multiplican por el tamaño del grupo, priorizan coincidencias con la preferencia turística y ordenan por costo.
- Un itinerario relaciona una solicitud con un destino y puede incluir un vuelo. Sus rubros corresponden a todo el grupo y el servidor calcula el total. La aplicación bloquea la eliminación de registros vinculados a itinerarios activos.
- El formulario de destinos acepta imágenes JPEG, PNG o WebP de hasta 5 MiB y 16 megapíxeles. El servidor comprueba el formato, convierte la imagen a JPEG y guarda su URL.
- El reporte muestra destinos, solicitudes e itinerarios activos, presupuesto promedio por grupo y un gráfico de los destinos que aparecen en más itinerarios.

## Arquitectura

FastAPI recibe peticiones web y de API. Pydantic valida los datos y SQLModel los persiste en la base relacional. Jinja2 genera las páginas. La fecha de eliminación permite mantener el historial y recuperar el mismo identificador. La base conserva la URL de cada fotografía. Supabase almacena el archivo en producción.

![Arquitectura de Ruta Salvaje Colombia](docs/figuras/arquitectura.png)

Los datos demostrativos representan viajes plausibles con estimaciones en COP. La solicitud 1 recomienda Parque Tayrona por $880.000 para dos personas en destino. El itinerario 1 suma $560.000 en vuelos y llega a $1.440.000 para el grupo. [Datos de demostración](data/demo/README.md) · [Fuentes de las fotografías](docs/imagenes.md)

Los CSV de la entrega anterior siguen en `data/activos/` y `data/eliminados/`. Para recuperar el histórico, ejecuta `python -m app.importar_csv data` en una base vacía distinta de la de demostración. La importación conserva identificadores y fechas, valida relaciones y se aplica en una sola transacción. Repetir una importación idéntica conserva los registros.

## Rutas

| Método y ruta | Uso |
| --- | --- |
| `GET /` | Selecciona HTML o JSON mediante el encabezado `Accept`. El navegador solicita HTML. |
| `GET /docs`, `GET /salud` | Swagger y verificación de la conexión a la base. |
| `GET /web/destinos?q=Tayrona`, `GET /web/reportes` | Búsqueda en el catálogo y reporte de viajes. |
| `GET /web/<entidad>`, `GET /web/<entidad>/<id>` | Listado y ficha HTML. Usa `destinos`, `solicitudes`, `vuelos` o `itinerarios`. |
| `GET` y `POST /web/<entidad>/nuevo`, `GET` y `POST /web/<entidad>/<id>/editar` | Mostrar formulario y guardar cambios. |
| `GET` y `POST /web/<entidad>/<id>/eliminar`, `GET /web/<entidad>/historial`, `POST /web/<entidad>/<id>/restaurar` | Confirmar la eliminación, consultar el historial y restaurar. |
| `GET /web/solicitudes/<id>/recomendaciones` | Ver recomendaciones en HTML. |
| `GET` y `POST /<entidad>`, `GET`, `PUT` y `DELETE /<entidad>/<id>` | Operaciones CRUD del API JSON. |
| `GET /<entidad>/historial`, `POST /<entidad>/<id>/restaurar` | Historial y restauración del API. |
| `GET /destinos/buscar?nombre=Tayrona`, `GET /destinos/filtrar` | Búsqueda y filtros del API. |
| `POST /recomendaciones/<solicitud_id>` | Consultar opciones según una solicitud activa. |
| `POST /destinos/<id>/imagen` | Subir o reemplazar una foto con el campo multipart `archivo`. |

## Código, pruebas y sustentación

| Ubicación | Contenido |
| --- | --- |
| `main.py`, `app/routers.py`, `models.py` | Rutas del API, reglas de negocio y validación. |
| `app/database.py`, `app/tablas.py`, `app/importar_csv.py` | Persistencia, tablas e importación. |
| `app/web.py`, `app/web_forms.py`, `templates/`, `static/` | Vistas, formularios, estilos y fotografías del catálogo. |
| `app/media.py` | Validación, carga y consulta de fotos. |
| `tests/` | Pruebas del API, almacenamiento y formularios. |

Ejecuta `python -m pytest -q`. Las pruebas usan una base temporal.

[Informe técnico editable](docs/informe-tecnico.docx) · [Diagramas](docs/figuras/) · [Guía de sustentación](docs/sustentacion.md)
