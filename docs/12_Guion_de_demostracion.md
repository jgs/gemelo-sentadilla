# Guion de la exposición y la demostración

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-DEM · versión 0.3 · 7 de diciembre de 2026

Quince minutos con demostración en vivo y después preguntas (rúbrica, apartado B). El guion sigue el orden
que pide la rúbrica: problema → usuarios → arquitectura → demostración de extremo a extremo con una anomalía
provocada → resultados → madurez y reflexión.

## 1. Preparación (el día antes y 15 minutos antes)

| Cuándo | Qué | Comprobación |
| --- | --- | --- |
| Día antes | `git pull` y `docker compose up -d --build --force-recreate` | `docker compose ps`: todo `healthy` o `running` |
| Día antes | Ensayo completo con cronómetro | ≤ 15 min |
| Día antes | Grabar el vídeo de respaldo (sección 5) | Fichero en el escritorio |
| 15 min antes | Docker Desktop abierto y gemelo arrancado | `http://localhost:8000/health`: `sensor`, `bus`, `db`, `models` |
| 15 min antes | Navegador con tres pestañas: panel (como `administrador`), Grafana y las diapositivas | Panel sin incidencias nuevas |
| 15 min antes | Terminal abierta en la carpeta del repositorio, con letra grande | `docker compose ps` |
| 15 min antes | Volumen del portátil alto (aviso por voz) | Botón «Voz: sí» |
| 15 min antes | Si el panel tiene datos de un ensayo, recargar la página y elegir otro atleta | Panel limpio |

Atleta de la demostración: **A08** (1RM 165 kg; series de 149, 132 y 116 kg; consejo bien visible). Reserva:
A03.

## 2. Guion minuto a minuto

| Tiempo | Diapositiva o pantalla | Qué decir (idea, no texto literal) |
| --- | --- | --- |
| 0:00–1:30 | Problema | En fuerza se entrena dejando 1–3 repeticiones en reserva. Cerca del fallo la sensación engaña. La velocidad de la barra cae de forma predecible: con ella se puede saber cuántas quedan. |
| 1:30–2:30 | Usuarios y servicio | Atleta, entrenador, entrenador en formación, administrador. Servicio: «sigue o para» en cada repetición, previsión antes de la serie y carga siguiente. La persona decide. |
| 2:30–4:00 | Activo y arquitectura | Activo: 46 atletas reales del estudio de Jukic et al. (2024) reproducidos por un simulador que genera la trayectoria y la pasa por el mismo conector que usaría la cámara. Seis capas: simulador → conector → MQTT → lago + TimescaleDB → modelos → panel y Grafana. Reproducible en cualquier ordenador con un comando. |
| 4:00–10:00 | **Demostración** (sección 3) | |
| 10:00–12:30 | Resultados | Validación con atletas y días no vistos. 64 % de paradas a tiempo frente al 38 % de la regla del 20 %. Al 70 % baja al 52 %: el panel lo avisa. Solo velocidad da casi lo mismo: se mantiene la mezcla porque permite prever antes de la serie. 1RM del día con un 3,9 % de error. |
| 12:30–14:30 | Madurez y reflexión | Nivel 4 (prescriptivo) con lazo de retorno a través de la persona: es gemelo, no sombra. Errores y lecciones (sección 4). Fase 2: cámara y uso real. |
| 14:30–15:00 | Cierre | Una frase de valor y los siguientes pasos. |

## 3. Demostración (6 minutos)

1. **El gemelo está vivo (30 s).** Panel como `administrador`. Señalar la cabecera: sensor, bus, base de datos
   y gemelo, la deriva de reloj y el rol. «Antes de entrenar, el administrador sabe si puede fiarse del sistema.»
2. **El activo llega al gemelo (30 s).** Elegir A08 y pulsar **Simular**. Es su día 2, que el modelo no vio al
   calibrarse. Aparece la previsión: «con 149 kg se esperan unas 4: para hacia la 2». En la tarjeta 3D se cargan
   los discos y la barra sube y baja con la posición medida.
3. **El modelo aporta lo que el dato no da (1 min).** Cada barra es una repetición: la velocidad es el dato; el
   número dentro, las repeticiones que quedan, es el modelo. Pasa de SEGUIR a PARAR y suena el aviso. Señalar la
   línea de error del atleta y la de confianza a esa carga.
4. **Adiestramiento a ciegas (1 min).** Antes de la segunda serie, activar **A ciegas** en la cabecera. Durante
   la serie solo se ven las velocidades: ni consejo ni reserva real. Al acabar, el panel pregunta en qué
   repetición habría parado yo; respondo y entonces aparecen el consejo del gemelo, mi respuesta y la realidad.
   Desactivar **A ciegas** para la tercera serie.
