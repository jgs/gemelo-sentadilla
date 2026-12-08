# Documento de diseño

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-SDD · versión 0.3 · 8 de diciembre de 2026

Estructura según el anexo 10.4 de la guía: alcance, documentos de referencia, decisiones de diseño del sistema,
diseño de la arquitectura, concepto de ejecución, diseño de interfaces, asignación de requisitos y acrónimos.

## 1. Alcance

### 1.1 Identificación

| Campo | Valor |
| --- | --- |
| Sistema | Gemelo digital del sistema atleta–barra en sentadilla (estación `EST1`) |
| Documento | GD-SQ-SDD, versión 0.3 |
| Versión del sistema que describe | Rama `main` del repositorio `gemelo-sentadilla` en la fecha del documento |
| Autor | Anxo Fandiño García |
| Documentos hermanos | CONOPS (GD-SQ-CONOPS), requisitos (GD-SQ-SRS), interfaces (GD-SQ-IDS), despliegue (GD-SQ-OPS) |

### 1.2 Visión general del sistema

El gemelo acompaña a un atleta durante una sesión de sentadilla. Por cada repetición recibe la velocidad de la
barra con su marca temporal y su calidad, estima cuántas repeticiones le quedan antes del fallo (RIR), le aconseja
seguir o parar para dejar el RIR objetivo y, al cerrar la serie, propone la carga de la siguiente. El activo de
esta entrega son los 46 atletas del conjunto público de Jukic et al. (2024), reproducidos repetición a repetición
por un simulador que entra en el gemelo por el mismo conector que usará la cámara en la fase 2 (DD-01, DD-02).
El lazo de retorno pasa por la persona: el gemelo recomienda y el atleta decide (nivel 4, prescriptivo; DD-10).

### 1.3 Visión general del documento

El apartado 3 recoge las decisiones transversales (infraestructura, seguridad, red, tiempo, calidad de servicio,
datos) y el registro de decisiones con sus alternativas descartadas. El apartado 4 descompone el sistema en
elementos de hardware y software. El apartado 5 cuenta cómo se ejecuta: el recorrido de una repetición, las
alertas, el arranque y la parada. El apartado 6 resume las interfaces, que se especifican en `05_Interfaces.md`.
El apartado 7 asigna cada requisito a sus componentes.

## 2. Documentos de referencia

| Ref. | Documento |
| --- | --- |
| [R1] | GD-SQ-CONOPS v0.2, Concepto de operación (`docs/01_CONOPS.md`) |
| [R2] | GD-SQ-SRS v0.2, Especificación de requisitos (`docs/02_Requisitos.md`) |
| [R3] | GD-SQ-IDS, Especificación de interfaces y catálogo de tags (`docs/05_Interfaces.md`, `config/tags.json`) |
| [R4] | Maqueta digital (`docs/06_Maqueta.md`, `config/maqueta.json`, `assets/estacion.glb`) |
| [R5] | Fichas de modelo e informe de validación (`docs/07_Fichas_de_modelo.md`, `docs/07_Validacion.md`) |
| [R6] | GD-SQ-OPS, Despliegue y operación (`docs/08_Despliegue_y_operacion.md`) |
| [R7] | Guía para la construcción de un gemelo digital, UIE: capítulos 3 y 4, anexo 10.4 |
| [R8] | Jukic, I., et al. (2024). *Physiological Reports*, 12(5), e15955. Datos: OSF 5ejcp |
| [R9] | OASIS (2019). *MQTT Version 5.0*. OASIS Standard |
| [R10] | Khronos Group (2017). *glTF 2.0 Specification* |

## 3. Decisiones de diseño del sistema

### 3.1 Infraestructura

Un solo ordenador con Docker (HW-PC) aloja todo el gemelo. Una estación de entrenamiento genera muy poco
volumen (unos 5 GB al año con margen ×2, [R6] §1), así que no hay nube ni clúster: la nube añadiría coste,
latencia y dependencia de Internet sin aportar nada a una sala. Los servicios son contenedores definidos en un
único `docker-compose.yml`. Los cuatro servicios del sistema (bus, historian, ingesta, modelos) y Grafana
arrancan juntos; el simulador, la calibración y el conector de cámara son perfiles que se lanzan a demanda.
No se necesita GPU.

