# Concepto de operación (CONOPS)

**Gemelo digital del sistema atleta–barra en sentadilla**
Documento GD-SQ-CONOPS · versión 0.1 · 7 de diciembre de 2026 · autor: Anxo Fandiño García

| Versión | Fecha | Cambio |
| --- | --- | --- |
| 0.1 | 2026-12-07 | Primera versión a partir del borrador S01 |

---

## 1. Introducción y objeto

En el entrenamiento de fuerza, la carga y el descanso de la serie siguiente se deciden casi siempre por
sensación: el atleta estima su esfuerzo (RPE o repeticiones en reserva, RIR) y el entrenador lo corrige a ojo.
Esa estimación es poco fiable cuando hay fatiga acumulada, y el resultado son series demasiado duras
(repeticiones fallidas o muy lentas, con riesgo de lesión y fatiga innecesaria) o demasiado fáciles (estímulo
perdido).

La velocidad de la barra es un indicador objetivo del esfuerzo: a igual atleta, cuanto más cerca del fallo, más
lenta es la repetición. El entrenamiento basado en velocidad (VBT) aprovecha esta relación, pero suele quedarse
en mostrar números en un reloj o una app. Falta el paso que convierte esos números en una decisión.

Este gemelo digital cubre ese paso. **Su objeto es ayudar al atleta o al entrenador a decidir la carga y el
descanso de la siguiente serie de sentadilla**, a partir de la velocidad observada en directo y de un modelo
individual de rendimiento y fatiga que se recalibra con cada sesión. El gemelo recomienda; nunca actúa sobre la
barra ni sustituye el juicio de la persona.

**Alcance funcional:** un atleta, un ejercicio (sentadilla *low bar*), una estación de entrenamiento, una cámara.
Quedan fuera otros ejercicios, varios atletas simultáneos y cualquier actuación automática.

## 2. Contexto

### 2.1 El activo

El activo físico es el **sistema atleta–barra durante las series de trabajo**:

- **Atleta:** una persona adulta entrenada, que realiza 2–3 sesiones de sentadilla por semana.
- **Barra olímpica** de 20 kg y **discos** de 1,25 a 25 kg (discos de 450 mm de diámetro para la escala de la
  imagen).
- **Rack** con barras de seguridad ajustadas a la altura de la sentadilla.
- **Móvil** en un trípode lateral, a la altura de la barra, que actúa como cámara IP.
- **Portátil** en la sala, que hace de nodo *edge* y de servidor del gemelo.

No hay un sistema de control previo (PLC o SCADA). El papel del sistema de control lo asume el conector de
visión, que convierte la imagen en señales con calidad y marca temporal.

### 2.2 Entorno y organizaciones

El entrenamiento se realiza en un gimnasio o garaje con red Wi-Fi local. No hay conexión obligatoria a
Internet: el gemelo funciona íntegramente en la red local. Las organizaciones implicadas son el propio atleta y,
cuando lo hay, su entrenador.

### 2.3 Proceso actual de una sesión

1. Calentamiento y series de aproximación con cargas crecientes.
2. Series de trabajo programadas (por ejemplo, 4 × 5 al 80 % de 1RM) con descansos de 2–4 minutos.
3. Tras cada serie, el atleta anota RPE y decide a ojo si mantiene, sube o baja la carga.
4. Al acabar, registra la sesión en una hoja o app.

El gemelo se inserta en el paso 3, sin cambiar el resto del proceso.

## 3. Objetivos priorizados y limitaciones

### 3.1 Necesidades de origen

| Código | Necesidad |
| --- | --- |
| NEC-01 | Decidir la carga y el descanso de la siguiente serie con información objetiva, no solo con sensación. |
| NEC-02 | Evitar series de baja calidad: repeticiones fallidas o con pérdida de velocidad excesiva. |
| NEC-03 | Cumplir el volumen programado sin acumular fatiga innecesaria. |
| NEC-04 | Mantener la seguridad: la persona decide, y el sistema nunca empuja a cargar más ante señales de riesgo. |
| NEC-05 | Ver la evolución del rendimiento entre sesiones. |

### 3.2 Objetivos

