# Datos de demostración

Este catálogo académico contiene seis destinos colombianos, seis solicitudes de viaje, tres vuelos y cinco itinerarios. Los nombres de los lugares corresponden a destinos reales. Los costos, los presupuestos y las combinaciones de viaje son ejemplos en pesos colombianos (COP). Los enlaces de los proveedores permiten consultar tarifas vigentes.

Para cargarlo en una base de demostración vacía, ejecuta el siguiente comando desde la raíz del proyecto, con la conexión a esa base ya configurada.

```bash
python -m app.importar_csv data/demo
```

La entrega anterior conserva sus archivos en `data/activos` y `data/eliminados`. El ejemplo y el histórico usan sus propios identificadores, por lo que conviene importarlos en bases distintas.

## Ejemplos para la sustentación

- La solicitud 1 tiene dos viajeros, tres días y un presupuesto grupal de $1.500.000. Su preferencia es «Playa y naturaleza». Parque Tayrona requiere dos días y cuesta $440.000 por persona o $880.000 por grupo en el destino. El itinerario 1 incorpora $560.000 en vuelos para ambos y el total llega a $1.440.000.
- Las solicitudes 1 y 4 tienen itinerarios en Parque Tayrona. Los demás destinos elegidos aparecen una sola vez. Esta relación permite mostrar qué destino se repite más entre los itinerarios.
- La solicitud 6 tiene cuatro viajeros y $1.000.000. El destino más económico del catálogo cuesta $340.000 por persona. Ninguna opción alcanza a cubrir a los cuatro, por lo que esta consulta permite demostrar qué ocurre cuando el presupuesto resulta insuficiente.

Los costos de cada destino están expresados por persona para la estancia completa. En los itinerarios de ejemplo, cada rubro corresponde al grupo completo. Los vuelos tienen precios estimados por persona. Las fotografías del catálogo incluyen créditos de autor y licencia. [Créditos fotográficos](../../docs/imagenes.md)