### 3.2 Seguridad

El bus no admite conexiones anónimas y aplica una ACL por rol. El panel y la API exigen HTTP Basic con los
mismos tres roles. Las contraseñas se leen de `.env` y, si no existe, toman un valor por defecto que solo vale
para el laboratorio. No hay TLS: es una decisión consciente para la red local de la sala (DD-13) y se documenta
cómo activarlo (listener 8883 y proxy HTTPS, [R3] §4.4). Los datos son públicos y seudonimizados, y nunca salen
de la máquina. El RIR real se aísla en un tema propio que la sesión del gemelo no lee (REQ-0063): es una
barrera de diseño para que la validación no se contamine.

### 3.3 Roles

| Rol | Persona | Bus MQTT | Panel y API |
| --- | --- | --- | --- |
| Observador | Entrenador en formación, visitante | Solo lectura (lo usa la ingesta) | Solo consulta |
| Operador | Atleta, entrenador | Publica y lee `gd/est1/#` (simulador, conector, modelos) | Además: entradas, simulación, «¿qué pasa si…?» |
| Administrador | Responsable del gemelo | Todo, incluido `$SYS` | Además: incidencias |

### 3.4 Elementos estándar (COTS) y desarrollo propio

| Elemento | Tipo | Motivo |
| --- | --- | --- |
| Eclipse Mosquitto 2 | COTS | Broker MQTT de referencia, ligero, con ACL |
| TimescaleDB (PostgreSQL 16) | COTS | Historian con SQL estándar, que Grafana lee de forma nativa |
| Grafana 11 | COTS | Históricos y tendencias sin programar |
| Docker Compose | COTS | Orquestación reproducible con un fichero |
| FastAPI, paho-mqtt, psycopg, numpy, pandas | Bibliotecas libres | API, bus, base de datos y cálculo |
| Conector edge, simulador, modelos, calibración, panel | Desarrollo propio | Son el valor del proyecto: no existe nada comercial que estime el RIR con la velocidad |

### 3.5 Red

Red local única. Puertos publicados en el anfitrión: 1883 (MQTT), 5432 (TimescaleDB), 8000 (panel y API) y 3000
(Grafana). Entre contenedores se usa la red interna de Compose y el nombre del servicio (`mosquitto`,
`timescaledb`). El sistema funciona sin Internet: el panel no carga nada de fuera (DD-11). En la fase 2, el móvil
que hace de cámara y el servidor comparten la misma Wi-Fi.

### 3.6 Orientación a servicios

Cada función es un servicio con una sola responsabilidad que solo habla con los demás a través del bus o de una
API (guía, capítulo 3). Hay un único conector por sistema externo: el conector edge es la única entrada de datos
del activo, la use el simulador o la cámara. Así, sustituir el simulador por la cámara no toca nada aguas abajo.
Los modelos se exponen como servicio con API (`GET /models`, `POST /simulate`), que es su encapsulado para
reutilizarlos (REQ-0035).

### 3.7 Sincronización horaria y de datos

- **Hora.** Todos los contenedores usan el reloj del anfitrión, sincronizado por NTP por el sistema operativo
  (REQ-0024). Todas las marcas temporales son UTC en ISO 8601 con milisegundos y las pone quien mide (el
  conector), no quien recibe. El servicio de modelos mide en continuo la diferencia entre la marca de cada
  mensaje y su llegada y la publica en `/health` (mediana 6,7 ms, p95 12,9 ms; [R2] y `09_Verificacion.md`).
- **Datos.** El orden lo da la marca temporal, no la llegada. Cada mensaje lleva la sesión, la serie y el número
  de repetición, de forma que la ingesta y la sesión del gemelo pueden reconstruir el estado aunque un mensaje
  se repita (QoS 1 entrega «al menos una vez»).

### 3.8 Interfaz humano-máquina

Dos pantallas para dos usos (DD-11). El **panel de decisión** (puerto 8000) responde a una sola pregunta, «¿sigo
o paro?», con letra grande legible a 2–3 m, el RIR estimado, su confianza y un aviso sonoro al pasar a «parar».
La **vista del gemelo** (`/gemelo`) muestra la maqueta, la escena 3D y el inspector de tags con su Q y su K.
**Grafana** sirve al entrenador para ver históricos. El detalle y su justificación están en `04_Servicios_e_IHM.md`.

