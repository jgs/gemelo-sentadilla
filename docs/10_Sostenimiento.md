# Plan de sostenimiento del gemelo

Documento GD-SQ-SOS · versión 0.3 · 7 de diciembre de 2026

El gemelo es un sistema que hay que mantener vivo: sus modelos envejecen, sus dependencias cambian y sus datos
crecen (guía, cap. 6). Este plan dice qué se vigila, cada cuánto y quién lo hace.

## 1. Responsables

| Rol | Persona | Responsabilidades |
| --- | --- | --- |
| Administrador del gemelo | Anxo Fandiño García | Versiones, copias, recalibración, incidencias |
| Usuario operador | Atleta o entrenador | Avisar si el consejo no encaja con lo que siente; registrar dolor y decisiones |
| Usuario observador | Quien solo mira (otro entrenador, tribunal) | Ninguna: solo lectura |

Administración de usuarios (REQ-0056): los tres roles tienen una contraseña cada uno en el panel y en el bus
(`.env`). Se cambian al pasar de la demostración a un uso real y cada vez que alguien deja de necesitar
acceso; tras cambiarlas, `docker compose up -d --force-recreate`. No hay cuentas personales: si hiciera falta
saber quién hizo qué, el siguiente paso sería un usuario por persona.

## 2. Modelos

| Disparador | Acción | Criterio para aceptar la nueva versión |
| --- | --- | --- |
| Cambio de código de un modelo o del detector | `docker compose run --rm calibrate`; revisar `docs/07_Validacion.md` y confirmar los cambios en git | En los atletas de prueba: paradas con RIR 1–3 ≥ 52 % (límite inferior del IC actual), error de RIR ≤ 2 (REQ-0032) y mejor que la regla del 20 % (REQ-0060) |
| Fase 2, atleta propio | Recalibrar con una sesión hasta el fallo a dos cargas (con barras de seguridad) cada 4 semanas, o tras un cambio de técnica, equipamiento o peso corporal superior al 3 % (SGD-02) | El consejo de la sesión siguiente deja entre 1 y 3 en reserva en al menos 2 de cada 3 series |
| Incidencia «MOD-002 fuera de tolerancia» (automática, REQ-0067) | El administrador la ve en el registro de incidencias. Revisar `GET /models/health` (sesgo positivo: el atleta rinde más de lo calibrado; negativo: menos) y recalibrar ese atleta con una sesión hasta el fallo | Tras recalibrar, la incidencia «en tolerancia» aparece sola en las 3 series siguientes |
| Deriva observada | Si en vivo el factor de capacidad del día se aleja de 1 en más de un 20 % durante 3 sesiones seguidas, recalibrar | — |

Cada calibración queda versionada en git (`data/models/athletes/*.json` y `validation.json`), así que siempre
se puede volver a la anterior.

## 3. Datos

| Qué | Frecuencia | Cómo |
| --- | --- | --- |
| Copia de base de datos, lago y modelos | Tras cada sesión y semanal fuera del equipo | `scripts/backup.sh`; restauración probada con `scripts/restore.sh` (REQ-0054) |
| Prueba de restauración | Trimestral | Restaurar en una máquina limpia y comparar recuentos |
| Poda de la posición a 10 Hz | Cuando la base supere 5 GB | Borrar `BAR1.position.vertical` con más de 90 días; el resto se conserva 12 meses (REQ-0022) |
| Integridad del conjunto público | En cada carga | Comprobación SHA-256 automática |
| Registro de incidencias | Semanal | Revisar `data/logs/incidencias.jsonl` (o la tarjeta del panel como administrador); archivar el fichero al superar 10 MB |

## 4. Software y dependencias

| Qué | Frecuencia | Cómo |
| --- | --- | --- |
| Pruebas automáticas | En cada cambio | GitHub Actions (REQ-0055) |
| Actualización de imágenes base (Python, Mosquitto, TimescaleDB, Grafana) | Trimestral | Subir versión en una rama, `docker compose build`, pruebas y simulación de un atleta antes de fusionar |
| Versiones | En cada entrega | Etiqueta `git tag v0.x` y nota de cambios en el historial |

## 5. Incidencias habituales

| Síntoma | Causa probable | Acción |
| --- | --- | --- |
| El panel pide usuario y contraseña | Autenticación activa (REQ-0056) | Usuario y contraseña del rol (por defecto, el nombre del rol) |
| Los servicios no conectan al bus tras actualizar | El broker sigue con la configuración antigua o las contraseñas de `.env` no coinciden | `docker compose up -d --force-recreate` |
| `mosquitto is unhealthy` al arrancar en Windows | Git convirtió los scripts del broker a CRLF | Corregido: el arranque quita los `\r` y `.gitattributes` fuerza LF |
| Punto «BD» en rojo | TimescaleDB parada | `docker compose start timescaledb`; la ingesta vuelca lo pendiente (REQ-0023) |
| El punto «sensor» en rojo | El simulador o la cámara no publican latido | Relanzar `replay`; en fase 2, revisar la Wi-Fi y la app de cámara |
| «Sin modelos calibrados» en el panel | Falta `data/models/athletes` | `docker compose run --rm calibrate` |
| El simulador dice que falta el fichero | `data/publico/Dataset.xlsx` no está o no coincide | Descargarlo de OSF (`data/publico/LEEME.md`) |
| Repeticiones con K ≠ 0 | Posición perdida o repetición incompleta | No se usan para estimar (MON-02); revisar el encuadre en fase 2 |
| Error al construir imágenes | Docker Desktop parado o sin espacio | Abrir Docker Desktop y comprobar con `docker version` |

## 6. Fin de vida

Si el gemelo deja de usarse: copia final con `scripts/backup.sh`, `docker compose down -v` y archivo del
repositorio. El conjunto público no se redistribuye y se borra de la máquina.
