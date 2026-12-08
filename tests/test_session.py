"""Integración sin broker: simulador (formato idéntico al conector) → sesión del gemelo."""

from gemelo import calibrate
from gemelo.models.repository import AthleteModels
from gemelo.models.session import Session
from gemelo.replay import dataset_session
from gemelo.tags import K_OK, Q_OK, catalog, coherence


def run(day1, day2):
    inst = calibrate.calibrate(day1)
    models = AthleteModels(inst.athlete, inst.one_rm, inst.profile, inst.rir, 0.0, "test", "sintético")
    out = []
    s = Session(lambda topic, m: out.append((topic, m)), models=models)
    msgs = dataset_session(day2, rest_s=60)
    for topic, m in msgs:
        s.handle(topic, m)
    return s, msgs, out


def test_simulator_publishes_clean_reps_with_dataset_velocities(day1, day2):
    _, msgs, _ = run(day1, day2)
    reps = [m for _, m in msgs if m["type"] == "rep"]
    assert len(reps) == sum(st.n_reps for st in day2.sets)
    assert all(t["q"] == Q_OK and t["k"] == K_OK for m in reps for t in m["body"]["tags"])
    measured = [next(t["v"] for t in m["body"]["tags"] if t["t"] == "BAR1.rep.vmean") for m in reps]
    real = [r.mv for st in day2.sets for r in st.reps]
    err = [abs(a - b) for a, b in zip(measured, real)]
    # Error de la cadena de medida (trayectoria → detector) frente a la velocidad del transductor del estudio.
    assert sum(err) / len(err) < 0.03 and max(err) < 0.08


def test_twin_never_receives_the_true_rir(day1, day2):
    _, msgs, _ = run(day1, day2)
    for _, m in msgs:
        if m["type"] != "truth":
            assert "rir" not in str(m).lower()


def test_twin_advises_stopping_with_reps_in_reserve(day1, day2):
    s, _, out = run(day1, day2)
    advice = [m["body"] for _, m in out if m["type"] == "advice" and m["body"]["rep"] > 0]
    assert len(advice) == sum(st.n_reps for st in day2.sets)
    for n, st in enumerate(day2.sets, 1):
        first_stop = next(a["rep"] for a in advice if a["set"] == n and a["detail"]["action"] == "parar")
        assert 1 <= st.reps[first_stop - 1].rir <= 3


def test_forecast_before_each_set_and_recommendation_after(day1, day2):
    s, _, out = run(day1, day2)
    forecasts = [m["body"] for _, m in out if m["type"] == "advice" and m["body"]["rep"] == 0]
    assert [f["set"] for f in forecasts] == [1, 2, 3]
    recs = [m["body"] for _, m in out if m["type"] == "recommendation"]
    assert [r["set"] for r in recs] == [2, 3, 4]
    assert s.sets[2].recommendation["for_set"] == 2  # cada serie sabe qué se le recomendó antes (cierre del lazo)


def test_published_tags_are_in_the_catalog_and_coherent(day1, day2):
    _, msgs, out = run(day1, day2)
    cat = catalog()
    for _, m in msgs + out:
        for t in m["body"].get("tags", []):
            assert t["t"] in cat, t["t"]
            if m["type"] in {"advice", "recommendation"}:
                assert coherence(t["t"], t["v"]) == K_OK, t


def test_demo_endpoint_refuses_without_dataset(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMELO_NO_BUS", "1")
    monkeypatch.setenv("GEMELO_DATASET", str(tmp_path / "no.xlsx"))
    from fastapi.testclient import TestClient

    from gemelo.models import service

    r = TestClient(service.app).post("/demo", json={"athlete": "A08"}, auth=("operador", "operador"))
    assert r.status_code == 409


def test_roles_and_health(monkeypatch):
    """REQ-0056 (roles) y REQ-0050 (estado de componentes)."""
    monkeypatch.setenv("GEMELO_NO_BUS", "1")
    monkeypatch.setenv("PANEL_PASSWORD_OPERADOR", "op-secreta")
    from fastapi.testclient import TestClient

    from gemelo.models import service

    c = TestClient(service.app)
    assert c.get("/state").status_code == 401
    assert c.get("/state", auth=("operador", "mala")).status_code == 401
    assert c.get("/state", auth=("observador", "observador")).status_code == 200
    assert c.post("/input", json={"rpe": 7}, auth=("observador", "observador")).status_code == 403
    assert c.post("/input", json={"rpe": 7}, auth=("operador", "op-secreta")).status_code == 200
    assert c.get("/incidents", auth=("operador", "op-secreta")).status_code == 403
    assert c.get("/incidents", auth=("administrador", "administrador")).status_code == 200
    h = c.get("/health").json()  # abierto: lo usa la comprobación de salud de Docker
    assert set(h["components"]) == {"sensor", "bus", "db", "models"}
    # vista del gemelo y catálogo de tags (REQ de visualización del modelo)
    assert c.get("/gemelo").status_code == 401
    assert "vista del gemelo" in c.get("/gemelo", auth=("observador", "observador")).text
    tags = c.get("/tags", auth=("observador", "observador")).json()
    assert "BAR1.rep.vmean" in str(tags)


def test_unmarking_pain_recomputes_the_recommendation_and_forecast_is_kept_per_set(day1, day2):
    s, _, out = run(day1, day2)
    n = max(s.sets)

    def last_rec():
        return [m["body"]["detail"] for _, m in out if m["type"] == "recommendation"][-1]

    before = last_rec()
    s.handle("input", {"type": "input", "body": {"session": s.session_id, "set": n, "tags": [{"t": "ATL1.set.pain", "v": 1}]}})
    assert any("dolor" in b for b in last_rec()["blocked_increase"])
    s.handle("input", {"type": "input", "body": {"session": s.session_id, "set": n, "tags": [{"t": "ATL1.set.pain", "v": 0}]}})
    assert last_rec() == before  # desmarcar el dolor devuelve la propuesta sin dolor
    snap = s.snapshot()
    assert all(x["forecast"] is not None for x in snap["sets"])


def test_decision_needs_a_finished_set(monkeypatch):
    monkeypatch.setenv("GEMELO_NO_BUS", "1")
    from fastapi.testclient import TestClient

    from gemelo.models import service

    c = TestClient(service.app)
    auth = ("operador", "operador")
    assert c.post("/input", json={"decision": "ajustar"}, auth=auth).status_code == 409
    assert c.post("/input", json={"set": 999, "decision": "ajustar"}, auth=auth).status_code == 409
