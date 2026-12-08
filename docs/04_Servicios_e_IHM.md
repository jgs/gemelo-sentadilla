# Servicios e interfaz con las personas

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-IHM · versión 0.3 · 7 de diciembre de 2026

## 1. Objeto

Este documento corresponde al paso 7 del método de la guía y explica cómo llega el valor del gemelo a cada
usuario: qué servicios se ejecutan en vivo, en qué pantallas aparecen, cómo funcionan las alertas y cómo se
enseña al usuario cuánto puede fiarse de cada cosa. El diseño interno está en `03_Diseno.md`, los mensajes y la API en
`05_Interfaces.md` y los modelos en `07_Fichas_de_modelo.md`.

Todo el documento parte de una regla de diseño: el gemelo aconseja y la persona decide (DD-10). Por eso
ningún servicio actúa sobre el activo; todos terminan en algo que una persona lee u oye.

## 2. Usuarios y lo que necesitan

| Usuario (rol) | Momento | Necesita | Dónde lo encuentra |
| --- | --- | --- | --- |
| Atleta (operador) | Durante la serie, sin mirar con calma | Saber si sigue o para, sin pensar | Veredicto SEGUIR/PARAR, frase llana y aviso por voz |
| Entrenador (operador) | Entre series | Por qué el gemelo dice lo que dice y cuánto acierta | Previsión, razones de la propuesta, error del atleta, confianza por carga |
| Entrenador en formación (operador) | Al acabar cada serie | Comparar su intuición con la realidad | Pregunta «¿en qué repetición habrías parado?» y comparación con el RIR real |
| Administrador | Antes y después de la sesión | Saber si el gemelo es fiable ahora y qué ha fallado | Estado de componentes en la cabecera e incidencias |
| Observador | Cuando quiera | Ver la evolución sin tocar nada | Panel en solo lectura y Grafana |

Las necesidades salen del CONOPS (secciones 5 y 6). El contraste con tres personas reales (anexo B del
CONOPS) cambió la forma de atender varias de ellas, como se explica en las secciones 5 y 7.

## 3. Catálogo de servicios

| N.º | Servicio | Pregunta que responde | Cuándo | Modelo | Nivel | Requisitos |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | Previsión de la serie | Con esta carga, ¿cuántas repeticiones haré y dónde paro? | Al fijar la carga | MOD-002 (capacidad) | Predictivo | REQ-0062 |
| S2 | Consejo de seguir o parar | ¿Cuántas me quedan? ¿Sigo? | Tras cada repetición, < 2 s | MOD-002 (mezcla) | Prescriptivo | REQ-0044, REQ-0061, REQ-0064 |
| S3 | Propuesta de carga | ¿Qué pongo en la siguiente serie? | Al cerrar la serie | Recomendador sobre MOD-002 | Prescriptivo | REQ-0036, REQ-0040 a REQ-0043 |
| S4 | 1RM del día | ¿Cómo estoy hoy de fuerza? | Al cerrar cada serie | MOD-001 v0.2 | Diagnóstico | REQ-0037 |
| S5 | Alertas | ¿Hay algo que deba saber ya? | Tras cada repetición o serie | MOD-003 | Diagnóstico | REQ-0045 |
| S6 | ¿Qué pasa si…? | ¿Y si pongo 120 kg × 5? | A demanda (`POST /simulate`) | MOD-002 | Predictivo | REQ-0049 |
| S7 | Comparación con la percepción (modo «A ciegas») | ¿Acierto yo más o menos que el gemelo? | Al cerrar la serie | RIR real del simulador | Adiestramiento | REQ-0065 |
| S8 | Vigilancia del gemelo | ¿Puedo fiarme del sistema ahora? | Cada 5 s | — | Monitorización | REQ-0024, REQ-0050, REQ-0053 |

Los servicios S1 a S3 cierran el lazo de retorno del gemelo: el dato alimenta el modelo, el modelo da un
consejo, la persona decide y de esa decisión sale el dato siguiente. La decisión queda registrada
(`ATL1.set.decision`), así que se puede medir si el consejo se sigue o no.

## 4. Pantallas

### 4.1 Panel de decisión (`http://localhost:8000`)

Es una sola página, pensada para leerse a 2–3 m en una pantalla o en un portátil junto a la barra.

