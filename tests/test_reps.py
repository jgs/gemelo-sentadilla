import pytest

from gemelo.sim import squat_set
from gemelo.tags import K_INCOHERENT, K_MARKER_LOST, K_OK
from gemelo.vision.reps import RepDetector, SetTracker, velocity_loss


def run(samples):
    det = RepDetector()
    return [r for s in samples if (r := det.update(s)) is not None]


@pytest.mark.parametrize("fps", [30, 60])
def test_detects_every_rep_with_accurate_mean_velocity(fps):
    target = [0.62, 0.58, 0.55, 0.50, 0.44, 0.32]
    truth: list[float] = []
    reps = run(squat_set(target, fps=fps, seed=1, truth=truth))
    assert len(reps) == len(target)
    errors = [abs(rep.vmean - v) for rep, v in zip(reps, truth)]
    # REQ-0018 exige MAE ≤ 0,05 m/s frente a la referencia real. Con ruido de 2 mm por fotograma y sin error
    # de escala, el detector por sí solo debe quedar muy por debajo: MAE ≤ 0,02 y ninguna > 0,04 m/s.
    assert sum(errors) / len(errors) <= 0.02
    assert max(errors) <= 0.04
    for rep in reps:
        assert rep.k == K_OK
        assert rep.rom == pytest.approx(0.55, abs=0.03)


def test_slow_grinding_rep_is_detected():
    reps = run(squat_set([0.35, 0.25], seed=2))
    assert len(reps) == 2
    assert reps[1].vmean == pytest.approx(0.25, abs=0.03)


def test_no_false_reps_when_standing_still():
    samples = squat_set([], pause_s=20, seed=3)
    assert run(samples) == []


def test_marker_loss_sets_k20():
    reps = run(squat_set([0.6, 0.6], lost_prob=0.25, seed=4))
    assert reps, "debe seguir detectando aunque se pierdan fotogramas"
    assert all(r.k == K_MARKER_LOST for r in reps)


def test_partial_rep_is_incoherent():
    reps = run(squat_set([0.5], rom=0.18, seed=5))
    # 0,18 m supera el umbral de emisión pero no el de repetición válida
    assert len(reps) == 1 and reps[0].k == K_INCOHERENT


def test_horizontal_drift_is_measured():
    reps = run(squat_set([0.55], drift_x=0.08, seed=6))
    assert reps[0].xdev == pytest.approx(0.08, abs=0.02)


def test_velocity_loss_fastest_to_last():
    assert velocity_loss([0.60, 0.62, 0.55, 0.496]) == pytest.approx(20.0, abs=0.1)
    assert velocity_loss([0.5]) == 0.0


def test_set_tracker_closes_after_gap():
    tr = SetTracker(gap_s=10)
    reps = run(squat_set([0.6, 0.55], seed=7))
    assert tr.add_rep(reps[0]) is True
    assert tr.add_rep(reps[1]) is False
    assert tr.check_end(reps[1].t_end + 5) is None
    done = tr.check_end(reps[1].t_end + 11)
    assert done is not None and len(done) == 2
    assert tr.set_index == 1
