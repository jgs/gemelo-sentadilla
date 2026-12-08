import pandas as pd
import pytest

from gemelo import calibrate, dataset
from gemelo.models import mod001, mod002, mod003
from gemelo.models.mod001 import ProfilePoint
from gemelo.models.mod002 import CalibrationSet, SetTracking
from gemelo.models.recommender import Goal, recommend_load
from conftest import A0, A1, B0, B1, synthetic_day

TRUE_A, TRUE_B = 1.60, -0.0100  # e1RM = (0,30 − 1,60)/−0,01 = 130 kg


# ---------------------------------------------------------------- Adaptador del conjunto público
def test_dataset_from_frame_builds_ordered_sets():
    rows = []
    for set_no, (pct, load, mvs) in zip((5, 6, 7), [(90, 135, [0.40, 0.30]), (80, 120, [0.55, 0.45, 0.35]),
                                                    (70, 105, [0.65, 0.5])]):
        for i, mv in enumerate(mvs, 1):
            rows.append({"ID": 3, "Sex": "F", "BM": 60.0, "Day": "Day 2", "Set": set_no, "Weight": load, "Rep": i,
                         "RIR": len(mvs) - i, "Day.1RM": 150.0, "Day.Perc.1RM": pct, "RIGHT.GYM.MV": mv,
                         "RIGHT.GYM.PV": float("nan")})
    (d,) = dataset.from_frame(pd.DataFrame(rows))
    assert (d.athlete, d.day, d.one_rm) == ("A03", 2, 150.0)
    assert [s.pct for s in d.sets] == [0.9, 0.8, 0.7]
    assert [s.n_reps for s in d.sets] == [2, 3, 2]
    assert d.sets[1].reps[-1].rir == 0 and d.sets[0].reps[0].pv is None


# ---------------------------------------------------------------- MOD-001
def test_mod001_recovers_line_and_e1rm():
    p = mod001.fit([ProfilePoint(load, TRUE_A + TRUE_B * load) for load in (60, 80, 100, 110)])
    assert p.a == pytest.approx(TRUE_A, abs=1e-6)
    assert p.e1rm() == pytest.approx(130, abs=0.1)
    assert p.in_validated_range(112) and not p.in_validated_range(130)


def test_mod001_needs_two_loads():
    with pytest.raises(ValueError):
        mod001.fit([ProfilePoint(80, 0.8), ProfilePoint(80, 0.82)])


# ---------------------------------------------------------------- MOD-002
def test_mod002_recovers_rir_velocity_relation(day1):
    m = mod002.fit([CalibrationSet(s.pct, [r.mv for r in s.reps]) for s in day1.sets])
    assert m.a(0.8) == pytest.approx(A0 + A1 * 0.8, abs=0.03)
    assert m.b(0.8) == pytest.approx(B0 + B1 * 0.8, abs=0.01)
    assert m.capacity(0.8) == 9 and m.capacity(0.75) == pytest.approx(11.5)
    assert m.in_validated_range(0.72) and not m.in_validated_range(0.5)


def test_mod002_needs_two_loads(day1):
    with pytest.raises(ValueError):
        mod002.fit([CalibrationSet(0.8, [r.mv for r in day1.sets[1].reps])])


def test_stop_advice_arrives_before_failure_on_an_unseen_day(day1, day2):
    inst = calibrate.calibrate(day1)
    for s in day2.sets:
        tr = SetTracking(inst.rir, s.load / inst.one_rm, target_rir=2.0)
        for r in s.reps:
            tr.add(r.mv)
        assert tr.stop_at is not None and tr.stop_at < s.n_reps
        assert 1 <= s.reps[tr.stop_at - 1].rir <= 3


def test_validation_protocol_reports_metrics(day1, day2):
    rows = calibrate.replay_day(calibrate.calibrate(day1), day2, margin=0.0)
    m = calibrate.summarise(rows)
    assert m["n_sets"] == 3 and m["rir_mae_all"] < 1.5
    assert m["stop_at_failure_pct"] == 0


def test_adaptive_factor_learns_a_stronger_day(day1):
    stronger = synthetic_day(day=2, seed=3, extra=3)
    rows = calibrate.replay_day(calibrate.calibrate(day1), stronger, margin=0.0)
    assert rows[-1]["pred_capacity"] > 14  # tras dos series con más repeticiones de las previstas


# ---------------------------------------------------------------- MOD-003
def tg(v, q=0, k=0):
    return {"v": v, "q": q, "k": k}


def test_mod003_rules():
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.28)}, mvt=0.30)[0].severity == "alarma"
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.33)}, mvt=0.30)[0].severity == "alarma"  # < MVT + 0,06
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.38)}, mvt=0.30)[0].severity == "aviso"  # < MVT + 0,11
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.50)}, mvt=0.30) == []
    assert mod003.check_rep({"BAR1.rep.vmean": tg(0.50, k=20)}, mvt=0.30)[0].mode == "DATO_NO_VALIDO"
    assert {f.mode for f in mod003.check_set(tg(32.0), pain=1)} == {"DOLOR", "VL_EXCESIVA"}


# ---------------------------------------------------------------- Recomendador
def test_recommender_targets_reps_in_reserve_and_caps_increase(day1):
    rir = calibrate.calibrate(day1).rir
    rec = recommend_load(rir, 150.0, last_load=105.0, goal=Goal(reps=5, target_rir=2))
    assert rec.load <= 110.0
    assert rec.expected_rir >= 2
    assert rec.reasons


def test_recommender_blocks_increase_with_pain(day1):
    rir = calibrate.calibrate(day1).rir
    rec = recommend_load(rir, 150.0, last_load=105.0, goal=Goal(reps=5), pain=True)
    assert rec.load <= 105.0 and rec.blocked_increase


def test_recommender_backs_off_when_goal_is_too_hard(day1):
    rir = calibrate.calibrate(day1).rir
    rec = recommend_load(rir, 150.0, last_load=135.0, goal=Goal(reps=6, target_rir=2))
    assert rec.action == "bajar"


def test_recommender_never_proposes_a_load_outside_the_validated_range(day1):
    rir = calibrate.calibrate(day1).rir  # calibrado entre el 70 % y el 90 % de 1RM
    rec = recommend_load(rir, 150.0, last_load=145.0, goal=Goal(reps=1, target_rir=0))
    assert rir.in_validated_range(rec.load / 150.0)
    low = recommend_load(rir, 150.0, last_load=90.0, goal=Goal(reps=5))  # 60 % de 1RM: fuera del rango
    assert rir.in_validated_range(low.load / 150.0) or low.blocked_increase
