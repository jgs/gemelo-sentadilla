# Concepto de operación (CONOPS)

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-CONOPS · versión 0.2 · 7 de diciembre de 2026 · autor: Anxo Fandiño García

| Versión | Fecha | Cambio |
| --- | --- | --- |
| 0.1 | 2026-12-07 | Primera versión a partir del borrador S01 |
| 0.2 | 2026-12-07 | El activo pasa a ser el conjunto público de Jukic et al. (2024), reproducido por un simulador; el servicio principal pasa a ser el consejo de parar con RIR objetivo; el descanso queda fuera de alcance |

---

## 1. Introducción y objeto

En el entrenamiento de fuerza, cuándo parar una serie y qué carga usar en la siguiente se deciden casi siempre por
sensación: el atleta estima su esfuerzo (RPE o repeticiones en reserva, RIR) y el entrenador lo corrige a ojo.
Esa estimación falla cuando hay fatiga acumulada, y el resultado son series demasiado duras (repeticiones
fallidas o muy lentas, con riesgo de lesión y fatiga innecesaria) o demasiado fáciles, en las que se pierde
estímulo.

La velocidad de la barra es un indicador objetivo del esfuerzo: a igual atleta, cuanto más cerca del fallo, más
lenta es la repetición. El entrenamiento basado en velocidad (VBT) aprovecha esta relación, pero casi siempre se
queda en mostrar números en un reloj o una app, y nadie convierte esos números en una decisión.

Ese es el paso que cubre este gemelo digital. Su objeto es ayudar al atleta o al entrenador a decidir, durante la
serie, cuándo parar para dejar las repeticiones en reserva previstas (por defecto, 2) y, al acabarla, qué carga
usar en la siguiente, a partir de la velocidad de cada repetición y de un modelo individual calibrado con una
sesión hasta el fallo. El gemelo recomienda, pero nunca actúa sobre la barra ni sustituye el juicio de la persona.

**Alcance.** Sentadilla trasera, un atleta a la vez y una estación. Quedan fuera otros ejercicios, varios atletas
simultáneos, el efecto del descanso y cualquier actuación automática.

**El activo en esta entrega.** Quería que el gemelo se pudiera reproducir en cualquier ordenador sin grabar a
nadie, así que elegí como activo a las 46 personas entrenadas del estudio público de Jukic et al. (2024). Hicieron
series de sentadilla hasta el fallo al 90, 80 y 70 % de 1RM en dos días, y la velocidad de cada repetición se midió
con un transductor lineal. Un simulador reproduce sus series repetición a repetición por el mismo camino de datos
que usaría un sensor en la sala: trayectoria de la barra, detector de repeticiones y MQTT. El gemelo nunca recibe
el RIR real, que se usa solo para validar. El conector de cámara del primer diseño lo he conservado como fase 2
(activo propio en la sala), con el mismo formato de mensajes.

## 2. Contexto

### 2.1 El activo

El activo físico es el sistema atleta–barra durante las series de trabajo. En esta entrega sus instancias son
los atletas del conjunto público (apartado 1); la descripción de la sala que sigue corresponde a la fase 2:

- Atleta: una persona adulta entrenada, que hace 2–3 sesiones de sentadilla por semana.
- Barra olímpica de 20 kg y discos de 1,25 a 25 kg (los de 450 mm de diámetro sirven de escala en la imagen).
- Rack con barras de seguridad ajustadas a la altura de la sentadilla.
- Móvil en un trípode lateral, a la altura de la barra, que hace de cámara IP.
- Portátil en la sala, que hace de nodo *edge* y de servidor del gemelo.

No hay un sistema de control previo (PLC o SCADA). Su papel lo asume el conector de visión, que convierte la
imagen en señales con calidad y marca temporal.

### 2.2 Entorno y organizaciones

El entrenamiento se hace en un gimnasio o un garaje con red Wi-Fi local. No hace falta conexión a Internet,
porque el gemelo funciona entero en la red local. Las organizaciones implicadas son el propio atleta y,
cuando lo hay, su entrenador.

