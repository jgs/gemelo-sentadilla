# Fichas de modelo

Documento GD-SQ-MOD · versión 0.2 · 7 de diciembre de 2026

Cada modelo tiene una instancia por atleta (`data/models/athletes/<ID>.json`), calibrada con su día 1 por
`python -m gemelo.calibrate`. Los modelos se ejecutan solo en el servicio de modelos; el usuario no puede
modificarlos (guía 4.7.4). Las cifras de validación salen de `docs/07_Validacion.md`, que se genera
automáticamente, y se refieren a los 23 atletas de prueba (día 2, no usado para calibrar).

## Jerarquía de modelos

Los modelos no son independientes: cada uno usa lo que calcula el de debajo, y el diagnóstico vigila a todos.

| Nivel | Modelo | Usa | Lo usan |
| --- | --- | --- | --- |
| Medida | Conector edge (detector de repeticiones) | Posición de la barra | Todos: velocidad media de cada repetición con Q y K |
| Rendimiento (nivel 3) | MOD-001 · perfil carga–velocidad | Primera repetición de cada serie | 1RM del día (cabecera del panel); su MVT da el umbral de REP_LENTA de MOD-003 |
| Comportamiento (nivel 2) | MOD-002 · RIR | Velocidades fiables de la serie, carga relativa, factor de capacidad del día | Consejo seguir/parar, previsión, recomendador |
| Prescripción (nivel 4) | Recomendador de carga | Capacidad de MOD-002 y alertas de MOD-003 | La persona, que decide (lazo de retorno) |
| Diagnóstico | MOD-003 · modos de fallo | Q y K del conector, MVT del atleta, pérdida de velocidad, dolor | Bloquea subidas del recomendador; alertas en el panel |
| Vigilancia del modelo | Salud de MOD-002 (`gemelo/models/salud.py`) | RIR estimado en vivo frente al real, al cerrar la serie | Incidencia «fuera de tolerancia» → revalidar (plan de sostenimiento, §2) |

Cada modelo se puede consultar por separado como servicio sin estado (`POST /mod001/predict`,
`/mod002/predict`, `/mod003/check`, `GET /models` y `/models/health`; `05_Interfaces.md`, 5.3), sin pasar por la
sesión ni por el bus: otro sistema podría reutilizarlos sin el panel.

## MOD-002 · Repeticiones en reserva a partir de la velocidad

| Campo | Contenido |
| --- | --- |
| Pregunta | Tras esta repetición, ¿cuántas repeticiones le quedan al atleta antes del fallo? |
| Nivel y tipo | Nivel 2 (comportamiento), híbrido basado en datos |
| Entradas | Carga relativa p = carga / 1RM de calibración; velocidad media de cada repetición de la serie (`BAR1.rep.vmean`, solo Q = 0 y K = 0); factor de capacidad del día |
| Salidas | RIR estimado (`GD.BAR1.rir.estimate`), consejo seguir/parar (`GD.BAR1.advice`), repeticiones previstas hasta el fallo (`GD.BAR1.capacity.forecast`) |
| Ecuaciones | Velocidad–RIR: MV = a0 + a1·p + (b0 + b1·p)·RIR, invertida con la media de las dos últimas repeticiones. Capacidad: N(p), interpolación lineal de las repeticiones hasta el fallo de la calibración, por el factor del día f. Estimación: RIR = w·RIR_v + (1 − w)·max(0, N(p)·f − i) |
| Consejo | Parar cuando RIR ≤ objetivo (2) + margen (1,0). El margen compensa el retraso del consejo: se emite después de la repetición |
| Dato no fiable | Una repetición con Q ≠ 0 o K ≠ 0 no entra en la parte de velocidad, pero sí cuenta como hecha en la de capacidad (i = número de la repetición, no de repeticiones fiables). Hasta el 8-dic contaba una menos y el RIR salía medio punto alto tras una repetición perdida (REQ-0066) |
| Vigilancia en uso | Al conocerse el RIR real de una serie se calcula el error con la métrica de la validación; si la media de las últimas 3 series supera 2, incidencia «MOD-002 fuera de tolerancia» (REQ-0067, `GET /models/health`) |
| Adaptación | f = 0,5·f + 0,5·(repeticiones hechas / previstas) al cerrar cada serie, salvo si el atleta paró antes por el consejo (no se sabe cuántas le quedaban) |
| Parámetros de diseño | w = 0,5 y margen = 1,0, elegidos por rejilla (w ∈ {0; 0,25; 0,5; 0,75; 1}, margen ∈ {−0,5; 0; 0,5; 1}) en los 23 atletas de desarrollo, maximizando «% de paradas con RIR 1–3 − % de paradas en el fallo» |
| Parámetros individuales (mediana y percentiles 10–90 de los 46 atletas) | a0 0,47 (0,23–0,90) · a1 −0,19 (−0,65–0,12) · b0 −0,03 (−0,09–0,03) · b1 0,07 (0,00–0,16) · MVT 0,31 m/s (0,25–0,36) · residuo 0,031 m/s (0,021–0,044) |
| Calibración | Series hasta el fallo a al menos dos cargas distintas (en el estudio, 90, 80 y 70 % de 1RM). Mínimos cuadrados ordinarios |
| Rango validado | Cargas entre el 65 % y el 95 % de 1RM (rango calibrado ± 5 puntos). Fuera de él, el servicio lo indica y el recomendador no propone esa carga |
| Validación (REQ-0032, REQ-0060) | Error absoluto medio de RIR con RIR real ≤ 4: **1,21** (requisito ≤ 2: cumple). Paradas con RIR real 1–3: **64 %** (IC 95 %: 52–74 %) frente al 38 % de la regla del 20 % (cumple). Paradas en el fallo o sin consejo: 17 % frente al 19 % |
| Limitaciones | Peor al 70 % de 1RM (52 % de aciertos, 30 % tarde), donde la velocidad cae poco. No representa el efecto del descanso ni del orden de las cargas (fijos en los datos). Frente a «solo velocidad» (w = 1) la diferencia no es significativa |
| Referencia | Jukic et al. (2024): modelos individuales velocidad–RIR por carga, con error < 2 repeticiones. Aquí se usa un único modelo con p como variable para poder interpolar entre cargas |

