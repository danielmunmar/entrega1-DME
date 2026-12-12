# ViveTuMunicipio

Aplicación local en español para que las personas mayores de Madrid encuentren actividades cerca de casa y para comparar la oferta por distrito con la población mayor y las personas mayores que viven solas.

El proyecto integra catálogos oficiales, previsión meteorológica, avisos, calidad del aire, búsqueda de direcciones y recorridos a pie. Utiliza un servidor Python e interfaz HTML/CSS/JavaScript. Se puede ejecutar con MongoDB o directamente con Python y los archivos CSV y GeoJSON incluidos.

## Entrega y reproducción de las figuras

En `entrega/` se encuentran la memoria en PDF y `ViveTuMunicipio_Evidencias.zip`. El ZIP reúne el código, los datos originales e integrados, la previsión de AEMET de la captura, las imágenes y la versión editable de la memoria.

Después de descomprimirlo, ejecuta `python3 evidencias/reproducir.py` desde el directorio extraído. En Windows usa `py -3 evidencias/reproducir.py`. El script muestra los enlaces locales al plan semanal y a los distritos. Reproduce las respuestas archivadas del 20 de noviembre de 2026 con la interfaz de la aplicación. Se necesita Python 3.10 o posterior. El fondo de calles usa OpenStreetMap si hay conexión.

Los parámetros de la captura están en `evidencias/captura.json`. La consulta y las respuestas utilizadas para las figuras están en `evidencias/integrados/`. Las imágenes están en `evidencias/visualizaciones/` y la procedencia de las descargas se conserva en `evidencias/originales/`. Para ejecutar el sistema en vivo desde el ZIP, entra en `codigo/` y sigue el modo de instalación de este README. Para repetir las importaciones, copia los archivos originales correspondientes a `codigo/data/`.

## Demostración rápida para evaluación

Se necesita Python 3.10 o posterior y un navegador. Desde la carpeta del proyecto, ejecuta:

```bash
python3 run_demo.py
```

