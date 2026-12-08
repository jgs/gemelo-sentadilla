# Especificación de requisitos del sistema

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-SRS · versión 0.3 · 8 de diciembre de 2026

## 1. Alcance

Este documento recoge los requisitos del gemelo descrito en el CONOPS (GD-SQ-CONOPS v0.2). Cada requisito
deriva de una capacidad del CONOPS, se asigna a un componente del documento de diseño y se verifica con uno de
los cuatro métodos de la guía: Demostración (D), Test (T), Análisis (A) o Inspección (I).

Para redactarlos seguí unas reglas fijas: identificador `REQ-nnnn` único y nunca reutilizado; frase en futuro con
sujeto claro; un requisito por fila; valores pendientes marcados como `TBD`. Cada fila es una ficha con los campos del anexo 10.1 de la guía (identificador, enunciado, prioridad, origen, método y lugar de verificación, componente y estado: Propuesto, Aprobado, Verificado o Retirado, tomado de la matriz de verificación). Cada fila es una ficha con los campos
del anexo 10.1 de la guía: identificador, enunciado, prioridad, origen, método y lugar de verificación, componente
y estado (Propuesto, Aprobado, Verificado o Retirado, tomado de la matriz de verificación). Cuando un requisito deja
de aplicar, lo marco como Retirado y anoto el motivo, pero su identificador no vuelve a usarse. Los marcados como
Fase 2 solo aplican con la cámara en una sala real.

## 2. Documentos de referencia

- GD-SQ-CONOPS v0.2, `docs/01_CONOPS.md`.
- Jukic et al. (2024), *Physiological Reports* 12(5) e15955: conjunto de datos del activo (`data/publico/LEEME.md`).
- Guía para la construcción de un gemelo digital, UIE, capítulo 4 y anexo 10.1.

## 3. Componentes a los que se asignan los requisitos

| Código | Elemento de configuración | Tipo |
| --- | --- | --- |
| DS-PUB | Conjunto de datos público de Jukic et al. (2024) (`data/publico/Dataset.xlsx`) | Datos |
| HW-PC | Cualquier ordenador con Docker (servidor del gemelo) | Hardware |
| HW-CAM | Fase 2: móvil en trípode usado como cámara IP | Hardware |
| SW-EDGE | Conector edge y detector de repeticiones (`src/gemelo/vision`) | Software |
| SW-SIM | Simulador del activo (`src/gemelo/replay.py`, `src/gemelo/sim.py`) | Software |
| SW-CAL | Calibración y validación de modelos (`src/gemelo/calibrate.py`) | Software |
| SW-BUS | Bus MQTT Mosquitto (`infra/mosquitto`) | Software |
| SW-ING | Servicio de ingesta (`src/gemelo/ingest.py`) | Software |
| SW-LAGO | Lago de datos bruto (`data/raw`) | Software |
| SW-DB | TimescaleDB (`infra/timescale`) | Software |
| SW-MOD | Servicio de modelos y recomendador (`src/gemelo/models`) | Software |
| SW-UI | Panel Grafana y página de decisión (`infra/grafana`, `src/gemelo/models/static`) | Software |
| SW-OPS | Orquestación y procedimientos (`docker-compose.yml`, `scripts/`, `.github/workflows`) | Software |

## 4. Requisitos

En la columna de lugar de verificación, Dev es el entorno de desarrollo con el simulador; Val, el protocolo de
validación con el conjunto público (`docs/07_Validacion.md`); Lab, una sala con el activo real (fase 2), y Op,
el sistema desplegado en uso, sobre los registros que deja cada sesión. La prioridad es Imprescindible o Deseable.
Los requisitos que empiezan por «Fase 2.» solo se pueden verificar con la cámara y quedan aprobados hasta entonces.

