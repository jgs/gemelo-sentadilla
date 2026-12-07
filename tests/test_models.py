import random

import numpy as np
import pytest

from gemelo.models import mod001, mod002, mod003
from gemelo.models.mod001 import ProfilePoint
from gemelo.models.mod002 import FatigueParams, FatigueState, SessionData, SetRecord
from gemelo.models.recommender import Goal, recommend

TRUE_A, TRUE_B = 1.60, -0.0100  # e1RM = (0,30 − 1,60)/−0,01 = 130 kg


def profile():
    pts = [ProfilePoint(load, TRUE_A + TRUE_B * load) for load in (60, 80, 100, 110)]
    return mod001.fit(pts)


# ---------------------------------------------------------------- MOD-001
def test_mod001_recovers_line_and_e1rm():
    p = profile()
    assert p.a == pytest.approx(TRUE_A, abs=1e-6)
    assert p.b == pytest.approx(TRUE_B, abs=1e-8)
    assert p.e1rm() == pytest.approx(130, abs=0.1)
    assert p.in_validated_range(112) and not p.in_validated_range(130)


def test_mod001_old_points_weigh_less():
    pts = [ProfilePoint(60, 1.0, age_days=60), ProfilePoint(100, 0.5, age_days=60),
           ProfilePoint(60, 1.1), ProfilePoint(100, 0.6)]
    p = mod001.fit(pts)
    assert p.predict(60) == pytest.approx(1.1, abs=0.02)


def test_mod001_needs_two_loads():
    with pytest.raises(ValueError):
        mod001.fit([ProfilePoint(80, 0.8), ProfilePoint(80, 0.82)])


# ---------------------------------------------------------------- MOD-002
TRUE = np.array([0.012, 0.05, 0.15, 0.6, 150.0])


def synthetic_sessions(n=8, noise=0.02, seed=0):
    rng = random.Random(seed)
    prof = profile()
    sessions = []
    for _ in range(n):
        sets = []
        for k in range(4):
            rest = 1e4 if k == 0 else rng.choice([120.0, 240.0])
            load = rng.choice([90.0, 95.0, 100.0, 105.0])
            sets.append(SetRecord(load, rest, [0.0] * 5))
        data = SessionData(prof, sets)
        sim = mod002.simulate_session(TRUE, data)
        for s, vs in zip(sets, sim):
            s.vmeans = [v + rng.gauss(0, noise) for v in vs]
        sessions.append(data)
    return sessions


def test_mod002_fit_predicts_independent_sessions():
    train = synthetic_sessions(8, seed=1)
    test = synthetic_sessions(4, seed=2)
    params = mod002.fit(train)
    errs = []
    for d in test:
        pred = mod002.simulate_session(params.vector(), d)
        errs += [abs(o - p) for s, ps in zip(d.sets, pred) for o, p in zip(s.vmeans, ps)]
    assert np.mean(errs) < 0.03  # REQ-0030/0032 se validan con datos reales; aquí, coherencia del ajuste


def test_mod002_longer_rest_means_faster_next_set():
    prof = profile()
    params = FatigueParams(*TRUE)
    st = mod002.advance(FatigueState(), params, prof, SetRecord(100, 1e4, [0.60, 0.58, 0.56, 0.53, 0.50]))
    short = mod002.predict_next(st, params, prof, 100, 120, 5)
    long_ = mod002.predict_next(st, params, prof, 100, 240, 5)
    assert long_.v_first > short.v_first
    assert long_.risk_below_mvt <= short.risk_below_mvt


# ---------------------------------------------------------------- MOD-003
def tg(v, q=0, k=0):
    return {"v": v, "q": q, "k": k}


def test_mod003_rules():
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.28)}, mvt=0.30)[0].severity == "alarma"
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.33)}, mvt=0.30)[0].severity == "aviso"
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.50)}, mvt=0.30) == []
    bad = mod003.check_rep({"BAR1.rep.vmean": tg(0.50, k=20)}, mvt=0.30)
    assert bad[0].mode == "DATO_NO_VALIDO"
    assert mod003.check_rep({"BAR1.rep.xdev": tg(0.10)}, 0.3, xdev_mean=0.02)[0].mode == "DESVIO"
    modes = {f.mode for f in mod003.check_set(tg(32.0), pain=1)}
    assert modes == {"DOLOR", "VL_EXCESIVA"}


# ---------------------------------------------------------------- Recomendador
def test_recommender_never_increases_with_pain_and_caps_at_5kg():
    prof = profile()
    params = FatigueParams(*TRUE)
    fresh = FatigueState()
    rec = recommend(prof, params, fresh, last_load=90, goal=Goal(reps=5))
    assert rec.load - 90 <= 5
    assert rec.action in {"subir", "mantener"}
    blocked = recommend(prof, params, fresh, last_load=90, goal=Goal(reps=5), pain=True)
    assert blocked.load <= 90 and blocked.blocked_increase


def test_recommender_backs_off_under_heavy_fatigue():
    prof = profile()
    params = FatigueParams(*TRUE)
    tired = FatigueState(carry=0.25, last_generated=0.30)
    rec = recommend(prof, params, tired, last_load=110, goal=Goal(reps=5))
    assert rec.action == "bajar" or rec.rest_s == 240
    assert rec.reasons
