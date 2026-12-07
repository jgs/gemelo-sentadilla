# Protocolo de sesión y de recogida de datos

Este protocolo es lo primero que hay que poner en marcha: los modelos necesitan entre 12 y 18 sesiones
grabadas antes de poder calibrarse y validarse por separado. **Empieza a grabar esta semana**, aunque el
gemelo todavía no esté terminado. Si el conector aún no está en marcha, graba el vídeo en el móvil: se puede
procesar después con `python -m gemelo.vision.connector --source video.mp4 --file-clock`.

## 1. Montaje (una vez)

1. **Marcador:** pega un círculo de cartulina o cinta **verde fluorescente** de unos 5 cm en el centro del
   disco exterior del lado de la cámara. Es lo único que el sistema sigue. Evita ropa o fondo verdes.
2. **Cámara:** móvil en un trípode (o apoyado en algo estable) **perpendicular a la barra**, a la altura de
   la barra cuando estás de pie y a 2–3 m de distancia. Encuadre horizontal en el que quepa todo el
   recorrido de la barra con margen arriba y abajo.
3. **Luz:** sin contraluz; mejor luz de frente o lateral. Si el panel dice que pierde el marcador, cambia la
   luz antes que el código.
4. **App:** instala gratis *IP Webcam* (Android) o *DroidCam* (Android/iOS). Pon 1280×720 y la máxima tasa de
   fotogramas que permita (60 fps si puede, mínimo 30).
5. **Escala:** el sistema la calcula sola con el disco de 450 mm. Si falla, mide en una foto cuántos píxeles
   ocupa el diámetro del disco y pon `PX_PER_M = píxeles / 0,45` en `.env`.
6. **Discos:** pesa cada disco una vez en una báscula y apunta la masa en `config/maqueta.json`
   (configuración *as-built*). Haz una foto de la etiqueta de la barra.

## 2. Estructura de cada sesión

La clave es que los datos permitan **identificar** los modelos: MOD-001 necesita varias cargas en fresco y
MOD-002 necesita descansos distintos.

| Bloque | Qué hacer | Para qué sirve |
| --- | --- | --- |
| Aproximación | 3–4 series de 2–3 repeticiones a ~50, 65, 80 y 90 % de tu carga de trabajo, a máxima intención de velocidad, con 2–3 min de descanso. Márcalas como «Aproximación». | Calibrar el perfil carga–velocidad del día (MOD-001). |
| Trabajo | Las series programadas (por ejemplo, 4 × 5). Márcalas como «Trabajo». | Medir la fatiga (MOD-002). |
| Descansos | **Alterna 2 y 4 minutos** entre series de trabajo (por ejemplo, 2, 4, 2). Una sesión sí y otra no, empieza por 4. | Sin esta variación es imposible saber qué efecto tiene el descanso. |
| Intención | Todas las subidas a la máxima velocidad posible con buena técnica. | Si se sube despacio a propósito, la velocidad deja de medir el esfuerzo. |
| Después de cada serie | RPE (1–10), dolor sí/no y qué hiciste con la recomendación. | Cierre del lazo y salvaguardas. |

**Seguridad:** barras de seguridad siempre a la altura adecuada. No se entrena hasta el fallo para validar el
modelo. Si hay dolor, se marca y se para.

## 3. Calendario de datos

| Semanas | Sesiones | Uso de los datos |
| --- | --- | --- |
| 1–2 | 5–6 | Puesta a punto de la cámara y primeras sesiones de calibración |
| 3–4 | 5–6 | Calibración de MOD-001 y MOD-002 |
| 4–5 | 4–6 | **Validación** con sesiones no usadas para calibrar; el recomendador se usa en real |

Regla de partición: las sesiones se asignan a calibración o validación **por fecha** (las últimas 4–6 para
validar), nunca repetición a repetición, para que la validación sea independiente.

## 4. Series de validación de la velocidad (REQ-0018)

En 2 sesiones, sujeta un segundo móvil a la barra (con cinta, cerca del disco, que no pueda caer) con la app
gratuita **phyphox** en modo «Aceleración (sin g)» y exportación CSV. Haz 3 series de 5 repeticiones a cargas
distintas. Se compara la velocidad de cada repetición calculada a partir de la aceleración con la de la
visión. Objetivo: MAE ≤ 0,05 m/s en al menos 30 repeticiones.

## 5. Antes de cada sesión (lista rápida)

- [ ] Portátil y móvil en la misma Wi-Fi; `docker compose up -d` y `docker compose --profile camera up -d edge_vision`
- [ ] Panel (http://localhost:8000) con los puntos «cámara» y «gemelo» en verde
- [ ] Marcador visible en todo el recorrido (haz una repetición con la barra vacía y mira que aparezca)
- [ ] Carga y tipo de serie introducidos antes de cada serie
- [ ] Al acabar: `scripts/backup.sh`