### 4.1 Interfaces externas y adquisición

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0010 | Fase 2. El conector de visión leerá el vídeo de la cámara IP a un mínimo de 30 fps de forma continua durante toda la sesión. | Imprescindible | PLA-01 | T | Lab | SW-EDGE, HW-CAM | Aprobado |
| REQ-0011 | El conector de visión detectará automáticamente el inicio y el fin de la fase concéntrica de cada repetición sin intervención del usuario. | Imprescindible | PLA-01, OPE-01 | T | Dev | SW-EDGE | Verificado |
| REQ-0012 | El conector edge detectará al menos el 95 % de las repeticiones de una sesión, con no más de un 2 % de falsos positivos. | Imprescindible | OPE-01 | A | Val | SW-EDGE | Aprobado |
| REQ-0013 | El conector de visión publicará, por cada repetición, la velocidad media concéntrica, la velocidad pico, el desplazamiento vertical y la duración, en el plazo de 1 s desde el final de la repetición. | Imprescindible | OPE-01 | A | Dev | SW-EDGE | Verificado |
| REQ-0014 | Cada valor publicado incluirá marca temporal UTC en ISO 8601 con resolución de milisegundos, código de calidad Q y código de coherencia K. | Imprescindible | PLA-01, MON-02 | I, T | Dev | SW-EDGE | Verificado |
| REQ-0015 | El conector asignará Q = 1 cuando el sensor deje de entregar muestras durante más de 1 s o la tasa caiga por debajo de 20 por segundo. | Imprescindible | MON-02 | T | Dev | SW-EDGE | Verificado |
| REQ-0016 | El conector asignará los códigos K definidos en el catálogo de tags cuando la posición se pierda en más del 10 % de las muestras de la repetición o un valor salga de su rango físico. | Imprescindible | MON-02 | T | Dev | SW-EDGE | Verificado |
| REQ-0017 | El conector publicará un latido cada 5 s con el estado del sensor. | Imprescindible | MON-01 | D | Dev | SW-EDGE | Verificado |
| REQ-0018 | La velocidad media concéntrica medida por la cadena del gemelo diferirá de la del transductor del estudio en menos de 0,03 m/s (MAE) en el día 2 de los atletas de prueba. Fase 2: con cámara, menos de 0,05 m/s frente a una referencia. | Imprescindible | OPE-01 | A | Val | SW-EDGE, SW-SIM | Verificado |

### 4.2 Plataforma de datos

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0020 | El servicio de ingesta guardará en el lago todo mensaje recibido del bus, sin modificar, antes de cualquier procesado. | Imprescindible | PLA-03 | I, D | Dev | SW-ING, SW-LAGO | Verificado |
| REQ-0021 | El servicio de ingesta escribirá cada repetición, serie y evento en TimescaleDB en menos de 1 s desde su recepción. | Imprescindible | PLA-04 | D | Dev | SW-ING, SW-DB | Verificado |
| REQ-0022 | El sistema conservará el histórico completo de repeticiones durante al menos 12 meses. | Imprescindible | SEG-01 | A | Dev | SW-DB | Verificado |
| REQ-0023 | Si la base de datos no está disponible, el servicio de ingesta seguirá escribiendo en el lago y volcará lo pendiente al recuperarse. | Imprescindible | PLA-03 | D | Dev | SW-ING | Verificado |
| REQ-0024 | Todos los componentes usarán la hora del servidor sincronizada por NTP, con una deriva máxima de 100 ms. | Imprescindible | PLA-09 | A | Dev | HW-PC, SW-OPS | Verificado |

