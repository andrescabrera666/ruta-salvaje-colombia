# Publicar Ruta Salvaje Colombia

El servicio web de Render ejecuta FastAPI. PostgreSQL conserva los destinos, las solicitudes, los vuelos y los itinerarios entre despliegues. Las fotos que se cargan desde un formulario se guardan en Supabase Storage. La base de datos guarda la URL pública de cada foto.

## 1. Preparar los dos servicios de datos

1. Crea una base PostgreSQL para el proyecto. En Neon abre **Connect**, elige la base y el rol y copia la cadena de conexión que incluye el usuario, la contraseña y `sslmode=require`. Si usas otro proveedor, obtén su URL PostgreSQL con conexión cifrada. El rol necesita permisos para crear las tablas y gestionar registros.
2. En tu proyecto de Supabase abre **Storage**, crea un bucket llamado `destinos` y activa **Public bucket** para mostrar las imágenes en el navegador. La aplicación enviará las cargas desde el servidor.
3. Copia la **Project URL** de Supabase y, desde **Settings → API Keys**, la clave de servidor `service_role`. Guárdala en la configuración del servicio de Render. Quien tenga esta clave puede operar con privilegios elevados en el proyecto.

Referencias del proveedor. [Conectar con Neon](https://neon.com/docs/connect/connect-from-any-app) · [Crear un bucket de Supabase](https://supabase.com/docs/guides/storage/buckets/creating-buckets) · [Claves de Supabase](https://supabase.com/docs/guides/api/api-keys)

## 2. Crear el servicio web en Render

1. Sube la rama `entrega-final` con el archivo `render.yaml` a tu repositorio de GitHub.
2. En Render selecciona **New → Blueprint**, conecta el repositorio y elige la rama `entrega-final`. Si publicas desde otra rama, ajusta también `branch` en el Blueprint.
3. Render solicitará los cuatro valores de la tabla al crear el Blueprint por primera vez. En un servicio existente se cambian en **Environment**.

| Variable | Valor |
| --- | --- |
| `DATABASE_URL` | Cadena de conexión PostgreSQL de tu proveedor, con usuario, contraseña, host, base y opciones de TLS. |
| `SUPABASE_URL` | URL del proyecto, con la forma `https://TU-PROYECTO.supabase.co`. |
| `SUPABASE_SERVICE_ROLE_KEY` | Clave de servidor del paso anterior. |
| `SUPABASE_STORAGE_BUCKET` | Nombre exacto del bucket público que creaste. |

4. Revisa los recursos y el plan en la pantalla de confirmación de Render. El Blueprint selecciona un servicio web gratuito. Un servicio de este plan puede tardar en reactivarse tras un periodo de inactividad.
5. Aplica el Blueprint. La compilación instala las dependencias. Durante el arranque, `CARGAR_DEMO=true` ejecuta `python -m app.importar_csv data/demo --si-vacia`. La carga inicial conserva los datos existentes al reiniciar o volver a desplegar. Si quieres empezar con un catálogo vacío, configura `CARGAR_DEMO=false` antes del primer arranque.
6. Cuando Render indique **Live**, abre la URL exacta que muestra el panel. Copia esa dirección al formato de entrega y al informe técnico.

El servicio escucha en el puerto que asigna Render y comprueba `/salud` para determinar si la aplicación está disponible. [Blueprint de Render](https://render.com/docs/blueprint-spec) · [Servicios gratuitos](https://render.com/docs/free)

## 3. Comprobar la entrega publicada

| Prueba en la URL pública | Resultado que se debe observar |
| --- | --- |
| Abrir `/` desde un celular y buscar un destino por nombre. | La portada y la lista de resultados se adaptan al ancho de pantalla. |
| Abrir `/salud`, `/docs` y `/web/reportes`. | El servicio responde, Swagger permite consultar la API y las estadísticas se muestran en HTML. |
| Crear un destino de prueba con una foto real desde el formulario. | La ficha muestra el destino y la imagen. En PostgreSQL existe una fila con su URL. En el bucket aparece el archivo. |
| Abrir la ficha desde una ventana privada y luego de un nuevo despliegue. | El destino y su foto siguen disponibles para el visitante. |
| Medir varias solicitudes a la portada y a los listados. | Registrar la primera carga después de inactividad y las siguientes por separado. La rúbrica fija menos de cinco segundos para el nivel superior. |

## Ejecutar en tu computador

Desde la carpeta del repositorio, crea y activa un entorno virtual con Python 3.12. En Windows PowerShell puedes usar `py -3.12 -m venv .venv` y luego `.\.venv\Scripts\Activate.ps1`. En macOS o Linux usa `python3.12 -m venv .venv` y `source .venv/bin/activate`.

```console
python -m pip install -r requirements.txt
python -m app.importar_csv data/demo --si-vacia
python -m uvicorn main:app --reload
```

Abre `http://127.0.0.1:8000/`. Con los valores predeterminados se crea una base SQLite en la carpeta del repositorio y las nuevas fotos se guardan en `media/`. Para usar otra configuración en el servidor local, copia `.env.example` a `.env`, edita los valores y arranca con `python -m uvicorn main:app --reload --env-file .env`. Si ejecutas la importación por separado con una base distinta, configura `DATABASE_URL` en el entorno de esa terminal antes de invocar el comando.

## Diagnóstico

- Si falla la conexión a PostgreSQL, revisa en los eventos de Render el primer error de arranque. Comprueba con el proveedor el host, el nombre de la base, el usuario y las opciones TLS de `DATABASE_URL`.
- Si falla una carga de fotos, comprueba que el nombre del bucket sea exacto y que la clave de servidor corresponda al mismo proyecto que `SUPABASE_URL`. Si la carga termina y la imagen falla en una ventana privada, revisa el acceso público de lectura del bucket.
- Si cambias de plan o de proveedor, repite las comprobaciones de disponibilidad, persistencia y tiempos en la URL que entregarás.