| Zona | Contenido | Servicio |
| --- | --- | --- |
| Cabecera | Atleta, 1RM calibrado y 1RM estimado hoy; estado de sensor (con segundos desde el último latido), bus, base de datos y gemelo; deriva de reloj; rol del usuario; voz sí/no | S4, S8 |
| Serie en curso | Veredicto SEGUIR/PARAR muy grande, frase llana, RIR estimado, error del atleta, confianza a esta carga, previsión y tiempo de descanso; a la derecha, la barra en 3D | S1, S2 |
| Barras | Una por repetición: altura = velocidad, número = RIR estimado, debajo el RIR real al acabar la serie; al cerrar la serie, la pregunta «¿dónde habrías parado?» con su respuesta en el mismo recuadro | S2, S7 |
| Propuesta de carga | Acción (subir, mantener, bajar), rango de carga y razones; aviso de que no está validada con datos reales; botones Seguir, Ajustar y Anular junto a la propuesta | S3 |
| Antes y después de la serie | Atleta, Simular, carga, objetivo; dolor | S1 |
| Alertas | Una línea por serie y modo de fallo, máximo seis | S5 |
| Incidencias | Últimas caídas y recuperaciones (solo administrador) | S8 |
| ¿Cuánto acierta? | Resultados de la validación con atletas no vistos frente a la regla del 20 % | — |

### 4.2 Vista del gemelo (`http://localhost:8000/gemelo`)

La misma información que el panel, ordenada como la maqueta y no como la decisión. Sirve para explicar el gemelo
y para revisar una serie, no para entrenar (en la serie se mira el panel, 4.1).

| Zona | Qué muestra |
|---|---|
| Cabecera | Atleta y 1RM, serie y carga, sesión y diagnóstico: «N alarmas en la sesión». Al pulsarlo se listan las alarmas y avisos por serie, y cada una lleva a su repetición. Se separa a propósito del color del atleta, que es el consejo de la repetición |
| Instante | Encima de la escena: «En vivo · serie 2 · rep. 3» o «Histórico · serie 1 · rep. 3», con botón para volver |
| Explorador | Árbol de la maqueta (`GET /maqueta`) con buscador, número de tags y alarmas por elemento, y un ojo para ocultar cada uno en la escena |
| Escena 3D | Rack con barras de seguridad, atleta, barra con los discos que forman la carga, marcador y sensor. La altura de la barra es la medida (10 Hz); la postura del atleta se deduce de ella. El color del atleta es el consejo (verde seguir, rojo parar). Etiquetas flotantes con velocidad, reserva estimada y real, carga y fps del sensor |
| Inspector | Sin selección: resumen del atleta, instante y alertas. Con un elemento: atributos de la maqueta, geometría, tags vinculados con valor, Q, K y antigüedad (catálogo `GET /tags`), modelos que lo usan y sus alertas |
| Línea de tiempo | Una marca por repetición, coloreada por el consejo. Al elegir una, el inspector muestra los valores de esa repetición y la escena la reproduce (bajada a 0,5 m/s, subida a su velocidad media real). «En vivo» vuelve al instante actual. En el histórico, cada tag muestra solo su valor en esa repetición o en esa serie («Origen»), nunca el de la serie que esté entrando, y «no registrado» si no lo hay |

Se dibuja en `canvas` sin librerías, igual que la tarjeta 3D del panel (DD-11). La postura es solo ilustrativa,
porque el gemelo no mide el cuerpo del atleta; eso queda para la fase 2, con cámara (REQ-0012).

### 4.3 Grafana (`http://localhost:3000`)

Grafana está pensado para mirar los datos después, no durante la serie: velocidad media por repetición, pérdida de velocidad por serie, RIR
estimado frente al real, recomendaciones y alertas, muestras por segundo del sensor y altura de la barra en
directo. La lectura es anónima; para editar hace falta el usuario de Grafana.

### 4.4 API

Todo lo que muestra el panel sale de la API documentada en `05_Interfaces.md` (sección 5.3) y en
`/docs` (OpenAPI). Sobre ella podría construirse cualquier otra interfaz, como una aplicación móvil o un reloj.

## 5. Cómo se enseña la confianza

Un consejo sin su margen de error invita a fiarse demasiado o a no fiarse nada. En el contraste, la confianza
fue la nota más baja (2,7 de 5) y la entrenadora pidió ver «cuánto acierta» junto al consejo, así que el panel
lo enseña en tres niveles:

1. **Para este atleta:** «cerca del fallo, el gemelo se equivoca de media en 0,7 repeticiones», calculado con
   su día 2, que no se usó para calibrar (REQ-0064).
2. **Para esta carga:** confianza alta, media o baja según cómo funcionó el consejo con los atletas de prueba
   a esa carga (`07_Validacion.md`):

   | Carga | Consejo a tiempo (RIR real 1–3) | Llega en el fallo o no llega | Confianza mostrada |
   | --- | --- | --- | --- |
   | ≈ 90 % | 70 % | 13 % | Alta |
   | ≈ 80 % | 70 % | 9 % | Alta |
   | ≈ 70 % | 52 % | 30 % | Baja, con el aviso «si notas que no sale otra, para aunque diga seguir» |

   Umbrales: alta ≥ 65 %, media ≥ 55 %, baja por debajo.
