# Guion de la exposición y la demostración

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-DEM · versión 0.4 · 8 de diciembre de 2026

Quince minutos con demostración en vivo y después preguntas (rúbrica, apartado B). El guion sigue el orden
que pide la rúbrica: problema, usuarios, arquitectura, demostración de extremo a extremo con una anomalía
provocada, resultados y, para terminar, madurez y reflexión.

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

Atleta de la demostración: A08 (1RM 165 kg; series de 149, 132 y 116 kg; consejo bien visible). Reserva:
A03.

## 2. Guion minuto a minuto

| Tiempo | Diapositiva o pantalla | Qué decir (idea, no texto literal) |
| --- | --- | --- |
| 0:00–1:30 | Problema | En fuerza se entrena dejando 1–3 repeticiones en reserva, pero cerca del fallo la sensación engaña. Lo que sí cae de forma predecible es la velocidad de la barra, y con ella se puede saber cuántas quedan. |
| 1:30–2:30 | Usuarios y servicio | Los usuarios son el atleta, el entrenador, el entrenador en formación y el administrador. El gemelo les dice «sigue» o «para» en cada repetición, les da una previsión antes de la serie y les propone la carga siguiente. Pero quien decide es la persona. |
| 2:30–4:00 | Activo y arquitectura | El activo son 46 atletas reales del estudio de Jukic et al. (2024). Un simulador genera la trayectoria de la barra y la pasa por el mismo conector que usaría la cámara. La arquitectura tiene seis capas: simulador, conector, MQTT, lago y TimescaleDB, modelos y, arriba del todo, panel y Grafana. Y todo esto se levanta en cualquier ordenador con un comando. |
| 4:00–10:00 | Demostración (sección 3) | |
| 10:00–12:30 | Resultados | He validado con atletas y días que el modelo no había visto. Consigue un 64 % de paradas a tiempo, frente al 38 % de la regla del 20 %. Al 70 % baja al 52 %, y el panel lo avisa. Con solo la velocidad sale casi lo mismo, pero mantengo la mezcla porque deja prever antes de la serie. Y el 1RM del día sale con un 3,1 % de error en los atletas de prueba. |
| 12:30–14:30 | Madurez y reflexión | Es nivel 4, prescriptivo: el consejo de parar es una prescripción validada (64 % frente a 38 %), y la propuesta de carga, también prescriptiva, está implementada pero sin validar. El lazo de retorno pasa por la persona: por eso es un gemelo y no una sombra. Cuento los errores y lo que aprendí (sección 4). La fase 2 es la cámara y el uso real. |
| 14:30–15:00 | Cierre | Cierro con una frase sobre lo que aporta y con los siguientes pasos. |

## 3. Demostración (6 minutos)

1. **El gemelo está vivo (30 s).** Panel como `administrador`. Señalar la cabecera: sensor, bus, base de datos
   y gemelo, la deriva de reloj y el rol. «Antes de entrenar, el administrador sabe si puede fiarse del sistema.»
2. **El activo llega al gemelo (30 s).** Elegir A08 y pulsar «Simular». «Este es su día 2, que el modelo no vio
   al calibrarse.» Aparece la previsión: «con 149 kg se esperan unas 4: para hacia la 2». En la tarjeta 3D se cargan
   los discos y la barra sube y baja con la posición medida.
3. **El modelo aporta lo que el dato no da (1 min).** «Cada barra es una repetición. La velocidad es el dato; el
   número de dentro, las repeticiones que quedan, lo pone el modelo.» Pasa de SEGUIR a PARAR y suena el aviso.
   Señalar la línea de error del atleta y la de confianza a esa carga.
   A ×20 una serie pasa en uno o dos segundos y el descanso de 10 min se queda en 30 s. Por eso lo que hay que
   señalar se señala en el resumen de la serie, al cerrarse, y las acciones en la terminal se hacen en el descanso.
4. **Anomalía principal: caída de la base de datos (1 min 30 s).** Es la que ensayo y la que hago siempre. En el descanso entre la primera y la segunda serie, en la terminal:

   ```bash
   docker compose stop timescaledb
   ```

   En unos segundos (≤ 10 s) el punto «BD» se pone en rojo y aparece la incidencia «db caído». «Fijaos en que el
   consejo sigue llegando: el gemelo no depende de la base de datos para decidir, y la ingesta guarda lo pendiente
   en el lago.» Después:

   ```bash
   docker compose start timescaledb
   ```

   La segunda serie llega con la base caída. Al terminar, en el descanso siguiente, arrancarla otra vez. Aparece la
   incidencia «db recuperado». La ingesta tarda uno o dos minutos en volcar lo pendiente, así que Grafana se
   enseña al final de la demostración: «En Grafana están todas las repeticiones de la serie: no se ha perdido
   nada» (REQ-0023).

   Fallo del sensor, solo para preguntas o si sobra tiempo (no entra en los 15 minutos): en
   lugar de pulsar «Simular», lanzar la sesión desde la terminal tapando el marcador en la repetición 3 de la
   serie 2:

   ```bash
   docker compose run --build --rm replay --athlete A08 --day 2 --speed 20 --fallo 2:3
   ```

   La barra de esa repetición sale en gris y aparece la alarma «Repetición con dato no fiable (marcador
   perdido)» de MOD-003. «El gemelo no usa esa repetición para estimar, pero la cuenta: el consejo sigue llegando
   en la 4 y siguientes sin retrasarse, y la propuesta de carga no sube. Lo que acabo de provocar en directo es un
   modo de fallo de la ficha de MOD-003, el del marcador perdido.» (REQ-0066)