### 3.9 Calidad de servicio

| Aspecto | Decisión |
| --- | --- |
| Entrega de mensajes | QoS 1 para todos los eventos; QoS 0 solo para la posición a 10 Hz, que es efímera |
| Plazos | Consejo ≤ 1 s tras la repetición (REQ-0061), alerta ≤ 2 s (REQ-0045), propuesta de carga ≤ 5 s tras la serie (REQ-0040) |
| Calidad del dato | Cada tag lleva V/Q/K. Un dato con Q ≠ 0 o K ≠ 0 se muestra en gris y no se usa para aprender ni para recomendar (MON-02, REQ-0042) |
| Disponibilidad | `restart: unless-stopped` y comprobaciones de salud; reconexión al bus con espera de 1 a 10 s; cola en disco si cae la base de datos (REQ-0023). Punto único de fallo aceptado y documentado ([R6] §7) |

### 3.10 Almacenamiento y procesamiento de datos

El lago va antes del procesado (guía, capítulo 3): la ingesta escribe cada mensaje del bus, sin tocar, en
`data/raw/AAAA-MM-DD.jsonl` y solo después lo inserta en TimescaleDB (`tag_values`, `events`, vista `reps`). El
lago permite reprocesar todo y reinyectar cualquier sesión con el simulador. Los parámetros calibrados de cada
atleta son ficheros JSON en `data/models/`, versionados en Git (DD-06). El conjunto público no se versiona
porque no tiene licencia explícita: se descarga y se comprueba su SHA-256 (`data/publico/LEEME.md`). El
procesado ocurre en dos sitios: en el borde (detección de repeticiones, velocidades, Q y K) y en el servicio de
modelos (RIR, consejo, previsión, alertas, propuesta de carga).

### 3.11 Registro de decisiones

| N.º | Decisión | Alternativas descartadas | Motivo |
| --- | --- | --- | --- |
| DD-01 | El activo de esta entrega es el conjunto público de Jukic et al. (2024) reproducido por un simulador | Grabar al autor con el móvil; comprar un sensor IMU | Reproducible en cualquier ordenador, coste cero, sin riesgo físico y con RIR real para validar (grabando, el RIR real exige llegar al fallo). Decisión de Anxo del 7-12-2026 |
| DD-02 | El simulador genera la trayectoria y la pasa por el mismo conector que la cámara | Publicar directamente la velocidad del estudio | Ejercita toda la cadena (detección, Q/K, series) y permite medir cuánto error añade (0,014 m/s) |
| DD-03 | El servicio principal es el consejo de parar con RIR objetivo | Recomendar carga y descanso entre series (diseño 0.1) | Los datos tienen descansos y cargas fijas: lo único que se puede validar con ellos es el momento de parar |
| DD-04 | MOD-002 mezcla relación velocidad–RIR y capacidad (w = 0,5) | Solo velocidad; solo capacidad; reglas fijas de pérdida de velocidad | Elegido en los atletas de desarrollo. Frente a la regla del 20 %, +26 puntos de paradas acertadas. Frente a solo velocidad, igual en paradas, menor error y permite prever antes de la serie |
| DD-05 | Las instancias en vivo se calibran con el día 1 medido por la propia cadena del gemelo | Calibrar con las velocidades del transductor | Calibrar con el instrumento con el que se mide: devuelve el acierto en cadena completa del 58 % al 61 % |
| DD-06 | Una instancia de modelos por atleta, en ficheros JSON versionados en el repositorio | Un modelo de población | Las relaciones velocidad–RIR son muy individuales (MVT de 0,25 a 0,36 m/s en los percentiles 10–90) |
| DD-07 | Protocolo de validación con atletas de desarrollo y de prueba | Validar en todos los atletas | Evita ajustar las decisiones de diseño al conjunto con el que se informa |
| DD-08 | MQTT con temas jerárquicos y envoltura común con tags V/Q/K | REST entre servicios; OPC UA | Ligero, publicación-suscripción y fácil de grabar y reinyectar; la guía lo propone para IoT |
| DD-09 | Lago JSON Lines antes de cualquier procesado y TimescaleDB como historian | Solo base de datos; InfluxDB | Permite reprocesar todo; TimescaleDB es SQL estándar y Grafana lo lee de forma nativa |
| DD-10 | Lazo de retorno a través de la persona (recomendación) | Actuación automática | No hay actuadores y la seguridad lo exige: la persona decide (nivel 4, prescriptivo) |
| DD-11 | Panel propio en HTML sin dependencias externas, además de Grafana | Solo Grafana | El atleta necesita una pantalla de decisión grande y simple; funciona sin Internet |
| DD-12 | MOD-001 v0.2 estima el 1RM con la relación individual velocidad–%1RM | Extrapolar la recta carga–velocidad hasta la MVT (v0.1) | La v0.1 sobreestimaba un 14 % (tres puntos, extrapolación larga); la v0.2 da un 3,9 % de error medio (REQ-0037) |
| DD-13 | Usuarios por rol con HTTP Basic en el panel y contraseña con ACL en el bus | Sin autenticación (v0.1); OAuth o cuentas personales | Cubre REQ-0056 sin servicios añadidos y sin romper la reproducibilidad (contraseñas por defecto en `.env`). Sin TLS: aceptable en la red local del laboratorio, no fuera de ella |
| DD-14 | La vigilancia y el registro de incidencias viven en el servicio de modelos | Un servicio de monitorización aparte (Prometheus, Loki) | Ya está suscrito al bus y es el que muestra el panel; un servicio más sería desproporcionado para una estación |
| DD-15 | Vista 3D dibujada en canvas a partir de la maqueta | Visor glTF con una librería 3D | Sin dependencias ni Internet (DD-11); la maqueta es la fuente de verdad tanto del `.glb` como de la vista |

