# Verificación y validación

Documento GD-SQ-VER · versión 0.3 · 8 de diciembre de 2026

## 1. Cómo se verifica

- T (test): pruebas automáticas en `tests/` (57 el 8 de diciembre de 2026), que se ejecutan con `pytest` y en
  GitHub Actions en cada cambio, con datos sintéticos de la misma estructura que el conjunto público.
- A (análisis): protocolo de validación con el conjunto público (`docs/07_Validacion.md`, generado por
  `python -m gemelo.calibrate`). Calibro con el día 1 y evalúo con el día 2; las decisiones de diseño las tomé con
  23 atletas de desarrollo y las cifras que doy salen de los otros 23.
- D (demostración): ejecución registrada del sistema desplegado.
- I (inspección): revisión del código, de los mensajes o de la documentación.

Cada requisito acaba en uno de estos estados: Cumple; Parcial, si cumple con reservas explicadas; No cumple;
Pendiente, si aún no se ha verificado; Fase 2, si solo aplica con cámara, o No implementado, si es un deseable que
quedó fuera de alcance.

## 2. Niveles de prueba

| Nivel (guía, 4.10) | Qué se prueba | Cómo y dónde | Resultado |
| --- | --- | --- | --- |
| Unitarias | Detector de repeticiones, códigos Q/K, modelos, recomendador, ingesta, autenticación, vigilancia de MOD-002 | `pytest` con datos sintéticos, en desarrollo y en GitHub Actions en cada cambio | 57 de 57 |
| Integración | Pila completa en contenedores: bus con ACL, ingesta, historian, servicio de modelos y panel | `docker compose up` y simulación de un atleta; construcción de imágenes en GitHub Actions | Correcta (registro de pruebas) |
| Aceptación en fábrica, con el simulador del activo | Cadena de extremo a extremo con los 92 días de los 46 atletas; caída provocada de la base de datos | Simulador → conector → bus → modelos → panel, en desarrollo y en mi PC | 2.601 de 2.601 repeticiones; sin pérdida de datos al caer la base |
| Aceptación en el emplazamiento, con el activo real | Cámara del móvil en una sala real | Fase 2 | Pendiente: es la causa de que REQ-0012 sea parcial |

## 3. Matriz de verificación

