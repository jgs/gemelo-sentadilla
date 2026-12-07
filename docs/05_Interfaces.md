# Especificación de interfaces (IDS)

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-IDS · versión 0.2 · 7 de diciembre de 2026

## 1. Introducción

El gemelo intercambia información con dos sistemas externos y con un bus interno:

| Interfaz | Sistema externo | Sentido | Protocolo |
| --- | --- | --- | --- |
| IF-01 | Cámara IP (móvil en trípode, EST1.CAM1) | Activo → gemelo | HTTP, MJPEG sobre Wi-Fi local |
| IF-02 | Atleta y entrenador (panel web) | Bidireccional | HTTP REST + Server-Sent Events |
| IF-03 | Bus interno entre servicios | Interno | MQTT 3.1.1/5 (Mosquitto) |
| IF-04 | Referencia de validación (phyphox) | Activo → gemelo, por lotes | Fichero CSV |

```mermaid
flowchart LR
  CAM["EST1.CAM1<br/>móvil, IP Webcam"] -- "IF-01 HTTP MJPEG" --> EDGE["Conector visión<br/>(edge)"]
  EDGE -- "IF-03 MQTT gd/est1/#" --> BUS["Mosquitto"]
  BUS --> ING["Ingesta → lago + TimescaleDB"]
  BUS <--> MOD["Modelos y recomendador"]
  MOD -- "IF-02 HTTP + SSE" --> UI["Panel (atleta, entrenador)"]
  UI -- "IF-02 POST /input" --> MOD
  REF["phyphox CSV"] -. "IF-04" .-> VAL["Script de validación"]
```

*Figura 1. Interfaces externas e internas. Fuente: elaboración propia.*

**Un único conector por sistema externo** (guía 3.3): solo `gemelo.vision.connector` habla con la cámara.
Ningún servicio accede a la cámara directamente; todos se suscriben al bus.

## 2. Documentos de referencia

- GD-SQ-CONOPS v0.1 y GD-SQ-SRS v0.1.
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

Cada señal es un tag con valor **V**, calidad de comunicación **Q** y coherencia **K**, y viaja con marca
temporal UTC en ISO 8601 con milisegundos. Nomenclatura `EQUIPO.magnitud.cualificador`, donde el equipo
procede de la maqueta (`EST1.BAR1` → `BAR1`). Los tags escritos por el gemelo llevan prefijo `GD.` y son los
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

Un dato con Q ≠ 0 o K ≠ 0 se guarda (nunca se descarta en el lago) pero **no se usa** para aprender ni
recomendar (MON-02).

### 4.3 Suscripción, históricos y desconexión

- **Suscripción:** la cámara solo admite lectura continua; el conector la lee y publica en el bus **solo
  eventos** (una repetición, un cambio de estado de serie, un latido) más la posición a 10 Hz para la vista en
  directo. El resto del sistema se suscribe por temas (`gd/est1/rep`, `gd/est1/#`).
- **Latido:** `gd/est1/heartbeat` cada 5 s con `CAM1.status.on` y `CAM1.fps`. El panel marca la cámara como
  caída si no recibe latido en 12 s.
- **Desconexión de la cámara:** el conector reintenta abrir el flujo cada 0,5 s, sigue emitiendo latidos con
  `CAM1.status.on = 0` y marca Q = 1 en la serie afectada, que el recomendador no usa (REQ-0042).
- **Desconexión del broker:** los clientes reconectan con espera exponencial de 1 a 10 s.
- **Base de datos caída:** la ingesta sigue escribiendo en el lago y vuelca lo pendiente al volver (REQ-0023).
- **Históricos:** la API de históricos es TimescaleDB (`tag_values`, `events`, vista `reps`). Para
  recuperar una sesión completa se lee el lago (`data/raw/AAAA-MM-DD.jsonl`), que es la fuente de la réplica.

### 4.4 Seguridad

Estado actual (laboratorio, red aislada): bus sin autenticación y panel sin usuarios, accesibles solo desde
la red local del gimnasio. Endurecimiento previsto (REQ-0056, deseable):

