# Fichas de modelo

Documento GD-SQ-MOD · versión 0.3 · 8 de diciembre de 2026

Cada modelo tiene una instancia por atleta (`data/models/athletes/<ID>.json`), calibrada con su día 1 por
`python -m gemelo.calibrate`. Los modelos se ejecutan como procesos de backend, solo en el servicio de modelos, y
se guardan versionados en el repositorio; el usuario no puede modificarlos (guía 4.7.4). Las cifras de validación
salen de `docs/07_Validacion.md`, que se genera automáticamente, y se refieren a los 23 atletas de prueba (día 2,
no usado para calibrar).

Cada ficha sigue los campos de la plantilla del anexo 10.3 de la guía, en su orden (identificador y versión,
nivel, propósito y servicio, tipo, entradas, salidas, lógica, rangos, calibración, validación, ejecución y
revalidación). Al final de cada una he añadido sus limitaciones.

## Jerarquía de modelos

Los modelos no son independientes: cada uno usa lo que calcula el de debajo, y el diagnóstico vigila a todos.
El nivel sigue la jerarquía de la guía (4.7.2): 1 es el activo completo, 2 el sistema atleta–barra y 3 un
equipo o una parte de él. No hay que confundirlo con el nivel de madurez del gemelo (0–5), que es otra escala.

| Nivel | Modelo | Usa | Lo usan |
| --- | --- | --- | --- |
| Medida (no es un modelo) | Conector edge (detector de repeticiones) | Posición de la barra | Todos: velocidad media de cada repetición con Q y K |
| 3, rendimiento | MOD-001 · perfil carga–velocidad | Primera repetición de cada serie | 1RM del día (cabecera del panel); su MVT da el umbral de REP_LENTA de MOD-003 |
| 2, comportamiento | MOD-002 · RIR | Velocidades fiables de la serie, carga relativa, factor de capacidad del día | Consejo seguir/parar, previsión, recomendador |
| 1, prescripción | Recomendador de carga | Capacidad de MOD-002 y alertas de MOD-003 | La persona, que decide (lazo de retorno) |
| 3, diagnóstico | MOD-003 · modos de fallo | Q y K del conector, MVT del atleta, pérdida de velocidad, dolor | Bloquea subidas del recomendador; alertas en el panel |
| Vigilancia (no es un modelo) | Salud de MOD-002 (`gemelo/models/salud.py`) | RIR estimado en vivo frente al real, al cerrar la serie | Incidencia «fuera de tolerancia» → revalidar (plan de sostenimiento, §2) |

Cada modelo se puede consultar por separado como servicio sin estado (`POST /mod001/predict`,
`/mod002/predict`, `/mod003/check`, `GET /models` y `/models/health`; `05_Interfaces.md`, 5.3), sin pasar por la
sesión ni por el bus, así que otro sistema podría reutilizarlos sin el panel.

## MOD-002 · Repeticiones en reserva a partir de la velocidad