## 4. Diseño de la arquitectura

```mermaid
flowchart TB
  subgraph C1["1 · Activo y sensorización"]
    DS["Conjunto público<br/>46 atletas, 2 días"]
    SIM["Simulador<br/>gemelo.replay + gemelo.sim"]
    CAM["Fase 2: cámara IP"]
  end
  subgraph C2["2 · Adquisición (edge)"]
    EDGE["EdgePipeline<br/>detector de repeticiones, V/Q/K"]
  end
  subgraph C3["3 · Plataforma de datos"]
    BUS["Mosquitto<br/>gd/est1/#"]
    LAKE["Lago JSONL<br/>data/raw"]
    TS["TimescaleDB<br/>tag_values, events"]
  end
  subgraph C4["4 · Maqueta y modelos"]
    MAQ["maqueta.json · tags.json<br/>estacion.glb"]
    MOD["MOD-001 · MOD-002 · MOD-003<br/>instancia por atleta"]
    CAL["gemelo.calibrate<br/>día 1 → día 2"]
  end
  subgraph C5["5 · Servicios"]
    SES["Sesión: consejo seguir/parar,<br/>previsión, propuesta de carga, alertas"]
  end
  subgraph C6["6 · Interfaz"]
    UI["Panel de decisión :8000"]
    GRA["Grafana :3000"]
  end
  DS --> SIM --> EDGE
  CAM -.-> EDGE
  EDGE --> BUS
  BUS --> LAKE
  BUS --> TS
  BUS --> SES
  DS --> CAL --> MOD --> SES
  MAQ -.-> EDGE
  MAQ -.-> SES
  SES --> BUS
  SES --> UI
  TS --> GRA
  UI -- "carga, dolor, decisión" --> BUS
```

*Figura 1. Arquitectura del gemelo en las seis capas de la guía (ilustración 3.1). Fuente: elaboración propia.*

### 4.1 Componentes de hardware

| Código | Elemento | Especificación | Notas |
| --- | --- | --- | --- |
| HW-PC | Servidor del gemelo | Cualquier ordenador con Docker, 8 GB de RAM, 10 GB libres, sin GPU | Punto único de fallo aceptado |
| HW-CAM | Cámara IP (fase 2) | Móvil en trípode a 2–3 m, 1280×720, 30–60 fps | Hoy la sustituye el simulador |
| — | Activo físico | Barra olímpica de 20 kg y discos de inventario (`config/maqueta.json`) | Descrito en la maqueta, sin sensores propios |

### 4.2 Componentes de software

