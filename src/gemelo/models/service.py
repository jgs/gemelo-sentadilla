"""Servicio de modelos y recomendación (FastAPI + MQTT).

Arranque: ``uvicorn gemelo.models.service:app --host 0.0.0.0 --port 8000``
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from gemelo.models import mod001, mod002, mod003
from gemelo.models.mod002 import predict_next
from gemelo.models.session import Session
from gemelo.tags import envelope, tag_value, topic_for, utc_now_iso

log = logging.getLogger("models")
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Gemelo digital atleta–barra · servicio de modelos", version="0.1")
_lock = threading.Lock()
_listeners: list[asyncio.Queue] = []
_loop: asyncio.AbstractEventLoop | None = None
_bus = None


def _broadcast(topic: str, msg: dict[str, Any]) -> None:
    if _loop is None:
        return
    for q in list(_listeners):
        _loop.call_soon_threadsafe(q.put_nowait, {"topic": topic, "msg": msg})


def _emit(topic: str, msg: dict[str, Any]) -> None:
    if _bus is not None:
        _bus.publish(topic, msg)
    _broadcast(topic, msg)


session = Session(_emit)


def _on_bus(topic: str, msg: dict[str, Any]) -> None:
    with _lock:
        session.handle(topic, msg)
    if msg.get("type") in {"rep", "set", "position", "heartbeat", "input"}:
        _broadcast(topic, msg)


@app.on_event("startup")
async def _startup() -> None:
    global _loop, _bus
    _loop = asyncio.get_running_loop()
    if os.environ.get("GEMELO_NO_BUS") != "1":
        from gemelo.bus import Bus

        _bus = Bus("models", on_message=_on_bus, subscriptions=[topic_for(k) for k in
                                                                ("rep", "set", "input", "position", "heartbeat")])


# ------------------------------------------------------------------------------------------------- API
class LoadQuery(BaseModel):
    load: float = Field(gt=0, description="kg")


class SetQuery(BaseModel):
    load: float = Field(gt=0, description="kg")
    rest_s: float = Field(ge=0, description="s de descanso antes de la serie")
    reps: int = Field(ge=1, le=20)


class InputBody(BaseModel):
    set: int | None = None
    load: float | None = None
    set_type: str | None = Field(None, pattern="^(aproximacion|trabajo|test)$")
    goal_reps: int | None = Field(None, ge=1, le=20)
    rpe: int | None = Field(None, ge=1, le=10)
    pain: int | None = Field(None, ge=0, le=1)
    decision: str | None = Field(None, pattern="^(seguir|ajustar|anular)$")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "bus": bool(_bus and _bus.connected), "ts": utc_now_iso(),
            "models_version": session.models.get("version")}


@app.get("/models")
def models() -> dict:
    """REQ-0035: entradas, salidas, parámetros y rango validado de cada modelo."""
    p = session.profile
    return {
        mod001.MODEL_ID: {"version": mod001.VERSION, "nivel": 3, "tipo": "analítico",
                          "entradas": {"load": "kg"}, "salidas": {"v": "m/s (BAR1.rep.vmean prevista)"},
                          "parametros": p.to_dict(),
                          "rango_validado_kg": [round(p.load_min * 0.95, 1), round(p.load_max * 1.05, 1)]},
        mod002.MODEL_ID: {"version": mod002.VERSION, "nivel": 2, "tipo": "semifísico basado en datos",
                          "entradas": {"load": "kg", "rest_s": "s", "reps": "-", "estado": "fatiga residual"},
                          "salidas": {"v_first": "m/s", "v_last": "m/s", "velocity_loss_pct": "%", "risk_below_mvt": "0–1"},
                          "parametros": asdict(session.params)},
        mod003.MODEL_ID: {"version": mod003.VERSION, "nivel": 3, "tipo": "reglas (diagnóstico)",
                          "modos": ["REP_LENTA", "VL_EXCESIVA", "DESVIO", "DOLOR", "DATO_NO_VALIDO"],
                          "umbrales": {"vl_aviso": mod003.VL_WARN, "vl_alarma": mod003.VL_ALARM,
                                       "mvt": p.mvt, "margen_lenta": mod003.SLOW_MARGIN}},
        "validated": session.models.get("validated", False),
    }


@app.post("/mod001/predict")
def mod001_predict(q: LoadQuery) -> dict:
    p = session.profile
    return {"v": round(p.predict(q.load), 3), "in_validated_range": p.in_validated_range(q.load),
            "relative_load": round(p.relative_load(q.load), 3)}


@app.post("/simulate")
def simulate(q: SetQuery) -> dict:
    """REQ-0049: «¿qué pasa si…?» sin registrar nada."""
    with _lock:
        pr = predict_next(session.fatigue, session.params, session.profile, q.load, q.rest_s, q.reps)
    out = asdict(pr)
    out["in_validated_range"] = session.profile.in_validated_range(q.load)
    return out


@app.get("/state")
def state() -> dict:
    with _lock:
        return session.snapshot()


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
    body: dict[str, Any] = {"session": session.session_id, "set": b.set, "tags": tags}
    if b.set_type:
        body["set_type"] = b.set_type
    if b.goal_reps:
        body["goal_reps"] = b.goal_reps
    msg = envelope("input", body)
    if _bus is not None:
        _bus.publish(topic_for("input"), msg)  # vuelve por el bus: queda en el lago y lo asimila la sesión
    else:
        _on_bus(topic_for("input"), msg)
    return {"ok": True}


@app.get("/events")
async def events() -> StreamingResponse:
    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    _listeners.append(q)

    async def gen():
        try:
            yield f"data: {json.dumps({'topic': 'state', 'msg': session.snapshot()}, ensure_ascii=False)}\n\n"
            while True:
                item = await q.get()
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            _listeners.remove(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/")
def index() -> FileResponse:
    f = STATIC / "index.html"
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f)
