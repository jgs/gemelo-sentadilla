# Especificación de interfaces (IDS)

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-IDS · versión 0.3 · 8 de diciembre de 2026

## 1. Introducción

El gemelo intercambia información con dos sistemas externos (el activo y el conjunto de calibración), con las
personas a través del panel y, por dentro, a través de un bus:

| Interfaz | Sistema externo | Sentido | Protocolo |
| --- | --- | --- | --- |
| IF-01 | Activo: hoy, simulador del conjunto público (`gemelo.replay`); en fase 2, cámara IP (móvil en trípode, EST1.CAM1) | Activo → gemelo | Trayectoria de la barra a 60 muestras/s entregada al conector edge dentro del contenedor del simulador; fase 2: HTTP MJPEG sobre Wi-Fi local |
| IF-02 | Atleta y entrenador (panel web) | Bidireccional | HTTP REST + Server-Sent Events |
| IF-03 | Bus interno entre servicios | Interno | MQTT 3.1.1/5 (Mosquitto) |
| IF-04 | Conjunto público de Jukic et al. (2024) (`data/publico/Dataset.xlsx`) | Datos → calibración y validación, por lotes | Fichero Excel con huella SHA-256 comprobada |

```mermaid
flowchart LR
  SIM["Simulador<br/>conjunto público"] -- "IF-01 trayectoria 60/s" --> EDGE["Conector edge<br/>(EdgePipeline)"]
  CAM["Fase 2: EST1.CAM1<br/>móvil, IP Webcam"] -. "IF-01 HTTP MJPEG" .-> EDGE
  EDGE -- "IF-03 MQTT gd/est1/#" --> BUS["Mosquitto"]
  BUS --> ING["Ingesta → lago + TimescaleDB"]
  BUS <--> MOD["Modelos y recomendador"]
  MOD -- "IF-02 HTTP + SSE" --> UI["Panel (atleta, entrenador)"]
  UI -- "IF-02 POST /input" --> MOD
  DS["Dataset.xlsx"] -. "IF-04" .-> CAL["Calibración y validación"]
  CAL -. "parámetros por atleta" .-> MOD
```

*Figura 1. Interfaces externas e internas. Fuente: elaboración propia.*

Seguí la regla de un único conector por sistema externo (guía 3.3): el conector edge (`gemelo.vision.pipeline`)
es la única entrada de datos del activo, tanto si vienen del simulador como si, en fase 2, llegan de la cámara a
través de `gemelo.vision.connector`. Ningún servicio accede al activo directamente; todos se suscriben al bus.

## 2. Documentos de referencia

- GD-SQ-CONOPS v0.2, GD-SQ-SRS v0.3 y GD-SQ-SDD v0.3.
- Catálogo de tags: `config/tags.json` (fuente única; el código lo lee de ahí).
- Guía, apartados 4.5.1 a 4.5.4 y anexo 10.2.

## 3. Información intercambiada

| Sentido | Información | Caso de uso (CONOPS) |
| --- | --- | --- |
| Activo → gemelo | Trayectoria de la barra: simulada a partir del conjunto público o, en fase 2, vídeo lateral (30–60 fps) | OPE-01, PLA-01 |
| Activo → gemelo | Por repetición: VMC, pico, recorrido, duración, desvío horizontal | OPE-01, OPE-02, OPE-04 |
| Activo → gemelo | Por serie: estado, pérdida de velocidad | OPE-02, OPE-04 |
| Activo → gemelo | Estado del sensor (latido) | MON-01 |
| Simulador → panel | RIR real de cada repetición, solo al cerrar la serie y solo para comparar (nunca entra en los modelos) | ADI-01 |
| Usuario → gemelo | Atleta, carga, repeticiones objetivo, dolor, decisión | OPE-02, OPE-05 |
| Gemelo → usuario | Previsión antes de la serie y, tras cada repetición, RIR estimado y consejo seguir/parar | OPE-02 |
| Gemelo → usuario | Recomendación de carga para la serie siguiente con su explicación | OPE-02, OPE-03 |
| Gemelo → usuario | Alertas de diagnóstico | OPE-04 |

## 4. Descripción lógica

### 4.1 Capas

| Capa | IF-01 | IF-02 | IF-03 |
| --- | --- | --- | --- |
| Transporte | TCP sobre Wi-Fi local | TCP local | TCP 1883 |
| Seguridad | Red local aislada; sin exposición a Internet | Ver 4.4 | Ver 4.4 |
| Formato | JPEG por fotograma (multipart) | JSON (UTF-8) | JSON (UTF-8), envoltura común |