| Campo | Contenido |
| --- | --- |
| Identificador y versión | MOD-002 v0.2 (parámetros de diseño w = 0,5 y margen = 1,0; instancias calibradas el 2026-12-07) |
| Nivel | Nivel 2, modelo de comportamiento del sistema atleta–barra |
| Propósito y servicio | Responde a «tras esta repetición, ¿cuántas repeticiones le quedan al atleta antes del fallo?». Da soporte a OPE-02 (consejo seguir/parar y previsión antes de la serie), OPE-03 (explicación) y al recomendador de carga |
| Tipo | Híbrido basado en datos: regresión lineal individual velocidad–RIR más una curva de capacidad interpolada |
| Entradas | Parámetros (constantes por atleta): a0, a1 (m/s), b0, b1 (m/s por repetición), MVT (m/s), curva N(p) de repeticiones hasta el fallo, 1RM de calibración (kg); w y margen (diseño). Variables (tags): `BAR1.set.load` (kg), de la que sale la carga relativa p = carga / 1RM; `BAR1.rep.vmean` (m/s) de cada repetición, solo con Q = 0 y K = 0; factor de capacidad del día f (adimensional, interno) |
| Salidas | RIR estimado (repeticiones) en `GD.BAR1.rir.estimate`; consejo «seguir» o «parar» en `GD.BAR1.advice`; repeticiones previstas hasta el fallo al fijar la carga en `GD.BAR1.capacity.forecast`. Se publican en `gd/est1/advice` |
| Lógica de operación | Estados de la serie: sin carga → previsión (al fijar la carga: N(p)·f y repetición en que parar) → en serie (tras cada repetición: RIR = w·RIR_v + (1 − w)·max(0, N(p)·f − i), con RIR_v obtenido al invertir MV = a0 + a1·p + (b0 + b1·p)·RIR con la media de las dos últimas repeticiones fiables; consejo «parar» si RIR ≤ objetivo 2 + margen 1) → serie cerrada (10 s sin repeticiones: f = 0,5·f + 0,5·hechas/previstas, salvo si se paró por el consejo). Una repetición con Q ≠ 0 o K ≠ 0 no entra en RIR_v, pero cuenta como hecha en i (REQ-0066) |
| Rangos | Validado: carga relativa dentro del rango calibrado del atleta ± 5 puntos (≈ 65–95 % de 1RM). Nominal: 80–90 % de 1RM, la zona en la que se espera que entrene el usuario y en la que el consejo llegó a tiempo en el 70 % de las series de prueba. Aviso: carga en la zona de confianza baja (≈ 70 % de 1RM, con un 52 % de aciertos); el panel lo indica y recomienda parar si no sale otra. Alarma: carga fuera del rango validado (el servicio lo marca con `in_validated_range = false` y el recomendador no propone esa carga, REQ-0036) o error medio en uso > 2 repeticiones en las 3 últimas series (incidencia «MOD-002 fuera de tolerancia», REQ-0067) |
| Calibración | Día 1 de cada atleta: series hasta el fallo al 90, 80 y 70 % de 1RM (puntos de carga repartidos por el rango). Mínimos cuadrados ordinarios. Parámetros de diseño (w ∈ {0; 0,25; 0,5; 0,75; 1}, margen ∈ {−0,5; 0; 0,5; 1}) elegidos por rejilla en los 23 atletas de desarrollo. Mediana (p10–p90) de los 46: a0 0,47 (0,23–0,90), a1 −0,19 (−0,65–0,12), b0 −0,03 (−0,09–0,03), b1 0,07 (0,00–0,16), MVT 0,31 m/s (0,25–0,36), residuo 0,031 m/s |
| Validación | Día 2 de los 23 atletas de prueba (no usado para calibrar ni para elegir el diseño). Error absoluto medio de RIR con RIR real ≤ 4: 1,21 repeticiones (REQ-0032, límite 2: cumple). Paradas con RIR real 1–3: 64 % (IC 95 %: 52–74 %), frente al 38 % de la regla del 20 % de pérdida (REQ-0060: cumple); con la cadena completa en vivo, 61 % |
| Ejecución | Tiempo real, por repetición, en el servicio de modelos (FastAPI); consejo publicado en menos de 1 s (REQ-0061). Cálculo algebraico en CPU, sin GPU. También como servicio sin estado: `POST /mod002/predict` |
| Revalidación | Al cambiar el código del modelo o del detector (`docker compose run --rm calibrate` regenera la validación); al abrirse la incidencia de REQ-0067; con un atleta propio, cada 4 semanas y tras cambios de técnica, equipamiento o peso corporal superiores al 3 % (SGD-02); y si el factor de capacidad se aleja más de un 20 % de 1 durante 3 sesiones seguidas (`10_Sostenimiento.md`, apartado 2) |
| Limitaciones | Funciona peor al 70 % de 1RM, donde la velocidad cae poco hasta muy cerca del fallo. No representa el efecto del descanso ni del orden de las cargas, que en los datos son fijos. Frente a «solo velocidad» (w = 1, 65 %) la diferencia no es significativa; mantuve la mezcla porque con ella se puede prever antes de empezar la serie. Referencia: Jukic et al. (2024), que usan un modelo por carga; aquí elegí un único modelo con p como variable para poder interpolar entre cargas |