| Código | Prioridad | Objetivo | Indicador |
| --- | --- | --- | --- |
| OBJ-01 | Imprescindible | Medir la velocidad de cada repetición en directo, sin intervención manual. | Repeticiones detectadas automáticamente ≥ 95 % |
| OBJ-02 | Imprescindible | Predecir la velocidad y la pérdida de velocidad de la siguiente serie. | MAE de velocidad media ≤ 0,05 m/s en sesiones de validación |
| OBJ-03 | Imprescindible | Recomendar carga y descanso antes de cada serie, explicando en qué se basa. | Recomendación disponible ≤ 5 s tras terminar la serie |
| OBJ-04 | Deseable | Reducir las series con pérdida de velocidad > 20 % respecto al entrenamiento sin gemelo. | Hipótesis de valor, no verificable con n = 1 en 6 semanas |
| OBJ-05 | Deseable | Mantener al menos el 95 % del volumen programado. | Volumen realizado / programado por sesión |

OBJ-04 y OBJ-05 vienen del borrador S01. Se mantienen como hipótesis de valor y se informará de ellos, pero no
se usan como criterio de aceptación: con un único atleta y seis semanas no hay forma de separar el efecto del
gemelo de la propia adaptación al entrenamiento.

### 3.3 Alcance en cifras

| Elemento | Cantidad |
| --- | --- |
| Atletas representados | 1 |
| Ejercicios | 1 (sentadilla *low bar*) |
| Estaciones de entrenamiento | 1 |
| Fuentes de datos en vivo | 1 cámara (móvil) |
| Fuentes de referencia para validación | 1 (acelerómetro de un segundo móvil con phyphox, solo en series de prueba) |
| Equipos con identificador en la maqueta | 11 (atleta, barra, 7 parejas de discos, rack, cámara) |
| Modelos de comportamiento | 2 (MOD-001, MOD-002) |
| Modelos de diagnóstico | 1 (MOD-003) |
| Sesiones previstas para calibrar y validar | 12–18 |

### 3.4 Limitaciones declaradas

- **Presupuesto:** cero euros en hardware. Solo se usa lo que ya existe (móvil, portátil, Wi-Fi).
- **Tiempo:** seis semanas, una persona.
- **Datos:** un único atleta. Los modelos son individuales y no se generalizan.
- **Madurez tecnológica:** la visión monocular depende de la luz y del encuadre; la cámara debe estar
  perpendicular al plano de movimiento.
- **Seguridad física:** no se entrena hasta el fallo para validar RIR. RIR se valida solo con series test
  controladas, con barras de seguridad.
- **Fuera de modelo:** sueño, nutrición, dolor, estado psicológico. Se capturan solo como entrada manual
  (dolor sí/no) que bloquea la recomendación de subir carga.
- **Datos personales:** son datos de salud de una sola persona, que da su consentimiento. Se almacenan solo
  en local y no salen de la red de la sala (RGPD, art. 9).

### 3.5 Nivel de madurez objetivo y lazo de retorno

El objetivo es el **nivel 4 (prescriptivo)** de la tabla 2.1 de la guía. El lazo de retorno se decide de forma
explícita: **recomendación a una persona que ejecuta** (el atleta cambia los discos o espera más). No se
automatiza ninguna actuación sobre el activo, por seguridad y porque la barra no tiene actuadores.

Con este lazo, el sistema es un **gemelo digital** en el sentido de Kritzinger et al. (2018): el flujo es
automático del activo al gemelo y vuelve al activo a través de la recomendación. Si la recomendación no se usa
para cambiar la serie siguiente, el sistema se degrada a **sombra digital**, y así se indicará en el panel.

## 4. Vista operativa de alto nivel (OV-1)

```mermaid
flowchart LR
  subgraph SALA["Sala de entrenamiento (red local)"]
    ATL["Atleta<br/>barra y discos"]
    CAM["Móvil en trípode<br/>cámara IP"]
    REF["Móvil en la barra<br/>phyphox (solo validación)"]
    subgraph GD["Gemelo digital (portátil)"]
      EDGE["Visión en vivo"]
      PLAT["Bus, lago y series"]
      MOD["Modelos y recomendador"]
      UI["Panel"]
    end
  end
  ENT["Entrenador<br/>(presencial o remoto en la LAN)"]
  ADM["Administrador del gemelo"]
  ATL -- "imagen 30–60 fps" --> CAM
  CAM -- "vídeo por Wi-Fi" --> EDGE
  REF -. "CSV por serie" .-> PLAT
  EDGE -- "repeticiones MQTT" --> PLAT --> MOD --> UI
  UI -- "recomendación" --> ATL
  UI -- "recomendación y alertas" --> ENT
  ATL -- "RPE, dolor, decisión" --> UI
  ADM -- "configuración, copias, revalidación" --> GD
```