### 4.2 Concepto de tag

Cada señal es un tag con valor V, calidad de comunicación Q y coherencia K, y viaja con una marca temporal UTC
en ISO 8601 con milisegundos. Los nombres siguen la forma `EQUIPO.magnitud.cualificador`, donde el equipo
procede de la maqueta (`EST1.BAR1` → `BAR1`). Los tags que escribe el gemelo llevan el prefijo `GD.` y son los
únicos de escritura (lista blanca).

| Q | Significado |
| --- | --- |
| 0 | Comunicación correcta |
| 1 | Fallo en alguna etapa: cámara sin fotogramas más de 1 s o con menos de 20 fps |

| K | Significado | Regla |
| --- | --- | --- |
| 0 | Correcto | — |
| 10 | No inicializado | Sin calibración de escala |
| 20 | Marcador perdido | Más del 10 % de los fotogramas de la repetición sin marcador |
| 30 / 40 | Fuera de rango superior / inferior | Más de un 10 % del intervalo fuera del rango físico del catálogo |
| 50 | Incoherente | Recorrido < 0,25 m o subida > 6 s |
| 60 | Manual sin confirmar | Reservado |

Un dato con Q ≠ 0 o K ≠ 0 se guarda (en el lago nunca se descarta), pero no se usa para aprender ni para
recomendar (MON-02).

### 4.3 Suscripción, históricos y desconexión

- Suscripción: la cámara solo admite lectura continua, así que el conector la lee y publica en el bus solo
  eventos (una repetición, un cambio de estado de serie, un latido) más la posición a 10 Hz para la vista en
  directo. El resto del sistema se suscribe por temas (`gd/est1/rep`, `gd/est1/#`).
- Latido: `gd/est1/heartbeat` cada 5 s con `CAM1.status.on` y `CAM1.fps`. El panel marca la cámara como
  caída si no recibe latido en 12 s.
- Desconexión de la cámara: el conector reintenta abrir el flujo cada 0,5 s, sigue emitiendo latidos con
  `CAM1.status.on = 0` y marca Q = 1 en la serie afectada, que el recomendador no usa (REQ-0042).
- Desconexión del broker: los clientes reconectan con espera exponencial de 1 a 10 s.
- Base de datos caída: la ingesta sigue escribiendo en el lago y vuelca lo pendiente al volver (REQ-0023).
- Mensaje mal formado (sin nombre de tag, marca temporal ilegible…): queda en el lago, pero como la base no lo
  puede guardar se aparta a `data/pendiente/descartados_bd.jsonl` con el motivo, sin bloquear la cola de los demás.
- Reproducción: las copias que deja una reproducción en el lago llevan `replay: true` y no se vuelven a
  reproducir ni se cuentan en `--list`.
- Históricos: la API de históricos es TimescaleDB (`tag_values`, `events`, vista `reps`). Para
  recuperar una sesión completa se lee el lago (`data/raw/AAAA-MM-DD.jsonl`), que es la fuente de la réplica.

### 4.4 Seguridad (REQ-0056)

| Medida | Cómo |
| --- | --- |
| Bus sin acceso anónimo | `allow_anonymous false`; contraseñas generadas al arrancar a partir de `MQTT_PASSWORD_<ROL>` (`infra/mosquitto/entrypoint.sh`) |
| Roles en el bus | `operador` publica y lee `gd/est1/#` (simulador, conector de visión, servicio de modelos); `observador` solo lee (ingesta); `administrador` todo, incluido `$SYS` (comprobación de salud). ACL en `infra/mosquitto/acl` |
| Roles en el panel y la API | HTTP Basic con `observador` (solo GET), `operador` (además POST: entradas, simulación, consultas «¿qué pasa si…?») y `administrador` (además `GET /incidents`). Contraseñas en `PANEL_PASSWORD_<ROL>`. `/health` queda abierto para la comprobación de salud de Docker |
| Grafana | Lectura anónima (rol Viewer de Grafana); edición con el usuario admin de Grafana |
| Cifrado | Laboratorio (`docker-compose.yml`): sin TLS, solo en la red local de la sala. Producción (`docker-compose.prod.yml`): MQTT solo por TLS en 8883, panel, API y Grafana por HTTPS, con una CA propia (`scripts/generar_certificados.sh`); la base de datos no publica puerto y las contraseñas son obligatorias |
| Datos personales | Datos públicos seudonimizados; todo en local; copias cifradas si salen de la máquina |

