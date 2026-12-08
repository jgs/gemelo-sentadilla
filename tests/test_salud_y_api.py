"""Vigilancia del error de MOD-002 (REQ-0067) y modelos encapsulados como servicio sin estado (REQ-0035)."""

from gemelo.models.salud import LIMIT, ModelHealth


def advice(estimates):
    return [{"rep": i, "rir_estimate": e} for i, e in enumerate(estimates, 1)]


def test_health_opens_and_closes_an_incident():
    h = ModelHealth()
    real = [5, 4, 3, 2, 1, 0]
    err, change = h.on_truth("A08", 1, advice([5, 4, 3, 2, 1, 0]), real)
    assert err.mae == 0 and change is None and h.snapshot()["status"] == "en tolerancia"
    # El modelo se desvía: cree que quedan 4 más de las que quedan (p. ej. el atleta ha mejorado mucho)
    _, change = h.on_truth("A08", 2, advice([9, 8, 7, 6, 5, 4]), real)
    assert change is None  # media de la ventana: 2,0, todavía en el límite
    _, change = h.on_truth("A08", 3, advice([9, 8, 7, 6, 5, 4]), real)
    assert change == "fuera" and h.mae() > LIMIT and h.bias() > 0
    for n in (4, 5):
        _, change = h.on_truth("A08", n, advice([5, 4, 3, 2, 1, 0]), real)
    assert change == "dentro" and h.snapshot()["status"] == "en tolerancia"


def test_health_uses_only_reps_near_failure_and_resets_by_athlete():
    h = ModelHealth()
    err, _ = h.on_truth("A08", 1, advice([12, 10, 3]), [10, 7, 2])  # solo cuenta la de RIR real ≤ 4
    assert err.n == 1 and err.mae == 1
    h.on_truth("A09", 1, advice([2]), [2])
    assert h.athlete == "A09" and len(h.window) == 1


def test_service_watches_model_error_with_truth(monkeypatch):
    monkeypatch.setenv("GEMELO_NO_BUS", "1")
    from fastapi.testclient import TestClient

    from gemelo.models import service
    from gemelo.tags import envelope, tag_value, topic_for

    c = TestClient(service.app)
    sid = "TEST-SALUD"
    service._on_bus(topic_for("input"), envelope("input", {"session": sid, "set": None,
                                                         "tags": [tag_value("BAR1.set.load", 100.0)]}))
    st = service.session._set(1)
    st.advice[:] = advice([9, 8, 7, 6])  # el gemelo cree que quedan muchas…
    for n in (1, 2, 3):
        service.session.sets.setdefault(n, st)
        service._on_bus(topic_for("truth"), envelope("truth", {"session": sid, "set": n, "rir": [3, 2, 1, 0]}))
    h = c.get("/models/health", auth=("observador", "observador")).json()
    assert h["status"] == "fuera de tolerancia" and h["mae"] == 6
    inc = c.get("/incidents", auth=("administrador", "administrador")).json()
    assert any(i["component"] == "MOD-002" and i["event"] == "fuera de tolerancia" for i in inc)


def test_models_as_stateless_services(monkeypatch):
    monkeypatch.setenv("GEMELO_NO_BUS", "1")
    from fastapi.testclient import TestClient

    from gemelo.models import service

    c = TestClient(service.app)
    m = service.session.models
    auth = ("operador", "operador")
    load = round(0.8 * m.one_rm)
    fast = c.post("/mod002/predict", json={"load": load, "mv": [0.6, 0.58]}, auth=auth).json()
    slow = c.post("/mod002/predict", json={"load": load, "mv": [m.rir.mvt + 0.02] * 2, "reps_done": 8}, auth=auth).json()
    assert fast["rir"] > slow["rir"] and slow["advice"] == "parar" and fast["in_validated_range"]
    assert c.post("/mod002/predict", json={"load": load, "mv": [0.5]}, auth=("observador", "observador")).status_code == 403
    d = c.post("/mod003/check", json={"vmean": m.rir.mvt - 0.05, "vloss": 35, "pain": 1}, auth=auth).json()
    assert {f["mode"] for f in d["findings"]} == {"REP_LENTA", "VL_EXCESIVA", "DOLOR"}
    d = c.post("/mod003/check", json={"vmean": 0.5, "k": 20}, auth=auth).json()
    assert [f["mode"] for f in d["findings"]] == ["DATO_NO_VALIDO"]
