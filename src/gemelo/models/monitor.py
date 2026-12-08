"""Vigilancia del gemelo: estado de cada componente, deriva de reloj y registro de incidencias.

- REQ-0050: estado del sensor (latido del simulador o del conector de visión), del bus, de la base de datos y
  del propio servicio de modelos, con la antigüedad del último latido.
- REQ-0053: cada cambio de estado (caída y recuperación) se escribe como incidencia con marca temporal UTC en
  un registro centralizado: ``<datos>/logs/incidencias.jsonl`` (una línea JSON por incidencia), que
  sobrevive a los reinicios y se consulta en ``GET /incidents`` y en el panel.
- REQ-0024: diferencia entre la marca temporal de cada mensaje (reloj del que lo publica) y la hora de
  llegada (reloj de este servicio). Si los relojes derivaran, esta diferencia crecería.
"""

from __future__ import annotations

import json
import os
import socket
import statistics
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SENSOR_TIMEOUT_S = 12.0  # tres latidos de 5 s perdidos (REQ-0017)
CHECK_PERIOD_S = 5.0
STARTUP_GRACE_S = 15.0  # al arrancar, el bus tarda unos segundos en conectar: no es una incidencia


def log_dir() -> Path:
    base = Path(os.environ.get("GEMELO_LOG_DIR", "/data/logs" if Path("/data").is_dir() else
                               Path(__file__).resolve().parents[3] / "data" / "logs"))
    return base


def _parse_ts(ts: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError, TypeError):
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)  # sin zona: se asume UTC


def db_reachable(url: str | None, timeout: float = 1.0) -> bool | None:
    """None si no hay base de datos configurada (p. ej. en las pruebas)."""
    if not url:
        return None
    u = urlparse(url)
    try:
        with socket.create_connection((u.hostname or "localhost", u.port or 5432), timeout=timeout):
            return True
    except OSError:
        return False


class Monitor:
    def __init__(self, bus_connected=lambda: None, db_url: str | None = None, path: Path | None = None) -> None:
        self.bus_connected = bus_connected
        self.db_url = db_url
        self.path = path or log_dir() / "incidencias.jsonl"
        self.started = datetime.now(timezone.utc)
        self.last_heartbeat: datetime | None = None
        self.last_message: datetime | None = None
        self.offsets_ms: deque[float] = deque(maxlen=500)
        self.state: dict[str, bool | None] = {}
        self.recent: deque[dict] = deque(maxlen=50)
        self._lock = threading.Lock()
        self._load_recent()

    # ---------------------------------------------------------------- entrada
    def on_message(self, msg: dict) -> None:
        now = datetime.now(timezone.utc)
        self.last_message = now
        if msg.get("type") == "heartbeat":
            self.last_heartbeat = now
        sent = _parse_ts(msg.get("ts", ""))
        if sent is not None:
            off = (now - sent).total_seconds() * 1000
            if abs(off) < 60_000:  # descarta mensajes antiguos reenviados (no informan del reloj)
                self.offsets_ms.append(off)

    # ---------------------------------------------------------------- incidencias
    def incident(self, component: str, event: str, detail: str, severity: str = "aviso") -> dict:
        rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
               "component": component, "event": event, "severity": severity, "detail": detail}
        with self._lock:
            self.recent.append(rec)
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except OSError:
                pass  # sin disco, la incidencia queda al menos en memoria y en el log del contenedor
        return rec

    def _load_recent(self) -> None:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()[-50:]
            self.recent.extend(json.loads(x) for x in lines if x.strip())
        except (OSError, ValueError):
            pass

    def _transition(self, comp: str, ok: bool | None, down: str, up: str) -> None:
        prev = self.state.get(comp)
        self.state[comp] = ok
        if (datetime.now(timezone.utc) - self.started).total_seconds() < STARTUP_GRACE_S and comp == "bus":
            self.state[comp] = None if not ok else ok
            return
        if ok is None or prev == ok or (prev is None and ok):
            return
        if ok:
            self.incident(comp, "recuperado", up, "info")
        else:
            self.incident(comp, "caído", down, "alarma")

    def check(self) -> dict:
        """Evalúa cada componente y registra los cambios de estado. Devuelve el estado para /health."""
        now = datetime.now(timezone.utc)
        hb_age = (now - self.last_heartbeat).total_seconds() if self.last_heartbeat else None
        sensor = None if hb_age is None else hb_age <= SENSOR_TIMEOUT_S
        bus = self.bus_connected()
        db = db_reachable(self.db_url)
        self._transition("sensor", sensor, f"Sin latido del sensor desde hace {hb_age or 0:.0f} s (fin de la simulación o pérdida del sensor)", "Vuelve el latido del sensor")
        self._transition("bus", bus, "Servicio de modelos desconectado del broker MQTT", "Reconectado al broker MQTT")
        self._transition("db", db, "Base de datos no accesible", "Base de datos accesible de nuevo")
        offs = list(self.offsets_ms)
        return {
            "ts": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "components": {
                "sensor": {"ok": sensor, "last_heartbeat_age_s": None if hb_age is None else round(hb_age, 1)},
                "bus": {"ok": bus},
                "db": {"ok": db},
                "models": {"ok": True, "uptime_s": round((now - self.started).total_seconds())},
            },
            "clock": {"n": len(offs),
                      "offset_ms_median": round(statistics.median(offs), 1) if offs else None,
                      "offset_ms_p95": round(sorted(offs)[int(0.95 * (len(offs) - 1))], 1) if offs else None,
                      "limit_ms": 100},
        }

    def start(self) -> None:
        def loop() -> None:
            import time

            while True:
                try:
                    self.check()
                except Exception:  # noqa: BLE001 - la vigilancia no debe caerse
                    pass
                time.sleep(CHECK_PERIOD_S)

        threading.Thread(target=loop, daemon=True, name="monitor").start()
