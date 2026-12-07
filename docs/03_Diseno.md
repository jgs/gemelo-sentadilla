# Documento de diseño

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-SDD · versión 0.2 · 7 de diciembre de 2026

## 1. Objeto

Describe cómo se construye el gemelo que piden el CONOPS (`01_CONOPS.md`) y los requisitos (`02_Requisitos.md`):
componentes, flujo de datos, despliegue y decisiones de diseño con sus alternativas descartadas. Los mensajes se
especifican en `05_Interfaces.md`, la maqueta en `06_Maqueta.md` y los modelos en `07_Fichas_de_modelo.md`.

## 2. Arquitectura por capas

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

## 3. Componentes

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

## 4. Flujo de una repetición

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

## 5. Despliegue

Un único `docker-compose.yml` levanta Mosquitto, TimescaleDB, ingesta, servicio de modelos y Grafana, con
comprobaciones de salud y orden de arranque (guía 4.4.4). El simulador (`replay`) y la calibración (`calibrate`)
son servicios de un solo uso. Los servicios Python comparten un `Dockerfile`. Los datos persistentes viven en
`./data` (lago, modelos, conjunto público, copias) y en volúmenes de Docker (base de datos).

## 6. Decisiones de diseño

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
