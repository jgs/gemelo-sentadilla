"""REQ-0053 (registro de incidencias), REQ-0024 (deriva de reloj) y REQ-0037 (1RM del día)."""

import json
from datetime import datetime, timedelta, timezone

from gemelo.models import mod001
from gemelo.models.monitor import Monitor


def test_incidents_logged_on_transitions(tmp_path):
    bus = {"ok": True}
    m = Monitor(bus_connected=lambda: bus["ok"], path=tmp_path / "inc.jsonl")
    m.started -= timedelta(seconds=60)  # fuera del margen de arranque
    m.check()
    bus["ok"] = False
    m.check()
    m.check()  # sin cambio: no se repite
    bus["ok"] = True
    m.check()
    lines = [json.loads(x) for x in (tmp_path / "inc.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(x["component"], x["event"]) for x in lines] == [("bus", "caído"), ("bus", "recuperado")]
    assert all(x["ts"].endswith("Z") for x in lines)
    assert len(Monitor(path=tmp_path / "inc.jsonl").recent) == 2  # sobrevive a un reinicio


def test_sensor_loss_and_clock_offset(tmp_path):
    m = Monitor(path=tmp_path / "inc.jsonl")
    now = datetime.now(timezone.utc)
    m.on_message({"type": "heartbeat", "ts": (now - timedelta(milliseconds=20)).isoformat()})
    st = m.check()
    assert st["components"]["sensor"]["ok"] is True
    assert 0 <= st["clock"]["offset_ms_median"] < 100
    m.last_heartbeat = now - timedelta(seconds=30)
    assert m.check()["components"]["sensor"]["ok"] is False
    assert m.recent[-1]["component"] == "sensor" and m.recent[-1]["event"] == "caído"


def test_e1rm_from_individual_velocity_relation():
    c, e = mod001.fit_pct([0.7, 0.8, 0.9], [0.62, 0.52, 0.42])
    prof = mod001.LoadVelocityProfile(1.0, -0.005, 0.02, 100, 130, 3, pct_c=c, pct_e=e)
    # Atleta de 150 kg: a 120 kg (80 %) y 135 kg (90 %) mueve la barra a 0,52 y 0,42 m/s
    assert abs(prof.estimate_1rm([(120, 0.52), (135, 0.42)]) - 150) < 0.5
    assert mod001.fit_pct([0.7, 0.8], [0.4, 0.5]) is None  # pendiente positiva: sin relación
