"""Servicio de ingesta: bus MQTT → lago de datos bruto → TimescaleDB.

Regla de la guía (3.3): todo lo que llega se guarda en el lago antes de procesarse. Si la base de datos cae,
la ingesta sigue escribiendo en el lago y vuelca lo pendiente al recuperarse (REQ-0023).

Arranque: ``python -m gemelo.ingest``
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg

from gemelo.bus import Bus
from gemelo.tags import TOPIC_ROOT, utc_now_iso

log = logging.getLogger("ingest")
RETRY_S = 3.0  # segundos entre intentos de reconexión con la base mientras está caída


def lake_dir() -> Path:
    d = Path(os.environ.get("GEMELO_LAKE_DIR", Path(__file__).resolve().parents[2] / "data" / "raw"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def spool_path() -> Path:
    d = Path(os.environ.get("GEMELO_SPOOL_DIR", lake_dir().parent / "pendiente"))
    d.mkdir(parents=True, exist_ok=True)
    return d / "pendiente_bd.jsonl"


class Lake:
    """Ficheros JSON Lines diarios, solo se añade (append-only)."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or lake_dir()
        self._lock = threading.Lock()

    def append(self, topic: str, payload: dict[str, Any]) -> None:
        line = json.dumps({"received": utc_now_iso(), "topic": topic, "payload": payload}, ensure_ascii=False)
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._lock, open(self.root / f"{day}.jsonl", "a", encoding="utf-8") as f:
            f.write(line + "\n")


def rows_for(msg: dict[str, Any]) -> tuple[list[tuple], tuple | None]:
    """Filas para ``tag_values`` y, si procede, una fila para ``events``."""
    body = msg.get("body", {})
    ts = msg.get("ts")
    tag_rows = []
    for t in body.get("tags", []):
        v = t.get("v")
        num = float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        txt = None if num is not None else (None if v is None else str(v))
        tag_rows.append((ts, body.get("session"), body.get("set"), body.get("rep"), t["t"], num, txt,
                         t.get("q", 0), t.get("k", 0), msg.get("type")))
    event = None
    if msg.get("type") in {"set", "input", "recommendation", "alert", "truth"}:
        event = (ts, body.get("session"), body.get("set"), msg.get("type"), json.dumps(body, ensure_ascii=False))
    return tag_rows, event


class Store:
    """Escritura en TimescaleDB con cola persistente.

    Lo que no se puede escribir queda en ``pending`` y también en un fichero de cola en disco
    (``pendiente_bd.jsonl``), de modo que un reinicio de la ingesta durante una caída de la base de datos
    no pierde los envíos pendientes: al arrancar se recarga la cola y se vuelca en cuanto la base responde.
    """

    def __init__(self, dsn: str, spool: Path | None = None) -> None:
        self.dsn = dsn
        self.conn: psycopg.Connection | None = None
        self._retry_at = 0.0  # tras un fallo de conexión no se reintenta en cada mensaje (no frena la ingesta)
        self.pending: deque[dict] = deque(maxlen=200_000)
        self.spool = spool or spool_path()
        self.dead_path = self.spool.with_name("descartados_bd.jsonl")
        if self.spool.exists():
            with open(self.spool, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            self.pending.append(json.loads(line))
                        except json.JSONDecodeError:  # última línea cortada por un apagado brusco
                            log.warning("Línea dañada en la cola pendiente; se descarta")
            log.info("Recuperados %d mensajes pendientes de %s", len(self.pending), self.spool)

    def _rewrite_spool(self) -> None:
        tmp = self.spool.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            for m in self.pending:
                f.write(json.dumps(m, ensure_ascii=False) + "\n")
        os.replace(tmp, self.spool)

    def _append_spool(self, msg: dict) -> None:
        with open(self.spool, "a", encoding="utf-8") as f:
            f.write(json.dumps(msg, ensure_ascii=False) + "\n")

    def _dead_letter(self, msg: Any, err: Exception) -> None:
        """Aparta un mensaje que la base no puede guardar (sigue en el lago); no detiene la cola."""
        log.error("Mensaje descartado de la base (%s: %s); queda en %s", type(err).__name__, err, self.dead_path)
        try:
            with open(self.dead_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"error": f"{type(err).__name__}: {err}", "msg": msg}, ensure_ascii=False,
                                   default=str) + "\n")
        except OSError as e:
            log.warning("No se pudo guardar el mensaje descartado: %s", e)

    def _connect(self) -> bool:
        if self.conn is not None and not self.conn.closed:
            return True
        if time.monotonic() < self._retry_at:
            return False
        try:
            self.conn = psycopg.connect(self.dsn, autocommit=True, connect_timeout=3)
            log.info("Conectado a TimescaleDB")
            return True
        except psycopg.Error as e:
            log.warning("TimescaleDB no disponible: %s", e)
            self.conn = None
            self._retry_at = time.monotonic() + RETRY_S
            return False

    def write(self, msg: dict[str, Any]) -> None:
        self.pending.append(msg)
        popped = self.flush()
        if self.pending and not popped:  # la base no respondió: el mensaje nuevo también va a la cola en disco
            if self.spool.exists() and len(self.pending) > 1:
                self._append_spool(msg)
            else:
                self._rewrite_spool()

    def flush(self) -> int:
        """Vuelca lo pendiente; devuelve cuántos mensajes se escribieron."""
        if not self.pending or not self._connect():
            return 0
        assert self.conn is not None
        popped = 0
        try:
            with self.conn.cursor() as cur:
                while self.pending:
                    msg = self.pending[0]
                    try:
                        tag_rows, event = rows_for(msg)
                        if tag_rows:
                            cur.executemany(
                                "INSERT INTO tag_values (ts, session, set_n, rep_n, tag, v_num, v_text, q, k, msg_type)"
                                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", tag_rows)
                        if event:
                            cur.execute("INSERT INTO events (ts, session, set_n, type, body) VALUES (%s,%s,%s,%s,%s)",
                                        event)
                    except (psycopg.OperationalError, psycopg.InterfaceError):
                        raise  # la base no responde: el mensaje se queda en la cola y se reintenta
                    except Exception as e:  # mensaje mal formado: reintentarlo bloquearía toda la cola
                        self._dead_letter(msg, e)
                    self.pending.popleft()
                    popped += 1
        except psycopg.Error as e:
            log.warning("Fallo escribiendo en TimescaleDB (%s); %d mensajes pendientes", e, len(self.pending))
            try:
                self.conn.close()
            finally:
                self.conn = None
        if not self.pending:
            self.spool.unlink(missing_ok=True)
        elif popped:
            self._rewrite_spool()
        return popped


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    lake = Lake()
    store = Store(os.environ.get("DATABASE_URL", "postgresql://gemelo:gemelo@localhost:5432/gemelo"))
    lock = threading.Lock()

    def on_message(topic: str, payload: dict[str, Any]) -> None:
        lake.append(topic, payload)  # primero el lago, siempre
        with lock:
            store.write(payload)

    Bus("ingest", on_message=on_message, subscriptions=[f"{TOPIC_ROOT}/#"])
    log.info("Ingesta en marcha; lago en %s", lake.root)
    while True:
        time.sleep(5)
        with lock:
            try:
                store.flush()
            except Exception:  # nunca tumbar la ingesta por un volcado fallido
                log.exception("Fallo inesperado volcando la cola pendiente")


if __name__ == "__main__":
    main()
