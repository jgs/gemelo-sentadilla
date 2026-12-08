# Plan de sostenimiento del gemelo

Documento GD-SQ-SOS · versión 0.4 · 8 de diciembre de 2026

Un gemelo no se deja funcionando sin más: con el tiempo sus modelos envejecen, sus dependencias cambian y sus
datos crecen (guía, cap. 6). En este plan recojo qué se vigila, cada cuánto y quién se encarga.

## 1. Responsables

| Rol | Persona | Responsabilidades |
| --- | --- | --- |
| Administrador del gemelo | Anxo Fandiño García | Versiones, copias, recalibración, incidencias |
| Administrador suplente | El entrenador del grupo, con rol administrador | Si el administrador no está: revisar incidencias antes de la sesión, reiniciar con `docker compose restart` y restaurar la última copia con `scripts/restore.sh`. No recalibra ni publica versiones |
| Usuario operador | Atleta o entrenador | Avisar si el consejo no encaja con lo que siente; registrar dolor y decisiones |
| Usuario observador | Quien solo mira (otro entrenador, tribunal) | Ninguna: solo lectura |

En cuanto a la administración de usuarios (REQ-0056), cada uno de los tres roles tiene una contraseña en el
panel y en el bus (`.env`). Hay que cambiarlas al pasar de la demostración a un uso real y cada vez que alguien
deja de necesitar acceso, y después ejecutar `docker compose up -d --force-recreate`. No hay cuentas
personales, de modo que si hiciera falta saber quién hizo qué, el siguiente paso sería crear un usuario por
persona.

## 2. Modelos

| Disparador | Acción | Criterio para aceptar la nueva versión |
| --- | --- | --- |
| Cambio de código de un modelo o del detector | `docker compose run --rm calibrate`; revisar `docs/07_Validacion.md` y confirmar los cambios en git | En los atletas de prueba: paradas con RIR 1–3 ≥ 52 % (límite inferior del IC actual), error de RIR ≤ 2 (REQ-0032) y mejor que la regla del 20 % (REQ-0060) |
| MOD-001: nuevo 1RM medido, o cada 8 semanas | Recalibrar el perfil carga–velocidad con la sesión del test o con la primera repetición de 3 cargas | Error del 1RM estimado frente al medido ≤ 5 % (REQ-0037) |
| MOD-003: cambio de un umbral, o revisión semestral | Revisar la tasa de alarmas de las últimas sesiones frente a las series que terminaron en fallo | Ninguna repetición fallida sin alarma previa; menos de 1 falsa alarma por sesión |
| Fase 2, atleta propio | Recalibrar con una sesión hasta el fallo a dos cargas (con barras de seguridad) cada 4 semanas, o tras un cambio de técnica, equipamiento o peso corporal superior al 3 % (SGD-02) | El consejo de la sesión siguiente deja entre 1 y 3 en reserva en al menos 2 de cada 3 series |
| Incidencia «MOD-002 fuera de tolerancia» (automática, REQ-0067) | El administrador la ve en el registro de incidencias, revisa `GET /models/health` (sesgo positivo: el gemelo cree que quedan más repeticiones de las que quedan, es decir, el atleta rinde menos de lo calibrado; negativo: rinde más) y recalibra a ese atleta con una sesión hasta el fallo | Tras recalibrar, la incidencia «en tolerancia» aparece sola en las 3 series siguientes |
| Deriva observada | Si en vivo el factor de capacidad del día se aleja de 1 en más de un 20 % durante 3 sesiones seguidas, recalibrar | El mismo que tras la incidencia automática: el factor vuelve a ± 10 % de 1 en la sesión siguiente |

Cada calibración queda versionada en git (`data/models/athletes/*.json` y `validation.json`), así que siempre
se puede volver a la anterior.

## 3. Datos

| Qué | Frecuencia | Cómo |
| --- | --- | --- |
| Copia de base de datos, lago y modelos | Tras cada sesión y semanal fuera del equipo | `scripts/backup.sh`; restauración probada con `scripts/restore.sh` (REQ-0054) |
| Prueba de restauración | Trimestral | Restaurar en una máquina limpia y comparar recuentos |
| Poda de la posición a 10 Hz | Cuando la base supere 5 GB | Borrar `BAR1.position.vertical` con más de 90 días; el resto se conserva 12 meses (REQ-0022) |
| Fin de vida | Al retirar el gemelo | Copia final con `scripts/backup.sh`, `docker compose down -v`, archivo del repositorio y borrado del conjunto público, que no se redistribuye |
| Registro de incidencias | Semanal | Revisar `data/logs/incidencias.jsonl` (o la tarjeta del panel como administrador); archivar el fichero al superar 10 MB |

## 4. Software y dependencias

| Qué | Frecuencia | Cómo |
| --- | --- | --- |
| Pruebas automáticas | En cada cambio | GitHub Actions (REQ-0055) |
| Actualización de imágenes base (Python, Mosquitto, TimescaleDB, Grafana) | Trimestral | Subir la versión en una rama, `docker compose build`, pruebas y simulación de un atleta antes de fusionar |
| Versiones | En cada entrega | Se prueba en desarrollo (pruebas y simulación de un atleta), se etiqueta `git tag v0.x` con su nota de cambios y versiones de terceros, y solo entonces se despliega en el laboratorio como actualización completa (`docker compose up -d --build`). Cualquier versión anterior se restaura con su etiqueta y la copia de datos |

## 5. Gestión de incidencias y mejoras

| Origen | Cómo se registra | Quién y cuándo |
| --- | --- | --- |
| Automáticas (sensor, bus, base de datos, simulación, MOD-002 fuera de tolerancia) | Registro centralizado `data/logs/incidencias.jsonl` con marca UTC (REQ-0053), visible en el panel como administrador | El administrador, antes de cada sesión y en la revisión semanal |
| De los usuarios (un consejo que no encaja, un fallo de pantalla, una idea) | *Issue* en el repositorio con la etiqueta `incidencia` o `mejora`, o aviso directo al administrador, que la abre | El administrador la clasifica en 48 h; una incidencia que impide entrenar se atiende antes de la sesión siguiente |
| Cierre | Cada *issue* se cierra con el commit que la resuelve y se cita en la nota de la versión | El administrador |

Para el día a día, la tabla de síntomas, causas y acciones está en el documento de despliegue y operación
(`08_Despliegue_y_operacion.md`, apartado 10).
