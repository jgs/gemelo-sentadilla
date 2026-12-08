# Despliegue y operación

Documento GD-SQ-OPS · versión 0.3 · 8 de diciembre de 2026

## 1. Entorno de ejecución

| Elemento | Requisito |
| --- | --- |
| Máquina | Cualquier ordenador con Docker Desktop (Windows/macOS) o Docker Engine (Linux), 8 GB de RAM, 10 GB libres |
| Datos | `data/publico/Dataset.xlsx` (ver `data/publico/LEEME.md`) |
| Red | Solo local; en fase 2, la misma Wi-Fi que el móvil que hace de cámara |
| Puertos | 1883 (MQTT), 5432 (TimescaleDB), 8000 (panel y API), 3000 (Grafana) |

**Dimensionado.** Por cada repetición se guardan 5 tags (~0,5 kB con índice), y la posición a 10 Hz añade
~36 000 filas por hora de sesión. Para el cálculo supuse 3 sesiones de 1 h por semana durante 12 meses, lo que
da ~5,6 millones de filas, unos 1,5 GB en TimescaleDB y ~1 GB de lago; con el margen ×2 de la guía, 5 GB
bastan. No hace falta GPU, porque la visión procesa 720p a 60 fps en una CPU de portátil.

## 2. Arranque

```bash
docker compose up -d               # bus, base de datos, ingesta, modelos y Grafana
docker compose run --rm calibrate  # opcional: recalibra y revalida los 46 atletas (REQ-0039)
# Fase 2, con cámara: cp .env.example .env (URL de la cámara) y
# docker compose --profile camera up -d edge_vision
```

Los servicios arrancan en orden automático: primero Mosquitto y TimescaleDB (con comprobación de salud),
luego la ingesta y los modelos y, por último, Grafana. Para saber si todo ha ido bien, `docker compose ps` debe
mostrar todos los servicios *healthy* o *running*, y el panel en <http://localhost:8000> debe tener los puntos
de estado en verde.

## 3. Parada

```bash
docker compose --profile camera down    # para todos los servicios; los datos quedan en volúmenes y en data/
```

## 4. Simulador del activo

```bash
docker compose run --rm replay --athletes                          # atletas disponibles
docker compose run --rm replay --athlete A08 --day 2 --speed 20    # un día real de un atleta
docker compose run --rm replay --list                              # sesiones grabadas en el lago
docker compose run --rm replay --session A08-D2-20261207T152041Z --speed 10
```

## 5. Copia de seguridad y restauración (REQ-0054)

```bash
scripts/backup.sh                                   # tras cada sesión
scripts/restore.sh data/backups/20261209T193000Z    # restauración
```

La copia incluye un volcado de TimescaleDB, el lago, los parámetros de los modelos y el registro de
incidencias, con sumas SHA-256 que `restore.sh` comprueba antes de restaurar. Conviene sacar una copia semanal
fuera del portátil, a un disco externo.

| Fecha | Prueba de restauración | Resultado |
| --- | --- | --- |
| 2026-12-07 | Copia, borrado de las tablas y restauración en el entorno de desarrollo (sesión sintética) | Correcto: 9 008 filas de tags y 111 eventos recuperados, sumas SHA-256 verificadas |

## 6. Usuarios, incidencias y vigilancia

**Usuarios (REQ-0056).** El panel y el bus tienen los mismos tres roles (`observador`, `operador`,
`administrador`); en el bus, `operador` publica, `observador` lee y `administrador` puede hacerlo todo. Las
contraseñas están en `.env` (`PANEL_PASSWORD_<ROL>`, `MQTT_PASSWORD_<ROL>`) y por defecto coinciden con el
nombre del rol, algo aceptable solo en el laboratorio. Para cambiar una contraseña del bus hay que editar `.env`
y ejecutar `docker compose up -d --force-recreate`.

**Incidencias (REQ-0053).** Se guardan en `data/logs/incidencias.jsonl`, una línea JSON por incidencia con
marca UTC. Las escribe el servicio de modelos cuando detecta la caída o la recuperación del sensor, del bus o de
la base de datos, y también cuando falla una simulación; el administrador las ve en el panel. Los registros
técnicos de cada contenedor siguen en `docker compose logs`, con rotación (5 × 10 MB).

**Vigilancia (REQ-0050, REQ-0024).** El estado se consulta cada 5 s con `GET /health` y en la cabecera del
panel.

## 7. Punto único de fallo

Todo se ejecuta en un único ordenador, así que si este falla se pierde el gemelo en directo. Para recuperarlo
hay que instalar Docker en otra máquina, clonar el repositorio, copiar el conjunto de datos, restaurar la última
copia y lanzar `docker compose up -d` (el procedimiento completo está en `docs/00_Reproducir_el_gemelo.md`).

## 8. Registro de pruebas de operación