### 4.3 Modelos

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0030 | El modelo MOD-001 estimará la velocidad media de la primera repetición del día 2 a partir del día 1 con un MAE ≤ 0,05 m/s en los atletas de prueba. | Imprescindible | SEG-01 | A | Val | SW-MOD, SW-CAL | Verificado |
| REQ-0031 | ~~El modelo MOD-001 se recalibrará con las series de aproximación de cada sesión.~~ Retirado: los datos no tienen series de aproximación; lo sustituye REQ-0039. | Imprescindible | SEG-01 | — | — | SW-CAL | Retirado |
| REQ-0032 | El modelo MOD-002 estimará el RIR tras cada repetición con un error absoluto medio ≤ 2 repeticiones en las repeticiones con RIR real ≤ 4 del día 2 de los atletas de prueba (referencia: modelos individuales de Jukic et al., 2024). | Imprescindible | OPE-02 | A | Val | SW-MOD, SW-CAL | Verificado |
| REQ-0033 | ~~El modelo MOD-002 tendrá en cuenta el descanso previo con al menos los valores 2, 3 y 4 minutos.~~ Retirado: los datos tienen descansos fijos de 10 min y el efecto del descanso no se puede estimar. | Deseable | OPE-02 | — | — | SW-MOD | Retirado |
| REQ-0034 | El modelo MOD-003 clasificará cada repetición y serie según los modos de fallo de su ficha (repetición lenta, pérdida excesiva, desvío de trayectoria, dolor, dato no válido). | Imprescindible | OPE-04 | T | Dev | SW-MOD | Verificado |
| REQ-0035 | Cada modelo expondrá por API sus entradas, salidas, parámetros calibrados y rango validado. | Imprescindible | PLA-05 | I, T | Dev | SW-MOD | Verificado |
| REQ-0036 | Cada modelo indicará si una consulta cae fuera de su rango validado y, en ese caso, el recomendador no propondrá esa carga. | Imprescindible | OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0037 | El sistema estimará el 1RM del día a partir del perfil carga–velocidad con un error ≤ 5 % respecto al 1RM medido en el estudio. | Deseable | SEG-02 | A | Val | SW-MOD | Aprobado |
| REQ-0038 | Fase 2. El modelo MOD-003 marcará como desvío de trayectoria una repetición cuyo desplazamiento horizontal máximo supere en más de 3 cm (TBD) la media del atleta. | Deseable | SEG-03 | T | Dev | SW-MOD | Aprobado |
| REQ-0039 | El sistema calibrará la instancia de cada atleta (MOD-001 y MOD-002) con una sesión de series hasta el fallo a al menos dos cargas, con un único comando, y guardará sus parámetros versionados. | Imprescindible | SEG-01, SGD-02 | D | Dev | SW-CAL | Verificado |
| REQ-0060 | El consejo de parar llegará con RIR real entre 1 y 3 en más series que la regla de pérdida de velocidad del 20 %, en el día 2 de los atletas de prueba. | Imprescindible | OPE-02 | A | Val | SW-MOD, SW-CAL | Verificado |