### 2.3 Proceso actual de una sesión

1. Calentamiento y series de aproximación con cargas crecientes.
2. Series de trabajo programadas (por ejemplo, 4 × 5 al 80 % de 1RM) con descansos de 2–4 minutos.
3. Durante cada serie, el atleta decide por sensación cuándo parar (por ejemplo, «dejando 2 en reserva»); tras
   ella, decide a ojo si mantiene, sube o baja la carga.
4. Al acabar, registra la sesión en una hoja o app.

El gemelo se inserta en el paso 3, sin cambiar el resto del proceso.

## 3. Objetivos priorizados y limitaciones

### 3.1 Necesidades de origen

| Código | Necesidad |
| --- | --- |
| NEC-01 | Decidir cuándo parar la serie y la carga de la siguiente con información objetiva, no solo con sensación. |
| NEC-02 | Evitar series de baja calidad: repeticiones fallidas o con pérdida de velocidad excesiva. |
| NEC-03 | Cumplir el volumen programado sin acumular fatiga innecesaria. |
| NEC-04 | Mantener la seguridad: la persona decide, y el sistema nunca empuja a cargar más ante señales de riesgo. |
| NEC-05 | Ver la evolución del rendimiento entre sesiones. |

### 3.2 Objetivos

| Código | Prioridad | Objetivo | Indicador |
| --- | --- | --- | --- |
| OBJ-01 | Imprescindible | Recibir la velocidad de cada repetición en directo, sin intervención manual. | Repeticiones detectadas automáticamente ≥ 95 % |
| OBJ-02 | Imprescindible | Estimar las repeticiones en reserva tras cada repetición y aconsejar parar al llegar al objetivo. | Error medio de RIR ≤ 2 repeticiones cerca del fallo y más paradas acertadas que la regla del 20 % de pérdida, en atletas y días no usados para calibrar |
| OBJ-03 | Imprescindible | Recomendar la carga de la siguiente serie, explicando en qué se basa. | Recomendación disponible ≤ 5 s tras terminar la serie |
| OBJ-04 | Deseable | Reducir las series con pérdida de velocidad > 20 % respecto al entrenamiento sin gemelo. | Hipótesis de valor: no se puede medir con los datos públicos, porque los atletas no siguieron ningún consejo; la mediré en la fase 2 |
| OBJ-05 | Deseable | Mantener al menos el 95 % del volumen programado. | Volumen realizado / programado por sesión |

OBJ-04 y OBJ-05 los mantengo como hipótesis de valor, pero no los uso como criterio de aceptación. En el
conjunto público todos los atletas llegaron al fallo sin recibir consejo, así que no hay forma de medir qué habría
cambiado al seguirlo. Para medirlo hace falta la fase 2, con un atleta que entrene usando el gemelo y un periodo
de comparación sin él.

### 3.3 Alcance en cifras

Tabla: Alcance del gemelo en cifras. Fuente: elaboración propia con los datos de Jukic et al. (2024).

| Elemento | Cantidad |
| --- | --- |
| Atletas representados | 46 (una instancia calibrada por atleta; en A04 el día 1 no permite ajustar MOD-001, así que su instancia solo tiene MOD-002) |
| Ejercicios | 1 (sentadilla trasera) |
| Estaciones de entrenamiento | 1 |
| Fuentes de datos en vivo | 1 (simulador del conjunto público; en fase 2, cámara) |
| Datos para calibrar y validar | 2 días por atleta: día 1 para calibrar, día 2 para validar (276 series, 2.601 repeticiones) |
| Equipos con identificador en la maqueta | 11 (atleta, barra, 7 parejas de discos, rack, sensor) |
| Modelos de comportamiento | 2 (MOD-001, MOD-002) |
| Modelos de diagnóstico | 1 (MOD-003) |
| Modelos de prescripción | 1 (REC-001, recomendador de carga, que usa los anteriores) |

### 3.4 Limitaciones declaradas