| Requisito | Método | Lugar | Evidencia | Estado |
| --- | --- | --- | --- | --- |
| REQ-0010 | T | Laboratorio | Requiere cámara | Fase 2 |
| REQ-0011 | T | Desarrollo | `test_reps.py::test_detects_every_rep_with_accurate_mean_velocity`, `test_slow_grinding_rep_is_detected` | Cumple |
| REQ-0012 | A | Validación | Los 92 días de los 46 atletas pasados por la cadena: 2.601 de 2.601 repeticiones detectadas, 0 falsas (`test_no_false_reps_when_standing_still`). Reserva: la trayectoria simulada es limpia; con cámara hay que repetirlo | Parcial |
| REQ-0013 | A | Desarrollo | La repetición se publica al cerrarse (3 muestras bajo 0,03 m/s: 50 ms a 60 Hz) | Cumple |
| REQ-0014 | I, T | Desarrollo | Envoltura con `ts` ISO 8601 en ms y Q, K en cada tag (`test_published_tags_are_in_the_catalog_and_coherent`) | Cumple |
| REQ-0015 | T | Desarrollo | `test_vision_pipeline.py::test_camera_dropout_sets_q1_on_the_set` | Cumple |
| REQ-0016 | T | Desarrollo | `test_marker_loss_sets_k20`, `test_partial_rep_is_incoherent` | Cumple |
| REQ-0017 | D | Desarrollo | Latido cada 5 s visible en Grafana («Sensor: muestras por segundo») | Cumple |
| REQ-0018 | A | Validación | Error de la cadena frente al transductor: 0,014 m/s de media (sesgo +0,011) en los atletas de prueba (requisito < 0,03) | Cumple |
| REQ-0020 | I, D | Desarrollo | `ingest.py` escribe en el lago antes que en la base; `data/raw/*.jsonl` tras cada simulación | Cumple |
| REQ-0021 | D | Desarrollo | Tags y eventos de la simulación de A08 en TimescaleDB en el momento (`08_Despliegue_y_operacion.md`, registro de pruebas) | Cumple |
| REQ-0022 | A | Desarrollo | Dimensionado en `08_Despliegue_y_operacion.md`, apartado 1; sin borrado programado | Cumple |
| REQ-0023 | D | Desarrollo | 2026-12-07: con TimescaleDB parada se simuló A20 (día 2); la ingesta siguió escribiendo en el lago, reintentó la conexión y al volver la base volcó las 27 de 27 repeticiones | Cumple |
| REQ-0024 | A | Desarrollo | Los contenedores usan el reloj del anfitrión, sincronizado por NTP por el sistema operativo. El servicio de modelos mide la diferencia entre la marca temporal de cada mensaje y su llegada (`/health`, campo `clock`): con el simulador en otro contenedor, mediana 6,7 ms y p95 12,9 ms (límite 100 ms), incluida la latencia del bus | Cumple |
| REQ-0030 | A | Validación | Error medio de la velocidad de la primera repetición del día 2: 0,038 m/s (requisito ≤ 0,05) | Cumple |
| REQ-0032 | A | Validación | Error medio de RIR con RIR real ≤ 4: 1,21 repeticiones (requisito ≤ 2) | Cumple |
| REQ-0034 | T | Desarrollo | `test_models.py::test_mod003_rules`. Validación de REP_LENTA en el día 2 de los atletas de prueba (`scripts/validar_mod003.py`), con el margen de la alarma elegido en los de desarrollo: alarma en el 78 % de las repeticiones con RIR real ≤ 1 (antes, 51 %) y falsa en el 8,1 % de las de RIR ≥ 3 (antes, 1,2 %); llega con 2 repeticiones de margen en mediana. Reserva: la sensibilidad queda a 2 puntos del 80 % que me fijé en la ficha | Cumple |
| REQ-0035 | I, T | Desarrollo | `GET /models` devuelve entradas, salidas, parámetros y rango validado de cada modelo; MOD-002 y MOD-003 también se consultan como servicios sin estado (`POST /mod002/predict`, `/mod003/check`, `test_models_as_stateless_services`) | Cumple |
| REQ-0036 | T | Desarrollo | `test_recommender_never_proposes_a_load_outside_the_validated_range`; `/simulate` y la previsión indican `in_validated_range` | Cumple |
| REQ-0037 | A | Validación | MOD-001 v0.2 (relación velocidad–%1RM individual): error absoluto medio del 1RM del día 2 de 3,1 % en prueba, 4,7 % en desarrollo y 3,9 % con los 45 atletas (antes, 14 %). Cumple en media, pero no atleta a atleta: el 29 % de los 45 queda fuera de ±5 %, y el estudio midió el 1RM una sola vez (`07_Validacion.md`). Acción: uso la estimación para ajustar la carga, no para sustituir un test, y la reviso en la fase 2 con 1RM medidos en varias fechas | Parcial |
| REQ-0038 | T | Desarrollo | Regla implementada y probada; sin trayectoria real no tiene sentido | Fase 2 |
| REQ-0039 | D | Desarrollo | `docker compose run --rm calibrate`: 46 instancias, mismas cifras en local y en contenedor | Cumple |
| REQ-0060 | A | Validación | Paradas con RIR real 1–3: 64 % (IC 95 % 52–74 %) frente al 38 % de la regla del 20 % | Cumple |
| REQ-0040 | T | Desarrollo | La propuesta se publica en el mismo ciclo que el cierre de serie (`test_forecast_before_each_set_and_recommendation_after`) | Cumple |
| REQ-0041 | T | Desarrollo | `test_recommender_targets_reps_in_reserve_and_caps_increase` | Cumple |
| REQ-0042 | T | Desarrollo | `test_recommender_blocks_increase_with_pain`; bloqueo por repetición bajo la MVT visto en la demostración con A08 | Cumple |
| REQ-0043 | I | Desarrollo | Campo `detail` de `recommendation` (`05_Interfaces.md`, anexo A) | Cumple |
| REQ-0061 | T | Desarrollo | `test_twin_advises_stopping_with_reps_in_reserve`: un consejo por repetición, en el mismo ciclo | Cumple |
| REQ-0062 | T | Desarrollo | `test_forecast_before_each_set_and_recommendation_after` | Cumple |
| REQ-0063 | T | Desarrollo | `test_twin_never_receives_the_true_rir` | Cumple |
| REQ-0064 | D | Desarrollo | Captura del panel del 7-12-2026: error medio del atleta junto al consejo; aviso sonoro y hablado con interruptor «Voz» | Cumple |
| REQ-0065 | D | Desarrollo | Captura del panel: pregunta antes de revelar la serie y comparación de tres cifras | Cumple |
| REQ-0044 | D | Desarrollo | Panel por SSE: en la demostración cada repetición aparece en cuanto el servicio la recibe. Medido del simulador al servicio de modelos: mediana 6,7 ms y p95 12,9 ms (campo `clock` de `/health`, ver REQ-0024); el envío SSE al navegador sale en el mismo ciclo. Muy por debajo de 2 s | Cumple |
| REQ-0045 | D | Desarrollo | Alertas de MOD-003 en el panel durante la demostración, en el mismo mensaje SSE que la repetición que las provoca (misma latencia que REQ-0044) | Cumple |
| REQ-0046 | D | Desarrollo | Carga, dolor y decisión con un toque cada una | Cumple |
| REQ-0047 | I | Operación | Cada serie guarda la propuesta previa (`recommendation_before`), la decisión (`ATL1.set.decision`) y lo observado (repeticiones, velocidades) | Cumple |
| REQ-0048 | D | Desarrollo | Tarjeta «Barra en 3D» del panel: barra y discos dibujados a partir de `config/maqueta.json` (diámetros, masas e inventario), con la carga fijada y la altura medida de la barra en tiempo real; avisa si el inventario no permite formar la carga | Cumple |
| REQ-0049 | D | Desarrollo | `POST /simulate` con `{"load": 120, "reps": 5}` | Cumple |
| REQ-0050 | D | Desarrollo | Cabecera del panel y `GET /health`: sensor (con antigüedad del último latido), bus, base de datos, servicio de modelos y deriva de reloj, actualizados cada 5 s. Probado parando TimescaleDB | Cumple |
| REQ-0051 | D | Desarrollo | 2026-12-07: el sistema se levantó con `docker compose up -d` en mi PC con Windows, distinto del de desarrollo, y simuló A08 | Cumple |
| REQ-0052 | T | Desarrollo | `replay --athlete A08 --day 2` y `replay --session` | Cumple |
| REQ-0053 | T | Desarrollo | Registro centralizado `data/logs/incidencias.jsonl` (una línea JSON con marca UTC por incidencia: caída y recuperación de sensor, bus y base de datos, arranque, fallos de simulación), visible en el panel para el administrador y en `GET /incidents`. Prueba: `test_incidents_logged_on_transitions` y parada real de TimescaleDB (caído 16:37:59, recuperado 16:38:09) | Cumple |
| REQ-0054 | D | Desarrollo | Prueba de copia y restauración del 7-12-2026 (`08_Despliegue_y_operacion.md`, apartado 5) | Cumple |
| REQ-0055 | I, D | Desarrollo | `.github/workflows/ci.yml`: pruebas y construcción de Compose en cada cambio; primera ejecución en GitHub el 2026-12-07, correcta | Cumple |
| REQ-0066 | T | Desarrollo | `test_fallos.py::test_occluded_rep_is_flagged_and_not_used` (repetición tapada: K = 20, DATO_NO_VALIDO, sin consejo en ella pero sí en las demás, no se sube carga) y `test_lost_rep_still_counts_for_the_estimate` (antes de la corrección del 8-dic el RIR salía medio punto alto tras una repetición perdida). Demostrable en vivo con `gemelo.replay --fallo 2:3` | Cumple |
| REQ-0067 | T | Desarrollo | `test_salud_y_api.py::test_health_opens_and_closes_an_incident`, `test_service_watches_model_error_with_truth`. Reserva: en la fase 1 el RIR real lo da el simulador; en uso real solo se conoce en las series llevadas hasta el fallo | Cumple |
| REQ-0056 | T | Desarrollo | Bus: sin acceso anónimo, usuarios `operador`, `observador` y `administrador` con ACL por tema (probado: anónimo y contraseña errónea rechazados; el observador no puede publicar). Panel y API: HTTP Basic con los mismos tres roles (`test_roles_and_health`). Producción (`docker-compose.prod.yml`, probado con Docker): el broker solo acepta TLS en 8883 (un cliente sin TLS no conecta), panel y Grafana solo por HTTPS, la base sin puerto publicado y sin contraseñas por defecto (rechazadas con 401). Reserva: en el laboratorio, sin TLS y con contraseñas de laboratorio | Cumple |