En Windows, el comando equivalente es `py -3 run_demo.py`. La primera ejecución requiere Internet para instalar las dependencias en un entorno local. Después abre [ViveTuMunicipio](http://127.0.0.1:8004/index.html). Puedes elegir otro puerto con `--port 8005` y detener el servidor con Ctrl+C.

El demostrador parte de los catálogos oficiales incluidos y actualiza las dos agendas en segundo plano. Comprueba si toca actualizar al abrirse y vuelve a comprobar cada día a las **06:00, hora de Madrid**, mientras está abierto. Si estuvo cerrado, recupera la actualización pendiente al volver a abrirlo. Si una descarga falla, conserva el último catálogo disponible y reintenta una hora después. La copia se guarda en `data/cache/demo-activities.csv`.

El profesor puede ver el plan semanal, el mapa y el gráfico de distritos sin instalar MongoDB ni configurar una clave. La aplicación indica si no hay previsión o avisos disponibles. Para buscar sin geocodificación, introduce las coordenadas de Puerta del Sol (latitud `40.4168`, longitud `-3.7038`) y selecciona distancia en línea recta.

## Modo de instalación

En Linux con Python 3.10 o posterior, Podman e Internet, ejecuta desde la carpeta del proyecto:

```bash
python3 run_demo.py --install
```

El modo de instalación prepara las dependencias, arranca los tres miembros de MongoDB e importa los catálogos si la base todavía está vacía. Después inicia la aplicación y comprueba las agendas a diario mientras esté abierta. Si ya hay un MongoDB compatible, se puede indicar mediante `MONGODB_URI`.

Para mostrar la previsión y los avisos en directo, el responsable de la demostración puede usar `python3 run_demo.py --install --aemet` e introducir una clave en el terminal. La aplicación también acepta la variable de entorno `AEMET_API_KEY`. Los visitantes de una instancia compartida no necesitan introducir ninguna clave.

Abre [Fuentes → Almacenamiento de datos](http://127.0.0.1:8004/fuentes.html#almacenamiento) para comprobar el almacén activo, los miembros del replica set, los recuentos de los catálogos y la última comprobación de las agendas. Genera un plan semanal para ver el estado de la previsión y los avisos.

## Puesta en marcha para desarrollo

Desde la carpeta del proyecto, en Linux/macOS o WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py --port 8004
```

En Windows / PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --port 8004
```

Abre **http://127.0.0.1:8004/index.html**. Desde el menú principal puedes acceder a:

- **Plan semanal:** http://127.0.0.1:8004/propuesta.html#plan
- **Distritos:** http://127.0.0.1:8004/propuesta.html#territorio
- **Fuentes:** http://127.0.0.1:8004/fuentes.html
- **Actividades, Lugares y Mis planes:** en la portada.

Mantén abierta la terminal del servidor; detén el proceso con Ctrl+C. Si el puerto está ocupado, comprueba si ya hay una instancia en ejecución. El puerto predeterminado, si no se indica, es 8000.

Tras modificar Python, reinicia el servidor. Tras modificar la interfaz, recarga con Ctrl+F5. El servidor escucha en el equipo local: abrir `127.0.0.1` desde otro dispositivo no conecta con este ordenador.

## Demostración con MongoDB

En Linux, instala Podman y las dependencias Python indicadas arriba. Desde la raíz del proyecto:

```bash
bash scripts/start_mongodb.sh
export MONGODB_URI='mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=vivetumunicipio'
python -m scripts.seed_mongodb
python app.py --port 8004
```

El script arranca tres miembros locales con volúmenes persistentes. La primera elección de primario puede tardar unos segundos. `MONGODB_DATABASE` permite elegir el nombre de base de datos, cuyo valor por defecto es `vivetumunicipio`. `GET /api/health` indica `"storage": "mongodb"` cuando se usa este almacén. Si MongoDB está configurado pero no responde, las consultas al catálogo devuelven 503. Si se omite `MONGODB_URI`, se usa el catálogo CSV/GeoJSON.

Para volver a cargar todos los catálogos desde los archivos normalizados, ejecuta `python -m scripts.seed_mongodb`. Esto sustituye el catálogo activo, incluido su archivo de actividades, por los registros de los ficheros. Para actualizar solo las agendas y conservar el archivo, usa el procedimiento de actualización automática.

Los tres miembros de la demostración escuchan únicamente en la interfaz local, sin autenticación. Para una implantación en máquinas distintas se requieren autenticación, TLS, una red privada y nombres de host accesibles a todos los miembros.

## Plan semanal

1. Busca una dirección, revisa la calle y el número y selecciona la correcta. Si el portal no se encuentra, prueba una plaza o un centro cercano. Las coordenadas quedan en una opción desplegable.
2. Elige la fecha de inicio, la distancia máxima y el público. Los intereses, el horario, la accesibilidad, el precio y el máximo diario quedan en «Elegir horario, intereses y otras opciones».
3. Selecciona cómo medir la distancia: **recorrido a pie** o **línea recta**.
4. Ajusta el público, la accesibilidad indicada y la gratuidad si lo necesitas.
5. Genera el plan. Verás el tiempo y los avisos, el centro de mayores más cercano, el mapa y los siete días.

El filtro de público ofrece **Todas las actividades**, **Dirigidas a mayores** y **Público general**. Las actividades cuyo público no consta aparecen únicamente en «Todas», con una advertencia. La clasificación puede apoyarse en el título y la sede; no garantiza adecuación individual. El plan semanal excluye las actividades identificadas como infantiles y prioriza las dirigidas a mayores. Cada tarjeta muestra una etiqueta visible de público debajo del título; también se conserva al guardar la actividad en Mis planes. Si ya hay resultados, cambiar el público actualiza la búsqueda. En el catálogo, la selección de público se guarda entre visitas y también se aplica al archivo de actividades pasadas.

Solo se proponen sesiones publicadas con fecha y hora conocidas. No se inventan actividades, repeticiones ni horarios para completar la semana. Puede haber días vacíos. Si no hay resultados, la aplicación distingue entre falta de oferta en esas fechas, distancia, filtros y condiciones externas; ofrece acciones explícitas sin cambiar tus preferencias automáticamente. Si falta la hora de fin, se reserva el día completo para una sola actividad, evitando asumir una duración.

### Distancias y mapa

El modo **recorrido a pie** consulta OSRM / FOSSGIS con datos de OpenStreetMap. Filtra según la distancia del recorrido recomendado y muestra una duración orientativa. «Ver recorrido a pie» dibuja el trayecto desde la ubicación de origen hasta una actividad; también puede consultarse el trayecto al centro de mayores.

El modo **línea recta** calcula Haversine con NumPy. No equivale a una distancia por calles. La API usa este modo si se omite `modo_distancia`; el formulario selecciona recorrido a pie por defecto.

El mapa utiliza Leaflet y el callejero de OpenStreetMap, con zoom, marcadores y fichas. La vista de distritos se abre por separado desde el menú. El plan incluye controles de texto grande y contraste alto; el detalle meteorológico y las advertencias adicionales pueden desplegarse.

Los minutos a pie no están adaptados a la movilidad de cada persona. El ajuste de las coordenadas a la red admite hasta 100 m; no es una medición puerta a puerta. El filtro de accesibilidad se refiere al lugar, y no garantiza un trayecto sin escalones. Se ofrece además «Solo entradas sin escalones indicadas expresamente»: exige una mención afirmativa en la información publicada tanto para las actividades como para el centro cercano, y conserva la evidencia. En el catálogo actual no hay confirmaciones expresas; el filtro puede devolver cero resultados. No se equipara accesibilidad general con ausencia de escalones ni se afirma que OSRM calcule recorridos accesibles. Cada actividad y el centro cercano permiten abrir el trayecto en transporte público en Google Maps. El enlace envía origen y destino, pero no fija automáticamente la fecha ni la hora: junto al botón se indica cuándo empieza la actividad y cómo elegir «Llegar a» en Google Maps. El cálculo y los horarios se consultan en ese servicio externo.

Si no hay una ruta verificable o el servicio falla, no se inventa una distancia a pie: puedes reintentar o elegir explícitamente línea recta.

### AEMET y calidad del aire

El bloque **El tiempo y los avisos para tu plan** muestra la previsión diaria de lluvia y temperatura, el estado de los avisos AEMET y las mediciones municipales de aire.

Para activar AEMET, solicita una clave en el [formulario oficial](https://opendata.aemet.es/centrodedescargas/altaUsuario). Configúrala en la terminal que va a arrancar el servidor. En Bash puedes introducirla sin mostrarla:

```bash
read -rsp "Clave AEMET: " AEMET_API_KEY; echo
export AEMET_API_KEY
python app.py --port 8004
```

En PowerShell, usando la instalación anterior:

```powershell
$claveAemet = Read-Host "Clave AEMET" -AsSecureString
$env:AEMET_API_KEY = [System.Net.NetworkCredential]::new('', $claveAemet).Password
.\.venv\Scripts\python.exe app.py --port 8004
```

No incluyas la clave en archivos del proyecto ni en capturas. Debe volver a configurarse si se inicia el servidor desde otra terminal sin esa variable.

Sin clave, la aplicación sigue funcionando, pero indica que no puede verificar la previsión ni los avisos. La previsión tiene un horizonte limitado: elegir una semana futura no garantiza que ya esté disponible.

Las respuestas se guardan con fecha y estado: consulta actual, copia vigente, copia caducada o no disponible. Las copias caducadas no se usan para excluir actividades. La caché local está en `data/cache`: previsión 3 horas, avisos y aire 30 minutos, geocodificación 30 días y recorridos a pie 7 días.

Para actividades al aire libre o de interior/exterior desconocido, se aplican avisos oficiales y reglas propias de lluvia diaria máxima ≥60 % o temperatura máxima ≥35 °C. La clasificación interior/exterior puede ser inferida. Se descartan las sesiones afectadas y se seleccionan otras publicadas cuando existen; las exclusiones enlazan con las alternativas en interior elegidas para ese mismo día. Se ha comprobado un caso con catálogos y previsión reales: una visita situada en El Retiro descartada por lluvia prevista para el 11 de noviembre de 2026 y una conferencia en interior seleccionada ese día. La clasificación interior/exterior sigue siendo inferida; no es una observación de lluvia ya ocurrida. No se cambia la fecha oficial de ningún evento. La lluvia se aplica por máximo diario, no por franja de la sesión.

El aire usa mediciones recientes de estaciones municipales y solo se aplica a hoy. No predice los siete días ni mide la exposición en el domicilio. Sus umbrales operativos son reglas del proyecto, no un índice oficial de calidad del aire ni recomendaciones médicas.

## Análisis por distrito

La vista **Distritos** cruza actividades y centros con población de 65 años o más, mayores que viven solos y límites de los 21 distritos. Incluye mapa, gráfico, tabla y descarga CSV. El periodo utiliza fecha inicial incluida y fecha final excluida.

Se muestran actividades y centros por cada 1.000 mayores y un índice exploratorio de necesidad:

```text
25 × (1 − normalizar(actividades/1000))
+ 25 × (1 − normalizar(centros/1000))
+ 50 × normalizar(proporción de mayores solos)
```

La normalización es min–max entre distritos con datos. Los pesos son una decisión del proyecto. Vivir solo no equivale a sufrir soledad no deseada, y la agenda no es un censo de toda la oferta. El índice cambia con el periodo elegido.

Los datos incluidos tienen fechas distintas: padrón de **1 de octubre de 2026** y mayores solos de **1 de enero de 2026**. Sus tasas deben interpretarse como aproximaciones; las dos fechas aparecen en la vista.

## Catálogo y Mis planes

El buscador de **Actividades** ofrece hasta tres recomendaciones compatibles y otras coincidencias para una semana, con afinidad orientativa A–E. Es distinto del plan semanal por cercanía. Permite filtrar intereses, público, días, horario, accesibilidad y gratuidad.

**Lugares** incluye centros, áreas para mayores, equipamiento y áreas deportivas, con filtros de tipo, distrito y etiquetas de servicios. Las etiquetas se extraen por reglas de texto, conservan evidencia y no confirman disponibilidad actual. Las fichas enlazan a las fuentes oficiales.

Los talleres regionales son **oferta anual de 2024**, sin sesiones, plazas, horarios ni sedes confirmadas para la semana actual.

**Mis planes**, en el catálogo, guarda eventos y lugares en el navegador y permite descargar una tarjeta PNG. El plan semanal por cercanía se exporta como JSON. Guardar una actividad no reserva plaza.

Los guardados y ajustes utilizan `localStorage`: `vtm.plans.v1`, `vtm.preferences.v1` y `vtm.accessibility.v1`. No hay cuentas ni sincronización. Cambiar el puerto o alternar `localhost` y `127.0.0.1` cambia el almacenamiento visible. Borrar los datos del navegador elimina lo guardado. «Olvidar mis preferencias» no elimina Mis planes.

## Fuentes y procedencia

La página **Fuentes** distingue los conjuntos de la propuesta, los catálogos complementarios y los servicios añadidos.

| Fuente | Uso |
| --- | --- |
| Agenda general de Madrid, 300107 | Eventos con fecha y hora |
| Agenda cultural de Madrid, 206974 | Catálogo complementario de eventos |
| Centros municipales de mayores, 200337 | Centros y recurso fijo más cercano |
| Áreas de mayores, equipamiento y áreas deportivas, 200637 / 300395 / 300390 | Catálogos complementarios de lugares |
| Talleres regionales de envejecimiento activo | Oferta anual histórica |
| Padrón, 200076, y mayores que viven solos, 300431 | Demografía distrital |
| Distritos, 300497 / Geoportal de Madrid | Contornos oficiales |
| AEMET OpenData: previsión y Meteoalerta | Tiempo y avisos oficiales |
| Calidad del aire municipal, 212531 | Mediciones recientes |
| Photon / komoot, sobre OpenStreetMap | Proveedor añadido para buscar direcciones |
| OpenStreetMap | Callejero añadido para el mapa |
| OSRM / FOSSGIS, sobre OpenStreetMap | Servicio añadido para recorridos a pie |
| Google Maps | Consulta externa de itinerarios de transporte público |

Leaflet es una herramienta de visualización, no una fuente de actividades. NumPy, pandas y openpyxl intervienen en el procesamiento.

Las búsquedas de dirección se envían a Photon; las coordenadas de origen y destino se envían al servicio de recorridos. El callejero requiere peticiones a OpenStreetMap. `GEOCODER_URL` y `WALKING_ROUTER_URL` permiten configurar proveedores compatibles; este último debe utilizar un perfil peatonal.

### Datos incluidos

Recuentos verificados el **20 de noviembre de 2026**. El CSV del repositorio sirve de carga inicial. El ZIP de evidencias incluye un CSV normalizado con las **642 actividades** de la captura de MongoDB. El catálogo activo puede consultarse en [Fuentes → Almacenamiento de datos](http://127.0.0.1:8004/fuentes.html#almacenamiento).

| Público de las actividades | CSV del repositorio | Captura de MongoDB incluida en el ZIP |
| --- | ---: | ---: |
| Actividades únicas | 419 | 642 |
| Personas mayores | 6 | 16 |
| Público general | 11 | 12 |
| Adultos y jóvenes | 6 | 8 |
| Público infantil | 3 | 3 |
| Público sin especificar | 393 | 603 |

La captura de MongoDB también incluye **3.309 lugares**, de los que 94 son centros municipales de mayores, **198 talleres** de la oferta regional de 2024 y datos demográficos de los **21 distritos**. El plan semanal excluye las actividades identificadas como infantiles. El análisis territorial cuenta la oferta de todos los públicos.

Los eventos se deduplican conservando la procedencia. Los archivos originales son CSV, XLSX y KML. Los manifiestos de descarga registran la URL, la fecha y el hash SHA-256. Los atributos ausentes se mantienen como desconocidos.

## Actualización automática de las agendas

En modo MongoDB, `python -m scripts.refresh_activities` actualiza únicamente las actividades. Descarga ambas agendas oficiales en un directorio temporal y publica la nueva versión cuando las dos descargas y la importación terminan correctamente. Conserva las sesiones pasadas que ya estaban en MongoDB y retira las futuras ausentes de la nueva descarga. Los otros catálogos siguen usando sus versiones activas y los CSV del repositorio se mantienen como datos iniciales. Las nuevas peticiones del servidor ven los datos publicados sin reiniciar. La página Fuentes muestra, para cada agenda, la fecha de su última descarga correcta y la actualización declarada por el portal cuando está disponible.

En Linux con systemd de usuario y Podman, instala el temporizador desde una terminal del host con un entorno Python que tenga PyMongo:

```bash
python -m scripts.install_activity_timer
systemctl --user list-timers vivetumunicipio-activities.timer
```

La tarea usa el replica set local y la base de datos predeterminada. Se ejecuta a las **06:00, hora de Madrid**, mientras el gestor de usuario está activo. Si el ordenador estaba apagado, recupera la ejecución pendiente al activarse el gestor. El temporizador arranca los miembros de MongoDB antes de actualizar.

```bash
systemctl --user start vivetumunicipio-activities.service
journalctl --user -u vivetumunicipio-activities.service -n 30
systemctl --user disable --now vivetumunicipio-activities.timer
```

## Actualizar los datos

Haz una copia de los catálogos normalizados antes de actualizar. Con el entorno virtual activado:

```bash
python scripts/download_official.py general cultural centres areas equipment sports
python scripts/import_madrid_agenda.py
python scripts/import_places.py
python scripts/build_centre_tags.py
```

La descarga requiere Internet. El importador de agenda reconstruye el catálogo, excluye eventos anteriores al día de importación y no acumula el histórico. Si una agenda solicitada no produce registros válidos, conserva el catálogo anterior y devuelve error. Se excluyen horas 00:00 de relleno, recurrencias y rangos que no permiten confirmar sesiones puntuales.

Para importar el CSV oficial de talleres:

```bash
python scripts/import_talleres_envejecimiento.py --input "ruta/al/archivo.csv"
```

Para las fuentes territoriales:

```bash
python scripts/prepare_proposal_data.py districts padron solos
python scripts/import_demographics.py --inspect-xlsx data/solos_raw.xlsx
```

Revisa la estructura y las fechas del Excel antes de aplicar el mapeo. Para los originales actualmente incluidos:

```bash
python scripts/import_demographics.py --solos-mapping data/solos_mapping.json --fecha-padron 2026-10-01 --fecha-solos 2026-01-01
```

Una descarga nueva exige comprobar de nuevo esas fechas y el mapeo. Tras modificar `places.csv`, regenera las etiquetas. Los planes ya guardados no se actualizan automáticamente.

## Alcance técnico de la prueba de concepto

La prueba de concepto puede usar un replica set local de MongoDB de tres miembros. También admite los CSV y GeoJSON incluidos para ejecutar la aplicación sin un servidor de base de datos. El análisis territorial se ejecuta con pandas.

El [diseño de integración](docs/arquitectura-integracion.md) describe la implantación en máquinas distintas. Los tres contenedores locales permiten demostrar la replicación y la elección de otro primario, pero comparten el mismo host.

### Relación con el temario

El diseño híbrido aplica la integración material y el sistema mediador del **tema 1.1**. Los extractores, adaptadores y procesos de carga siguen el **tema 1.2**. El mapa y el gráfico aplican la visualización como etapa del flujo del **tema 1.3**. El almacén documental y el conjunto de réplicas se basan en la **Sesión Experimental 3, MongoDB** (pp. 2, 6–8). El demostrador ejecuta MongoDB 8.0 con tres miembros.

## API local

| Método y ruta | Resultado |
| --- | --- |
| `GET /api/health` | Estado, almacén activo y número de eventos del catálogo |
| `GET /api/options` | Municipios e intereses disponibles |
| `GET /api/activities?municipio=Madrid` | Eventos conservados |
| `GET /api/workshops?municipio=...` | Oferta anual de talleres |
| `GET /api/places?municipio=Madrid` | Lugares y recursos |
| `GET /api/sources` | Catálogos originales y fuentes adicionales |
| `GET /api/geocode?q=...` | Coincidencias para una dirección |
| `POST /api/weekly-plan` | Plan de siete días, centro, exclusiones y servicios |
| `GET /api/walking-route?lat=...&lon=...&dest_lat=...&dest_lon=...` | Trazado peatonal y duración orientativa |
| `GET /api/territory?inicio=YYYY-MM-DD&fin=YYYY-MM-DD` | Indicadores de los 21 distritos; fin exclusivo |
| `POST /api/recommendations` | Hasta tres recomendaciones y alternativas del catálogo |

Ejemplo para `POST /api/weekly-plan`; al omitir `semana_inicio` se usa hoy:

```json
{
  "lat": 40.4168,
  "lon": -3.7038,
  "radio_km": 2,
  "modo_distancia": "walking",
  "publico": "todos",
  "por_dia": 2,
  "intereses": [],
  "momento": "cualquiera",
  "solo_accesibles": false,
  "solo_sin_escalones": false,
  "solo_gratuitas": false
}
```

`modo_distancia` admite `walking` o `straight`. Los valores de público ofrecidos en los formularios son `todos`, `mayores` y `general`. `semana_inicio` debe ser una fecha ISO actual o futura.

## Comprobaciones

Con las dependencias instaladas:

```bash
python -m unittest discover -s tests
```

La revisión del 20 de noviembre de 2026 verificó **70 pruebas de Python y todas las pruebas de JavaScript del repositorio**. En Chromium se comprobaron el plan semanal, las rutas a pie, los filtros, el mapa y el gráfico distritales, las descargas JSON/CSV/PNG y el inventario de fuentes. Las figuras de la entrega están en el ZIP de evidencias.

Para las pruebas de interfaz con Node y jsdom:

```bash
npm install
npm test
node tests/test_travel.cjs
node tests/test_web.js
node tests/test_proposal_ui.cjs
node --check web/app.js
node --check web/propuesta.js
```

`test_proposal_ui.cjs` necesita el servidor local en el puerto 8004. Las pruebas con DOM simulado no sustituyen una revisión visual ni una prueba de descarga PNG en el dispositivo de presentación.

## Límites actuales

- La oferta puede dejar días vacíos, especialmente al limitar distancia, público o accesibilidad.
- Algunas búsquedas de dirección devuelven coincidencias ambiguas: revisa la selección.
- No hay reservas, cuentas ni sincronización. Los itinerarios de transporte público se consultan en Google Maps; no se calculan dentro de esta aplicación.
- La accesibilidad publicada y las etiquetas inferidas requieren confirmación con el organizador.
- El callejero, los servicios externos y los enlaces oficiales requieren Internet. La caché no convierte toda la aplicación en una solución sin conexión.
- Los catálogos CSV y las vistas territoriales pueden consultarse localmente; la disponibilidad de los servicios se informa en el plan.
- El servidor está destinado a una demostración local.


## Organización del proyecto

- `app.py`: servidor HTTP y API local.
- `src/`: catálogo, recomendaciones, plan, servicios externos y análisis territorial.
- `web/`: interfaz y Leaflet incluido, con su licencia.
- `scripts/`: descarga, importación y generación de etiquetas.
- `data/`: originales oficiales, catálogos integrados y metadatos de procedencia; `cache/` se regenera durante el uso.
- `tests/`: comprobaciones y datos sintéticos separados en `fixtures/`.
- `docs/arquitectura-integracion.md`: diseño técnico y alcance del demostrador.
- `docs/images/`: dos ejemplos de las visualizaciones.

Las etiquetas de centros se generan con `python scripts/build_centre_tags.py` y se guardan en `web/centre-tags.json`. Cada etiqueta conserva evidencia del equipamiento publicado. No implica gratuidad, accesibilidad, horarios ni disponibilidad; su ausencia tampoco demuestra que falte el servicio.

La revisión con personas mayores sigue pendiente. Debe comprobarse que pueden encontrar una actividad, interpretar fecha y precio, abrir la ficha oficial, distinguir oferta histórica de actual y usar texto grande, contraste y teclado. Registrar dificultades sin datos personales antes de afirmar que la usabilidad está validada.