- Presupuesto: cero euros. Solo software libre y un conjunto de datos público.
- Tiempo: seis semanas, una persona.
- Datos: el conjunto público no declara licencia de redistribución, así que no lo incluyo en el repositorio;
  cada usuario lo descarga una vez y el sistema comprueba su huella SHA-256.
- Lo que los datos no dejan modelar: los descansos fueron fijos (10 min) y el orden de cargas siempre el mismo
  (90, 80 y 70 %), de modo que el efecto del descanso y del orden queda fuera. Además, los atletas siempre
  llegaron al fallo, por lo que la validación mide si el consejo habría llegado a tiempo, no su efecto sobre el
  entrenamiento.
- Trayectoria simulada: la velocidad de cada repetición es real, pero la trayectoria de la barra que la produce
  se genera. El error que añade la cadena de medida se cuantifica en el informe de validación.
- Seguridad física: nadie entrena para este proyecto; las series hasta el fallo ya se hicieron en el estudio,
  con su protocolo.
- Fuera de modelo: sueño, nutrición, dolor y estado psicológico. Del dolor solo se recoge una entrada manual
  (sí/no) que bloquea la recomendación de subir carga.
- Datos personales: el conjunto público está seudonimizado (identificador numérico, sexo, masa corporal). En la
  fase 2, con un atleta propio, sus datos se guardarán solo en local (RGPD, art. 9).

### 3.5 Nivel de madurez objetivo y lazo de retorno

El objetivo es el nivel 4 (prescriptivo) de la tabla 2.1 de la guía. Como lazo de retorno elegí la
recomendación a una persona que ejecuta: el atleta para la serie o cambia los discos. No automatizo ninguna
actuación sobre el activo, por seguridad y porque la barra no tiene actuadores.

Con este lazo, el sistema es un gemelo digital en el sentido de Kritzinger et al. (2018), ya que el flujo es
automático del activo al gemelo y vuelve al activo a través de la recomendación. Si la recomendación no se usa
para cambiar la serie siguiente, el sistema se degrada en la práctica a sombra digital. Por eso el panel registra
cada decisión (seguir, ajustar o anular, OPE-05): sin decisiones registradas no hay lazo. En la fase 1 el atleta
es una reproducción y no puede obedecer el consejo, así que el lazo lo demuestro con la decisión registrada y con
la simulación de la carga recomendada (OPE-06), no con un cambio real en la serie siguiente.

## 4. Vista operativa de alto nivel (OV-1)

```mermaid
flowchart LR
  subgraph SALA["Sala de entrenamiento (red local)"]
    ATL["Atleta–barra<br/>(conjunto público: 46 atletas)"]
    SIM["Simulador<br/>series reales repetición a repetición"]
    CAM["Fase 2: móvil como cámara IP"]
    subgraph GD["Gemelo digital (cualquier ordenador con Docker)"]
      EDGE["Conector edge<br/>detector de repeticiones"]
      PLAT["Bus, lago y series"]
      MOD["Modelos y recomendador"]
      UI["Panel"]
    end
  end
  ENT["Entrenador<br/>(presencial o remoto en la LAN)"]
  ADM["Administrador del gemelo"]
  ATL -- "velocidad de cada repetición" --> SIM
  SIM -- "trayectoria de la barra" --> EDGE
  CAM -. "fase 2: vídeo" .-> EDGE
  SIM -. "RIR real, solo validación" .-> UI
  EDGE -- "repeticiones MQTT" --> PLAT --> MOD --> UI
  UI -- "seguir / parar y carga siguiente" --> ATL
  UI -- "consejo y alertas" --> ENT
  ATL -- "carga, dolor, decisión" --> UI
  ADM -- "configuración, copias, revalidación" --> GD
```

*Figura 1. OV-1 del gemelo digital atleta–barra. Fuente: elaboración propia.*

El OV-1 y la demostración se contrastaron el 7 de diciembre de 2026, en persona, con tres personas de mi casa que
no participan en el proyecto, entre ellas una entrenadora de fuerza; sus comentarios y los cambios que provocaron están en el anexo B.