3. **Para el sistema:** la tarjeta «¿Cuánto acierta?» con la comparación frente a la regla habitual del 20 %.

La propuesta de carga lleva siempre la advertencia de que no se ha podido validar, ya que las cargas del
estudio eran fijas. Además, la muestro como rango porque la principiante del contraste se tomaba la cifra
exacta al pie de la letra.

## 6. Sistema de alertas

| Modo | Señal | Aviso | Alarma | Qué ve la persona |
| --- | --- | --- | --- | --- |
| REP_LENTA | Velocidad media de la repetición | < MVT del atleta + 0,11 m/s | < MVT + 0,06 m/s | «Repetición a 0,36 m/s: muy cerca del fallo (alarma por debajo de 0,40; umbral mínimo 0,34)» |
| VL_EXCESIVA | Pérdida de velocidad de la serie | > 20 % | > 30 % | «Pérdida de velocidad del 45 %» |
| DOLOR | Marca de dolor | — | = 1 | Alerta y bloqueo de subidas de carga |
| DATO_NO_VALIDO | Q o K de cualquier tag | — | Q ≠ 0 o K ≠ 0 | La repetición se pinta en gris y no se usa |
| DESVIO | Desvío horizontal | Fase 2 (necesita trayectoria real) | | |

Las alertas se presentan en una línea por serie y modo (la última sustituye a la anterior), con seis como
máximo, los avisos en amarillo y las alarmas en rojo. El paso a PARAR suena una sola vez por serie (pitido y
«Para. Te quedan unas N.»); añadí el sonido porque el principiante del contraste no iba a girar la cabeza para
leer. Las alertas del propio gemelo (sensor, bus, base de datos) no se mezclan con las del atleta, sino que van
a «Incidencias».

## 7. Principios de la interfaz y de dónde salen

| Principio | Origen |
| --- | --- |
| Lo que hay que hacer, en una palabra y muy grande | Deportista con experiencia: «quiero ver sigue o para en grande» |
| Lenguaje llano en vez de jerga («te quedan unas 2» y no «RIR 2») | Principiante: «dos en reserva» le confundía |
| El margen de error, al lado del consejo | Entrenadora: «¿cuánto acierta?» |
| Preguntar antes de enseñar la realidad, sin pistas | Entrenadora: preguntaría primero al atleta. En mi prueba del 7-12-2026 el panel enseñaba el consejo y la reserva real antes de que respondiera: el modo «A ciegas» oculta ambos hasta la respuesta |
| No mezclar sesiones | Prueba del 7-12-2026: al cambiar de atleta se veían datos del anterior; ahora todo se limpia al cambiar de atleta o de sesión |
| Avisos por voz, desactivables | Principiante: no iba a girar la cabeza |
| Propuestas como rango y marcadas como orientativas | Principiante: tomaba la cifra exacta como orden |
| Sin dependencias externas, funciona sin Internet | Gimnasio sin buena conexión (DD-11) |

## 8. Roles y permisos

| Rol | Ve | Puede hacer |
| --- | --- | --- |
| Observador | Todo el panel salvo incidencias | Nada |
| Operador | Lo mismo | Fijar carga, marcar dolor y decisión, responder a la pregunta de percepción, Simular |
| Administrador | Todo, incluidas incidencias | Todo lo anterior; además recalibra, copia y restaura desde la línea de órdenes |

Detalle técnico y contraseñas: `05_Interfaces.md` (sección 4.4) y `08_Despliegue_y_operacion.md` (sección 6).

## 9. Verificación

| Requisito | Cómo se comprueba | Resultado |
| --- | --- | --- |
| REQ-0044 (repetición en < 2 s) | Simulación con el panel abierto | Cumple (`09_Verificacion.md`) |
| REQ-0045 (alerta en < 2 s) | Simulación de A08 | Cumple |
| REQ-0046 (dos toques) | Demostración | Cumple |
| REQ-0048 (3D desde la maqueta) | Demostración | Cumple |
| REQ-0050 (estado de componentes) | Parada de TimescaleDB con el panel abierto | Cumple |
| REQ-0064, REQ-0065 (error, voz, percepción) | Demostración y contraste | Cumple |

## 10. Limitaciones

La interfaz se ha contrastado con tres personas, pero antes de los cambios, así que falta repetir el contraste
con la versión actual y medir si sube la confianza. Además, nadie ha usado el panel entrenando de verdad, porque
el atleta lo representa el simulador; la legibilidad a 2–3 m y la voz con ruido de gimnasio quedan por
comprobar en la fase 2. La propuesta de carga (S3) tampoco está validada con datos reales. Por último, en la
configuración de laboratorio no hay TLS, de modo que fuera de la red local hay que usar la de producción (HTTPS).