| Componente | Código | Tecnología | Responsabilidad | Requisitos |
| --- | --- | --- | --- | --- |
| Adaptador del conjunto público | `gemelo.dataset` | pandas, openpyxl | Leer `Dataset.xlsx`, comprobar SHA-256, construir días, series y repeticiones | REQ-0039 |
| Simulador | `gemelo.replay`, `gemelo.sim` | Python | Generar la trayectoria de la barra con la velocidad real de cada repetición y pasarla por el conector; reinyectar sesiones del lago; publicar el RIR real aparte | REQ-0052, REQ-0063 |
| Conector edge | `gemelo.vision.pipeline`, `reps` | Python (OpenCV en fase 2) | Detectar repeticiones y series, calcular velocidades, asignar Q y K, latido | REQ-0011 a REQ-0018 |
| Bus | Mosquitto 2 | MQTT 3.1.1/5 | Publicación-suscripción entre servicios, QoS 1 para eventos; usuarios y ACL por rol | PLA-02, REQ-0056 |
| Ingesta | `gemelo.ingest` | paho-mqtt, psycopg | Lago bruto antes de procesar; escritura en TimescaleDB con cola si la base cae; la cola se guarda en disco (`data/pendiente/`) y sobrevive a un reinicio de la ingesta | REQ-0020, REQ-0021, REQ-0023 |
| Historian | TimescaleDB (PostgreSQL 16) | SQL | Series temporales de tags y eventos; vistas para Grafana | REQ-0021, REQ-0022 |
| Calibración | `gemelo.calibrate` | numpy | Calibrar cada atleta con el día 1, elegir diseño en atletas de desarrollo, validar en atletas de prueba, generar informe | REQ-0030, REQ-0032, REQ-0039, REQ-0060 |
| Servicio de modelos | `gemelo.models.service`, `session` | FastAPI, SSE | Ejecutar los modelos en vivo y publicar consejo, previsión, propuesta y alertas; API; vigilancia de componentes, registro de incidencias y usuarios por rol | REQ-0024, REQ-0035, REQ-0036, REQ-0040 a REQ-0049, REQ-0050, REQ-0053, REQ-0056, REQ-0061, REQ-0062 |
| Panel de decisión | `models/static/index.html` | HTML y JavaScript sin dependencias | Mostrar al atleta qué hacer, por qué y con cuánta confianza; recoger carga, dolor, decisión y percepción; vista 3D; estado e incidencias | REQ-0044 a REQ-0048, REQ-0050, REQ-0064, REQ-0065 |
| Grafana | Grafana 11 | SQL sobre TimescaleDB | Históricos, RIR estimado frente al real, estado del sensor | REQ-0050 |
| Operación | Docker Compose, `scripts/`, GitHub Actions | | Despliegue con un comando, copias, pruebas en cada cambio | REQ-0051, REQ-0054, REQ-0055 |

### 4.3 Servicios de usuario y componentes que los prestan

| Servicio (CONOPS) | Componentes |
| --- | --- |
| OPE-01 Velocidad en directo | SW-SIM o HW-CAM → SW-EDGE → SW-BUS → SW-MOD → SW-UI |
| OPE-02 Consejo seguir/parar, previsión y propuesta de carga | SW-MOD (MOD-002, recomendador) con parámetros de SW-CAL → SW-UI |
| OPE-03 Explicación de la recomendación | SW-MOD → SW-UI |
| OPE-04 Alertas | SW-MOD (MOD-003) → SW-UI |
| OPE-05 Registro de la decisión | SW-UI → SW-BUS → SW-ING → SW-DB |
| OPE-06 «¿Qué pasa si…?» | SW-MOD (`POST /simulate`) → SW-UI |
| SEG-01, SEG-02 Seguimiento y 1RM | SW-CAL, SW-MOD (MOD-001), SW-DB, Grafana |
| ADI-01 Reproducción con la realidad | SW-SIM (tema `truth`) → SW-UI |
| MON-01, MON-02 Estado del gemelo y calidad | SW-EDGE (latido, Q/K), SW-MOD (vigilancia), SW-UI |

## 5. Concepto de ejecución

### 5.1 Flujo de una repetición