Las contraseñas por defecto coinciden con el nombre del rol y solo valen para el laboratorio; se cambian en
`.env` (ver `.env.example`).

## 5. Especificación funcional

### 5.1 Temas MQTT

| Tema | Tipo | Origen | Destino | QoS | Frecuencia | Plazo |
| --- | --- | --- | --- | --- | --- | --- |
| `gd/est1/rep` | rep | edge_vision, replay | ingest, models | 1 | Por repetición | ≤ 1 s tras la repetición (REQ-0013) |
| `gd/est1/set` | set | edge_vision, replay | ingest, models | 1 | Inicio y fin de serie | Fin: 10 s sin repeticiones |
| `gd/est1/position` | position | edge_vision, replay | ingest, models (panel) | 0 | 10 Hz | — |
| `gd/est1/heartbeat` | heartbeat | edge_vision | ingest, models | 1 | 5 s | — |
| `gd/est1/input` | input | models (desde el panel), replay | ingest, models | 1 | Por acción del usuario | — |
| `gd/est1/advice` | advice | models | ingest, panel | 1 | Al fijar la carga (`rep` = 0) y por repetición | ≤ 1 s tras la repetición (REQ-0061) |
| `gd/est1/truth` | truth | replay | ingest, panel (nunca la sesión del gemelo) | 1 | Al cerrar cada serie simulada | — (REQ-0063) |
| `gd/est1/recommendation` | recommendation | models | ingest, panel | 1 | Por serie | ≤ 5 s tras la serie (REQ-0040) |
| `gd/est1/alert` | alert | models | ingest, panel | 1 | Por evento | ≤ 2 s (REQ-0045) |

### 5.2 Envoltura común

```json
{"type": "<tipo>", "ts": "2026-12-09T18:15:32.120Z", "body": {"session": "S20261209T181000Z", "set": 4, "tags": [ ... ]}}
```

### 5.3 API REST del servicio de modelos (puerto 8000)

| Método y ruta | Uso |
| --- | --- |
| `GET /models` | Entradas, salidas, parámetros y rango validado de MOD-001, MOD-002 y MOD-003 (REQ-0035) |
| `GET /athletes` | Atletas con instancia calibrada |
| `GET /validation` | Resultados de la validación independiente (`data/models/validation.json`) |
| `POST /mod001/predict` | Velocidad prevista de la primera repetición para una carga |
| `POST /mod002/predict` | MOD-002 sin estado: con `{"load", "mv": [...], "reps_done"?, "capacity_factor"?}`, RIR estimado, parte de velocidad, capacidad, consejo y si la carga está en el rango validado. No toca la sesión |
| `POST /mod003/check` | MOD-003 sin estado: con `{"vmean"?, "q"?, "k"?, "vloss"?, "pain"?}`, modos de fallo detectados con los umbrales del atleta en curso |
| `GET /models/health` | Error de MOD-002 frente al RIR real en las últimas 3 series del atleta y estado «en tolerancia» o «fuera de tolerancia» (REQ-0067) |
| `POST /simulate` | «¿Qué pasa si…?»: con `{"load", "reps"}`, repeticiones previstas hasta el fallo, reserva esperada y repetición en que parar, sin registrar nada (REQ-0049) |
| `GET /state` | Estado de la sesión en curso, con el RIR real ya publicado por el simulador |
| `GET /health` | Estado de sensor (antigüedad del latido), bus, base de datos y modelos; deriva de reloj medida (REQ-0024, REQ-0050). Sin autenticación |
| `GET /incidents` | Últimas incidencias del registro centralizado (REQ-0053). Solo administrador |
| `GET /maqueta` | Configuración de la maqueta (barra y discos) para la vista 3D (REQ-0048) |
| `GET /tags` | Catálogo de tags (`config/tags.json`): unidad, descripción y códigos Q/K |
| `GET /gemelo` | Vista del gemelo: explorador de la maqueta, escena 3D, inspector y línea de tiempo (`04_Servicios_e_IHM.md`, 4.2) |
| `GET /whoami` | Rol del usuario autenticado |
| `POST /input` | Entradas del usuario (`athlete`, `load`, `goal_reps`, `pain`, `decision`, `stop_perceived`: repetición en la que el usuario habría parado, tag `ATL1.set.stop_perceived`, REQ-0065); se publican en `gd/est1/input` |
| `POST /demo` | Lanza el simulador desde el panel con `{"athlete", "day", "speed", "fallo"?}` (`fallo`: anomalía provocada, `"2:3"` tapa el marcador en la repetición 3 de la serie 2); 409 si ya hay una simulación o falta el conjunto |
| `GET /events` | Flujo SSE para el panel |

