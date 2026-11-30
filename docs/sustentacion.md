# Cómo sustentar Ruta Salvaje Colombia

Ensayo de siete minutos. Ajusta el tiempo al que asigne el profesor. Practica primero con la base de demostración indicada en el README. Las cifras y los identificadores del ejemplo corresponden a esa carga.

## Demostración

| Tiempo | Acción en pantalla | Qué explicar con tus palabras |
|---|---|---|
| 0:00–0:45 | Abre el inicio y busca «Tayrona» en el catálogo. | Una persona organiza un viaje de naturaleza en Colombia. La aplicación le ayuda a elegir destinos para los días y el dinero de todo su grupo. Los precios son estimaciones académicas en COP. |
| 0:45–2:00 | Abre la solicitud 1 y consulta sus recomendaciones. Luego abre el itinerario 1. | Dos personas salen de Medellín con tres días y $1.500.000. Calcula en voz alta cuánto queda para volar. Muestra qué cambió entre la recomendación y el itinerario. |
| 2:00–3:25 | Abre el formulario de destinos, crea un destino de ensayo coherente y adjunta una foto propia. Consulta su ficha y vuelve a abrirla desde el catálogo. | Sigue una petición desde el formulario hasta la base. Explica dónde están los bytes de la foto, dónde queda la URL y cómo vuelve a aparecer la imagen al recargar. |
| 3:25–4:30 | Edita el destino de ensayo, elimínalo y restáuralo desde el historial. | Crear, consultar, actualizar y eliminar constituyen el CRUD. La fecha de eliminación permite recuperar el registro con el mismo identificador. |
| 4:30–5:25 | Abre el reporte y señala la barra de Tayrona. | El conteo proviene de los itinerarios activos asociados al destino. Los dos itinerarios de ejemplo dan dos apariciones. Ese número mide planes registrados en esta aplicación. |
| 5:25–7:00 | Abre Swagger en `/docs`, reproduce el error de validación de abajo y muestra la prueba que cubre el cálculo. | Explica cuál capa rechazó la petición, cómo lo sabes y cómo la corregirías. Si te preguntan por otra función, localízala en el código y sigue sus entradas y salidas. |

### La cuenta que conviene poder hacer sin mirar

En la carga de ejemplo, el Parque Tayrona tiene $80.000 de transporte local, $200.000 de alojamiento, $100.000 de alimentación y $60.000 de actividades por persona para la estancia. En total son **$440.000 por viajero**. Para dos personas, la recomendación muestra **$880.000**. Quedan $620.000 del presupuesto del grupo. Tayrona requiere dos días y coincide con la preferencia «Playa y naturaleza».

El itinerario 1 registra $280.000 por viajero en el vuelo Medellín–Santa Marta. Los vuelos del grupo suman $560.000. El total registrado para este plan es **$1.440.000**, que deja **$60.000** de margen. Si el presupuesto del grupo bajara a $870.000, los gastos en destino ya lo superarían. El buscador de recomendaciones descartaría Tayrona.

### Seguir una petición en el código

1. Abre `/web/destinos/nuevo`. El formulario usa etiquetas, límites y campos obligatorios. En `app/web_forms.py` se ve cómo se obtienen esas restricciones del modelo.
2. Al enviar los datos, FastAPI encuentra la ruta web que corresponde al método y la dirección. El servidor vuelve a validar los campos con el modelo de `models.py`. Para una foto, `app/media.py` comprueba el formato y el tamaño reales y genera una imagen JPEG.
3. `SQLRepository` en `app/database.py` escribe la fila mediante una sesión SQLModel. Para una foto subida, el registro guarda la URL que devuelve el almacenamiento. La subida usa Supabase Storage cuando el servicio está configurado en producción. La práctica local puede usar la carpeta de medios.
4. Jinja2 rellena la plantilla HTML con los datos recuperados. El navegador recibe esa página y solicita la imagen mediante su URL. Compara la ficha con `GET /destinos/{id}` desde Swagger para ver el mismo registro en JSON.

### Enfrentar un error frente al profesor

En Swagger, abre `POST /solicitudes`, pulsa **Try it out** y envía los datos de abajo. Elige una solicitud nueva para que la prueba se pueda repetir.

```json
{
  "ciudad_origen": "Medellín",
  "presupuesto": 1500000,
  "dias_disponibles": 3,
  "preferencia_turistica": "Playa y naturaleza",
  "numero_personas": 0
}
```

Espera **HTTP 422**. Busca `numero_personas` en la respuesta y ubica `Field(ge=1, le=50)` en `models.py`. El servidor recibió un entero, pero la regla exige entre 1 y 50 viajeros. Cambia el valor a 2 y reenvía la petición. La respuesta **201** trae el identificador asignado por la base. Puedes usar ese identificador en `POST /recomendaciones/{solicitud_id}`. Si practicas en un sistema compartido, elimina al terminar la solicitud de ensayo.

## Preguntas para practicar

| Pregunta posible | Cómo construir la respuesta |
|---|---|
| ¿Qué aporta FastAPI? | Localiza una ruta con su método, modelo de entrada y modelo de respuesta. Muestra la validación de Pydantic y la documentación que FastAPI genera en Swagger. |
| ¿Cómo se relacionan las entidades? | Un itinerario necesita una solicitud y un destino. Puede incluir un vuelo. Las claves foráneas apuntan a filas existentes. Además, la aplicación exige que esas filas estén activas. |
| ¿Por qué bloquear la eliminación de un destino con itinerarios activos? | El plan seguiría apuntando a un destino retirado del catálogo. La operación devuelve 409 para que primero se resuelvan los itinerarios asociados. |
| ¿Cómo compruebas que se respeta el presupuesto de todos? | Abre `tests/test_api.py` y busca `test_recomendaciones_compara_el_presupuesto_con_el_costo_de_todo_el_grupo`. Para tres viajeros, la prueba acepta exactamente $300.000,30 y descarta el destino cuando solo hay $300.000,29. |
| ¿Qué prueba la ejecución local y qué requiere la URL pública? | La ejecución local permite validar formularios, rutas y reglas. Para demostrar persistencia remota, abre la URL del despliegue, registra un elemento y consúltalo de nuevo. Para acreditar multimedia externa, abre la URL de la foto subida y señala el dominio del almacenamiento. |
| ¿Qué cambió desde la entrega anterior? | Ubica una operación que ya existía en CSV y sigue la misma operación en la versión SQL. Explica qué aprendiste al preparar la entrega y qué partes probaste tú. |

Para ensayar, pídele a alguien que cambie un dato de la solicitud y predice el resultado antes de ejecutar. Si la diferencia aparece al recomendar, revisa los gastos por persona; si aparece en el itinerario, revisa los importes registrados para todo el grupo.