## 5. Actores y roles

| Actor | Rol en el gemelo | Qué hace |
| --- | --- | --- |
| Atleta | Operador | Ejecuta las series, fija la carga, marca dolor, ve el consejo y decide. En esta entrega lo representa el simulador. |
| Entrenador | Operador | Ve en directo las series, la recomendación y las alertas; puede anular la recomendación. |
| Administrador | Administrador | Arranca y para el sistema, gestiona copias, recalibra y revalida modelos. En el proyecto, el autor. |
| Observador | Usuario (solo lectura) | Consulta históricos y evolución (por ejemplo, el profesor). |

## 6. Capacidades del gemelo (servicios de usuario)

Las capacidades se agrupan en cuatro familias: OPE, apoyo a la decisión de entrenamiento (operación); SEG,
seguimiento del rendimiento (sostenimiento del activo); ADI, adiestramiento; y MON, monitorización del propio
gemelo.

| Código | Prioridad | Descripción | Usuario | Valor para ese usuario |
| --- | --- | --- | --- | --- |
| OPE-01 | Imprescindible | El sistema mostrará en directo la velocidad media y pico de cada repetición y la pérdida de velocidad de la serie. | Atleta, entrenador | Saber al instante si la serie va según lo previsto. |
| OPE-02 | Imprescindible | El sistema estimará tras cada repetición las repeticiones en reserva y aconsejará seguir o parar para dejar el RIR objetivo; antes de la serie, dirá en qué repetición se espera parar; al acabarla, recomendará la carga de la siguiente (pasos de 2,5 kg, como mucho +5 kg). | Atleta, entrenador | Parar a tiempo sin depender de la sensación de esfuerzo, que es poco fiable cerca del fallo. |
| OPE-03 | Imprescindible | El sistema explicará cada recomendación: repeticiones previstas hasta el fallo, reserva esperada, rendimiento del día y datos usados. | Entrenador | Confiar en la recomendación o anularla con criterio. |
| OPE-04 | Imprescindible | El sistema alertará cuando una repetición caiga por debajo del umbral mínimo de velocidad o la pérdida supere el 20 %, umbral habitual en la literatura (Pareja-Blanco et al., 2017). | Atleta, entrenador | Cortar a tiempo una serie que se está yendo al fallo. |
| OPE-05 | Imprescindible | El sistema registrará la decisión tomada (seguir, ajustar o anular la recomendación) y la comparará con el resultado. | Entrenador | Cerrar el lazo y medir si la recomendación acierta. |
| OPE-06 | Deseable | El sistema permitirá simular opciones («¿cuántas repeticiones haré con 120 kg y dónde paro?») antes de decidir. | Entrenador | Explorar alternativas sin probarlas en el cuerpo. |
| SEG-01 | Imprescindible | El sistema mantendrá para cada atleta su relación velocidad–RIR y su perfil carga–velocidad, calibrados con una sesión hasta el fallo y versionados. | Atleta, entrenador | Ver el progreso real de fuerza sin test máximos. |
| SEG-02 | Deseable | El sistema estimará el 1RM del día a partir del perfil carga–velocidad. | Entrenador | Ajustar la programación sin hacer un test de 1RM. |
| SEG-03 | Deseable | El sistema mostrará la trayectoria de la barra y avisará de desvíos horizontales mayores de lo habitual. | Entrenador | Detectar pérdida de técnica con fatiga. |
| ADI-01 | Imprescindible | El sistema permitirá reproducir la sesión de cualquier atleta del conjunto público, o una sesión grabada, repetición a repetición, mostrando al final de cada serie cuántas repeticiones le quedaban de verdad. | Entrenador en formación | Aprender a leer la velocidad comparando el consejo con la realidad. |
| MON-01 | Imprescindible | El sistema mostrará el estado del sensor (simulador o cámara), del bus, de la base de datos y de los modelos. | Administrador | Saber si el gemelo es fiable antes de empezar a entrenar. |
| MON-02 | Imprescindible | El sistema marcará como no válidas las repeticiones con calidad de dato insuficiente y no las usará para aprender ni recomendar. | Atleta, administrador | No tomar decisiones con datos erróneos. |

