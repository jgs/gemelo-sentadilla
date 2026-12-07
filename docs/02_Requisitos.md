# Especificación de requisitos del sistema

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-SRS · versión 0.1 · 7 de diciembre de 2026

## 1. Alcance

Este documento recoge los requisitos del gemelo descrito en el CONOPS (GD-SQ-CONOPS v0.1). Cada requisito
deriva de una capacidad del CONOPS, se asigna a un componente del documento de diseño y se verifica con uno de
los cuatro métodos de la guía: Demostración (D), Test (T), Análisis (A) o Inspección (I).

Reglas de redacción: identificador `REQ-nnnn` único y nunca reutilizado; frase en futuro con sujeto claro;
un requisito por fila; valores pendientes marcados como `TBD`.

## 2. Documentos de referencia

- GD-SQ-CONOPS v0.1, `docs/01_CONOPS.md`.
- Guía para la construcción de un gemelo digital, UIE, capítulo 4 y anexo 10.1.

## 3. Componentes a los que se asignan los requisitos

| Código | Elemento de configuración | Tipo |
| --- | --- | --- |
| HW-CAM | Móvil en trípode usado como cámara IP | Hardware |
| HW-EDGE | Portátil (nodo *edge* y servidor) | Hardware |
| HW-REF | Segundo móvil con phyphox (solo validación) | Hardware |
| SW-EDGE | Conector de visión en vivo (`services/edge_vision`) | Software |
| SW-BUS | Bus MQTT Mosquitto (`infra/mosquitto`) | Software |
| SW-ING | Servicio de ingesta (`services/ingest`) | Software |
| SW-LAGO | Lago de datos bruto (`data/raw`) | Software |
| SW-DB | TimescaleDB (`infra/timescale`) | Software |
| SW-MOD | Servicio de modelos y recomendador (`services/models`) | Software |
| SW-UI | Panel Grafana y página de decisión (`infra/grafana`, `services/models/app/static`) | Software |
| SW-REP | Simulador del activo por réplica (`services/replay`) | Software |
| SW-OPS | Orquestación y procedimientos (`docker-compose.yml`, `scripts/`) | Software |

## 4. Requisitos

Lugar de verificación: **Dev** = entorno de desarrollo con réplica; **Lab** = sala con el activo real;
**Op** = durante las sesiones reales de entrenamiento.

### 4.1 Interfaces externas y adquisición

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-0010 | El conector de visión leerá el vídeo de la cámara IP a un mínimo de 30 fps de forma continua durante toda la sesión. | Imprescindible | PLA-01 | T | Lab | SW-EDGE, HW-CAM |
| REQ-0011 | El conector de visión detectará automáticamente el inicio y el fin de la fase concéntrica de cada repetición sin intervención del usuario. | Imprescindible | PLA-01, OPE-01 | T | Lab | SW-EDGE |
| REQ-0012 | El conector de visión detectará al menos el 95 % de las repeticiones ejecutadas en una sesión, con no más de un 2 % de falsos positivos. | Imprescindible | OPE-01 | A | Op | SW-EDGE |
| REQ-0013 | El conector de visión publicará, por cada repetición, la velocidad media concéntrica, la velocidad pico, el desplazamiento vertical y la duración, en el plazo de 1 s desde el final de la repetición. | Imprescindible | OPE-01 | T | Lab | SW-EDGE |
| REQ-0014 | Cada valor publicado incluirá marca temporal UTC en ISO 8601 con resolución de milisegundos, código de calidad Q y código de coherencia K. | Imprescindible | PLA-01, MON-02 | I | Dev | SW-EDGE |
| REQ-0015 | El conector asignará Q = 1 cuando la cámara deje de entregar fotogramas durante más de 1 s o la tasa caiga por debajo de 20 fps. | Imprescindible | MON-02 | T | Dev | SW-EDGE |
| REQ-0016 | El conector asignará los códigos K definidos en el catálogo de tags cuando el marcador se pierda en más del 10 % de los fotogramas de la repetición o un valor salga de su rango físico. | Imprescindible | MON-02 | T | Dev | SW-EDGE |
| REQ-0017 | El conector publicará un latido cada 5 s con el estado de la cámara. | Imprescindible | MON-01 | T | Dev | SW-EDGE |
| REQ-0018 | La velocidad media concéntrica medida por visión diferirá de la medida de referencia en menos de 0,05 m/s (MAE) en al menos 30 repeticiones de prueba. | Imprescindible | OPE-01 | A | Lab | SW-EDGE, HW-REF |