| Medida | Cómo |
| --- | --- |
| Cifrado | Listener 8883 con TLS en Mosquitto; panel detrás de un proxy con HTTPS |
| Credenciales propias | Un usuario MQTT por servicio (`edge_vision`, `ingest`, `models`, `replay`) |
| Permisos mínimos | ACL: `edge_vision` solo publica `rep`, `set`, `position`, `heartbeat`; solo `models` publica `recommendation` y `alert` |
| Roles | Operador (atleta, entrenador), administrador, observador de solo lectura en Grafana |
| Datos personales | Todo en local; copias cifradas si salen de la máquina |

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
| `GET /health` | Estado del servicio y del bus |
| `GET /models` | Entradas, salidas, parámetros y rango validado de MOD-001, MOD-002 y MOD-003 (REQ-0035) |
| `GET /athletes` | Atletas con instancia calibrada |
| `GET /validation` | Resultados de la validación independiente (`data/models/validation.json`) |
| `POST /mod001/predict` | Velocidad prevista de la primera repetición para una carga |
| `POST /simulate` | «¿Qué pasa si…?»: con `{"load", "reps"}`, repeticiones previstas hasta el fallo, reserva esperada y repetición en que parar, sin registrar nada (REQ-0049) |
| `GET /state` | Estado de la sesión en curso, con el RIR real ya publicado por el simulador |
| `POST /input` | Entradas del usuario (`athlete`, `load`, `goal_reps`, `pain`, `decision`, `stop_perceived`: repetición en la que el usuario habría parado, tag `ATL1.set.stop_perceived`, REQ-0065); se publican en `gd/est1/input` |
| `POST /demo` | Lanza el simulador desde el panel con `{"athlete", "day", "speed"}`; 409 si ya hay una simulación o falta el conjunto |
| `GET /events` | Flujo SSE para el panel |

Documentación interactiva generada: `http://localhost:8000/docs`.

## 6. Especificación física