## 7. Capacidades de la plataforma (servicios base)

| Código | Prioridad | Descripción |
| --- | --- | --- |
| PLA-01 | Imprescindible | Adquisición automática de la trayectoria de la barra (simulada o por cámara) y conversión en señales por repetición con estructura V/Q/K y marca temporal UTC. |
| PLA-02 | Imprescindible | Bus de mensajería publicación-suscripción (MQTT) entre el conector y el resto de servicios. |
| PLA-03 | Imprescindible | Lago de datos con todo lo recibido, sin procesar, antes de cualquier tratamiento. |
| PLA-04 | Imprescindible | Base de datos de series temporales para históricos de repeticiones, series y sesiones. |
| PLA-05 | Imprescindible | Servicio de modelos con API (entradas, salidas, parámetros) y repositorio versionado de parámetros calibrados. |
| PLA-06 | Imprescindible | Simulador del activo que reproduce los atletas del conjunto público, o reinyecta sesiones grabadas, por el mismo camino de datos. |
| PLA-07 | Imprescindible | Despliegue reproducible con un único fichero de orquestación. |
| PLA-08 | Deseable | Acceso por roles y cifrado TLS en el bus y en el panel. |
| PLA-09 | Imprescindible | Sincronización horaria de los componentes con NTP. |

## 8. Sostenimiento del propio gemelo

| Código | Prioridad | Descripción |
| --- | --- | --- |
| SGD-01 | Imprescindible | El sistema registrará sus propias incidencias (pérdida de cámara, caída de servicios) y las mostrará al administrador. |
| SGD-02 | Imprescindible | Los modelos se recalibrarán y revalidarán con un solo comando; con un atleta propio, cada 4 semanas y tras cambios de técnica, equipamiento o peso corporal superiores al 3 %. |
| SGD-03 | Imprescindible | Habrá copia de seguridad de la base de datos y del lago tras cada sesión, y un procedimiento de restauración probado. |
| SGD-04 | Deseable | Cada versión del gemelo se identificará con una etiqueta en el repositorio y una nota de cambios. |

## 9. Arquitectura a nivel de contexto

El gemelo sigue la arquitectura de seis capas de la guía (ilustración 3.1):

1. Activo y sensorización: atletas del conjunto público reproducidos por el simulador (fase 2: móvil como cámara IP).
2. Adquisición: conector *edge* con detector de repeticiones, que publica una muestra por repetición.
3. Plataforma de datos: Mosquitto, lago de datos en ficheros JSON Lines y TimescaleDB.
4. Maqueta y modelos: estructura jerárquica de la estación en JSON, barra y discos en glTF, MOD-001 a MOD-003.
5. Servicios: consejo de parar, recomendación de carga, alertas y simulación «¿qué pasa si…?».
6. Interfaz: panel Grafana y página de decisión con visor 3D de la barra cargada.

Son transversales Docker Compose, NTP, el registro centralizado y la monitorización del propio gemelo. El detalle
está en el documento de diseño (`03_Diseno.md`).

## Anexo A. Glosario

| Término | Definición |
| --- | --- |
| 1RM | Carga máxima que se puede levantar una sola vez. |
| Pérdida de velocidad | Caída porcentual de la velocidad media de la repetición más lenta respecto a la más rápida de la serie. |
| RIR | Repeticiones en reserva: cuántas repeticiones más se podrían haber hecho. |
| RPE | Esfuerzo percibido en escala 1–10. |
| Instancia | Copia del gemelo calibrada para un atleta concreto (`data/models/athletes/<ID>.json`). |
| Umbral mínimo de velocidad (MVT) | Velocidad media de la última repetición posible antes del fallo; en sentadilla ronda 0,30 m/s (Sánchez-Medina et al., 2017) y se calibra para cada atleta. |
| Velocidad media concéntrica (VMC) | Velocidad vertical media de la barra durante la fase de subida. |
| VBT | Entrenamiento basado en velocidad. |
| V/Q/K | Valor, calidad de comunicación y coherencia del valor de un tag (guía, 4.5.1). |