```mermaid
sequenceDiagram
  participant S as Simulador
  participant E as Conector edge
  participant B as Bus MQTT
  participant M as Sesión del gemelo
  participant U as Panel
  S->>B: input (carga de la serie, sin RIR)
  B->>M: input
  M->>B: advice rep 0 (previsión: repeticiones hasta el fallo, dónde parar)
  S->>E: muestras de posición (60/s)
  E->>B: rep (VMC, pico, recorrido, Q, K)
  B->>M: rep
  M->>M: MOD-003 (alertas) y MOD-002 (RIR)
  M->>B: advice (RIR estimado, seguir o parar)
  B->>U: advice (SSE)
  E->>B: set ended (10 s sin repeticiones)
  M->>M: factor de capacidad del día
  M->>B: recommendation (propuesta de carga)
  S->>B: truth (RIR real, solo para comparar)
```

*Figura 2. Secuencia de mensajes en una serie. Fuente: elaboración propia.*

Antes de la serie, al fijar la carga, el servicio publica la previsión: repeticiones esperadas hasta el fallo y
en cuál conviene parar (REQ-0062). Después, por cada repetición, el conector publica la velocidad con Q y K,
y la sesión aplica MOD-003 (alertas) y MOD-002 (RIR) y publica el consejo. Al cerrar la serie (10 s sin
repeticiones) actualiza el factor de capacidad del día y propone la carga siguiente. Solo entonces el simulador
publica el RIR real, en su propio tema.

### 5.2 Alertas

MOD-003 evalúa cada repetición y cada serie contra los modos de fallo de su ficha (repetición lenta, pérdida
excesiva, dolor, dato no válido). Las alertas del atleta van al panel en amarillo (aviso) o rojo (alarma). Las
del propio gemelo (sensor sin latido, bus o base de datos caídos) van al registro de incidencias y a los puntos
de estado, sin mezclarse con las del atleta. Una alarma de dolor o de dato no válido bloquea las subidas de
carga (REQ-0042).

### 5.3 Arranque y parada

`docker compose up -d` levanta el sistema en este orden: Mosquitto y TimescaleDB, con comprobación de salud;
después la ingesta y el servicio de modelos, que esperan a que estén sanos; después Grafana. El servicio de
modelos carga las instancias calibradas de `data/models/` al arrancar. `docker compose down` para todo sin
perder datos: el lago está en `./data` y la base de datos en un volumen. Antes de una parada planificada se
recomienda `scripts/backup.sh` ([R6] §5).

### 5.4 Sincronización

Ver 3.7. En ejecución, el panel marca el sensor como caído si no recibe latido en 12 s y muestra la deriva de
reloj medida en el estado de administración.

### 5.5 Actualizaciones

- **Modelos:** `docker compose run --rm calibrate` recalibra con el día 1 y revalida con el día 2 de los 46
  atletas, y reescribe `data/models/` e informe de validación. Los parámetros nuevos se revisan como un cambio
  más del repositorio (REQ-0039, SGD-02).
- **Software:** cada cambio pasa por las pruebas automáticas de GitHub Actions (pruebas unitarias, validación
  del fichero de Compose y construcción de imágenes) antes de llegar a `main` (REQ-0055). Las imágenes base se
  revisan cada trimestre ([R6], `10_Sostenimiento.md`).

### 5.6 Comunicaciones y degradación

| Fallo | Comportamiento |
| --- | --- |
| Se pierde el sensor | El conector reintenta cada 0,5 s, sigue enviando latidos con el sensor apagado y marca Q = 1; el recomendador ignora esa serie |
| Se cae el bus | Los clientes reconectan con espera de 1 a 10 s |
| Se cae la base de datos | La ingesta sigue escribiendo en el lago y guarda lo pendiente en `data/pendiente/`; lo vuelca al volver |
| Se reinicia el servicio de modelos | Recarga las instancias; la sesión en curso se puede reconstruir desde el lago |

## 6. Diseño de interfaces

El gemelo tiene dos sistemas externos: el activo, al que hoy representa el simulador y en la fase 2 la cámara
(ambos entran por el conector edge), y el conjunto público con el que se calibra por lotes. Las interfaces internas son los temas MQTT del bus, la API REST del servicio
de modelos, el flujo SSE hacia el panel y las consultas SQL de Grafana al historian.