5. **Adiestramiento a ciegas (1 min).** En el descanso antes de la tercera serie, activar «A ciegas» en la
   cabecera. Durante la serie solo se ven las velocidades, sin consejo ni reserva real. Al acabar, el panel me
   pregunta en qué repetición habría parado yo; respondo, y entonces aparecen el consejo del gemelo, mi respuesta y
   la realidad.
6. **Lazo de retorno (1 min).** Al cerrar la serie aparece la propuesta de carga como rango, con sus razones.
   Pulsar «Ajustar»: la decisión queda registrada y la próxima propuesta tiene en cuenta el rendimiento del día.
   Como el atleta reproducido no puede obedecer, enseño la consecuencia de la propuesta con la consulta «¿qué pasa
   si…?» (REQ-0049), con la carga que proponga el panel (aquí, 140 kg):

   ```bash
   curl -s -u operador:operador -H 'Content-Type: application/json' \
     -d '{"load": 140, "reps": 5}' http://localhost:8000/simulate
   ```

   Devuelve las repeticiones previstas hasta el fallo y en cuál pararía. «Con una persona real, aquí es donde el
   lazo se cierra.»
   Señalar en la cabecera el 1RM estimado hoy.
   Opcional (30 s, si sobra tiempo): botón «Vista 3D» del panel. Pulsar «Barra olímpica» en el árbol y una
   repetición en la línea de tiempo; la escena la reproduce y el inspector enseña sus tags con Q y K.
7. **Grafana (30 s).** Enseñar el RIR estimado frente al real en todas las series.

Si algo falla en directo, decirlo con naturalidad, pulsar «Simular» con A03 y, si tampoco va, poner el vídeo de
respaldo.

## 4. Reflexión crítica (lo que conviene decir antes de que lo pregunten)

Errores que cometí. La primera versión del 1RM extrapolaba la recta carga–velocidad hasta la velocidad mínima y
sobreestimaba un 14 %, así que la cambié a la relación individual velocidad–%1RM (3,9 %). También calibraba con
las velocidades del transductor y luego medía con otra cadena, y eso bajaba el acierto: hay que calibrar con el
mismo instrumento con el que se mide.

Lo que no está demostrado. No sé si seguir el consejo mejora el entrenamiento, porque los atletas del estudio no
lo siguieron. Tampoco está validada la propuesta de carga, ya que en el estudio las cargas eran fijas, ni la
cámara, que queda para la fase 2.

Lo que aprendí. Separar atletas de desarrollo y de prueba evita engañarse. Enseñar el margen de error cambia la
conversación con el usuario. Y el contraste con tres personas me hizo cambiar seis cosas del panel.

Cómo seguiría. Con la cámara del móvil y uso real con atletas propios; después repetiría el contraste y mediría
si sube la confianza.

## 5. Vídeo de respaldo

Con el gemelo arrancado, grabar la pantalla (en Windows, `Win + Alt + R` con la barra de juegos, o la
herramienta Recortes en modo vídeo) mientras se hacen los pasos 1 a 7 de la sección 3. Unos 4 minutos. Solo se
usa si la demostración en vivo falla: la rúbrica puntúa la demostración en directo.

## 6. Preguntas probables

| Pregunta | Respuesta corta |
| --- | --- |
| ¿Es un gemelo o una sombra digital? | Es un gemelo de nivel 4: el modelo prescribe (parar, carga siguiente) y la persona cierra el lazo. Si nadie actuara sobre la recomendación, sería una sombra, y lo diría tal cual. |
| ¿Por qué un conjunto público y no tus datos? | Porque da el RIR real de cada repetición, y grabándome tendría que llegar al fallo en cada serie para conocerlo. Además, es reproducible y sin riesgo. La cámara queda para la fase 2, y el conector ya existe. |
| ¿Cómo sabes que no has ajustado los resultados a los datos? | Calibro con el día 1 y valido con el día 2. Y las decisiones de diseño las tomé con 23 atletas, mientras que las cifras las doy con los otros 23. |
| ¿Por qué no aprendizaje automático? | Hay 3 series por atleta y día. Con tan pocos datos, un modelo físico-estadístico individual con pocos parámetros es más estable y se puede explicar. |
| Si solo velocidad da lo mismo, ¿para qué la mezcla? | Con 69 series la diferencia no es significativa. Pero la parte de capacidad deja prever, antes de empezar, en qué repetición parar, y eso la velocidad sola no puede hacerlo. |
| ¿Por qué falla más al 70 %? | Porque con cargas ligeras la velocidad cae poco entre repeticiones hasta que estás muy cerca del fallo. El estudio original vio lo mismo, y por eso el panel muestra confianza baja a esa carga. |
| ¿Qué pasa si se cae la base de datos? | Lo acabamos de ver: el consejo sigue, la incidencia queda registrada y no se pierden datos. |
| ¿Y la seguridad? | Hay usuarios por rol en el bus y en el panel, sin acceso anónimo. La demo usa la configuración de laboratorio, sin TLS, solo en red local. La de producción (`docker-compose.prod.yml`) cifra el bus y el panel con TLS y obliga a cambiar las contraseñas. |
| ¿Por qué MQTT? | Porque es publicación-suscripción ligera, fácil de grabar y reinyectar, y es un estándar en IoT. |
| ¿Cuánto cuesta? | Nada: es código abierto y un ordenador. |

Diapositivas de la exposición: se entregan aparte en PowerPoint o PDF.
