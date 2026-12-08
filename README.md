# Gemelo digital del sistema atleta–barra en sentadilla

**Repositorio:** <https://github.com/jgs/gemelo-sentadilla> (versión entregada: etiqueta
[`v1.0-entrega`](https://github.com/jgs/gemelo-sentadilla/tree/v1.0-entrega)).

Capturas de la versión final, con el atleta A08 del conjunto público: `docs/capturas/`.

Gemelo digital que sigue cada repetición de una serie de sentadilla, estima cuántas repeticiones quedan en
reserva (RIR), aconseja **parar** al llegar al objetivo y recomienda la carga de la serie siguiente. La decisión
final es siempre del atleta o del entrenador (lazo de retorno por recomendación).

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

- **Activo:** las 46 personas entrenadas del estudio público de Jukic et al. (2024), con series hasta el fallo
  al 90, 80 y 70 % de 1RM en dos días. Un simulador las reproduce repetición a repetición por el mismo camino
  de datos que usaría un sensor en la sala. El conector de cámara queda como fase 2.
- **Validación independiente:** cada atleta se calibra con su día 1 y se evalúa con su día 2. Las decisiones
  de diseño se toman con la mitad de los atletas y las cifras se dan con la otra mitad
  (`docs/07_Validacion.md`).
- **Resultado:** el consejo de parar llega con 1–3 repeticiones reales en reserva en el 64 % de las series,
  frente al 38 % de la regla habitual del 20 % de pérdida de velocidad. El 1RM del día se estima con un 3,1 %
  de error medio en los atletas de prueba. La alarma de repetición lenta (MOD-003) salta en el 78 % de las repeticiones a una o ninguna
  del fallo, con un 8,1 % de falsas alarmas y 2 repeticiones de margen en mediana (`scripts/validar_mod003.py`).
- **Nivel de madurez objetivo:** 4, prescriptivo. **Coste:** cero.
- **Asignatura:** Gemelos Digitales, Universidad Intercontinental de la Empresa.

## Arranque rápido

1. Descarga `Dataset.xlsx` de <https://osf.io/5ejcp/> y cópialo en `data/publico/`.
2. Ejecuta:

```bash
docker compose up -d                                            # bus, base de datos, ingesta, modelos y Grafana
docker compose run --build --rm replay --athlete A08 --day 2 --speed 20  # un atleta real, día no visto por el modelo
docker compose run --rm calibrate                               # opcional: recalibrar y revalidar los 46 atletas
```

Panel de decisión: <http://localhost:8000> (usuario `administrador`, contraseña `administrador` en el
laboratorio; ver roles en `docs/00_Reproducir_el_gemelo.md`). Históricos en Grafana: <http://localhost:3000>.
API: <http://localhost:8000/docs>.

Procedimiento completo: `docs/00_Reproducir_el_gemelo.md`. Operación, copias y restauración:
`docs/08_Despliegue_y_operacion.md`.

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| `docs/` | Entregables del capítulo 7 de la guía: 01 CONOPS, 02 requisitos, 03 diseño, 04 servicios e interfaz, 05 interfaces, 06 maqueta, 07 fichas y validación, 08 despliegue, 09 verificación, 10 sostenimiento, 11 contraste, 12 demostración |
| `config/` | Catálogo de tags y estructura de la maqueta digital (fuente única de identificadores) |
| `src/gemelo/dataset.py` | Adaptador del conjunto público, con comprobación SHA-256 |
| `src/gemelo/replay.py`, `sim.py` | Simulador del activo: atletas del conjunto público o sesiones grabadas |
| `src/gemelo/vision/` | Conector *edge*: detección de repeticiones y publicación MQTT con V/Q/K (y cámara, fase 2) |
| `src/gemelo/ingest.py` | Suscriptor MQTT que guarda todo en el lago de datos bruto y en TimescaleDB |
| `src/gemelo/calibrate.py` | Calibración (día 1) y validación (día 2) de los modelos; genera el informe |
| `scripts/validar_mod003.py` | Validación de las alarmas de MOD-003 con el día 2 (necesita `Dataset.xlsx`) |
| `src/gemelo/models/` | Servicio FastAPI con MOD-001, MOD-002, MOD-003, el recomendador y el panel de decisión |
| `data/models/` | Instancias calibradas por atleta y resultados de validación (versionados) |
| `scripts/` | Copia de seguridad y restauración |
| `infra/` | Configuración de Mosquitto, TimescaleDB y Grafana |
| `tests/` | Pruebas automáticas con datos sintéticos (no necesitan el conjunto público) |

## Pruebas

```bash
pip install -e ".[dev]"
pytest
```

## Fuente de datos

Jukic, I., Prnjak, K., Helms, E. R., y McGuigan, M. R. (2024). Modeling the repetitions-in-reserve-velocity
relationship: a valid method for resistance training monitoring and prescription, and fatigue management.
*Physiological Reports*, 12(5), e15955. https://doi.org/10.14814/phy2.15955. El fichero no se redistribuye.