| Interfaz | Tipo | Extremos | Especificación |
| --- | --- | --- | --- |
| IF-01 Activo → conector edge | Externa | Simulador (hoy) o cámara (fase 2) → SW-EDGE | [R3] §1, §3–6 |
| IF-02 Panel y API | Con las personas, HTTP REST + SSE, HTTP Basic | SW-MOD ↔ SW-UI | [R3] §5.3 |
| IF-03 Bus `gd/est1/*` | Interna, MQTT, JSON con envoltura común | Todos los servicios | [R3] §5.1–5.2 |
| IF-04 Conjunto público | Externa, por lotes, Excel con SHA-256 | DS-PUB → SW-CAL | [R3] §1, `data/publico/LEEME.md` |
| Historian (sin código IF) | Interna, SQL | SW-ING → SW-DB → Grafana | `infra/timescale/init.sql` |

## 7. Asignación de requisitos

Matriz requisitos → componentes. Cada uno de los 47 requisitos vigentes de [R2] está asignado al menos a
un componente; el sentido inverso (requisito → componente) figura en la última columna de cada fila de [R2], y la
prueba que lo verifica en `09_Verificacion.md`, lo que cierra la cadena capacidad → requisito → componente →
prueba. (F2) marca los requisitos de la fase 2.

<!-- generado:matriz -->
| Componente | Elemento | Requisitos asignados | N.º |
| --- | --- | --- | --- |
| DS-PUB | Conjunto de datos público | — (fuente de datos: el adaptador comprueba su SHA-256 antes de usarla) | 0 |
| HW-PC | Servidor del gemelo | REQ-0024 | 1 |
| HW-CAM | Cámara IP (fase 2) | REQ-0010 (F2) | 1 |
| SW-EDGE | Conector edge | REQ-0010 (F2), REQ-0011, REQ-0012, REQ-0013, REQ-0014, REQ-0015, REQ-0016, REQ-0017, REQ-0018 | 9 |
| SW-SIM | Simulador del activo | REQ-0018, REQ-0052, REQ-0063 | 3 |
| SW-CAL | Calibración y validación | REQ-0030, REQ-0032, REQ-0039, REQ-0060, REQ-0064 | 5 |
| SW-BUS | Bus MQTT | REQ-0056 | 1 |
| SW-ING | Ingesta | REQ-0020, REQ-0021, REQ-0023 | 3 |
| SW-LAGO | Lago de datos | REQ-0020 | 1 |
| SW-DB | Historian TimescaleDB | REQ-0021, REQ-0022, REQ-0047 | 3 |
| SW-MOD | Servicio de modelos | REQ-0030, REQ-0032, REQ-0034, REQ-0035, REQ-0036, REQ-0037, REQ-0038 (F2), REQ-0040, REQ-0041, REQ-0042, REQ-0043, REQ-0045, REQ-0047, REQ-0049, REQ-0060, REQ-0061, REQ-0062, REQ-0063, REQ-0066, REQ-0067 | 20 |
| SW-UI | Panel y Grafana | REQ-0043, REQ-0044, REQ-0045, REQ-0046, REQ-0048, REQ-0049, REQ-0050, REQ-0056, REQ-0064, REQ-0065 | 10 |
| SW-OPS | Orquestación y procedimientos | REQ-0024, REQ-0051, REQ-0053, REQ-0054, REQ-0055 | 5 |
<!-- /generado:matriz -->

## 8. Notas y acrónimos

| Término | Significado |
| --- | --- |
| ACL | Lista de control de acceso |
| API | Interfaz de programación de aplicaciones |
| COTS | Elemento comercial estándar |
| e1RM | 1RM estimado: carga máxima para una repetición |
| IHM | Interfaz humano-máquina |
| MQTT | Protocolo de mensajería publicación-suscripción |
| MVT | Umbral mínimo de velocidad: velocidad de la última repetición posible |
| NTP | Protocolo de sincronización horaria |
| QoS | Calidad de servicio de MQTT (0: como mucho una vez; 1: al menos una vez) |
| RIR | Repeticiones en reserva antes del fallo |
| SSE | Eventos enviados por el servidor (flujo HTTP unidireccional) |
| V/Q/K | Valor, calidad y coherencia de cada tag |
| VMC | Velocidad media concéntrica |

El glosario completo del proyecto está en el anexo A del CONOPS.