### 4.2 Plataforma de datos

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-0020 | El servicio de ingesta guardará en el lago todo mensaje recibido del bus, sin modificar, antes de cualquier procesado. | Imprescindible | PLA-03 | I | Dev | SW-ING, SW-LAGO |
| REQ-0021 | El servicio de ingesta escribirá cada repetición, serie y evento en TimescaleDB en menos de 1 s desde su recepción. | Imprescindible | PLA-04 | T | Dev | SW-ING, SW-DB |
| REQ-0022 | El sistema conservará el histórico completo de repeticiones durante al menos 12 meses. | Imprescindible | SEG-01 | A | Dev | SW-DB |
| REQ-0023 | Si la base de datos no está disponible, el servicio de ingesta seguirá escribiendo en el lago y volcará lo pendiente al recuperarse. | Imprescindible | PLA-03 | D | Dev | SW-ING |
| REQ-0024 | Todos los componentes usarán la hora del portátil sincronizada por NTP, con una deriva máxima de 100 ms. | Imprescindible | PLA-09 | I | Lab | HW-EDGE, SW-OPS |

### 4.3 Modelos

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-0030 | El modelo MOD-001 estimará la velocidad media de la primera repetición para cualquier carga entre el 50 % y el 95 % de 1RM con un MAE ≤ 0,05 m/s en sesiones no usadas para calibrar. | Imprescindible | OPE-02, SEG-01 | A | Op | SW-MOD |
| REQ-0031 | El modelo MOD-001 se recalibrará automáticamente con las series de aproximación de cada sesión. | Imprescindible | SEG-01 | T | Dev | SW-MOD |
| REQ-0032 | El modelo MOD-002 estimará la pérdida de velocidad de la serie siguiente con un error absoluto ≤ 5 puntos porcentuales en al menos el 80 % de las series de validación. | Imprescindible | OPE-02 | A | Op | SW-MOD |
| REQ-0033 | El modelo MOD-002 tendrá en cuenta el descanso previo con al menos los valores 2, 3 y 4 minutos. | Imprescindible | OPE-02, OPE-06 | I | Dev | SW-MOD |
| REQ-0034 | El modelo MOD-003 clasificará cada repetición y serie según los modos de fallo de su ficha (repetición lenta, pérdida excesiva, desvío de trayectoria, dolor, dato no válido). | Imprescindible | OPE-04 | T | Dev | SW-MOD |
| REQ-0035 | Cada modelo expondrá por API sus entradas, salidas, parámetros calibrados y rango validado. | Imprescindible | PLA-05 | I | Dev | SW-MOD |
| REQ-0036 | Cada modelo indicará si una consulta cae fuera de su rango validado y, en ese caso, el recomendador no emitirá recomendación de subir carga. | Imprescindible | OPE-02 | T | Dev | SW-MOD |
| REQ-0037 | El sistema estimará el 1RM del día con un error ≤ 5 % respecto a un test de 1RM real. | Deseable | SEG-02 | A | Lab | SW-MOD |
| REQ-0038 | El modelo MOD-003 marcará como desvío de trayectoria una repetición cuyo desplazamiento horizontal máximo supere en más de 3 cm (TBD) la media del atleta en esa carga. | Deseable | SEG-03 | T | Dev | SW-MOD |

### 4.4 Servicios e interfaz

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-0040 | El recomendador emitirá una recomendación de carga y descanso en menos de 5 s desde la última repetición de la serie. | Imprescindible | OPE-02 | T | Lab | SW-MOD |
| REQ-0041 | El recomendador limitará cualquier cambio de carga a ±5 kg por serie. | Imprescindible | OPE-02 | T | Dev | SW-MOD |
| REQ-0042 | El recomendador no propondrá subir carga si el atleta ha marcado dolor, la serie anterior tuvo una repetición bajo el umbral mínimo de velocidad o algún dato de la serie tiene Q ≠ 0 o K ≠ 0. | Imprescindible | OPE-02 | T | Dev | SW-MOD |
| REQ-0043 | Cada recomendación incluirá la velocidad prevista, la pérdida prevista, el riesgo de fallo y las series en que se basa. | Imprescindible | OPE-03 | I | Dev | SW-MOD, SW-UI |
| REQ-0044 | El panel mostrará cada repetición en menos de 2 s desde su final. | Imprescindible | OPE-01 | T | Lab | SW-UI |
| REQ-0045 | El sistema generará una alerta visible en el panel en menos de 2 s cuando una repetición caiga bajo el umbral mínimo de velocidad o la pérdida de la serie supere el 20 %. | Imprescindible | OPE-04 | T | Lab | SW-MOD, SW-UI |
| REQ-0046 | El panel permitirá al atleta introducir RPE (1–10) y dolor (sí/no) tras cada serie en no más de dos toques. | Imprescindible | OPE-05 | D | Lab | SW-UI |
| REQ-0047 | El sistema registrará para cada serie la recomendación, la decisión tomada (seguir, ajustar, anular) y el resultado observado. | Imprescindible | OPE-05 | I | Op | SW-MOD, SW-DB |
| REQ-0048 | El panel mostrará la barra con los discos cargados en 3D a partir de la configuración de la maqueta. | Deseable | OPE-01 | D | Dev | SW-UI |
| REQ-0049 | El sistema permitirá simular una opción de carga y descanso y mostrar su predicción sin registrarla como serie. | Deseable | OPE-06 | D | Dev | SW-MOD, SW-UI |