## Anexo B. Contraste con personas que no participan en el proyecto

Contraste del 7 de diciembre de 2026, en persona, con tres personas de mi casa que no participan en el proyecto.
Seguí el guion de `docs/11_Guion_de_contraste.md`: demostración en vivo con el atleta A08 y preguntas de 1 (nada)
a 5 (mucho). Se registran solo los roles. Al ser personas cercanas, sus respuestas pueden ser más benévolas que
las de un usuario desconocido; por eso el contraste orienta el diseño, pero no lo valida.

Tabla: Respuestas de las tres personas a las preguntas del guion de contraste. Fuente: elaboración propia.

| Persona (rol) | P1 Entiende la pantalla | P2 Se fiaría al parar | P3 Le serviría | P4 La carga le cuadra | P5 Dedicaría tiempo o dinero |
| --- | :-: | :-: | :-: | :-: | :-: |
| Entrenadora de fuerza | 4 | 3 | 4 | 3 | 4 |
| Persona que entrena por su cuenta desde hace años | 5 | 3 | 3 | 4 | 2 |
| Persona que lleva tres meses haciendo sentadilla | 2 | 2 | 4 | 2 | 3 |
| **Media** | **3,7** | **2,7** | **3,7** | **3,0** | **3,0** |

Tabla: Comentario principal de cada persona y cambio realizado en el gemelo. Fuente: elaboración propia.

| Persona | Comentario principal | Cambio realizado |
| --- | --- | --- |
| Entrenadora | Quiere saber cuánto se suele equivocar el consejo («¿por una repetición o por tres?»), junto al propio consejo | El panel muestra, junto al consejo, el error medio de ese atleta en su día de validación |
| Entrenadora | Lo usaría preguntando primero al atleta cuántas cree que le quedan y comparando después | Al cerrar la serie, el panel pregunta «¿en qué repetición habrías parado tú?» antes de enseñar la realidad, y compara las tres |
| Entrena por su cuenta | El «sigue / para» grande; los números, después. Al acabar, ver juntos lo calculado y lo real | Se mantiene el indicador grande; el resumen de la serie pone juntos consejo, percepción y realidad |
| Entrena por su cuenta | Montar el móvil cada sesión le cansaría (P5 = 2) | Sin cambio: es una limitación de la fase 2 con cámara; se anota como riesgo de adopción |
| Tres meses | «Dos en reserva» se entiende como «haz dos más» | Texto en lenguaje llano: «Para aquí: creemos que te quedan unas 2» |
| Tres meses | Un número de carga se toma como una orden | La carga se propone como rango orientativo, con una frase que dice que elija según cómo se note |
| Tres meses | Con la barra encima no va a girar la cabeza para leer | Aviso sonoro y hablado al llegar a PARAR (se puede desactivar) |

**Lectura.** La confianza en el consejo es la nota más baja (2,7), sobre todo en la persona novata, y encaja con
lo que pedía la entrenadora: ver el margen de error. En P5 ninguna puntuación es alta: el valor percibido es
mayor con un entrenador al lado que entrenando solo. Con tres personas, esto orienta el diseño pero
no lo valida.

## Anexo C. Trazabilidad de capacidades a necesidades

| Capacidad | NEC-01 | NEC-02 | NEC-03 | NEC-04 | NEC-05 |
| --- | :-: | :-: | :-: | :-: | :-: |
| OPE-01 | x | x | | | |
| OPE-02 | x | x | x | | |
| OPE-03 | x | | | x | |
| OPE-04 | | x | | x | |
| OPE-05 | x | | | x | |
| OPE-06 | x | | x | | |
| SEG-01 | | | | | x |
| SEG-02 | x | | | | x |
| SEG-03 | | x | | x | |
| ADI-01 | x | | | | |
| MON-01 | | | | x | |
| MON-02 | | x | | x | |