*Figura 1. OV-1 del gemelo digital atleta–barra. Fuente: elaboración propia.*

Pendiente: contrastar este OV-1 con una persona ajena al proyecto (idealmente un entrenador) y registrar sus
comentarios en el anexo B.

## 5. Actores y roles

| Actor | Rol en el gemelo | Qué hace |
| --- | --- | --- |
| Atleta | Operador | Ejecuta las series, introduce RPE y dolor, ve la recomendación y decide. |
| Entrenador | Operador | Ve en directo las series, la recomendación y las alertas; puede anular la recomendación. |
| Administrador | Administrador | Arranca y para el sistema, gestiona copias, recalibra y revalida modelos. En el proyecto, el autor. |
| Observador | Usuario (solo lectura) | Consulta históricos y evolución (por ejemplo, el profesor). |

## 6. Capacidades del gemelo (servicios de usuario)

Familias: **OPE** apoyo a la decisión de entrenamiento (operación); **SEG** seguimiento del rendimiento
(sostenimiento del activo); **ADI** adiestramiento; **MON** monitorización del propio gemelo.

| Código | Prioridad | Descripción | Usuario | Valor para ese usuario |
| --- | --- | --- | --- | --- |
| OPE-01 | Imprescindible | El sistema mostrará en directo la velocidad media y pico de cada repetición y la pérdida de velocidad de la serie. | Atleta, entrenador | Saber al instante si la serie va según lo previsto. |
| OPE-02 | Imprescindible | El sistema recomendará, antes de cada serie de trabajo, subir, mantener o bajar la carga (±2,5 o ±5 kg) y el descanso (2, 3 o 4 min). | Atleta, entrenador | Decidir con datos y no solo con sensación. |
| OPE-03 | Imprescindible | El sistema explicará cada recomendación: velocidad prevista, pérdida prevista, riesgo de fallo y datos usados. | Entrenador | Confiar en la recomendación o anularla con criterio. |
| OPE-04 | Imprescindible | El sistema alertará cuando una repetición caiga por debajo del umbral mínimo de velocidad o la pérdida supere el 20 %. | Atleta, entrenador | Cortar a tiempo una serie que se está yendo al fallo. |
| OPE-05 | Imprescindible | El sistema registrará la decisión tomada (seguir, ajustar o anular la recomendación) y la comparará con el resultado. | Entrenador | Cerrar el lazo y medir si la recomendación acierta. |
| OPE-06 | Deseable | El sistema permitirá simular opciones («¿qué pasa si subo 5 kg y descanso 2 min?») antes de decidir. | Entrenador | Explorar alternativas sin probarlas en el cuerpo. |
| SEG-01 | Imprescindible | El sistema mantendrá el perfil carga–velocidad individual y mostrará su evolución entre sesiones. | Atleta, entrenador | Ver el progreso real de fuerza sin test máximos. |
| SEG-02 | Deseable | El sistema estimará el 1RM del día a partir del perfil carga–velocidad. | Entrenador | Ajustar la programación sin hacer un test de 1RM. |
| SEG-03 | Deseable | El sistema mostrará la trayectoria de la barra y avisará de desvíos horizontales mayores de lo habitual. | Entrenador | Detectar pérdida de técnica con fatiga. |
| ADI-01 | Deseable | El sistema permitirá reproducir una sesión pasada repetición a repetición, con las recomendaciones que se dieron. | Entrenador en formación | Aprender a leer la velocidad y a decidir con ella. |
| MON-01 | Imprescindible | El sistema mostrará el estado de la cámara, del bus, de la base de datos y de los modelos. | Administrador | Saber si el gemelo es fiable antes de empezar a entrenar. |
| MON-02 | Imprescindible | El sistema marcará como no válidas las repeticiones con calidad de dato insuficiente y no las usará para aprender ni recomendar. | Atleta, administrador | No tomar decisiones con datos erróneos. |

## 7. Capacidades de la plataforma (servicios base)