La documentación interactiva generada está en `http://localhost:8000/docs`.

## 6. Especificación física

| Elemento | Detalle |
| --- | --- |
| Simulador | Contenedor `replay`; trayectoria a 60 muestras/s generada a partir de la velocidad real de cada repetición |
| Cámara (fase 2) | Móvil Android/iOS con IP Webcam o DroidCam, 1280×720, 30–60 fps, en trípode a 2–3 m |
| Red | Wi-Fi local de 2,4/5 GHz; móvil y portátil en la misma subred; sin salida a Internet necesaria |
| Servidor | Cualquier ordenador con Docker; punto único de fallo documentado en el plan de despliegue |
| Redundancia | No hay; las sesiones quedan en el lago y se pueden reinyectar con el simulador |

## 7. Interfaz IF-04: conjunto público (por lotes)

| Campo | Contenido |
| --- | --- |
| Sistema externo | Conjunto de datos de Jukic et al. (2024), OSF 5ejcp, fichero `Dataset.xlsx` (una hoja) |
| Sentido | Solo lectura, por lotes: al calibrar (`gemelo.calibrate`) y al simular (`gemelo.replay`, `POST /demo`) |
| Conector | `gemelo.dataset` (adaptador), único punto de lectura del fichero |
| Integridad | SHA-256 `262432a7d38ff314c45f7120b02d585093f7c41a19e6ec454f0a7ddd214f880e`; si no coincide, el adaptador se niega a cargarlo |
| Columnas usadas | `ID` (atleta), `Day` (día 1 o 2), `Sex`, `BM` (masa corporal, kg), `Day.1RM` (kg), `Set` (orden), `Weight` (kg), `Day.Perc.1RM` (%), `Rep`, `RIGHT.GYM.MV` (velocidad media, m/s), `RIGHT.GYM.PV` (velocidad pico, m/s, puede faltar), `RIR` (repeticiones en reserva reales) |
| Salida | Objetos `AthleteDay` → `SetObs` → `RepObs` con las mismas unidades; el identificador pasa a `A02`…`A53` |
| Calidad | Una velocidad pico vacía queda como nula y no se usa; el RIR real solo llega a la calibración y al tema `truth` |
| Seguridad y licencia | El fichero no declara licencia de redistribución: no se versiona y cada usuario lo descarga una vez (`data/publico/LEEME.md`). Datos seudonimizados |
| Procedimiento de carga | Descargar de https://osf.io/5ejcp/, copiar en `data/publico/Dataset.xlsx` (o fijar `GEMELO_DATASET`) y ejecutar `docker compose run --rm calibrate` |

## Anexo A. Ejemplos literales de mensajes

Repetición:

```json
{"type": "rep", "ts": "2026-12-09T18:15:32.120Z",
 "body": {"session": "S20261209T181000Z", "set": 4, "rep": 3, "t_start": "2026-12-09T18:15:31.250Z", "lost_fraction": 0.0,
  "tags": [{"t": "BAR1.rep.vmean", "v": 0.5712, "q": 0, "k": 0},
           {"t": "BAR1.rep.vpeak", "v": 0.8954, "q": 0, "k": 0},
           {"t": "BAR1.rep.rom", "v": 0.5481, "q": 0, "k": 0},
           {"t": "BAR1.rep.duration", "v": 0.9596, "q": 0, "k": 0},
           {"t": "BAR1.rep.xdev", "v": 0.0213, "q": 0, "k": 0}]}}
```

Fin de serie con un corte del sensor durante la serie:

```json
{"type": "set", "ts": "2026-12-09T18:15:51.003Z",
 "body": {"session": "S20261209T181000Z", "set": 4, "n_reps": 5, "vmeans": [0.62, 0.6, 0.57, 0.55, 0.52],
  "tags": [{"t": "BAR1.set.state", "v": "ended", "q": 1, "k": 0}, {"t": "BAR1.set.vloss", "v": 16.13, "q": 1, "k": 0}]}}
```

Entrada del simulador al empezar una serie (no incluye ningún dato de RIR):