## MOD-001 · Perfil carga–velocidad (v0.2)

| Campo | Contenido |
| --- | --- |
| Pregunta | ¿A qué velocidad se moverá la primera repetición con esta carga? ¿Cuál es el 1RM de hoy? |
| Nivel y tipo | Nivel 3 (rendimiento), analítico: regresión lineal ponderada |
| Entradas | Carga (kg); para el 1RM del día, carga y velocidad de la primera repetición de cada serie de hoy |
| Salidas | Velocidad media prevista de la primera repetición (m/s); 1RM estimado del día (kg), en la cabecera del panel |
| Lógica del 1RM (v0.2) | Relación individual v = c + e·%1RM, calibrada el día en que se conoce el 1RM. Cada serie de hoy da carga / %1RM(v); se promedian. Sustituye a la v0.1, que extrapolaba la recta carga–velocidad hasta la MVT |
| Calibración | Primera repetición de cada serie del día 1 (recta carga–velocidad y relación velocidad–%1RM). Pesos que decaen con la antigüedad del dato (vida media 14 días). Desviación residual con suelo de 0,02 m/s |
| Rango validado | Cargas calibradas ± 5 % |
| Validación (REQ-0030) | Error absoluto medio de la velocidad de la primera repetición del día 2: **0,038 m/s** (requisito ≤ 0,05: cumple) |
| Validación (REQ-0037) | 1RM del día 2 estimado sin conocerlo: error absoluto medio **4,7 %** en desarrollo, **3,1 %** en prueba y **3,9 %** con los 45 atletas; 71 % de los atletas dentro de ±5 %. Cumple. La v0.1 daba un 14 % (sobreestimaba siempre: tres puntos y extrapolación larga hasta la MVT). El método (media de las series) se eligió en los atletas de desarrollo frente a la mediana y a usar solo la serie más pesada |
| Reservas | El estudio midió el 1RM una sola vez: se valida que el perfil recupera ese 1RM con las velocidades de otro día, no que detecte cambios de fuerza. Un 29 % de atletas queda fuera de ±5 %: el panel lo muestra como estimación, no como dato |
| Limitaciones | En 1 de los 46 atletas (A04) los datos del día 1 no dan pendiente negativa y el modelo no está disponible: el servicio lo indica |

## MOD-003 · Diagnóstico por reglas

| Campo | Contenido |
| --- | --- |
| Pregunta | ¿Hay algo en esta repetición o serie que la persona deba saber ya? |
| Nivel y tipo | Nivel 3, reglas ligadas a modos de fallo (FMECA simplificado) |
| Modos | REP_LENTA (aviso < MVT + 0,05 m/s, alarma < MVT, con la MVT del atleta), VL_EXCESIVA (aviso > 20 %, alarma > 30 %), DOLOR, DATO_NO_VALIDO (Q ≠ 0 o K ≠ 0), DESVIO (fase 2, necesita trayectoria real) |
| Verificación | Pruebas automáticas (`tests/test_models.py`, `tests/test_fallos.py`). DATO_NO_VALIDO se demuestra en vivo provocando el fallo «marcador perdido» con `gemelo.replay --fallo 2:3` |
| Servicio | `POST /mod003/check`, sin estado |
| Limitación | En los datos del estudio todas las series llegan al fallo, así que casi todas terminan con alarmas: es lo esperado si se ignora el consejo de parar |

## Recomendador de carga (sobre MOD-002)

| Campo | Contenido |
| --- | --- |
| Pregunta | ¿Con qué carga hago la siguiente serie para completar las repeticiones objetivo dejando el RIR objetivo? |
| Método | Rejilla de cargas en pasos de 2,5 kg, del 80 % de la carga anterior a +5 kg; se elige la mayor con reserva esperada N(p)·f − repeticiones ≥ RIR objetivo |
| Salvaguardas | Nunca más de +5 kg (REQ-0041). No sube con dolor, con una repetición bajo la MVT o con datos no fiables (REQ-0042), ni a una carga fuera del rango validado (REQ-0036) |
| Validación | No validable con estos datos: el estudio fija las cargas de antemano. Se verifica su lógica con pruebas automáticas y queda como hipótesis de valor para la fase 2 |
