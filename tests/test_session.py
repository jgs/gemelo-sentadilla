"""Integración sin broker: sesión sintética (formato idéntico al conector) → sesión del gemelo."""

from gemelo.models.session import Session
from gemelo.replay import synthetic_session
from gemelo.tags import K_OK, Q_OK

DEFAULT_MODELS = {
    "version": "test", "validated": False, "mvt": 0.30,
    "profile_points": [{"load": 60.0, "v": 1.00, "date": "2000-01-01"}, {"load": 100.0, "v": 0.60, "date": "2000-01-01"}],
    "mod002": {"r0": 0.01, "r1": 0.04, "r2": 0.1, "lam": 0.5, "tau": 120.0, "residual_sd": 0.05, "n_reps": 0, "n_sessions": 0},
}


def run_session():
    out = []
    s = Session(lambda topic, m: out.append((topic, m)), models=DEFAULT_MODELS)
    msgs = synthetic_session()
    for topic, m in msgs:
        s.handle(topic, m)
    return s, msgs, out


def test_synthetic_session_has_clean_data():
    _, msgs, _ = run_session()
    reps = [m for _, m in msgs if m["type"] == "rep"]
    assert len(reps) == 3 + 2 + 1 + 4 * 5
    assert all(t["q"] == Q_OK and t["k"] == K_OK for m in reps for t in m["body"]["tags"])
    ends = [m for _, m in msgs if m["type"] == "set" and m["body"]["tags"][0]["v"] == "ended"]
    assert len(ends) == 7 and all(m["body"]["tags"][0]["q"] == Q_OK for m in ends)


def test_session_learns_profile_and_recommends_every_set():
    s, _, out = run_session()
    recs = [m for t, m in out if m["type"] == "recommendation"]
    assert [r["body"]["set"] for r in recs] == [2, 3, 4, 5, 6, 7, 8]
    # El perfil del día sale de las 3 series de aproximación: ~0,66 m/s a 95 kg.
    assert abs(s.profile.predict(95) - 0.66) < 0.05
    last = recs[-1]["body"]["detail"]
    assert abs(last["load"] - 100) <= 5
    assert last["reasons"]
    # Cada serie conoce su carga y la recomendación que tenía antes de empezar (cierre del lazo).
    assert s.sets[4].load == 100 and s.sets[5].recommendation["for_set"] == 5


def test_slow_reps_raise_alerts():
    _, _, out = run_session()
    alerts = [m["body"] for _, m in out if m["type"] == "alert"]
    assert any(a["mode"] == "VL_EXCESIVA" for a in alerts)  # la última serie pierde ~30 %


def test_no_increase_after_a_set_over_the_velocity_loss_target():
    s, _, out = run_session()
    recs = {m["body"]["set"] - 1: m["body"]["detail"] for _, m in out if m["type"] == "recommendation"}
    for n, st in s.sets.items():
        if st.set_type == "trabajo" and st.vloss and st.vloss["v"] > 20:
            assert recs[n]["action"] != "subir", (n, st.vloss)
            assert recs[n]["blocked_increase"]