```json
{"type": "input", "ts": "2026-12-07T15:22:41.000Z",
 "body": {"session": "A08-D2-20261207T152241Z", "source": "Jukic et al. (2024), doi 10.14814/phy2.15955",
  "athlete": "A08", "day": 2, "set": null, "tags": [{"t": "BAR1.set.load", "v": 132.0, "q": 0, "k": 0}]}}
```

Previsión al fijar la carga y consejo tras una repetición:

```json
{"type": "advice", "body": {"session": "A08-D2-20261207T152241Z", "set": 2, "rep": 0,
  "tags": [{"t": "GD.BAR1.capacity.forecast", "v": 10.1, "q": 0, "k": 0}],
  "detail": {"load": 132.0, "pct": 0.8, "capacity": 10.1, "suggested_stop_rep": 8, "in_validated_range": true,
             "capacity_factor": 1.13, "athlete": "A08"}}}
{"type": "advice", "body": {"session": "A08-D2-20261207T152241Z", "set": 2, "rep": 7,
  "tags": [{"t": "GD.BAR1.rir.estimate", "v": 2.4, "q": 0, "k": 0}, {"t": "GD.BAR1.advice", "v": "parar", "q": 0, "k": 0}],
  "detail": {"rep": 7, "rir_estimate": 2.4, "action": "parar", "target_rir": 2.0, "margin": 1.0}}}
```

RIR real publicado por el simulador al cerrar la serie (solo para el panel y la verificación):

```json
{"type": "truth", "body": {"session": "A08-D2-20261207T152241Z", "set": 2, "pct_1rm": 0.8, "n_reps": 10,
  "mv": [0.56, 0.51, 0.45, 0.44, 0.4, 0.39, 0.37, 0.34, 0.32, 0.29], "rir": [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]}}
```

Recomendación (abreviada):

```json
{"type": "recommendation", "body": {"session": "A08-D2-20261207T152241Z", "set": 4,
  "tags": [{"t": "GD.BAR1.recommendation", "v": "subir a 120 kg × 5", "q": 0, "k": 0}],
  "detail": {"action": "subir", "load": 120.0, "reps": 5, "expected_rir": 8.2, "for_set": 4,
   "reasons": ["Con 120,0 kg (73 % de 1RM) se esperan unas 13,2 repeticiones hasta el fallo: ...",
               "Hoy rindes un 10 % más repeticiones de lo que marca tu calibración, ..."],
   "blocked_increase": [], "based_on": {"athlete": "A08", "after_set": 3, "capacity_factor": 1.1}}}}
```

Latido:

```json
{"type": "heartbeat", "ts": "2026-12-09T18:15:35.000Z",
 "body": {"source": "edge_vision", "session": "S20261209T181000Z",
  "tags": [{"t": "CAM1.status.on", "v": 1, "q": 0, "k": 0}, {"t": "CAM1.fps", "v": 59.0, "q": 0, "k": 0}]}}
```

<!-- generado:catalogo-tags -->
## Anexo B. Catálogo de tags

Fichas de las 20 señales según la plantilla del anexo 10.2 de la guía, generadas a partir de `config/tags.json` (fuente única: el código las lee de ahí y la prueba `tests/test_config.py` comprueba que cada tag pertenece a un elemento de la maqueta). Reglas de calidad y coherencia: **Q = 1** si el sensor deja de entregar muestras más de 1 s o baja de 20 por segundo; **K = 20** marcador o posición perdidos en más del 10 % de la repetición; **K = 30/40** valor más de un 10 % por encima o por debajo del rango físico; **K = 50** repetición incoherente (recorrido incompleto o duración imposible). Los tags `GD.` los escribe el gemelo (lista blanca) y heredan la calidad de sus entradas: con una entrada Q ≠ 0 o K ≠ 0 no se recomienda subir carga (REQ-0042). Sentido «lectura»: del activo o del usuario al gemelo.