### 4.4 Servicios e interfaz

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0040 | El recomendador emitirá la recomendación de carga para la serie siguiente en menos de 5 s desde el cierre de la serie. | Imprescindible | OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0041 | El recomendador no propondrá subir la carga más de 5 kg respecto a la serie anterior. | Imprescindible | OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0042 | El recomendador no propondrá subir carga si el atleta ha marcado dolor, la serie anterior tuvo una repetición bajo el umbral mínimo de velocidad o algún dato de la serie tiene Q ≠ 0 o K ≠ 0. | Imprescindible | OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0043 | Cada recomendación incluirá las repeticiones previstas hasta el fallo, la reserva esperada, el rendimiento del día respecto a la calibración y la serie en que se basa. | Imprescindible | OPE-03 | I | Dev | SW-MOD, SW-UI | Verificado |
| REQ-0061 | El servicio publicará tras cada repetición el RIR estimado y el consejo «seguir» o «parar» en menos de 1 s desde que recibe la repetición. | Imprescindible | OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0062 | Al fijar la carga de una serie, el servicio publicará las repeticiones previstas hasta el fallo y la repetición en la que se aconseja parar. | Imprescindible | OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0063 | El gemelo no recibirá en ningún mensaje de entrada el RIR real de los datos; el simulador lo publicará solo al cerrar la serie y en un tema propio. | Imprescindible | OPE-02, ADI-01 | T | Dev | SW-SIM, SW-MOD | Verificado |
| REQ-0064 | El panel mostrará junto al consejo el error medio de RIR de ese atleta en su día de validación y avisará con sonido y voz, desactivables, al pasar a «parar». | Imprescindible | OPE-02, OPE-03 | D | Dev | SW-UI, SW-CAL | Verificado |
| REQ-0065 | Al cerrar cada serie, el panel pedirá al atleta en qué repetición habría parado antes de mostrar la realidad, y comparará su percepción, el consejo y el RIR real. | Deseable | OPE-05, ADI-01 | D | Dev | SW-UI | Verificado |
| REQ-0044 | El panel mostrará cada repetición en menos de 2 s desde su final. | Imprescindible | OPE-01 | D | Dev | SW-UI | Verificado |
| REQ-0045 | El sistema generará una alerta visible en el panel en menos de 2 s cuando una repetición caiga bajo el umbral mínimo de velocidad o la pérdida de la serie supere el 20 %. | Imprescindible | OPE-04 | D | Dev | SW-MOD, SW-UI | Verificado |
| REQ-0046 | El panel permitirá al atleta fijar la carga, marcar dolor (sí/no) y registrar su decisión en no más de dos toques cada una. | Imprescindible | OPE-05 | D | Dev | SW-UI | Verificado |
| REQ-0047 | El sistema registrará para cada serie la recomendación, la decisión tomada (seguir, ajustar, anular) y el resultado observado. | Imprescindible | OPE-05 | I | Op | SW-MOD, SW-DB | Verificado |
| REQ-0048 | El panel mostrará la barra con los discos cargados en 3D a partir de la configuración de la maqueta. | Deseable | OPE-01 | D | Dev | SW-UI | Verificado |
| REQ-0049 | El sistema permitirá consultar, para una carga cualquiera, las repeticiones previstas hasta el fallo y la repetición en que se aconsejaría parar, sin registrarlo como serie. | Deseable | OPE-06 | D | Dev | SW-MOD, SW-UI | Verificado |

### 4.5 Monitorización, despliegue y sostenimiento

| ID | Requisito | Prioridad | Origen | Verif. | Lugar | Componente | Estado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-0050 | El panel de administración mostrará el estado del sensor, el bus, la base de datos y el servicio de modelos, con antigüedad del último latido. | Imprescindible | MON-01 | D | Dev | SW-UI | Verificado |
| REQ-0051 | El sistema completo se levantará con un único comando de orquestación en una máquina distinta a la de desarrollo, y la calibración con otro. | Imprescindible | PLA-07 | D | Dev | SW-OPS | Verificado |
| REQ-0052 | El simulador publicará cualquier día de cualquier atleta del conjunto público, o una sesión grabada, por el mismo bus y con el mismo formato que el conector edge, a velocidad real o acelerada. | Imprescindible | PLA-06, ADI-01 | T | Dev | SW-SIM | Verificado |
| REQ-0053 | El sistema registrará sus incidencias (pérdida del sensor, caída de servicio) en un log centralizado con marca temporal. | Imprescindible | SGD-01 | T | Dev | SW-OPS | Verificado |
| REQ-0054 | Existirá un procedimiento de copia y restauración de la base de datos y del lago, probado al menos una vez. | Imprescindible | SGD-03 | D | Dev | SW-OPS | Verificado |
| REQ-0055 | Las pruebas automáticas se ejecutarán en cada cambio del repositorio sin necesitar el conjunto de datos y deberán pasar antes de etiquetar una versión. | Imprescindible | SGD-04 | I, D | Dev | SW-OPS | Verificado |
| REQ-0066 | Una repetición con dato no fiable (Q ≠ 0 o K ≠ 0) no se usará para estimar el RIR, pero contará como hecha: el consejo seguirá llegando en las repeticiones siguientes de la serie sin retrasarse por ella. | Imprescindible | MON-02, OPE-02 | T | Dev | SW-MOD | Verificado |
| REQ-0067 | El servicio comparará, al conocerse el RIR real de una serie, el RIR estimado en vivo con el real y registrará una incidencia «MOD-002 fuera de tolerancia» si el error medio de las últimas 3 series supera 2 repeticiones (REQ-0032), y otra al volver dentro. | Imprescindible | SGD-02 | T | Dev | SW-MOD | Verificado |
| REQ-0056 | El bus y el panel exigirán usuario y contraseña, con roles operador, administrador y observador. | Deseable | PLA-08 | T | Dev | SW-BUS, SW-UI | Verificado |