| Elemento | Detalle |
| --- | --- |
| Simulador | Contenedor `replay`; trayectoria a 60 muestras/s generada a partir de la velocidad real de cada repetición |
| Cámara (fase 2) | Móvil Android/iOS con IP Webcam o DroidCam, 1280×720, 30–60 fps, en trípode a 2–3 m |
| Red | Wi-Fi local de 2,4/5 GHz; móvil y portátil en la misma subred; sin salida a Internet necesaria |
| Servidor | Cualquier ordenador con Docker; punto único de fallo documentado en el plan de despliegue |
| Redundancia | No hay; las sesiones quedan en el lago y se pueden reinyectar con el simulador |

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
  "detail": {"load": 132.0, "pct": 0.8, "capacity": 10.1, "suggested_stop_rep": 7, "in_validated_range": true,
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

Latido:** `gd/est1/heartbeat` cada 5 s con `CAM1.status.on` y `CAM1.fps`. El panel marca la cámara como
  caída si no recibe latido en 12 s.
- **Desconexión de la cámara:** el conector reintenta abrir el flujo cada 0,5 s, sigue emitiendo latidos con
  `CAM1.status.on = 0` y marca Q = 1 en la serie afectada, que el recomendador no usa (REQ-0042).
- **Desconexión del broker:** los clientes reconectan con espera exponencial de 1 a 10 s.
- **Base de datos caída:** la ingesta sigue escribiendo en el lago y vuelca lo pendiente al volver (REQ-0023).
- **Históricos:** la API de históricos es TimescaleDB (`tag_values`, `events`, vista `reps`). Para
  recuperar una sesión completa se lee el lago (`data/raw/AAAA-MM-DD.jsonl`), que es la fuente de la réplica.

### 4.4 Seguridad

Estado actual (laboratorio, red aislada): bus sin autenticación y panel sin usuarios, accesibles solo desde
la red local del gimnasio. Endurecimiento previsto (REQ-0056, deseable):

| Medida | Cómo |
| --- | --- |
| Cifrado | Listener 8883 con TLS en Mosquitto; panel detrás de un proxy con HTTPS |
| Credenciales propias | Un usuario MQTT por servicio (`edge_vision`, `ingest`, `models`, `replay`) |
| Permisos mínimos | ACL: `edge_vision` solo publica `rep`, `set`, `position`, `heartbeat`; solo `models` publica `recommendation` y `alert` |
| Roles | Operador (atleta, entrenador), administrador, observador de solo lectura en Grafana |
| Datos personales | Todo en local; copias cifradas si salen de la máquina |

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
| `GET /health` | Estado del servicio y del bus |
| `GET /models` | Entradas, salidas, parámetros y rango validado de MOD-001, MOD-002 y MOD-003 (REQ-0035) |
| `GET /athletes` | Atletas con instancia calibrada |
| `GET /validation` | Resultados de la validación independiente (`data/models/validation.json`) |
| `POST /mod001/predict` | Velocidad prevista de la primera repetición para una carga |
| `POST /simulate` | «¿Qué pasa si…?»: con `{"load", "reps"}`, repeticiones previstas hasta el fallo, reserva esperada y repetición en que parar, sin registrar nada (REQ-0049) |
| `GET /state` | Estado de la sesión en curso, con el RIR real ya publicado por el simulador |
| `POST /input` | Entradas del usuario (`athlete`, `load`, `goal_reps`, `pain`, `decision`, `stop_perceived`: repetición en la que el usuario habría parado, tag `ATL1.set.stop_perceived`, REQ-0065); se publican en `gd/est1/input` |
| `POST /demo` | Lanza el simulador desde el panel con `{"athlete", "day", "speed"}`; 409 si ya hay una simulación o falta el conjunto |
| `GET /events` | Flujo SSE para el panel |

Documentación interactiva generada: `http://localhost:8000/docs`.

## 6. Especificación física

| Elemento | Detalle |
| --- | --- |
| Simulador | Contenedor `replay`; trayectoria a 60 muestras/s generada a partir de la velocidad real de cada repetición |
| Cámara (fase 2) | Móvil Android/iOS con IP Webcam o DroidCam, 1280×720, 30–60 fps, en trípode a 2–3 m |
| Red | Wi-Fi local de 2,4/5 GHz; móvil y portátil en la misma subred; sin salida a Internet necesaria |
| Servidor | Cualquier ordenador con Docker; punto único de fallo documentado en el plan de despliegue |
| Redundancia | No hay; las sesiones quedan en el lago y se pueden reinyectar con el simulador |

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

Entrada del atleta:

```json
{"type": "input", "ts": "2026-12-09T18:16:02.441Z",
 "body": {"session": "S20261209T181000Z", "set": 4, "tags": [{"t": "ATL1.set.rpe", "v": 8, "q": 0, "k": 0}, {"t": "ATL1.set.pain", "v": 0, "q": 0, "k": 0}]}}
```

Recomendación (abreviada):

```json
{"type": "recommendation", "ts": "2026-12-09T18:15:51.120Z",
 "body": {"session": "S20261209T181000Z", "set": 5,
  "tags": [{"t": "GD.BAR1.recommendation", "v": "mantener a 100 kg, descanso 4 min", "q": 0, "k": 0}],
  "detail": {"action": "mantener", "load": 100.0, "rest_s": 240.0,
   "prediction": {"v_first": 0.58, "v_last": 0.48, "velocity_loss_pct": 17.9, "risk_below_mvt": 0.01},
   "reasons": ["Es la mayor carga que mantiene la pérdida prevista bajo el 20 % ..."], "blocked_increase": []}}}
```

Latido:

```json
{"type": "heartbeat", "ts": "2026-12-09T18:15:35.000Z",
 "body": {"source": "edge_vision", "session": "S20261209T181000Z",
  "tags": [{"t": "CAM1.status.on", "v": 1, "q": 0, "k": 0}, {"t": "CAM1.fps", "v": 59.0, "q": 0, "k": 0}]}}
```