| Nombre | Elemento | Tipo y unidad | Rango físico | Origen | Periodo / disparo | Sentido | Calidad y coherencia | Servicios que la usan |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `BAR1.rep.vmean` | EST1.BAR1 | FLOAT, m/s | 0,1 a 2,0 | Conector edge, tema `gd/est1/rep` | por repetición | lectura | Q: 1; K: 20, 30/40, 50 | MOD-001, MOD-002, MOD-003, panel |
| `BAR1.rep.vpeak` | EST1.BAR1 | FLOAT, m/s | 0,1 a 3,0 | Conector edge, tema `gd/est1/rep` | por repetición | lectura | Q: 1; K: 20, 30/40, 50 | panel |
| `BAR1.rep.rom` | EST1.BAR1 | FLOAT, m | 0,25 a 0,9 | Conector edge, tema `gd/est1/rep` | por repetición | lectura | Q: 1; K: 20, 30/40, 50 | MOD-003, panel |
| `BAR1.rep.duration` | EST1.BAR1 | FLOAT, s | 0,2 a 6,0 | Conector edge, tema `gd/est1/rep` | por repetición | lectura | Q: 1; K: 20, 30/40, 50 | panel |
| `BAR1.rep.xdev` | EST1.BAR1 | FLOAT, m | 0,0 a 0,3 | Conector edge, tema `gd/est1/rep` | por repetición | lectura | Q: 1; K: 20, 30/40, 50 | MOD-003 |
| `BAR1.position.vertical` | EST1.BAR1 | FLOAT, m | -0,2 a 2,5 | Conector edge, tema `gd/est1/position` | periodo 100 ms | lectura | Q: 1; K: 30/40 | panel |
| `BAR1.set.load` | EST1.BAR1 | FLOAT, kg | 20,0 a 300,0 | Simulador o panel, tema `gd/est1/input` | por serie | lectura | Q: validación en la API; K: 30/40 | MOD-001, MOD-002 |
| `BAR1.set.vloss` | EST1.BAR1 | FLOAT, % | 0,0 a 100,0 | Conector edge, tema `gd/est1/set` | por serie | lectura | Q: 1; K: 20, 30/40, 50 | MOD-002, MOD-003, panel |
| `BAR1.set.state` | EST1.BAR1 | STRING | idle / in_set / ended | Conector edge, tema `gd/est1/set` | por cambio | lectura | Q: 1; K: 30/40 | recomendador, panel |
| `ATL1.set.rpe` | EST1.ATL1 | INTEGER | 1 a 10 | Panel (manual), tema `gd/est1/input` | por serie | lectura | Q: validación en la API; K: 30/40 | MOD-002, panel |
| `ATL1.set.pain` | EST1.ATL1 | BIT | 0 a 1 | Panel (manual), tema `gd/est1/input` | por serie | lectura | Q: validación en la API; K: 30/40 | MOD-003, recomendador |
| `ATL1.set.decision` | EST1.ATL1 | STRING | seguir / ajustar / anular | Panel (manual), tema `gd/est1/input` | por serie | lectura | Q: validación en la API; K: 30/40 | verificación del lazo |
| `CAM1.status.on` | EST1.CAM1 | BIT | 0 a 1 | Conector edge, tema `gd/est1/heartbeat` | latido 5 s | lectura | Q: 1; K: 30/40 | panel de administración |
| `CAM1.fps` | EST1.CAM1 | FLOAT, Hz | 0,0 a 120,0 | Conector edge, tema `gd/est1/heartbeat` | latido 5 s | lectura | Q: 1; K: 30/40 | panel de administración |
| `GD.BAR1.recommendation` | EST1.BAR1 | STRING | Texto | recomendador, tema `gd/est1/recommendation` | por evento | escritura (lista blanca) | Heredados de sus entradas | panel |
| `GD.BAR1.alert` | EST1.BAR1 | STRING | Texto | MOD-003, tema `gd/est1/alert` | por evento | escritura (lista blanca) | Heredados de sus entradas | panel |
| `GD.BAR1.rir.estimate` | EST1.BAR1 | FLOAT, rep | 0,0 a 40,0 | MOD-002, tema `gd/est1/advice` | por repetición | escritura (lista blanca) | Heredados de sus entradas | panel, verificación |
| `GD.BAR1.advice` | EST1.BAR1 | STRING | seguir / parar | MOD-002, tema `gd/est1/advice` | por repetición | escritura (lista blanca) | Heredados de sus entradas | panel, verificación |
| `GD.BAR1.capacity.forecast` | EST1.BAR1 | FLOAT, rep | 0,0 a 60,0 | MOD-002, tema `gd/est1/advice` | por serie (al fijar la carga) | escritura (lista blanca) | Heredados de sus entradas | panel |
| `ATL1.set.stop_perceived` | EST1.ATL1 | INTEGER, rep | 1 a 40 | Panel (manual), tema `gd/est1/input` | por serie | lectura | Q: validación en la API; K: 30/40 | panel, verificación del lazo |
<!-- /generado:catalogo-tags -->
