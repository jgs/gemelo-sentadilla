"""Servicio de modelos y recomendación (FastAPI + MQTT).

Arranque: ``uvicorn gemelo.models.service:app --host 0.0.0.0 --port 8000``
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from gemelo.models import auth, mod001, mod002, mod003, repository
from gemelo.models.monitor import Monitor
from gemelo.models.session import Session
from gemelo.tags import envelope, tag_value, topic_for, utc_now_iso

log = logging.getLogger("models")
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Gemelo digital atleta–barra · servicio de modelos", version="0.2")
_lock = threading.Lock()
_listeners: list[asyncio.Queue] = []
_loop: asyncio.AbstractEventLoop | None = None
_bus = None


@app.middleware("http")
async def _auth(request: Request, call_next):  # noqa: ANN001, ANN201
    """REQ-0056: usuario y contraseña con roles (ver gemelo.models.auth)."""
    needed = auth.required_role(request.method, request.url.path)
    if auth.enabled() and needed:
        role = auth.role_of(request.headers.get("authorization"))
        if role is None:
            return JSONResponse({"detail": "Hace falta usuario y contraseña"}, status_code=401,
                                headers={"WWW-Authenticate": 'Basic realm="Gemelo sentadilla", charset="UTF-8"'})
        if not auth.allowed(role, needed):
            return JSONResponse({"detail": f"El rol {role} no puede hacer esto (necesita {needed})"}, status_code=403)
        request.state.role = role
    return await call_next(request)


def _broadcast(topic: str, msg: dict[str, Any]) -> None:
    if _loop is None:
        return
    item = {"topic": topic, "msg": msg}
    for q in list(_listeners):
        _loop.call_soon_threadsafe(_offer, q, item)


def _offer(q: asyncio.Queue, item: dict) -> None:
    """Cola por cliente: si un navegador va lento, se descartan primero las posiciones (10 Hz) y nunca se bloquea."""
    if q.full():
        if item["msg"].get("type") == "position":
            return
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(item)


def _emit(topic: str, msg: dict[str, Any]) -> None:
    if _bus is not None:
        _bus.publish(topic, msg)
    _broadcast(topic, msg)


session = Session(_emit)
monitor = Monitor(bus_connected=lambda: bool(_bus.connected) if _bus is not None else None,
                  db_url=os.environ.get("DATABASE_URL"))
truth: dict[int, dict] = {}  # RIR real publicado por el simulador; solo para mostrar, el gemelo no lo usa


def _on_bus(topic: str, msg: dict[str, Any]) -> None:
    kind = msg.get("type")
    monitor.on_message(msg)
    with _lock:
        sid_before = session.session_id
        ath_before = session.models.athlete if session.models else None
        session.handle(topic, msg)
        if session.session_id != sid_before or (session.models.athlete if session.models else None) != ath_before:
            truth.clear()  # otra sesión u otro atleta: el RIR real anterior ya no corresponde
        if kind == "truth" and msg["body"].get("session") == session.session_id:
            truth[msg["body"]["set"]] = msg["body"]
    if kind in {"rep", "set", "position", "heartbeat", "input", "truth"}:
        _broadcast(topic, msg)


@app.on_event("startup")
async def _startup() -> None:
    global _loop, _bus
    _loop = asyncio.get_running_loop()
    if os.environ.get("GEMELO_NO_BUS") != "1":
        from gemelo.bus import Bus

        _bus = Bus("models", on_message=_on_bus, subscriptions=[topic_for(k) for k in
                                                                ("rep", "set", "input", "position", "heartbeat", "truth")])
    monitor.incident("models", "arranque", "Servicio de modelos iniciado", "info")
    monitor.start()


# ------------------------------------------------------------------------------------------------- API
class LoadQuery(BaseModel):
    load: float = Field(gt=0, description="kg")


class WhatIf(BaseModel):
    load: float = Field(gt=0, description="kg")
    reps: int = Field(5, ge=1, le=30)


class InputBody(BaseModel):
    set: int | None = None
    athlete: str | None = Field(None, pattern="^A[0-9]{2}$")
    load: float | None = Field(None, gt=0, le=500)
    goal_reps: int | None = Field(None, ge=1, le=30)
    rpe: int | None = Field(None, ge=1, le=10)
    pain: int | None = Field(None, ge=0, le=1)
    decision: str | None = Field(None, pattern="^(seguir|ajustar|anular)$")
    stop_perceived: int | None = Field(None, ge=1, le=40)


def _models() -> repository.AthleteModels:
    if session.models is None:
        raise HTTPException(503, "No hay modelos calibrados: ejecuta python -m gemelo.calibrate")
    return session.models


@app.get("/health")
def health() -> dict:
    """REQ-0050 y REQ-0024: estado de sensor, bus, base de datos y modelos, y deriva de reloj medida."""
    m = session.models
    return {"status": "ok", "bus": bool(_bus and _bus.connected), "ts": utc_now_iso(),
            "athlete": m.athlete if m else None, "athletes_calibrated": len(repository.athletes()),
            **monitor.check(), "auth": auth.enabled()}


@app.get("/maqueta")
def maqueta() -> dict:
    """REQ-0048: configuración de la maqueta (barra y discos) para la vista 3D del panel."""
    from gemelo.tags import config_dir

    return json.loads((config_dir() / "maqueta.json").read_text(encoding="utf-8"))


@app.get("/incidents")
def incidents() -> list[dict]:
    """REQ-0053: últimas incidencias del registro centralizado (solo administrador)."""
    return list(monitor.recent)[::-1]


@app.get("/whoami")
def whoami(request: Request) -> dict:
    return {"role": getattr(request.state, "role", None) or ("administrador" if not auth.enabled() else None)}


@app.get("/athletes")
def athletes() -> list[str]:
    return repository.athletes()


@app.get("/validation")
def validation() -> dict:
    """Resultados de la validación independiente (día 2) generados por ``gemelo.calibrate``."""
    return repository.validation()


@app.get("/models")
def models() -> dict:
    """REQ-0035: entradas, salidas, parámetros y rango validado de cada modelo del atleta activo."""
    m = _models()
    p = m.profile
    lo, hi = m.rir.pct_range
    return {
        "athlete": m.athlete, "one_rm_kg": m.one_rm, "calibrated": m.calibrated, "source": m.source,
        mod001.MODEL_ID: {"version": mod001.VERSION, "nivel": 3, "tipo": "analítico (regresión lineal)",
                          "entradas": {"load": "kg"}, "salidas": {"v": "m/s (velocidad de la 1.ª repetición)"},
                          "parametros": p.to_dict() if p else None,
                          "rango_validado_kg": [round(p.load_min * 0.95, 1), round(p.load_max * 1.05, 1)] if p else None,
                          "nota": None if p else "Los datos de calibración no dan pendiente negativa: modelo no disponible"},
        mod002.MODEL_ID: {"version": mod002.VERSION, "nivel": 2, "tipo": "híbrido basado en datos",
                          "entradas": {"load": "kg", "mv": "m/s de cada repetición", "capacity_factor": "-"},
                          "salidas": {"rir": "repeticiones en reserva", "advice": "seguir | parar"},
                          "parametros": {**m.rir.to_dict(), "margin": m.margin},
                          "rango_validado_pct_1rm": [round(100 * (lo - 0.05)), round(100 * (hi + 0.05))]},
        mod003.MODEL_ID: {"version": mod003.VERSION, "nivel": 3, "tipo": "reglas (diagnóstico)",
                          "modos": ["REP_LENTA", "VL_EXCESIVA", "DESVIO", "DOLOR", "DATO_NO_VALIDO"],
                          "umbrales": {"vl_aviso": mod003.VL_WARN, "vl_alarma": mod003.VL_ALARM,
                                       "mvt": m.rir.mvt, "margen_lenta": mod003.SLOW_MARGIN}},
    }


@app.post("/mod001/predict")
def mod001_predict(q: LoadQuery) -> dict:
    p = _models().profile
    if p is None:
        raise HTTPException(409, "MOD-001 no disponible para este atleta")
    return {"v": round(p.predict(q.load), 3), "in_validated_range": p.in_validated_range(q.load)}


@app.post("/simulate")
def simulate(q: WhatIf) -> dict:
    """REQ-0049: «¿qué pasa si…?» sin registrar nada: con esta carga, ¿cuántas repeticiones y dónde parar?"""
    with _lock:
        m = _models()
        pct = q.load / m.one_rm
        cap = m.rir.capacity(pct) * session.capacity_factor
    return {"load": q.load, "pct_1rm": round(pct, 3), "capacity": round(cap, 1),
            "expected_rir_after_reps": round(cap - q.reps, 1),
            "suggested_stop_rep": max(1, int(cap - session.goal.target_rir + 0.5)),
            "in_validated_range": m.rir.in_validated_range(pct), "capacity_factor": round(session.capacity_factor, 2)}


@app.get("/state")
def state() -> dict:
    with _lock:
        # Copia profunda bajo el candado: el hilo del bus no puede cambiarla mientras FastAPI la serializa.
        return copy.deepcopy({**session.snapshot(), "truth": truth})


@app.post("/input")
def post_input(b: InputBody) -> dict:
    tags = []
    if b.load is not None:
        tags.append(tag_value("BAR1.set.load", b.load))
    if b.rpe is not None:
        tags.append(tag_value("ATL1.set.rpe", b.rpe))
    if b.pain is not None:
        tags.append(tag_value("ATL1.set.pain", b.pain))
    if b.decision is not None:
        tags.append(tag_value("ATL1.set.decision", b.decision))
    if b.stop_perceived is not None:
        tags.append(tag_value("ATL1.set.stop_perceived", b.stop_perceived))
    body: dict[str, Any] = {"session": session.session_id, "set": b.set, "tags": tags}
    if b.athlete:
        body["athlete"] = b.athlete
    if b.goal_reps:
        body["goal_reps"] = b.goal_reps
    msg = envelope("input", body)
    if _bus is not None:
        _bus.publish(topic_for("input"), msg)  # vuelve por el bus: queda en el lago y lo asimila la sesión
    else:
        _on_bus(topic_for("input"), msg)
    return {"ok": True}


class DemoBody(BaseModel):
    athlete: str = Field(pattern="^A[0-9]{2}$")
    day: int = Field(2, ge=1, le=2)
    speed: float = Field(20, ge=1, le=200)


_demo = {"running": False}
_demo_lock = threading.Lock()


def _run_demo(b: DemoBody) -> None:
    import time

    from gemelo import dataset
    from gemelo.replay import dataset_session, retimed

    try:
        days = dataset.by_athlete(dataset.load())
        msgs = dataset_session(days[b.athlete][b.day], rest_s=600)
        start = time.monotonic()
        for wait, topic, m in retimed(msgs, b.speed):
            delay = wait - (time.monotonic() - start)
            if delay > 0:
                time.sleep(delay)
            if _bus is not None:
                _bus.publish(topic, m, qos=0 if m["type"] == "position" else 1)
            else:
                _on_bus(topic, m)
    except Exception as e:  # noqa: BLE001 - la demo no debe tumbar el servicio
        log.exception("Fallo en la simulación lanzada desde el panel")
        monitor.incident("simulador", "fallo", f"La simulación de {b.athlete} falló: {e}", "alarma")
    finally:
        _demo["running"] = False


@app.post("/demo")
def demo(b: DemoBody) -> dict:
    """Lanza el simulador desde el panel (mismo camino que ``gemelo.replay``): útil para demostraciones."""
    from gemelo import dataset

    if not dataset.default_path().exists():
        raise HTTPException(409, "Falta data/publico/Dataset.xlsx (ver data/publico/LEEME.md)")
    with _demo_lock:  # comprobar y marcar a la vez: dos clics seguidos no lanzan dos simulaciones
        if _demo["running"]:
            raise HTTPException(409, "Ya hay una simulación en marcha")
        _demo["running"] = True
    threading.Thread(target=_run_demo, args=(b,), daemon=True).start()
    return {"ok": True, "athlete": b.athlete, "day": b.day, "speed": b.speed}


@app.get("/events")
async def events() -> StreamingResponse:
    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    _listeners.append(q)

    async def gen():
        try:
            yield f"data: {json.dumps({'topic': 'state', 'msg': state()}, ensure_ascii=False)}\n\n"
            while True:
                item = await q.get()
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            _listeners.remove(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/tags")
def tags() -> dict:
    """Catálogo de tags (nombre, unidad, rango, elemento de la maqueta) y códigos de calidad Q y K."""
    from gemelo.tags import config_dir

    return json.loads((config_dir() / "tags.json").read_text(encoding="utf-8"))


@app.get("/gemelo")
def gemelo_view() -> FileResponse:
    """Vista del gemelo: explorador de la maqueta, escena 3D con valores en vivo, inspector y línea de tiempo."""
    return FileResponse(STATIC / "gemelo.html")


@app.get("/")
def index() -> FileResponse:
    f = STATIC / "index.html"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f)