De los 45 requisitos en vigor (49 menos 2 retirados y 2 de fase 2), 43 cumplen y 2 se cumplen en parte:

- REQ-0012: la detección de repeticiones solo la he probado con trayectorias simuladas. Acción: repetir la prueba
  con la cámara real en la fase 2.
- REQ-0037: el error del 1RM cumple en media (3,1 % en prueba), pero el 29 % de los atletas queda fuera de ±5 %.
  Acción: usar la estimación para ajustar la carga, no como sustituto de un test, y revisarla con 1RM medidos en
  varias fechas.

Ninguno queda sin cumplir ni sin implementar. Dos filas que cumplen llevan una reserva: REQ-0056 (en la configuración de
laboratorio no hay TLS y las contraseñas por defecto son de laboratorio; la de producción sí cifra) y REQ-0067 (en la fase 1 el RIR real lo da el
simulador).

## 4. Validación (¿es el gemelo que hacía falta?)

Verificar dice si el gemelo cumple sus requisitos; validar, si sirve a su usuario (guía, cap. 5).

Con atletas y días que el modelo no ha visto, el consejo de parar deja la reserva objetivo bastante más a menudo
que la práctica habitual (64 % frente a 38 %), y de media para a 2,2 repeticiones del fallo, frente a 4,1. Ese
valor está demostrado. Lo que no he podido demostrar es que seguir el consejo mejore el entrenamiento, porque los
atletas del estudio no lo siguieron; para medirlo haría falta un estudio con el gemelo en uso (fase 2).