En total hay 49 identificadores. Quedan 47 vigentes tras retirar 2; de ellos, 45 se verifican en esta fase (40
imprescindibles y 5 deseables) y 2 esperan a la fase 2 con cámara.

Supero los 40 requisitos orientativos de la guía porque dividí los requisitos compuestos de la primera versión en
requisitos atómicos, uno por condición verificable (guía, 4.3). Por ejemplo, el consejo, la previsión y la carga
de OPE-02 son REQ-0041, REQ-0061 y REQ-0040, cada uno con su prueba. Fusionarlos bajaría el número, pero un mismo
requisito tendría partes que cumplen y partes que no. Ninguno es redundante: cada uno tiene su propia evidencia
en la matriz.

## 5. Requisitos de calificación

El método de cada requisito figura en su fila. Los de análisis (A) se verifican con los datos del informe de
validación de modelos (`docs/07_Validacion.md`, generado por `python -m gemelo.calibrate`) y con las fichas de
modelo (`docs/07_Fichas_de_modelo.md`); los de test (T), con las pruebas automáticas de `tests/` o con pruebas
manuales registradas en la matriz de verificación (`docs/09_Verificacion.md`).

## 6. Trazabilidad hacia el CONOPS

| Capacidad | Requisitos |
| --- | --- |
| OPE-01 | REQ-0011, REQ-0012, REQ-0013, REQ-0018, REQ-0044, REQ-0048 |
| OPE-02 | REQ-0032, REQ-0036, REQ-0040, REQ-0041, REQ-0042, REQ-0060, REQ-0061, REQ-0062, REQ-0063, REQ-0064, REQ-0066 |
| OPE-03 | REQ-0043, REQ-0064 |
| OPE-04 | REQ-0034, REQ-0045 |
| OPE-05 | REQ-0046, REQ-0047, REQ-0065 |
| OPE-06 | REQ-0049 |
| SEG-01 | REQ-0022, REQ-0030, REQ-0039 |
| SEG-02 | REQ-0037 |
| SEG-03 | REQ-0038 |
| ADI-01 | REQ-0052, REQ-0063, REQ-0065 |
| MON-01 | REQ-0017, REQ-0050 |
| MON-02 | REQ-0014, REQ-0015, REQ-0016, REQ-0066 |
| PLA-01 | REQ-0010, REQ-0011, REQ-0014 |
| PLA-03 | REQ-0020, REQ-0023 |
| PLA-04 | REQ-0021 |
| PLA-05 | REQ-0035 |
| PLA-06 | REQ-0052 |
| PLA-07 | REQ-0051 |
| PLA-08 | REQ-0056 |
| PLA-09 | REQ-0024 |
| SGD-01 | REQ-0053 |
| SGD-02 | REQ-0039, REQ-0067; plan de sostenimiento (`docs/10_Sostenimiento.md`) |
| SGD-03 | REQ-0054 |
| SGD-04 | REQ-0055 |

PLA-02 (bus MQTT) no tiene requisito propio porque es una decisión de diseño; se verifica por inspección del
documento de diseño.

## 7. Acrónimos

D: demostración · T: test · A: análisis · I: inspección · MAE: error absoluto medio · TBD: pendiente de definir.