## MOD-001 · Perfil carga–velocidad

| Campo | Contenido |
| --- | --- |
| Identificador y versión | MOD-001 v0.2 (la v0.1 extrapolaba la recta carga–velocidad hasta la MVT y se retiró por un error del 14 %) |
| Nivel | Nivel 3, modelo de comportamiento de equipo (rendimiento del atleta con la barra) |
| Propósito y servicio | Responde a «¿a qué velocidad se moverá la primera repetición con esta carga?» y «¿cuál es el 1RM de hoy?». Da soporte a SEG-01 y SEG-02 (seguimiento y 1RM del día) y aporta la MVT que usa MOD-003 |
| Tipo | Analítico: regresión lineal ponderada carga–velocidad y relación individual velocidad–%1RM |
| Entradas | Parámetros: recta v = a + b·carga (a en m/s, b en m/s por kg), relación v = c + e·%1RM, rango de cargas calibrado (kg), desviación residual (m/s), MVT (m/s). Variables (tags): `BAR1.set.load` (kg) y `BAR1.rep.vmean` (m/s) de la primera repetición de cada serie, solo con Q = 0 y K = 0 |
| Salidas | Velocidad media prevista de la primera repetición (m/s), en la previsión de la serie y en `POST /mod001/predict`; 1RM estimado del día (kg), en la cabecera del panel y en el estado de la sesión (`GET /state`) |
| Lógica de operación | Al fijar la carga, predice la velocidad. Al cerrar cada serie, cada serie de hoy da carga / %1RM(v) y el 1RM del día es la media. Sin series válidas hoy no hay 1RM del día. Si los datos de calibración no dan pendiente negativa, el modelo queda «no disponible» y el servicio lo indica |
| Rangos | Validado: cargas calibradas ± 5 % (`in_validated_range`). Nominal: dentro del rango de cargas calibrado. Aviso: extrapolación dentro del ± 5 % (se muestra como estimación). Alarma: carga fuera del rango validado (el servicio lo marca y no la propone) o modelo no disponible |
| Calibración | Primera repetición de cada serie del día 1 (90, 80 y 70 % de 1RM), con pesos que decaen con la antigüedad del dato (vida media 14 días) y una desviación residual con un suelo de 0,02 m/s. Para el 1RM elegí la media de las series, comparándola en los atletas de desarrollo con la mediana y con usar solo la serie más pesada |
| Validación | Día 2, sin conocer su 1RM. Velocidad de la primera repetición: error absoluto medio de 0,038 m/s (REQ-0030, límite 0,05: cumple). 1RM del día: error absoluto medio del 3,1 % en prueba, 4,7 % en desarrollo y 3,9 % con los 45 atletas. Dentro de ± 5 %: 83 % de los atletas de prueba y 71 % de los 45 (REQ-0037: cumple en media, parcial atleta a atleta) |
| Ejecución | Casi real: al fijar la carga y al cerrar cada serie, en el servicio de modelos. CPU, sin GPU |
| Revalidación | Las mismas condiciones que MOD-002 (comparten calibración), y además cuando se mida un 1RM nuevo |
| Limitaciones | El estudio midió el 1RM una sola vez, así que lo que se valida es que el perfil recupera ese 1RM con las velocidades de otro día, no que detecte cambios de fuerza. Un 29 % de los atletas queda fuera de ± 5 %. En 1 de los 46 atletas (A04) no hay modelo |

## MOD-003 · Diagnóstico por reglas