Las alarmas de MOD-003 también las he validado con el día 2 de los atletas de prueba. Con la alarma en la MVT
(v0.2) casi no había falsas alarmas (1,2 %), pero solo saltaba en la mitad de las repeticiones a una o ninguna del
fallo. Elegí un margen nuevo, 0,06 m/s sobre la MVT, solo con los atletas de desarrollo, y lo evalué una vez en
los de prueba: la alarma salta ahora en el 78 % de esas repeticiones, con un 8,1 % de falsas alarmas, y llega con
2 repeticiones de margen en mediana. Se queda a 2 puntos del 80 % que me fijé; no he seguido ajustando para no
adaptar la regla a los atletas con los que doy la cifra (ficha de MOD-003).

El contraste con usuarios (7-12-2026) lo hice en persona con tres personas de mi casa (entrenadora, deportista con años de
experiencia y principiante). Entienden la pantalla (3,7 de 5) y creen que les serviría (3,7), pero se fían poco
del consejo (2,7). Sus siete comentarios produjeron seis cambios (anexo B del CONOPS), entre ellos mostrar el margen de
error, el aviso por voz y el lenguaje llano. Me falta repetir el contraste tras los cambios para ver si sube la
confianza.

## 5. Registro de pruebas

| Fecha | Prueba | Resultado |
| --- | --- | --- |
| 2026-12-07 | `pytest` | 31 pruebas superadas |
| 2026-12-07 | Calibración y validación completas | Ver `07_Validacion.md` |
| 2026-12-07 | Cadena completa con los 92 días | 2.601 de 2.601 repeticiones, todas con Q = 0 y K = 0 |
| 2026-12-07 | Caída de TimescaleDB durante una simulación (REQ-0023) | Sin pérdida: 27 de 27 repeticiones en la base tras recuperarla |
| 2026-12-07 | GitHub Actions, primera ejecución | Pruebas y construcción correctas |
| 2026-12-07 | Contraste con tres usuarios | Ver anexo B del CONOPS |
| 2026-12-07 | `pytest` tras los cambios de cierre | 36 pruebas superadas |
| 2026-12-07 | Pila completa en Docker con usuarios y ACL en el bus | Simulación de A03 y A08: 29 repeticiones en la base; anónimo rechazado; deriva p95 12,9 ms |
| 2026-12-07 | Parada de TimescaleDB con el panel abierto (REQ-0050, REQ-0053) | Incidencia «db caído» y «db recuperado» registradas con marca UTC |
| 2026-12-07 | Prueba propia con A08 (día 2, ×20) | Encontró cuatro fallos de interfaz (pistas antes de responder, datos del atleta anterior, «Serie en curso» al terminar y propuesta poco clara). Corregidos y comprobados con A20 → A08 en modo «A ciegas» |
| 2026-12-07 | Despliegue en mi PC (Windows, Docker Desktop) y simulación de A08 | Correcto, tras corregir la construcción en paralelo de las imágenes |
| 2026-12-07 | Revisión propia del código (7 comentarios) y prueba en navegador | Corregidos: consejo que llega antes que la repetición, histórico mezclado con la serie en curso, cola de la ingesta perdida al reiniciar (nueva prueba `test_ingest.py`), decisión sin serie tras recargar, respuesta rechazada que destapaba la solución, modo a ciegas perdido al recargar y escena 3D invisible en móvil. Comprobados en Chromium: consejo antes que repetición, retroceder a la serie 1 mientras entra la 2 (carga 149 kg frente a 132) y recarga a ciegas con respuesta pendiente rechazada (sigue oculta). `pytest`: 37 superadas |
| 2026-12-08 | Revisión de errores del código (casos límite y concurrencia) | Corregidos: un mensaje mal formado bloqueaba la cola de la ingesta y podía tumbarla (ahora se aparta a `descartados_bd.jsonl`); una carga negativa o desmesurada en `POST /input` daba error 500 o congelaba el servicio (ahora se rechaza); por debajo del rango validado el recomendador proponía bajar (ahora mantiene); un %1RM repetido en la calibración dividía por cero; una marca temporal sin zona descartaba el mensaje; reproducir una sesión ya reproducida duplicaba sus repeticiones; carreras en `/state` y en el botón Simular. Cifras de los documentos comprobadas contra `validation.json`: coinciden. `pytest`: 43 superadas |
| 2026-12-08 | `pytest` tras integrar las revisiones de interfaz, errores y modelos | 50 pruebas superadas; GitHub Actions correcto |
| 2026-12-08 | Validación de MOD-003 con el día 2 de los atletas de prueba (`scripts/validar_mod003.py`) | Alarma REP_LENTA: sensibilidad 51 % (objetivo 80 %, no cumple), falsas alarmas 1,2 % (objetivo 10 %, cumple). Con el aviso: 77 % y 6,2 %; primer aviso con 1 repetición de margen en mediana, sin aviso en 7 de 69 series |
| 2026-12-08 | MOD-003 v0.3: margen de la alarma elegido en los atletas de desarrollo (MVT + 0,06 m/s: 81 % y 7,6 %) y evaluado una vez en los de prueba | Sensibilidad 78 % (objetivo 80 %, a 2 puntos), falsas alarmas 8,1 % (cumple); alarma con 2 repeticiones de margen en mediana. `pytest`: 52 superadas |
| 2026-12-08 | `docker compose up -d --build --force-recreate` y réplica de A08 con `--fallo 2:3` en mi PC | Correcta: alarma DATO_NO_VALIDO en la repetición 3 de la serie 2 y en el cierre de la serie. La imagen de `replay` no se reconstruía con `up --build` (está en un perfil) y rechazaba `--fallo`; ahora la orden lleva `--build` |
| 2026-12-08 | `pytest` tras la revisión final del código (réplica de sesiones, ingesta con la BD caída, panel con fallo de sensor, TimescaleDB fijada, TLS opcional) | 54 pruebas superadas; GitHub Actions correcto |
| 2026-12-08 | Auditoría de datos: caída de TimescaleDB y reinicio de la ingesta con la base aún parada, durante una réplica de A08 a velocidad 20 | Antes se perdían las repeticiones que llegaban con la ingesta parada. Ahora la ingesta usa una sesión MQTT persistente y el broker le guarda lo que llega mientras tanto: 29 de 29 repeticiones en el modelo, la base y el lago, y la base al día en menos de 10 s tras volver |
| 2026-12-08 | Réplica de una sesión guardada (`--session`) | Antes se mezclaba con la original y duplicaba su historial. Ahora recibe un identificador nuevo (`…-R<fecha>`) y guarda de qué sesión viene: la original sigue con 29 repeticiones y la réplica tiene las suyas |
| 2026-12-08 | Ingesta a velocidad 20 en el PC con Windows | La base iba hasta 30 s por detrás del panel porque el lago abría su fichero en cada mensaje (unos 6 ms en la carpeta compartida de Docker Desktop). Con el fichero abierto, 0,3 ms por mensaje y la base al día al terminar la réplica |
| 2026-12-08 | `scripts/backup.sh` con el lago o los modelos vacíos | Antes terminaba «correcto» con una copia incompleta. Ahora falla con un mensaje si falta el lago, los modelos o el volcado, y comprueba el contenido del archivo antes de escribir las sumas SHA-256. `pytest`: 57 superadas |
