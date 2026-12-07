# Verificación y validación

Documento GD-SQ-VER · versión 0.2 · 7 de diciembre de 2026

## 1. Cómo se verifica

- **T (test):** pruebas automáticas en `tests/` (31), que se ejecutan con `pytest` y en GitHub Actions en cada
  cambio, con datos sintéticos de la misma estructura que el conjunto público.
- **A (análisis):** protocolo de validación con el conjunto público (`docs/07_Validacion.md`, generado por
  `python -m gemelo.calibrate`). Calibración con el día 1, evaluación con el día 2; decisiones de diseño en 23
  atletas de desarrollo y cifras en los otros 23.
- **D (demostración):** ejecución registrada del sistema desplegado.
- **I (inspección):** revisión del código, los mensajes o la documentación.

Estado: **Cumple**, **Parcial** (cumple con reservas explicadas), **No cumple**, **Pendiente** (no verificado aún),
**Fase 2** (solo aplica con cámara) o **No implementado** (deseable fuera de alcance).

## 2. Matriz de verificación

| Requisito | Método | Evidencia | Estado |
| --- | --- | --- | --- |
| REQ-0010 | T | Requiere cámara | Fase 2 |
| REQ-0011 | T | `test_reps.py::test_detects_every_rep_with_accurate_mean_velocity`, `test_slow_grinding_rep_is_detected` | Cumple |
| REQ-0012 | A | Los 92 días de los 46 atletas pasados por la cadena: 2.601 de 2.601 repeticiones detectadas, 0 falsas (`test_no_false_reps_when_standing_still`). Reserva: la trayectoria simulada es limpia; con cámara hay que repetirlo | Parcial |
| REQ-0013 | A | La repetición se publica al cerrarse (3 muestras bajo 0,03 m/s: 50 ms a 60 Hz) | Cumple |
| REQ-0014 | I, T | Envoltura con `ts` ISO 8601 en ms y Q, K en cada tag (`test_published_tags_are_in_the_catalog_and_coherent`) | Cumple |
| REQ-0015 | T | `test_vision_pipeline.py::test_camera_dropout_sets_q1_on_the_set` | Cumple |
| REQ-0016 | T | `test_marker_loss_sets_k20`, `test_partial_rep_is_incoherent` | Cumple |
| REQ-0017 | D | Latido cada 5 s visible en Grafana («Sensor: muestras por segundo») | Cumple |
| REQ-0018 | A | Error de la cadena frente al transductor: 0,014 m/s de media (sesgo +0,011) en los atletas de prueba (requisito < 0,03) | Cumple |
| REQ-0020 | I, D | `ingest.py` escribe en el lago antes que en la base; `data/raw/*.jsonl` tras cada simulación | Cumple |
| REQ-0021 | D | Tags y eventos de la simulación de A08 en TimescaleDB en el momento (`08_Despliegue_y_operacion.md`, apartado 7) | Cumple |
| REQ-0022 | A | Dimensionado en `08_Despliegue_y_operacion.md`, apartado 1; sin borrado programado | Cumple |
| REQ-0023 | D | 2026-12-07: con TimescaleDB parada se simuló A20 (día 2); la ingesta siguió escribiendo en el lago, reintentó la conexión y al volver la base volcó las 27 de 27 repeticiones | Cumple |
| REQ-0024 | I | Los contenedores usan el reloj del anfitrión, sincronizado por el sistema operativo. No se mide la deriva | Parcial |
| REQ-0030 | A | Error medio de la velocidad de la primera repetición del día 2: 0,038 m/s (requisito ≤ 0,05) | Cumple |
| REQ-0032 | A | Error medio de RIR con RIR real ≤ 4: 1,21 repeticiones (requisito ≤ 2) | Cumple |
| REQ-0034 | T | `test_models.py::test_mod003_rules` | Cumple |
| REQ-0035 | I | `GET /models` devuelve entradas, salidas, parámetros y rango validado de cada modelo | Cumple |
| REQ-0036 | T | `test_recommender_never_proposes_a_load_outside_the_validated_range`; `/simulate` y la previsión indican `in_validated_range` | Cumple |
| REQ-0037 | A | 1RM estimado: error medio del 18 % (sobreestima), 20 % de atletas dentro de ±5 % | No cumple |
| REQ-0038 | T | Regla implementada y probada; sin trayectoria real no tiene sentido | Fase 2 |
| REQ-0039 | D | `docker compose run --rm calibrate`: 46 instancias, mismas cifras en local y en contenedor | Cumple |
| REQ-0060 | A | Paradas con RIR real 1–3: 64 % (IC 95 % 52–74 %) frente al 38 % de la regla del 20 % | Cumple |
| REQ-0040 | T | La propuesta se publica en el mismo ciclo que el cierre de serie (`test_forecast_before_each_set_and_recommendation_after`) | Cumple |
| REQ-0041 | T | `test_recommender_targets_reps_in_reserve_and_caps_increase` | Cumple |
| REQ-0042 | T | `test_recommender_blocks_increase_with_pain`; bloqueo por repetición bajo la MVT visto en la demostración con A08 | Cumple |
| REQ-0043 | I | Campo `detail` de `recommendation` (`05_Interfaces.md`, anexo A) | Cumple |
| REQ-0061 | T | `test_twin_advises_stopping_with_reps_in_reserve`: un consejo por repetición, en el mismo ciclo | Cumple |
| REQ-0062 | T | `test_forecast_before_each_set_and_recommendation_after` | Cumple |
| REQ-0063 | T | `test_twin_never_receives_the_true_rir` | Cumple |
| REQ-0064 | D | Captura del panel del 7-12-2026: error medio del atleta junto al consejo; aviso sonoro y hablado con interruptor «Voz» | Cumple |
| REQ-0065 | D | Captura del panel: pregunta antes de revelar la serie y comparación de tres cifras | Cumple |
| REQ-0044 | D | Panel por SSE: cada repetición aparece al instante en la demostración | Cumple |
| REQ-0045 | D | Alertas de MOD-003 en el panel durante la demostración | Cumple |
| REQ-0046 | D | Carga, dolor y decisión con un toque cada una | Cumple |
| REQ-0047 | I | Cada serie guarda la propuesta previa (`recommendation_before`), la decisión (`ATL1.set.decision`) y lo observado (repeticiones, velocidades) | Cumple |
| REQ-0048 | — | Geometría disponible (`assets/estacion.glb`), visor no hecho | No implementado |
| REQ-0049 | D | `POST /simulate` con `{"load": 120, "reps": 5}` | Cumple |
| REQ-0050 | D | El panel muestra sensor y gemelo; el estado de la base de datos no se muestra | Parcial |
| REQ-0051 | D | 2026-12-07: el sistema se levantó con `docker compose up -d` en el PC con Windows de Anxo, distinto del de desarrollo, y simuló A08 | Cumple |
| REQ-0052 | D | `replay --athlete A08 --day 2` y `replay --session` | Cumple |
| REQ-0053 | I | Registros de cada contenedor con rotación (`docker compose logs`); no hay un log centralizado propio | Parcial |
| REQ-0054 | D | Prueba de copia y restauración del 7-12-2026 (`08_Despliegue_y_operacion.md`, apartado 5) | Cumple |
| REQ-0055 | I, D | `.github/workflows/ci.yml`: pruebas y construcción de Compose en cada cambio; primera ejecución en GitHub el 2026-12-07, correcta | Cumple |
| REQ-0056 | — | Fuera del alcance de esta entrega | No implementado |

