# Arquitectura de integración: diseño y demostrador

## Prueba de concepto implementada

El demostrador se ejecuta mediante `python app.py --port 8004`. Usa MongoDB si se configura `MONGODB_URI` y CSV/GeoJSON si se omite. El análisis se realiza con pandas y NumPy y la interfaz utiliza HTML, CSS y JavaScript.

```mermaid
flowchart LR
  A[Catálogos oficiales] --> B[Descarga y normalización]
  B --> C[MongoDB o CSV y GeoJSON locales]
  C --> D[Mediador y análisis Python]
  E[Meteorología, aire, geocodificación y rutas] --> D
  D --> F[API]
  F --> G[Mapas, gráficos, tabla y plan semanal]
```

Los adaptadores normalizan nombres, fechas, coordenadas, público y distritos. Las actividades conservan su identificador oficial, sesión y procedencia. Se deduplican con una identidad de evento y sesión. Los talleres regionales históricos se mantienen como oferta de referencia; no se convierten en actividades actuales. No se generan eventos para completar días vacíos.

El plan filtra por fecha, público, intereses, accesibilidad, precio y distancia. La distancia en línea recta se calcula con Haversine; para caminar se consulta la red peatonal del servicio externo. La meteorología interviene en las exclusiones y alternativas conforme a reglas explícitas.

El análisis territorial relaciona actividades y centros con demografía y geometrías de los 21 distritos. pandas realiza agrupaciones y cruces por código de distrito. Se conservan los distritos sin oferta, se informan los eventos sin distrito y no se inventan tasas cuando falta población. El indicador exploratorio combina déficit relativo de actividades y centros (25 % cada uno) y proporción de mayores solos (50 %); no es una medida oficial ni causal.

## Almacenamiento material distribuido con MongoDB

El demostrador utiliza MongoDB 8.0 con un replica set de tres miembros. Cada miembro tiene un volumen propio y una copia de los catálogos. El primario recibe las escrituras con confirmación de la mayoría. Si cae y los otros dos miembros se comunican, el conjunto puede elegir un nuevo primario. En la demostración los tres miembros comparten un host. En la implantación propuesta se ejecutan en tres máquinas distintas, con una red privada, autenticación interna y TLS.

Los importadores producen catálogos normalizados a partir de las fuentes originales. El cargador conserva su estructura, procedencia e identidad oficial en colecciones de actividades, lugares, talleres, demografía y contornos. Cada documento contiene la generación, la posición y el registro normalizado. El índice único compuesto por generación y posición ordena la lectura de cada catálogo. El distrito y las fechas se cruzan en pandas y la distancia se calcula con NumPy o el proveedor de rutas. Si aumenta el volumen, se pueden trasladar filtros de fecha y distrito a MongoDB y añadir un GeoJSON Point WGS84 e índice 2dsphere para filtrar candidatos por proximidad.

La carga revisa que los catálogos estén presentes y que la demografía y geometría cubran los 21 distritos. Inserta todos los documentos de una nueva generación antes de publicar su identificador activo. Cada petición utiliza ese identificador para consultar una sola generación. Las respuestas meteorológicas, de aire y de rutas siguen gestionadas por los adaptadores y su caché local.

## Relación con la asignatura

- **Tema 1.1, Introducción y Modelos de Integración**, pp. 28–37. El diseño combina la materialización de catálogos con el enfoque virtual. Los adaptadores traducen los servicios al esquema que usa el mediador Python.
- **Tema 1.2, extracción y proceso ETL**, pp. 7–8, 13 y 21. Los importadores extraen, transforman y cargan los catálogos. Los adaptadores de servicios transforman las respuestas al consultarlas.
- **Tema 1.3, Aplicaciones**, pp. 6–11. El mapa semanal, el mapa distrital y el gráfico permiten examinar los resultados del flujo de integración.
- **Sesión Experimental 3, MongoDB**, pp. 2, 6–8. Aplicamos el modelo documental, el replica set, la elección de primario y la confirmación de escrituras por mayoría. Los apuntes describen MongoDB 9.0. La imagen del demostrador ejecuta MongoDB 8.0.
