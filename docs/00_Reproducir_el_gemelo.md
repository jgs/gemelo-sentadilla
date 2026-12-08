# Reproducir el gemelo en otro ordenador

Documento GD-SQ-REP · versión 0.2 · 7 de diciembre de 2026

Este procedimiento sustituye al protocolo de grabación de la versión 0.1: el gemelo ya no necesita grabar a
nadie. Cualquier persona puede levantarlo, calibrarlo y verlo funcionar con atletas reales del conjunto público
en unos 15 minutos.

> **Acceso (para la corrección).** Con Docker Desktop abierto y `docker compose up -d --build`:
>
> | Dónde | Usuario | Contraseña |
> | --- | --- | --- |
> | Panel del gemelo, <http://localhost:8000> | `administrador` | `administrador` |
> | Otros roles del panel | `operador` / `observador` | `operador` / `observador` |
> | Grafana, <http://localhost:3000> | sin usuario (entra como visor) | |
> | Grafana como administrador | `admin` | `gemelo` |
>
> Para ver la demostración, entra en el panel como `administrador` y lanza un atleta con
> `docker compose run --build --rm replay --athlete A08 --day 2 --speed 20`.

## 1. Requisitos

- Docker Desktop (Windows o macOS) o Docker Engine con Compose (Linux), 8 GB de RAM y 10 GB libres.
- Navegador web. No hace falta Python salvo para ejecutar las pruebas.

## 2. Datos

1. Descarga `Dataset.xlsx` de <https://osf.io/5ejcp/> (Jukic et al., 2024).
2. Cópialo en `data/publico/Dataset.xlsx`.

El sistema comprueba su SHA-256 al cargarlo; si el fichero no es el publicado, se niega a usarlo. Sin el fichero,
el servicio arranca igual con los modelos ya calibrados del repositorio, pero no se puede simular ni recalibrar.

## 3. Arranque

```bash
docker compose up -d                        # bus, base de datos, ingesta, modelos y Grafana
docker compose ps                           # todo "healthy" o "running"
```

Panel de decisión: <http://localhost:8000> · Grafana: <http://localhost:3000> · API: <http://localhost:8000/docs>

El panel pide usuario y contraseña (REQ-0056). En el laboratorio, la contraseña es el nombre del rol:

| Usuario | Puede |
| --- | --- |
| `observador` | Ver el panel |
| `operador` | Además, registrar entradas y pulsar «Simular» |
| `administrador` | Además, ver el registro de incidencias |

Para la demostración, entra como `administrador`. Las contraseñas se cambian en `.env` (ver `.env.example`).
Si ya tenías el gemelo arrancado de antes, recrea el broker para que active los usuarios:
`docker compose up -d --build --force-recreate`.

## 4. Calibración y validación (opcional: los resultados ya están en el repositorio)

```bash
docker compose run --rm calibrate
```

Calibra los 46 atletas con su día 1, los valida con su día 2 y escribe `data/models/athletes/*.json`,
`data/models/validation.json` y el informe `data/models/07_Validacion.md` (desde Python, en `docs/`). Tarda
unos segundos. Como el proceso es determinista, debe dar exactamente las mismas cifras que `docs/07_Validacion.md`.

## 5. Demostración

1. En el panel, elige un atleta (por ejemplo, A08) y pulsa «Simular»: se reproduce su día 2, que el gemelo no ha
   visto, a ×20. También se puede lanzar desde la terminal:

   ```bash
   docker compose run --build --rm replay --athlete A08 --day 2 --speed 20
   ```

   `--speed 20` comprime los 10 minutos de descanso del estudio en 30 s. Para verlo a velocidad real, usa
   `--speed 1`.
2. La cabecera muestra el estado del sensor, el bus, la base de datos y el gemelo, y el 1RM de hoy estimado a
   partir de la velocidad (MOD-001). La tarjeta «Barra en 3D» carga los discos de la serie y sigue la altura de la barra.
3. Antes de cada serie aparece la previsión («se esperan unas 9 repeticiones: para hacia la 6»). Durante la
   serie, cada barra muestra la velocidad y el RIR estimado, y el indicador pasa de SEGUIR a PARAR. Al acabar la
   serie aparecen, debajo de cada barra, el RIR real del estudio y una frase que compara el consejo con la realidad.
4. Tras cada serie llega la recomendación de carga para la siguiente, con sus razones.

Para ver la lista de atletas y su 1RM: `docker compose run --rm replay --athletes`.

## 6. Comprobaciones rápidas

| Qué | Cómo | Esperado |
| --- | --- | --- |
| Flujo de datos | Grafana, panel «Velocidad media por repetición» | Un punto por repetición |
| Calidad | `GET /state` o Grafana | Q = 0 y K = 0 en todas las repeticiones simuladas |
| Modelo del atleta | `GET /models` | Parámetros de MOD-001, MOD-002 y su rango validado |
| Estado y deriva de reloj | `GET /health` | Sensor, bus, BD y modelos en `ok: true`; `clock.offset_ms_p95` < 100 |
| Incidencias | Parar la base (`docker compose stop timescaledb`) y volver a arrancarla | «db caído» y «db recuperado» en el panel (administrador) y en `data/logs/incidencias.jsonl` |
| ¿Qué pasa si…? | `POST /simulate` con `{"load": 120, "reps": 5}` | Repeticiones previstas y dónde parar |
