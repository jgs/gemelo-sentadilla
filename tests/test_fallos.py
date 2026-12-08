"""Anomalía provocada (marcador tapado) y respuesta del gemelo: diagnóstico, dato descartado y consejo a tiempo."""

import pytest

from gemelo import calibrate
from gemelo.models.repository import AthleteModels
from gemelo.models.session import Session
from gemelo.replay import dataset_session, parse_faults
from gemelo.tags import K_MARKER_LOST, K_OK


def run(day1, day2, faults=None):
    inst = calibrate.calibrate(day1)
    models = AthleteModels(inst.athlete, inst.one_rm, inst.profile, inst.rir, 0.0, "test", "sintético")
    out = []
    s = Session(lambda topic, m: out.append((topic, m)), models=models)
    msgs = dataset_session(day2, rest_s=60, faults=faults)
    for topic, m in msgs:
        s.handle(topic, m)
    return s, msgs, out


def test_parse_faults():
    assert parse_faults("2:3") == {2: (3,)}
    assert parse_faults("2:3, 2:4,3:1") == {2: (3, 4), 3: (1,)}
    assert parse_faults(None) == {}
    with pytest.raises(ValueError):
        parse_faults("2-3")


def test_occluded_rep_is_flagged_and_not_used(day1, day2):
    s, msgs, out = run(day1, day2, faults={2: (3,)})
    reps = [m["body"] for _, m in msgs if m["type"] == "rep"]
    assert len(reps) == sum(st.n_reps for st in day2.sets)  # la repetición se detecta igual
    bad = [r for r in reps if any(t["k"] != K_OK for t in r["tags"])]
    assert [(r["set"], r["rep"]) for r in bad] == [(2, 3)]
    assert all(t["k"] == K_MARKER_LOST for t in bad[0]["tags"])
    alerts = [m["body"] for _, m in out if m["type"] == "alert"]
    assert any(a["mode"] == "DATO_NO_VALIDO" and a["set"] == 2 and a["rep"] == 3 and "marcador perdido" in a["message"]
               for a in alerts)
    assert any(a["mode"] == "DATO_NO_VALIDO" and a["rep"] is None and "repetición 3" in a["message"] for a in alerts)
    advice = [m["body"] for _, m in out if m["type"] == "advice" and m["body"]["rep"] > 0 and m["body"]["set"] == 2]
    assert 3 not in [a["rep"] for a in advice]  # sin consejo con un dato no fiable…
    assert len(advice) == day2.sets[1].n_reps - 1  # …pero sí en todas las demás
    rec = s.sets[3].recommendation  # la propuesta tras la serie 2
    assert rec["action"] != "subir"  # serie con datos no fiables: no se sube carga


def test_lost_rep_still_counts_for_the_estimate(day1, day2):
    """Tras una repetición perdida, MOD-002 sigue contando las repeticiones hechas. Antes de la corrección la
    parte de capacidad contaba una menos: el RIR salía medio punto alto y el consejo de parar llegaba tarde."""

    def estimates(out):
        return {m["body"]["rep"]: m["body"]["detail"]["rir_estimate"] for _, m in out
                if m["type"] == "advice" and m["body"]["set"] == 2 and m["body"]["rep"] > 0}

    clean = estimates(run(day1, day2)[2])
    faulty = estimates(run(day1, day2, faults={2: (2,)})[2])
    assert 2 not in faulty
    late = [r for r in faulty if r >= 6]  # cuando la media de las dos últimas velocidades ya no incluye el hueco
    assert late and all(abs(faulty[r] - clean[r]) <= 0.15 for r in late)


def test_snapshot_keeps_lost_rep_in_its_place(day1, day2):
    """El panel y la vista del gemelo redibujan desde /state: la repetición no fiable sigue en su sitio."""
    s, _, _ = run(day1, day2, faults={2: (3,)})
    snap = next(x for x in s.snapshot()["sets"] if x["number"] == 2)
    assert [r["rep"] for r in snap["reps"]] == list(range(1, day2.sets[1].n_reps + 1))
    assert [r["rep"] for r in snap["reps"] if r["bad"]] == [3]
    assert len(snap["vmeans"]) == len(snap["reps"]) - 1  # vmeans sigue siendo solo las fiables