| Fecha | Prueba | Resultado |
| --- | --- | --- |
| 2026-12-07 | `docker compose up -d` en una máquina limpia (entorno de integración) | Los 5 servicios arrancan y quedan sanos |
| 2026-12-07 | Réplica de sesión sintética a ×100 (versión 0.1) | 26 repeticiones, 7 series, 7 recomendaciones y 2 alertas en TimescaleDB, lago y panel |
| 2026-12-07 | `docker compose run --rm calibrate` en el contenedor | 46 instancias calibradas; mismas cifras que `docs/07_Validacion.md` |
| 2026-12-07 | Pila con usuarios en el bus: simulador A03 (contenedor `replay`) y A08 (botón Simular) | Anónimo rechazado; ingesta como observador escribe las 29 repeticiones; deriva p95 12,9 ms |
| 2026-12-07 | Parada y arranque de TimescaleDB | Incidencias «db caído» (16:37:59 UTC) y «db recuperado» (16:38:09 UTC) |
| 2026-12-07 | Simulador con A08, día 2, a ×30 | 29 repeticiones, 3 series, 29 consejos, 3 previsiones, 3 recomendaciones y 10 alertas en TimescaleDB; RIR estimado y real en Grafana |
| 2026-12-08 | Despliegue desde cero según el README: imagen construida de nuevo, volúmenes vacíos, `docker compose up -d` (versión v1.0-entrega) | mosquitto, timescaledb y models sanos; ingest y grafana en marcha; panel con `administrador`, `/docs` y Grafana con sus 7 consultas sin error |
| 2026-12-08 | Simulador A08, día 2, a ×20, con un `Dataset.xlsx` sintético del mismo formato (OSF no accesible desde el entorno de integración) | 27 repeticiones, 3 series, 3 recomendaciones y 7 alertas en TimescaleDB |
| 2026-12-08 | Parada de TimescaleDB ~30 s durante la reproducción, como en el guion | Punto BD en rojo en ~4 s; incidencias «db caído» y «db recuperado»; el consejo sigue llegando; ninguna repetición perdida. Reinicio de la ingesta con la base caída: «Recuperados 732 mensajes pendientes» y volcados al volver |
| 2026-12-08 | `replay --fallo 2:3` (marcador tapado) | Repetición 3 de la serie 2 con K = 20 en sus 6 tags; alarmas por repetición y por serie; consejo en las repeticiones 4–9; la propuesta pasa de «subir» a «mantener» |
| 2026-12-08 | `scripts/backup.sh` y `scripts/restore.sh` (tras vaciar tablas y tras `down -v` + `up -d`) | Sumas SHA-256 verificadas; 48 526 / 87 / 108 filas restauradas en ambos casos |
| 2026-12-08 | Producción: `scripts/generar_certificados.sh` y `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d` | 5 servicios en marcha; panel solo por HTTPS (con http no responde); contraseña por defecto rechazada (401); Grafana por HTTPS y sin acceso anónimo (401); 1883 y 5432 cerrados desde fuera; un cliente con TLS en 8883 conecta y uno sin TLS no; una entrada del panel llega a TimescaleDB por el bus cifrado. Después, `docker compose up -d` de laboratorio sigue igual |

## 9. Entornos

En desarrollo trabajo con `pytest` (con datos sintéticos, sin el conjunto público) y con el simulador en el
ordenador de trabajo, y GitHub Actions ejecuta las pruebas en cada cambio. La producción es el portátil de la
sala del laboratorio, que recibe versiones etiquetadas (`git tag v0.x`); solo despliego una etiqueta cuyas
pruebas han pasado (REQ-0055).

**Laboratorio y producción.** `docker-compose.yml` solo es la configuración de laboratorio y de la demostración:
red local, sin TLS y con contraseñas por defecto. Para producción se superpone `docker-compose.prod.yml`:

```bash
scripts/generar_certificados.sh            # una vez: CA propia y certificado del servidor en infra/certs/ (no se versiona)
cp .env.example .env                       # y cambiar TODAS las contraseñas: en producción son obligatorias
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

| | Laboratorio | Producción |
| --- | --- | --- |
| Bus MQTT | 1883 sin cifrar | Solo 8883 con TLS (el 1883 queda dentro del contenedor para su comprobación de salud) |
| Panel y API | http://…:8000 | https://…:8000 (`curl --cacert infra/certs/ca.crt`) |
| Grafana | http, lectura anónima | https, sin acceso anónimo |
| TimescaleDB | puerto 5432 publicado | sin puerto publicado |
| Contraseñas | por defecto = nombre del rol | obligatorias en `.env`; sin ellas no arranca |

Los clientes del bus solo necesitan `infra/certs/ca.crt` (variable `MQTT_TLS_CA`).

## 10. Resolución de problemas

| Síntoma | Causa probable | Acción |
| --- | --- | --- |
| El panel pide usuario y contraseña | Autenticación activa (REQ-0056) | Usuario y contraseña del rol (por defecto, el nombre del rol) |
| Los servicios no conectan al bus tras actualizar | El broker sigue con la configuración antigua o las contraseñas de `.env` no coinciden | `docker compose up -d --force-recreate` |
| `mosquitto is unhealthy` al arrancar en Windows | Git convirtió los scripts del broker a CRLF | Corregido: el arranque quita los `\r` y `.gitattributes` fuerza LF |
| Punto «BD» en rojo | TimescaleDB parada | `docker compose start timescaledb`; la ingesta vuelca lo pendiente (REQ-0023) |
| Punto «sensor» en rojo | El simulador o la cámara no publican latido | Relanzar `replay`; en fase 2, revisar la Wi-Fi y la app de cámara |
| «Sin modelos calibrados» en el panel | Falta `data/models/athletes` | `docker compose run --rm calibrate` |
| El simulador dice que falta el fichero | `data/publico/Dataset.xlsx` no está o no coincide | Descargarlo de OSF (`data/publico/LEEME.md`) |
| Repeticiones con K ≠ 0 | Posición perdida o repetición incompleta | No se usan para estimar (MON-02); revisar el encuadre en fase 2 |
| Error al construir imágenes | Docker Desktop parado o sin espacio | Abrir Docker Desktop y comprobar con `docker version` |