| Campo | Contenido |
| --- | --- |
| Identificador y versión | MOD-003 v0.3 (8-12-2026: margen de la alarma de REP_LENTA recalibrado) |
| Nivel | Nivel 3, modelo de diagnóstico ligado a modos de fallo (FMECA simplificado) |
| Propósito y servicio | Responde a «¿hay algo en esta repetición o serie que la persona deba saber ya?». Da soporte a OPE-04 (alertas) y MON-02 (dato no válido), y bloquea las subidas del recomendador |
| Tipo | Reglas |
| Entradas | Parámetros: MVT del atleta (m/s, de MOD-001), umbrales de pérdida de velocidad (20 % y 30 %). Variables (tags): `BAR1.rep.vmean` (m/s), `BAR1.set.vloss` (%), `ATL1.set.pain` (0/1), y Q y K de cada tag |
| Salidas | Alertas con modo, nivel (aviso o alarma) y texto en `GD.BAR1.alert`, publicadas en `gd/est1/alert`; bloqueo de subidas en la recomendación |
| Lógica de operación | Evalúa cada repetición y cada serie. REP_LENTA: alarma si la velocidad < MVT + 0,06 m/s, aviso si < MVT + 0,11 m/s (hasta la v0.2, alarma si < MVT y aviso si < MVT + 0,05). VL_EXCESIVA: aviso si la pérdida > 20 %, alarma si > 30 %. DOLOR: alarma si se marca dolor. DATO_NO_VALIDO: alarma si Q ≠ 0 o K ≠ 0. DESVIO: queda para la fase 2, porque necesita la trayectoria horizontal real |
| Rangos | Validado: atletas con MVT calibrada. Nominal: velocidad ≥ MVT + 0,11 m/s y pérdida ≤ 20 %. Aviso y alarma: los umbrales de la lógica |
| Calibración | Usa la MVT de cada atleta calibrada con su día 1 y el umbral de pérdida de la literatura (20 %, Pareja-Blanco et al., 2017). El margen de la alarma de REP_LENTA (0,06 m/s) lo elegí solo con el día 2 de los 23 atletas de desarrollo (`scripts/validar_mod003.py --elegir`), probando de 0 a 0,12 m/s. Criterio fijado antes de mirar los atletas de prueba: cumplir los dos objetivos (sensibilidad ≥ 80 %, falsas alarmas ≤ 10 %) con la mayor holgura en el peor de los dos. En desarrollo, 0,06 da 81 % y 7,6 % |
| Validación | Validada con datos independientes (`scripts/validar_mod003.py`, resultados en `data/models/validation_mod003.json`): día 2 de los 23 atletas de prueba (69 series, 637 repeticiones), con la MVT de su día 1, evaluados una sola vez con la regla ya fijada. Métrica declarada: la alarma salta en el 78 % de las repeticiones con RIR real ≤ 1 (IC 95 % 71–84 %; objetivo ≥ 80 %: se queda a 2 puntos, dentro del intervalo pero sin alcanzarlo) y en el 8,1 % de las de RIR real ≥ 3 (IC 95 % 6–11 %; objetivo ≤ 10 %, cumple). Antelación: la alarma llega en 63 de las 69 series, con una mediana de 2 repeticiones antes de la última que el atleta completó, y en el 75 % de las series con al menos una de margen. Antes y después: con la v0.2 (alarma en la MVT) la sensibilidad era del 51 % (42–59 %), las falsas alarmas del 1,2 %, la alarma llegaba con margen en el 33 % de las series y en 20 no llegaba. Cada modo tiene además sus pruebas automáticas (`tests/test_models.py`, `tests/test_fallos.py`), y DATO_NO_VALIDO se demuestra en vivo con `gemelo.replay --fallo 2:3` |
| Ejecución | Tiempo real, por repetición y por serie; alerta visible en menos de 2 s (REQ-0045). También como servicio sin estado: `POST /mod003/check` |
| Revalidación | Al recalibrar la MVT del atleta o al cambiar un umbral |
| Limitaciones | La sensibilidad de la alarma (78 %) sigue algo por debajo del 80 % en los atletas de prueba, y subirla más cuesta falsas alarmas: en desarrollo, un margen de 0,08 m/s ya pasa del 10 %. El aviso, que va 0,05 m/s por encima, salta en el 24 % de las repeticiones lejos del fallo, así que es una señal de «atento», no de parar. La MVT es la media de un solo día de calibración; con más días por atleta la regla sería más precisa (fase 2). El recomendador sigue bloqueando subidas solo si una repetición cae por debajo de la propia MVT, no con la alarma, para no cambiar un comportamiento ya verificado. En los datos del estudio todas las series llegan al fallo, así que lo que se mide es si la alarma llega a tiempo, no su efecto sobre el entrenamiento |