**Resumen:** de los 43 requisitos en vigor (47 menos 2 retirados y 2 de fase 2), 36 cumplen, 4 parcialmente, 1 no
cumple (REQ-0037, deseable) y 2 deseables no están implementados (REQ-0048 y REQ-0056). Ningún imprescindible
queda sin cumplir; los parciales tienen la reserva explicada en su fila.

## 3. Validación (¿es el gemelo que hacía falta?)

La validación responde a si el gemelo sirve para su usuario (guía, cap. 5), no solo a si cumple requisitos:

- **Valor demostrado:** con atletas y días que el modelo no ha visto, el consejo de parar deja la reserva
  objetivo bastante más a menudo que la práctica habitual (64 % frente a 38 %), y para de media a 2,2
  repeticiones del fallo frente a 4,1.
- **Valor no demostrado:** si seguir el consejo mejora el entrenamiento. Los atletas del estudio no lo siguieron;
  para medirlo haría falta un estudio con el gemelo en uso (fase 2).
- **Contraste con usuarios (7-12-2026):** tres personas (entrenadora, deportista con años de experiencia y
  principiante). Entienden la pantalla (3,7 de 5) y les serviría (3,7), pero se fían poco del consejo (2,7). Sus
  comentarios produjeron siete cambios (anexo B del CONOPS), entre ellos mostrar el margen de error, el aviso
  por voz y el lenguaje llano. Falta repetir el contraste tras los cambios para ver si sube la confianza.

## 4. Registro de pruebas

| Fecha | Prueba | Resultado |
| --- | --- | --- |
| 2026-12-07 | `pytest` | 31 pruebas superadas |
| 2026-12-07 | Calibración y validación completas | Ver `07_Validacion.md` |
| 2026-12-07 | Cadena completa con los 92 días | 2.601 de 2.601 repeticiones, todas con Q = 0 y K = 0 |
| 2026-12-07 | Caída de TimescaleDB durante una simulación (REQ-0023) | Sin pérdida: 27 de 27 repeticiones en la base tras recuperarla |
| 2026-12-07 | GitHub Actions, primera ejecución | Pruebas y construcción correctas |
| 2026-12-07 | Contraste con tres usuarios | Ver anexo B del CONOPS |
| 2026-12-07 | Despliegue en el PC de Anxo (Windows, Docker Desktop) y simulación de A08 | Correcto, tras corregir la construcción en paralelo de las imágenes |
