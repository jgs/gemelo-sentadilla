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


def lake_dir() -> Path:
    d = Path(os.environ.get("GEMELO_LAKE_DIR", Path(__file__).resolve().parents[2] / "data" / "raw"))
    d.mkdir(parents=True, exist_ok=True)
    return d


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
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self.conn: psycopg.Connection | None = None
        self.pending: deque[dict] = deque(maxlen=200_000)

    def _connect(self) -> bool:
        if self.conn is not None and not self.conn.closed:
            return True
        try:
            self.conn = psycopg.connect(self.dsn, autocommit=True, connect_timeout=3)
            log.info("Conectado a TimescaleDB")
            return True
        except psycopg.Error as e:
            log.warning("TimescaleDB no disponible: %s", e)
            self.conn = None
            return False

    def write(self, msg: dict[str, Any]) -> None:
        self.pending.append(msg)
        self.flush()

    def flush(self) -> None:
        if not self.pending or not self._connect():
            return
        assert self.conn is not None
        try:
            with self.conn.cursor() as cur:
                while self.pending:
                    msg = self.pending[0]
                    tag_rows, event = rows_for(msg)
                    if tag_rows:
                        cur.executemany(
                            "INSERT INTO tag_values (ts, session, set_n, rep_n, tag, v_num, v_text, q, k, msg_type)"
                            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", tag_rows)
                    if event:
                        cur.execute("INSERT INTO events (ts, session, set_n, type, body) VALUES (%s,%s,%s,%s,%s)", event)
                    self.pending.popleft()
        except psycopg.Error as e:
            log.warning("Fallo escribiendo en TimescaleDB (%s); %d mensajes pendientes", e, len(self.pending))
            try:
                self.conn.close()
            finally:
                self.conn = None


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
            store.flush()


if __name__ == "__main__":
    main()
