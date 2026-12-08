# Informe de validación de modelos

Generado automáticamente por `python -m gemelo.calibrate` el 2026-12-07. No editar a mano.

## Datos y protocolo

- Conjunto público de Jukic et al. (2024), 46 atletas, sentadilla trasera, series hasta el fallo al 90, 80 y 70 % de 1RM en dos días (SHA-256 del fichero comprobado).
- Calibración con el **día 1** de cada atleta; validación con su **día 2**, no usado para calibrar.
- Decisiones de diseño (peso w de MOD-002 y margen de parada) elegidas en 23 atletas de desarrollo; las métricas se dan en los otros 23 atletas de prueba.
- Seleccionado: w = 0,50, margen = 1,0 repeticiones sobre el RIR objetivo de 2.

## Resultados en los atletas de prueba

| Métrica | Gemelo (MOD-002) | Solo velocidad | Solo capacidad | Regla de pérdida 20 % |
| --- | --- | --- | --- | --- |
| Error absoluto medio de RIR, todas las repeticiones | 1,44 | 1,55 | 1,76 | — |
| Error absoluto medio de RIR, repeticiones con RIR real ≤ 4 | 1,21 | 1,26 | 1,50 | — |
| Repeticiones con RIR real ≤ 4 estimadas a ±1 | 55 % | 58 % | 40 % | — |
| Series en que el consejo de parar llega con RIR real 1–3 | 64 % | 65 % | 52 % | 38 % |
| Series en que el consejo llega en el fallo (RIR 0) o no llega | 17 % | 16 % | 17 % | 19 % |
| RIR real medio al parar (objetivo 2) | 2,17 | 2,29 | 2,38 | 4,07 |

Series evaluadas: 69 (637 repeticiones). Con tan pocas series, la incertidumbre es grande: el intervalo de confianza del 95 % de la fila «RIR real 1–3» del gemelo va del 52 % al 74 %.

Por carga (gemelo, atletas de prueba):

| Carga | Series | Error medio de RIR (RIR real ≤ 4) | Parada con RIR real 1–3 | Parada en el fallo o sin consejo |
| --- | --- | --- | --- | --- |
| 90 % | 23 | 1,01 | 70 % | 13 % |
| 80 % | 23 | 1,03 | 70 % | 9 % |
| 70 % | 23 | 1,54 | 52 % | 30 % |

Cadena completa (simulador → trayectoria → detector de repeticiones → MOD-002 en vivo), mismos atletas. Aquí cada atleta se calibra con su día 1 medido por la misma cadena, como se haría en un despliegue real (calibrar con el instrumento con el que se mide):

- Error de la medida de velocidad frente al transductor del estudio: 0,014 m/s de media (sesgo 0,011).
- Consejo de parar con RIR real 1–3: 61 %; en el fallo o sin consejo: 20 %; RIR real medio al parar: 2,12.

Otros resultados en los atletas de prueba:

- MOD-001: error absoluto medio de la velocidad de la primera repetición del día 2 = 0,038 m/s.
- MOD-002, capacidad: error absoluto medio en repeticiones hasta el fallo = 1,7 (sesgo 0,2).

## MOD-001: 1RM del día (REQ-0037, umbral ±5 %)

El 1RM del día 2 se estima sin conocerlo: la relación velocidad–%1RM de cada atleta se calibra en su día 1 y se aplica a la velocidad de la primera repetición de cada serie del día 2. Método elegido en los atletas de desarrollo: **media de las series** (alternativas: media de las series 4,7 %, mediana de las series 5,3 %, solo la serie más pesada 6,6 %).

| Atletas | n | Error absoluto medio | Sesgo | Dentro de ±5 % | v0.1: extrapolar a la MVT (error medio / ±5 %) |
| --- | --- | --- | --- | --- | --- |
| Desarrollo | 22 | 4,7 % | -2,5 % | 59 % | 13,6 % / 26 % |
| Prueba | 23 | 3,1 % | -0,4 % | 83 % | 15,3 % / 41 % |
| Todos | 45 | 3,9 % | -1,4 % | 71 % | 14,4 % / 33 % |

Lectura: el error medio queda por debajo del 5 % en desarrollo, prueba y en conjunto, frente al 14 % de la versión anterior. Reservas: un 29 % de los atletas queda fuera de ±5 % (el error medio cumple, el caso individual no siempre); los atletas cuyo día 1 no da pendiente negativa no tienen estimación; y el estudio midió el 1RM una sola vez, así que se valida que el perfil recupera ese 1RM, no que detecte cambios de fuerza entre días.

## Lectura crítica

- Las columnas «solo velocidad» y «solo capacidad» son las alternativas descartadas; la regla de pérdida del 20 % es la práctica habitual en entrenamiento basado en velocidad y sirve de referencia.
- Frente a la regla del 20 %, el gemelo acierta en bastantes más series y para mucho más cerca del objetivo. Frente a «solo velocidad», la diferencia no es significativa con 69 series: se eligió la mezcla en los atletas de desarrollo y se mantiene porque reduce el error medio de RIR y porque la parte de capacidad permite prever antes de empezar en qué repetición parar, cosa que la velocidad sola no puede.
- El error crece en la carga ligera (70 %), donde la velocidad cae poco entre repeticiones; Jukic et al. (2024) observaron lo mismo. Es la principal limitación del consejo.
- Los atletas completaron todas las series hasta el fallo; el gemelo no influyó en ellas. La validación mide si el consejo habría llegado en el momento adecuado, no su efecto sobre el entrenamiento.
- Descansos fijos de 10 min: el efecto del descanso no se puede estimar con estos datos y queda fuera del modelo.