### 4.5 Monitorización, despliegue y sostenimiento

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-0050 | El panel de administración mostrará el estado de la cámara, el bus, la base de datos y el servicio de modelos, con antigüedad del último latido. | Imprescindible | MON-01 | D | Dev | SW-UI |
| REQ-0051 | El sistema completo se levantará con un único comando de orquestación en una máquina distinta a la de desarrollo. | Imprescindible | PLA-07 | D | Dev | SW-OPS |
| REQ-0052 | El simulador de réplica publicará una sesión grabada por el mismo bus y con el mismo formato que el conector de visión, a velocidad real o acelerada. | Imprescindible | PLA-06, ADI-01 | T | Dev | SW-REP |
| REQ-0053 | El sistema registrará sus incidencias (pérdida de cámara, caída de servicio) en un log centralizado con marca temporal. | Imprescindible | SGD-01 | I | Dev | SW-OPS |
| REQ-0054 | Existirá un procedimiento de copia y restauración de la base de datos y del lago, probado al menos una vez. | Imprescindible | SGD-03 | D | Dev | SW-OPS |
| REQ-0055 | Las pruebas automáticas se ejecutarán en cada cambio del repositorio y deberán pasar antes de etiquetar una versión. | Imprescindible | SGD-04 | I | Dev | SW-OPS |
| REQ-0056 | El bus y el panel exigirán usuario y contraseña, con roles operador, administrador y observador. | Deseable | PLA-08 | T | Dev | SW-BUS, SW-UI |

Total: 40 requisitos (35 imprescindibles, 5 deseables).

## 5. Requisitos de calificación

El método de cada requisito está en su fila. Los requisitos A se verifican con los datos del informe de
validación de modelos (`docs/07_Fichas_de_modelo.md`); los T con pruebas automáticas en `tests/` o pruebas
manuales registradas en la matriz de verificación (`docs/09_Verificacion.md`).

## 6. Trazabilidad hacia el CONOPS

| Capacidad | Requisitos |
| --- | --- |
| OPE-01 | REQ-0011, 0012, 0013, 0018, 0044, 0048 |
| OPE-02 | REQ-0030, 0032, 0033, 0036, 0040, 0041, 0042 |
| OPE-03 | REQ-0043 |
| OPE-04 | REQ-0034, 0045 |
| OPE-05 | REQ-0046, 0047 |
| OPE-06 | REQ-0033, 0049 |
| SEG-01 | REQ-0022, 0030, 0031 |
| SEG-02 | REQ-0037 |
| SEG-03 | REQ-0038 |
| ADI-01 | REQ-0052 |
| MON-01 | REQ-0017, 0050 |
| MON-02 | REQ-0014, 0015, 0016 |
| PLA-01 | REQ-0010, 0011, 0014 |
| PLA-03 | REQ-0020, 0023 |
| PLA-04 | REQ-0021 |
| PLA-05 | REQ-0035 |
| PLA-06 | REQ-0052 |
| PLA-07 | REQ-0051 |
| PLA-08 | REQ-0056 |
| PLA-09 | REQ-0024 |
| SGD-01 | REQ-0053 |
| SGD-02 | Plan de sostenimiento (`docs/10_Sostenimiento.md`) |
| SGD-03 | REQ-0054 |
| SGD-04 | REQ-0055 |

PLA-02 (bus MQTT) es una decisión de diseño y se verifica por inspección del documento de diseño.

## 7. Acrónimos

D: demostración · T: test · A: análisis · I: inspección · MAE: error absoluto medio · TBD: pendiente de definir.
