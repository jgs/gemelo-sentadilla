# Gemelo digital del sistema atleta–barra en sentadilla

Gemelo digital que observa cada serie de sentadilla, actualiza un modelo individual de rendimiento y fatiga y
recomienda la carga y el descanso de la serie siguiente. La decisión final es siempre del atleta o del
entrenador (lazo de retorno por recomendación).

- **Activo:** atleta, barra y discos durante las series de trabajo de sentadilla *low bar*.
- **Nivel de madurez objetivo:** 4, prescriptivo (gemelo digital en sentido estricto, no sombra).
- **Coste de hardware:** cero. Se usa un móvil como cámara IP y el portátil como nodo *edge*.
- **Asignatura:** Gemelos Digitales, Universidad Intercontinental de la Empresa.

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| `docs/` | Entregables del capítulo 7 de la guía (CONOPS, requisitos, diseño, interfaces, maqueta, fichas de modelo, verificación, sostenimiento) |
| `config/` | Catálogo de tags y estructura de la maqueta digital (fuente única de identificadores) |
| `services/edge_vision/` | Conector *edge*: visión en vivo con OpenCV, detección de repeticiones y publicación MQTT con V/Q/K |
| `services/ingest/` | Suscriptor MQTT que guarda todo en el lago de datos bruto y en TimescaleDB |
| `services/models/` | Servicio FastAPI con MOD-001, MOD-002, MOD-003 y el recomendador |
| `services/replay/` | Simulador del activo: reinyecta sesiones grabadas por el mismo camino MQTT |
| `infra/` | Configuración de Mosquitto, TimescaleDB y Grafana |
| `tests/` | Pruebas automáticas (se ejecutan en GitHub Actions) |

## Arranque rápido

```bash
cp .env.example .env          # ajustar la URL de la cámara del móvil
docker compose up -d          # levanta bus, base de datos, ingesta, modelos y panel
docker compose --profile replay up replay   # reproduce una sesión grabada (demo sin cámara)
```

Panel: <http://localhost:3000>. API de modelos: <http://localhost:8000/docs>.

Procedimientos completos de arranque, parada, copia de seguridad y restauración: `docs/08_Despliegue_y_operacion.md`.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```