### Modos de fallo que cubre MOD-003 (FMECA simplificado)

Tabla: Modos de fallo del sistema atleta–barra y de la cadena de medida, con la regla de MOD-003 que los detecta. Severidad de 1 (leve) a 4 (riesgo para la persona). Fuente: elaboración propia.

| Modo de fallo | Causa probable | Efecto | Tag que lo delata | Severidad | Regla | Acción |
| --- | --- | --- | --- | --- | --- | --- |
| Repetición fallida o al límite | Fatiga cerca del fallo | Repetición sin completar, riesgo de lesión | `BAR1.rep.vmean` | 4 | REP_LENTA (aviso < MVT + 0,11; alarma < MVT + 0,06) | Parar la serie; el recomendador no sube carga |
| Fatiga excesiva en la serie | Demasiadas repeticiones para la carga | Estímulo de mala calidad y más recuperación | `BAR1.set.vloss` | 3 | VL_EXCESIVA (aviso > 20 %; alarma > 30 %) | Aviso en el panel; propuesta de bajar o mantener |
| Dolor | Lesión o molestia | Riesgo de agravarla | `ATL1.set.pain` | 4 | DOLOR | Alarma; bloqueo de subidas |
| Dato no fiable | Marcador perdido, sensor caído o valor fuera de rango | Consejo calculado con un dato falso | Q y K de cada tag | 2 | DATO_NO_VALIDO (Q ≠ 0 o K ≠ 0) | La repetición cuenta, pero no se usa para estimar (REQ-0066) |
| Pérdida de técnica | Desvío horizontal con la fatiga | Carga mal repartida | `BAR1.rep.xdev` | 3 | DESVIO (fase 2) | Solo con trayectoria real |

## Recomendador de carga (sobre MOD-002)

| Campo | Contenido |
| --- | --- |
| Identificador y versión | REC-001 v0.2 |
| Nivel | Nivel 1, capa de prescripción sobre MOD-002 y MOD-003 |
| Propósito y servicio | Responde a «¿con qué carga hago la siguiente serie para completar las repeticiones objetivo dejando el RIR objetivo?». Da soporte a OPE-02 y OPE-03 |
| Tipo | Reglas de optimización sobre la curva de capacidad de MOD-002 |
| Entradas | Curva N(p) y factor f de MOD-002; alertas de MOD-003; repeticiones y RIR objetivo; carga de la serie anterior (`BAR1.set.load`, kg); dolor (`ATL1.set.pain`) |
| Salidas | Acción (subir, mantener o bajar), carga en kg como rango orientativo, repeticiones y reserva esperada, motivos y datos en que se basa, en `GD.BAR1.recommendation` (`gd/est1/recommendation`) |
| Lógica de operación | Rejilla de cargas en pasos de 2,5 kg, del 80 % de la carga anterior a + 5 kg; se elige la mayor con reserva esperada N(p)·f − repeticiones ≥ RIR objetivo. Un cambio menor que un disco de 2,5 kg se presenta como «mantener» |
| Rangos | Cambio máximo de + 5 kg por serie (REQ-0041); solo cargas dentro del rango validado de MOD-002 (REQ-0036). Bloqueo de subidas con dolor, con una repetición bajo la MVT o con datos no fiables (REQ-0042) |
| Calibración | Hereda la de MOD-002 |
| Validación | No se puede validar con estos datos, porque el estudio fija las cargas de antemano. Su lógica se verifica con pruebas automáticas y queda como hipótesis de valor para la fase 2 |
| Ejecución | Casi real: al cerrar cada serie, en menos de 5 s (REQ-0040), en el servicio de modelos. Cálculo sobre una rejilla de pocas decenas de cargas, en CPU y sin GPU. También bajo demanda con `POST /simulate` (REQ-0049) |
| Revalidación | Con el primer estudio en uso real (fase 2), midiendo si las series siguientes dejan el RIR objetivo |
| Limitaciones | Su acierto depende del de MOD-002, que al 70 % de 1RM baja al 52 %. Supone que el atleta descansa lo suficiente entre series, como en el estudio (10 min). Solo propone cargas que se pueden formar con discos de 2,5 kg |