5. **Anomalía provocada (1 min 30 s).** Durante la segunda serie, en la terminal:

   ```bash
   docker compose stop timescaledb
   ```

   En unos segundos (≤ 10 s) el punto «BD» se pone en rojo y aparece la incidencia «db caído». **El consejo sigue llegando**: el
   gemelo no depende de la base de datos para decidir, y la ingesta guarda lo pendiente en el lago. Después:

   ```bash
   docker compose start timescaledb
   ```

   Incidencia «db recuperado». En Grafana, las repeticiones de la serie están todas: no se ha perdido nada
   (REQ-0023).

   **Variante con fallo del sensor** (si se prefiere una anomalía del propio activo, o como segunda anomalía): en
   lugar de pulsar **Simular**, lanzar la sesión desde la terminal tapando el marcador en la repetición 3 de la
   serie 2:

   ```bash
   docker compose run --rm replay --athlete A08 --day 2 --speed 20 --fallo 2:3
   ```

   La barra de esa repetición sale en gris y aparece la alarma «Repetición con dato no fiable (marcador
   perdido)» de MOD-003. El gemelo no la usa para estimar, pero la cuenta: el consejo sigue llegando en la 4 y
   siguientes sin retrasarse (REQ-0066), y la propuesta de carga no sube. Es un modo de fallo de la ficha de
   MOD-003 provocado en directo.
6. **Lazo de retorno (1 min).** Al cerrar la serie aparece la propuesta de carga como rango, con sus razones.
   Pulsar **Ajustar**: la decisión queda registrada y la próxima propuesta tiene en cuenta el rendimiento del día.
   Señalar en la cabecera el 1RM estimado hoy.
   Opcional (30 s, si sobra tiempo): botón **Vista 3D** del panel. Pulsar «Barra olímpica» en el árbol y una
   repetición en la línea de tiempo: la escena la reproduce y el inspector enseña sus tags con Q y K.
7. **Grafana (30 s).** RIR estimado frente al real de todas las series.

Si algo falla en directo: decirlo sin dramatizar, pulsar **Simular** con A03 y, si tampoco va, poner el vídeo
de respaldo.

## 4. Reflexión crítica (lo que conviene decir antes de que lo pregunten)

- **Errores cometidos:** la primera versión del 1RM extrapolaba la recta carga–velocidad hasta la velocidad
  mínima y sobreestimaba un 14 %; se cambió a la relación individual velocidad–%1RM (3,9 %). Calibrar con las
  velocidades del transductor y luego medir con otra cadena bajaba el acierto: hay que calibrar con el mismo
  instrumento con el que se mide.
- **Lo que no está demostrado:** que seguir el consejo mejore el entrenamiento (los atletas del estudio no lo
  siguieron), la propuesta de carga (cargas fijas en el estudio) y la cámara (fase 2).
- **Lecciones:** separar atletas de desarrollo y de prueba evita engañarse; enseñar el margen de error cambia
  la conversación con el usuario; el contraste con tres personas cambió siete cosas del panel.
- **Evolución:** cámara del móvil, uso real con atletas propios, repetir el contraste y medir si sube la
  confianza.

## 5. Vídeo de respaldo

Con el gemelo arrancado, grabar la pantalla (en Windows, `Win + Alt + R` con la barra de juegos, o la
herramienta Recortes en modo vídeo) mientras se hacen los pasos 1 a 7 de la sección 3. Unos 4 minutos. Solo se
usa si la demostración en vivo falla: la rúbrica puntúa la demostración en directo.

## 6. Preguntas probables

| Pregunta | Respuesta corta |
| --- | --- |
| ¿Es un gemelo o una sombra digital? | Gemelo de nivel 4: el modelo prescribe (parar, carga siguiente) y la persona cierra el lazo. Si nadie actuara sobre la recomendación, sería una sombra, y se diría así. |
| ¿Por qué un conjunto público y no tus datos? | Da el RIR real de cada repetición, que grabándome exigiría llegar al fallo en cada serie. Es reproducible y sin riesgo. La cámara es fase 2 y el conector ya existe. |
| ¿Cómo sabes que no has ajustado los resultados a los datos? | Calibro con el día 1 y valido con el día 2; las decisiones de diseño se toman con 23 atletas y las cifras se dan con los otros 23. |
| ¿Por qué no aprendizaje automático? | 3 series por atleta y día: un modelo físico-estadístico individual con pocos parámetros es más robusto y explicable. |
| Si solo velocidad da lo mismo, ¿para qué la mezcla? | Con 69 series la diferencia no es significativa. La parte de capacidad permite prever antes de empezar en qué repetición parar, cosa que la velocidad sola no puede. |
| ¿Por qué falla más al 70 %? | Con cargas ligeras la velocidad cae poco entre repeticiones hasta muy cerca del fallo. El estudio original vio lo mismo. El panel muestra confianza baja a esa carga. |
| ¿Qué pasa si se cae la base de datos? | Lo acabamos de ver: el consejo sigue, la incidencia queda registrada y no se pierden datos. |
| ¿Y la seguridad? | Usuarios por rol en el bus y el panel, sin acceso anónimo. Sin TLS: solo para red local, declarado. |
| ¿Por qué MQTT? | Publicación-suscripción ligera, fácil de grabar y reinyectar, estándar en IoT. |
| ¿Cuánto cuesta? | Cero: código abierto y un ordenador. |

Diapositivas de la exposición: se entregan aparte en PowerPoint o PDF.
