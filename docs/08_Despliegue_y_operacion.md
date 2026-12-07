# Despliegue y operación

Documento GD-SQ-OPS · versión 0.1 · 7 de diciembre de 2026

## 1. Entorno de ejecución

| Elemento | Requisito |
| --- | --- |
| Máquina | Portátil con Docker Desktop (Windows/macOS) o Docker Engine (Linux), 8 GB de RAM, 10 GB libres |
| Red | Misma Wi-Fi que el móvil cámara |
| Puertos | 1883 (MQTT), 5432 (TimescaleDB), 8000 (panel y API), 3000 (Grafana) |

**Dimensionado.** Por repetición se guardan 5 tags (~0,5 kB con índice); la posición a 10 Hz añade
~36 000 filas por hora de sesión. Con 3 sesiones de 1 h por semana durante 12 meses: ~5,6 millones de filas,
unos 1,5 GB en TimescaleDB y ~1 GB de lago. Con el margen ×2 de la guía, 5 GB bastan. No se necesita GPU: la
visión procesa 720p a 60 fps en una CPU de portátil.

## 2. Arranque

```bash
cp .env.example .env               # una vez: URL de la cámara y contraseñas
docker compose up -d               # bus, base de datos, ingesta, modelos y Grafana
docker compose --profile camera up -d edge_vision   # conector de la cámara (solo en sesiones reales)
```

Orden automático: Mosquitto y TimescaleDB primero (con comprobación de salud), después ingesta y modelos,
después Grafana. Comprobación: `docker compose ps` con todos los servicios *healthy* o *running*, y el panel
en <http://localhost:8000> con los puntos de estado en verde.

## 3. Parada

```bash
docker compose --profile camera down    # para todos los servicios; los datos quedan en volúmenes y en data/
```

## 4. Modo réplica (demostración sin cámara y pruebas)

```bash
docker compose run --rm replay --list
docker compose run --rm replay --session S20261209T181000Z --speed 5
docker compose run --rm replay --synthetic --speed 10   # sesión sintética, solo para demostración
```

## 5. Copia de seguridad y restauración (REQ-0054)

```bash
scripts/backup.sh                                   # tras cada sesión
scripts/restore.sh data/backups/20261209T193000Z    # restauración
```

La copia incluye un volcado de TimescaleDB, el lago y los parámetros de los modelos, con sumas SHA-256 que
`restore.sh` comprueba antes de restaurar. Conviene llevar una copia semanal fuera del portátil (disco externo).

| Fecha | Prueba de restauración | Resultado |
| --- | --- | --- |
| 2026-12-07 | Copia, borrado de las tablas y restauración en el entorno de desarrollo (sesión sintética) | Correcto: 9 008 filas de tags y 111 eventos recuperados, sumas SHA-256 verificadas |

## 6. Punto único de fallo

El portátil ejecuta todo. Si falla: se pierde el gemelo en directo, pero el móvil puede seguir grabando la
sesión en vídeo, que se procesa después con el conector en modo fichero. Recuperación: instalar Docker en
otra máquina, clonar el repositorio, restaurar la última copia y `docker compose up -d`.

## 7. Registro de pruebas de operación

| Fecha | Prueba | Resultado |
| --- | --- | --- |
| 2026-12-07 | `docker compose up -d` en una máquina limpia (entorno de integración) | Los 5 servicios arrancan y quedan sanos |
| 2026-12-07 | Réplica de sesión sintética a ×100 | 26 repeticiones, 7 series, 7 recomendaciones y 2 alertas en TimescaleDB, lago y panel |

## 8. Entornos

- **Desarrollo:** `pytest` y réplica en el ordenador de trabajo; GitHub Actions ejecuta las pruebas en cada
  cambio.
- **Producción (laboratorio):** el portátil de la sala, con versiones etiquetadas (`git tag v0.x`). Solo se
  despliega una etiqueta cuyas pruebas han pasado (REQ-0055).