| Código | Prioridad | Descripción |
| --- | --- | --- |
| PLA-01 | Imprescindible | Adquisición automática de la imagen y conversión en señales por repetición con estructura V/Q/K y marca temporal UTC. |
| PLA-02 | Imprescindible | Bus de mensajería publicación-suscripción (MQTT) entre el conector y el resto de servicios. |
| PLA-03 | Imprescindible | Lago de datos con todo lo recibido, sin procesar, antes de cualquier tratamiento. |
| PLA-04 | Imprescindible | Base de datos de series temporales para históricos de repeticiones, series y sesiones. |
| PLA-05 | Imprescindible | Servicio de modelos con API (entradas, salidas, parámetros) y repositorio versionado de parámetros calibrados. |
| PLA-06 | Imprescindible | Modo réplica: un simulador del activo que reinyecta sesiones grabadas por el mismo camino de datos. |
| PLA-07 | Imprescindible | Despliegue reproducible con un único fichero de orquestación. |
| PLA-08 | Deseable | Acceso por roles y cifrado TLS en el bus y en el panel. |
| PLA-09 | Imprescindible | Sincronización horaria de los componentes con NTP. |

## 8. Sostenimiento del propio gemelo

| Código | Prioridad | Descripción |
| --- | --- | --- |
| SGD-01 | Imprescindible | El sistema registrará sus propias incidencias (pérdida de cámara, caída de servicios) y las mostrará al administrador. |
| SGD-02 | Imprescindible | Los modelos se revalidarán cada 4 semanas y tras cambios de técnica, equipamiento o peso corporal superiores al 3 %. |
| SGD-03 | Imprescindible | Habrá copia de seguridad de la base de datos y del lago tras cada sesión, y un procedimiento de restauración probado. |
| SGD-04 | Deseable | Cada versión del gemelo se identificará con una etiqueta en el repositorio y una nota de cambios. |

## 9. Arquitectura a nivel de contexto

El gemelo sigue la arquitectura de seis capas de la guía (ilustración 3.1):

1. **Activo y sensorización:** atleta, barra y discos; móvil como cámara IP.
2. **Adquisición:** conector de visión en el portátil (*edge*), que publica una muestra por repetición.
3. **Plataforma de datos:** Mosquitto, lago de datos en ficheros JSON Lines, TimescaleDB.
4. **Maqueta y modelos:** estructura jerárquica de la estación en JSON, barra y discos en glTF, MOD-001 a MOD-003.
5. **Servicios:** recomendador, alertas, seguimiento del perfil.
6. **Interfaz:** panel Grafana y página de decisión con visor 3D de la barra cargada.

Transversal: Docker Compose, NTP, registro centralizado y monitorización del propio gemelo. El detalle está en
el documento de diseño (`03_Diseno.md`).

## Anexo A. Glosario

| Término | Definición |
| --- | --- |
| 1RM | Carga máxima que se puede levantar una sola vez. |
| Pérdida de velocidad | Caída porcentual de la velocidad media de la repetición más lenta respecto a la más rápida de la serie. |
| RIR | Repeticiones en reserva: cuántas repeticiones más se podrían haber hecho. |
| RPE | Esfuerzo percibido en escala 1–10. |
| Umbral mínimo de velocidad (MVT) | Velocidad media de la última repetición posible antes del fallo; en sentadilla ronda 0,30 m/s y se calibra para cada atleta. |
| Velocidad media concéntrica (VMC) | Velocidad vertical media de la barra durante la fase de subida. |
| VBT | Entrenamiento basado en velocidad. |
| V/Q/K | Valor, calidad de comunicación y coherencia del valor de un tag (guía, 4.5.1). |

## Anexo B. Contraste con personas ajenas al proyecto

| Fecha | Persona (rol) | Comentarios | Cambios realizados |
| --- | --- | --- | --- |
| TBD | TBD (entrenador) | TBD | TBD |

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

## Referencias

- Guía para la construcción de un gemelo digital. Asignatura de Gemelos Digitales, UIE.
- Kritzinger, W., Karner, M., Traar, G., Henjes, J., y Sihn, W. (2018). Digital Twin in manufacturing: A categorical
  literature review and classification. *IFAC-PapersOnLine*, 51(11), 1016–1022.
- Pareja-Blanco, F., et al. (2017). Effects of velocity loss during resistance training on athletic performance,
  strength gains and muscle adaptations. *Scandinavian Journal of Medicine & Science in Sports*, 27(7), 724–735.
- Sánchez-Medina, L., Pallarés, J. G., Pérez, C. E., Morán-Navarro, R., y González-Badillo, J. J. (2017).
  Estimation of relative load from bar velocity in the full back squat exercise. *Sports Medicine International
  Open*, 1(2), E80–E88.
